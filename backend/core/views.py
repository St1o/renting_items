import hashlib
import io
import json
import uuid
from decimal import InvalidOperation
from pathlib import Path
from PIL import Image, ImageOps, UnidentifiedImageError
from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ObjectDoesNotExist, ValidationError as DjangoValidationError
from django.core.files.base import ContentFile
from django.db import transaction, IntegrityError
from django.db.models import Q
from django.http import FileResponse
from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_handler
from .models import *
from .services import now, sweep, action, event, staff, owns, require

def exception_handler(exc, context):
    if isinstance(exc, (ValueError, TypeError, InvalidOperation, DjangoValidationError)):
        exc=ValidationError("Проверьте формат и допустимые значения полей.")
    if isinstance(exc, ObjectDoesNotExist):
        exc=ValidationError("Запись не найдена.")
    if isinstance(exc, IntegrityError):
        exc=ValidationError("Конфликт данных. Обновите экран и повторите.")
    return drf_handler(exc, context)

def process_due():
    with transaction.atomic():
        Clock.objects.get_or_create(pk=1)
        Clock.objects.select_for_update().get(pk=1)
        sweep()

@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    user=authenticate(username=request.data.get("username"),password=request.data.get("password"))
    if not user:raise ValidationError("Неверное имя или пароль.")
    return Response({"token":Token.objects.get_or_create(user=user)[0].key})

@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):
    name=str(request.data.get("username","")).strip()
    require(3<=len(name)<=40 and name.isascii() and name.replace("_","").isalnum(),"Логин — 3–40 латинских букв, цифр или _.")
    password=str(request.data.get("password",""))
    user=get_user_model()(username=name,first_name=str(request.data.get("name",""))[:100])
    try:validate_password(password,user)
    except DjangoValidationError as e:raise ValidationError(e.messages)
    require(not get_user_model().objects.filter(username=name).exists(),"Имя уже занято.")
    user.set_password(password);user.save()
    return Response({"token":Token.objects.create(user=user).key},status=201)

@api_view(["POST"])
def logout(request):
    Token.objects.filter(user=request.user).delete()
    return Response({"message":"Вы вышли из аккаунта."})

def users_rating(user,role):
    rows=list(Rating.objects.filter(user=user,role=role,reviewed=True,disputed=False,
        created_at__gte=now()-timedelta(days=365)).order_by("-created_at","-pk").values_list("score",flat=True)[:20])
    return {"value":round(sum(rows)/len(rows),2) if rows else None,"count":len(rows)}

from datetime import timedelta

def allowed_photo(user,photo):
    return (user.is_staff or photo.kind=="catalog" or photo.item.owner_id==user.pk or
        (photo.rental_id and photo.rental.renter_id==user.pk))

@api_view(["GET"])
def snapshot(request):
    process_due()
    user=request.user
    rentals=Rental.objects.select_related("item__owner","renter").order_by("pk")
    if not user.is_staff:rentals=rentals.filter(Q(renter=user)|Q(item__owner=user))
    claims=Claim.objects.select_related("item__owner","rental__renter").order_by("pk")
    if not user.is_staff:claims=claims.filter(Q(reporter=user)|Q(item__owner=user)|Q(rental__renter=user))
    photos=Photo.objects.select_related("item","rental").order_by("pk")
    photos=[p for p in photos if allowed_photo(user,p)]
    events=Event.objects.select_related("actor")
    if not user.is_staff:events=events.filter(Q(actor=user)|Q(item__owner=user)|Q(rental__renter=user))
    visible_items=Item.objects.select_related("owner").all().order_by("pk")
    if not user.is_staff:
        visible_items=visible_items.filter(Q(status__in=["available","reserved","checking","rented","quarantine","charging","paused"])|Q(owner=user)|Q(rental__renter=user)).distinct()
    ratings=Rating.objects.select_related("user","rental__item").order_by("pk")
    if not user.is_staff:ratings=ratings.filter(user=user)
    return Response({
        "me":{"id":user.pk,"username":user.username,"name":user.first_name or user.username,"staff":user.is_staff,
              "renter_rating":users_rating(user,"renter"),"owner_rating":users_rating(user,"owner")},
        "now":now(),"simulator":settings.POLKA_SIMULATOR,
        "items":[dict(id=i.pk,owner=i.owner_id,owner_name=i.owner.first_name or i.owner.username,
            owner_rating=users_rating(i.owner,"owner"),name=i.name,description=i.description,category=i.category,
            daily_price=i.daily_price,status=i.status,tag=i.tag,serial=i.serial,identity_confirmed=i.identity_confirmed,
            components=i.components,cell=i.cell_id,charge_required=i.charge_required,charge_level=i.charge_level,
            charging_connected=i.charging_connected,independent_check=i.independent_check,safety_reports=i.safety_reports,
            publish_after=i.publish_after,owner_collect_due=i.owner_collect_due) for i in visible_items],
        "rentals":list(rentals.values("id","item_id","renter_id","renter__username","state","days","total","taken_at",
            "inspection_due","started_at","due_at","returned_at","reserved_until","return_requested_at")),
        "lockers":list(Locker.objects.order_by("pk").values()),
        "cells":list(Cell.objects.order_by("locker_id","number").values()),
        "tickets":list(Ticket.objects.filter(active=True).order_by("joined_at","pk").values()),
        "claims":list(claims.values("id","item_id","rental_id","description","status","decision","proposed_amount","liable_user_id","created_at")),
        "payments":list(Payment.objects.filter(rental__in=rentals).order_by("pk").values()),
        "photos":[dict(id=p.pk,item_id=p.item_id,rental_id=p.rental_id,kind=p.kind,width=p.width,height=p.height,
            byte_size=p.byte_size,created_at=p.created_at,digest=p.digest,original_name=Path(p.original.name).name) for p in photos],
        "events":[dict(id=e.pk,actor=e.actor.username if e.actor else "Система",kind=e.kind,description=e.description,
            item_id=e.item_id,rental_id=e.rental_id,at=e.at,data=e.data) for e in events.order_by("-at","-pk")[:200]],
        "ratings":list(ratings.values("id","user_id","user__username","rental_id","role","score","reason","disputed","reviewed")),
        "stats":{"items":Item.objects.count(),"rentals":rentals.count(),"open_claims":claims.filter(status__in=["open","appealed"]).count()},
    })

@api_view(["POST"])
def mutate(request):
    process_due()
    kind=str(request.data.get("kind",""))
    data=request.data.get("data",{})
    require(isinstance(data,dict),"Ожидается объект data.")
    try:key=uuid.UUID(request.headers.get("Idempotency-Key",""))
    except (ValueError,AttributeError):raise ValidationError("Нужен UUID в Idempotency-Key.")
    fingerprint=hashlib.sha256(json.dumps({"kind":kind,"data":data},sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    with transaction.atomic():
        # Global serialization is intentional for the single-computer prototype.
        Clock.objects.select_for_update().get(pk=1)
        previous=Mutation.objects.filter(actor=request.user,key=key).first()
        if previous:
            require(previous.fingerprint==fingerprint,"Ключ повторно использован для другой команды.")
            return Response(previous.response)
        result=action(request.user,kind,data)
        Mutation.objects.create(actor=request.user,key=key,fingerprint=fingerprint,response=result)
    return Response(result)

@api_view(["POST"])
def upload(request):
    process_due()
    item=Item.objects.get(pk=request.data.get("item"))
    kind=request.data.get("kind")
    require(kind in ("catalog","baseline","issue","return","damage"),"Некорректный вид снимка.")
    r=Rental.objects.filter(pk=request.data.get("rental"),item=item).first() if request.data.get("rental") else None
    if kind in ("catalog","baseline"):owns(request.user,item)
    else:
        require(r is not None,"Снимок осмотра связан с заказом.")
        if not (request.user.is_staff or request.user==item.owner or request.user==r.renter):raise PermissionDenied()
    if kind=="baseline":require(item.status in ("draft","ready"),"Эталон после выдачи не перезаписывается.")
    f=request.FILES.get("file")
    require(f is not None and 0<f.size<=10*1024*1024,"Загрузите JPEG, PNG или WebP до 10 МБ.")
    raw=f.read()
    try:
        with Image.open(io.BytesIO(raw)) as im:
            require(im.format in ("JPEG","PNG","WEBP"),"Поддерживаются JPEG, PNG и WebP.")
            require(im.width*im.height<=24_000_000,"Изображение не больше 24 мегапикселей.")
            fmt=im.format;im.verify()
        with Image.open(io.BytesIO(raw)) as im:
            rgb=ImageOps.exif_transpose(im).convert("RGB")
            width,height=rgb.size
            sizes=[]
            for bound in (1600,360):
                image=rgb.copy();image.thumbnail((bound,bound))
                out=io.BytesIO();image.save(out,format="WEBP",quality=82);sizes.append(out.getvalue())
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError):
        raise ValidationError("Повреждённое или недопустимое изображение.")
    p=Photo(item=item,rental=r,uploader=request.user,kind=kind,digest=hashlib.sha256(raw).hexdigest(),
        width=width,height=height,byte_size=len(raw),created_at=now())
    stem=uuid.uuid4().hex
    p.original.save(stem+"."+{"JPEG":"jpg","PNG":"png","WEBP":"webp"}[fmt],ContentFile(raw),save=False)
    p.preview.save(stem+".webp",ContentFile(sizes[0]),save=False)
    p.thumbnail.save(stem+".webp",ContentFile(sizes[1]),save=False)
    p.save()
    event(request.user,"photo_saved",f"Сохранён снимок {kind}, SHA-256 и две версии просмотра.",item,r,photo=p.pk)
    return Response({"id":p.pk},status=201)

@api_view(["GET"])
def photo(request,pk,variant):
    p=Photo.objects.select_related("item","rental").get(pk=pk)
    if not allowed_photo(request.user,p):raise PermissionDenied()
    require(variant in ("original","preview","thumbnail"),"Неизвестный размер.")
    f=getattr(p,variant)
    response=FileResponse(f.open("rb"),content_type=("image/webp" if variant!="original" else "application/octet-stream"))
    response["Cache-Control"]="private, max-age=3600"
    response["Vary"]="Authorization"
    response["X-Content-Type-Options"]="nosniff"
    return response

@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    return Response({"status":"ok","product":"polka","version":"1.0.0"})
