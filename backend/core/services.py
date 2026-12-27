from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.db import connection
from django.db.models import Sum, F
from django.utils import timezone
from rest_framework.exceptions import ValidationError, PermissionDenied
from .models import Clock, Item, Rental, Ticket, Payment, Claim, Event, Rating, Withdrawal, Locker, Cell

def lock_clock():
    """Caller owns an atomic block; acquire the local prototype's write lock."""
    if connection.vendor == "sqlite":
        # Reserve the single SQLite writer before reading the transaction state.
        Clock.objects.filter(pk=1).update(offset=F("offset"))
        Clock.objects.get_or_create(pk=1)
        return Clock.objects.get(pk=1)
    Clock.objects.get_or_create(pk=1)
    return Clock.objects.select_for_update().get(pk=1)


def now():
    clock, _ = Clock.objects.get_or_create(pk=1)
    return timezone.now() + timedelta(seconds=clock.offset)

def require(test, message):
    if not test:
        raise ValidationError(message)

def staff(user):
    if not user.is_staff:
        raise PermissionDenied("Это действие доступно оператору.")

def owns(user, item):
    if user != item.owner and not user.is_staff:
        raise PermissionDenied("Это другая вещь.")

def rental_access(user, r):
    if user != r.renter and not user.is_staff:
        raise PermissionDenied("Это чужой заказ.")

def event(user, kind, message, item=None, rental=None, **data):
    return Event.objects.create(actor=user, kind=kind, description=message, item=item,
                                rental=rental, at=now(), data=data)

def payment(r, kind, amount, status="confirmed"):
    return Payment.objects.get_or_create(rental=r, kind=kind,
        defaults={"amount": amount, "status": status, "created_at": now()})[0]

def settle(r):
    if r.started_at:
        payment(r, "capture", r.total)
        refunded = Payment.objects.filter(rental=r,kind="refund",status="confirmed").aggregate(s=Sum("amount"))["s"] or Decimal(0)
        base = max(r.total - refunded, Decimal(0))
        payment(r, "commission", (base * Decimal(settings.COMMISSION)).quantize(Decimal(".01")))
        payment(r, "owner_payout", (base * (1 - Decimal(settings.COMMISSION))).quantize(Decimal(".01")))
    else:
        payment(r, "release", r.total)

def available(item):
    if not item.identity_confirmed or not item.cell:
        return "draft"
    if item.publish_after and now() < item.publish_after:
        return "paused"
    if item.charge_required and item.charge_level < 80:
        return "charging"
    return "available"

def release_post(r):
    Locker.objects.filter(post_rental=r).update(post_rental=None, power=False)
    Ticket.objects.filter(rental=r,active=True).update(active=False)

def cancel(user, r, reason="Отмена своей брони"):
    require(r.state in ("reserved","waiting"),"Отменить можно только бронь до выдачи.")
    require(not r.item.cell or (not r.item.cell.door_open and r.item.cell.present),"Сначала закрыть дверцу и подтвердить наличие вещи.")
    r.state="cancelled";r.save()
    release_post(r)
    r.item.status=available(r.item);r.item.save()
    payment(r,"release",r.total)
    event(user,"booking_cancelled",reason,r.item,r)

def open_claim(user, item, r, description):
    require(description.strip(), "Опишите проблему.")
    require(len(description)<=4000,"Описание слишком длинное.")
    item.safety_reports += 1
    item.independent_check = item.safety_reports > 1
    item.status="quarantine"
    item.owner_collect_due=now()+timedelta(hours=24)
    item.save()
    claim=Claim.objects.create(item=item,rental=r,reporter=user,description=description,created_at=now())
    event(user,"safety_report",description,item,r,claim=claim.pk)
    return claim

def sweep():
    """Caller holds the Clock row lock. The worker and all mutations use the same lock."""
    t=now()
    for r in Rental.objects.select_related("item").filter(state__in=Rental.ACTIVE):
        if r.state=="reserved" and t>=r.reserved_until:
            cancel(None,r,"Истёк срок явки.")
        elif r.state=="checking" and t>=r.inspection_due:
            r.state="return_due";r.due_at=r.inspection_due+timedelta(minutes=5);r.save()
            Locker.objects.filter(post_rental=r).update(power=False)
            event(None,"inspection_timeout","Пять минут истекли. Аренда не началась.",r.item,r)
        elif r.state in ("active","return_due") and r.due_at and t>=r.due_at+timedelta(hours=24) and not r.return_requested_at:
            r.state="lost";r.save();release_post(r);settle(r)
            open_claim(r.renter,r.item,r,"Нет возврата через 24 часа после срока. Начат разбор.")
    # Recover fully charged items blocked by the earlier charge-button behavior.
    for item in Item.objects.filter(status="charging",charge_required=True,charge_level__gte=80):
        last=Event.objects.filter(item=item,kind__in=["published","demo_initialized","identity_bound","relist_requested"]).order_by("-at","-pk").first()
        item.charge_ready_at=None
        item.status=available(item) if last and last.kind in ("published","demo_initialized") else "ready"
        item.save()
        event(None,"charge_ready_recovered","Заряда достаточно. Ожидание зарядки снято.",item)
    for item in Item.objects.filter(status__in=["charging","ready"],charge_ready_at__lte=t,charging_connected=True):
        awaiting_publication = item.status == "ready"
        item.charge_level=100
        item.charge_ready_at=None
        if not awaiting_publication:
            item.status=available(item)
        item.save()
        event(None,"charged","Симулятор подтвердил готовность заряда.",item)
    for item in Item.objects.filter(status="paused",publish_after__lte=t):
        item.status=available(item);item.save()
    for item in Item.objects.filter(status="quarantine",owner_collect_due__lte=t):
        if not Event.objects.filter(item=item,kind="collection_due",at__gte=item.owner_collect_due).exists():
            event(None,"collection_due","Срок вывоза истёк. Задание на перемещение оператору.",item)

def action(user, kind, data):
    t=now()
    if kind=="advance":
        staff(user)
        require(settings.POLKA_SIMULATOR,"Симулятор отключён.")
        seconds=int(data.get("seconds",0))
        require(0<seconds<=2592000,"Можно перенести время на 1–2592000 секунд.")
        c=Clock.objects.get(pk=1);c.offset+=seconds;c.save()
        sweep();event(user,"clock_advanced",f"Время сдвинуто на {seconds} с.")
        return {"message":"Время изменено"}
    if kind=="locker":
        staff(user);require(settings.POLKA_SIMULATOR,"Симулятор отключён.")
        locker=Locker.objects.get(pk=data.get("locker"))
        mode=data.get("mode")
        require(mode in ("online","offline","fault","repair","disconnect","retract"),"Неизвестное событие.")
        if mode in ("online","offline"): locker.online=mode=="online"
        if mode=="fault": locker.post_fault=True;locker.power=False
        if mode=="repair": locker.post_fault=False
        if mode=="disconnect": locker.cable_connected=False
        if mode=="retract":
            require(not locker.power and not locker.cable_connected,"Сначала снять питание и отсоединить кабель.")
            locker.cable_parked=True
        if mode in ("offline","fault"): locker.power=False
        locker.save()
        event(user,"device_"+mode,f"Событие шкафа «{mode}»",locker.post_rental.item if locker.post_rental else None,locker.post_rental)
        return {"message":"Событие записано"}
    if kind=="new_item":
        name=str(data.get("name","")).strip()
        require(2<=len(name)<=160,"Название должно содержать от 2 до 160 символов.")
        price=Decimal(str(data.get("daily_price",0)))
        require(0<price<=100000,"Укажите цену от 0.01 до 100000 рублей.")
        components=data.get("components",[])
        require(isinstance(components,list) and len(components)<=30 and all(isinstance(s,str) and 0<len(s)<=120 for s in components),"Некорректный комплект.")
        item=Item.objects.create(owner=user,name=name,daily_price=price,description=str(data.get("description",""))[:4000],
            category=str(data.get("category","other"))[:30],components=components,
            charge_required=bool(data.get("charge_required",False)))
        event(user,"item_created","Заявка на размещение",item)
        return {"message":"Создана заявка. Следующий шаг — метка.","item":item.pk}
    if kind in ("initialize","publish","diagnose","charge","withdraw","cell","relist"):
        item=Item.objects.select_related("cell__locker","owner").get(pk=data.get("item"))
        if kind!="cell": owns(user,item)
        if kind=="initialize":
            require(item.status=="draft","Инициализация допустима только для заявки.")
            tag=str(data.get("tag","")).strip()
            require(3<=len(tag)<=80,"Укажите метку длиной 3–80 символов.")
            require(data.get("observed_tag")==tag,"Повторное считывание должно совпасть с нанесённой меткой.")
            require(not Item.objects.exclude(pk=item.pk).filter(tag=tag).exists(),"Метка уже связана с другой вещью.")
            cell=Cell.objects.select_related("locker").get(pk=data.get("cell"))
            require(cell.locker.online and not cell.fault and not cell.door_open and not cell.present and not Item.objects.filter(cell=cell).exists(),"Нужна свободная исправная закрытая ячейка.")
            require(item.photo_set.filter(kind="baseline").exists(),"Сначала загрузите снимок конкретного экземпляра.")
            item.tag=tag;item.serial=str(data.get("serial",""))[:120];item.identity_confirmed=True;item.cell=cell
            cell.present=True;cell.save();item.status="ready";item.save()
            event(user,"identity_bound","Метка считана, создан паспорт.",item,tag=tag,cell=cell.pk)
        elif kind=="publish":
            require(item.status in ("ready","paused"),"Публикация доступна после приёма или окончания паузы.")
            require(not item.publish_after or t>=item.publish_after,"Пока действует пауза повторной публикации.")
            require(item.identity_confirmed and item.cell and item.cell.present and not item.cell.door_open,"Предмет должен находиться в запертой ячейке.")
            item.status=available(item);item.save();event(user,"published","Карточка опубликована или ожидает зарядки.",item)
        elif kind=="diagnose":
            staff(user)
            require(item.status=="quarantine","Диагностика проводится для заблокированной вещи.")
            require(not item.rental_set.filter(state__in=Rental.ACTIVE).exists(),"Сначала принять вещь обратно.")
            note=str(data.get("note","")).strip()
            require(len(note)>=10,"Опишите, как проверили заявленный симптом.")
            require(not item.independent_check or data.get("independent") is True,"После повторной жалобы нужна независимая диагностика.")
            require(item.cell and item.cell.present and not item.cell.door_open,"Нужна вещь в закрытой ячейке.")
            item.status=available(item);item.owner_collect_due=None;item.save()
            event(user,"diagnosed",note,item,independent=bool(data.get("independent")))
        elif kind=="charge":
            require(item.status in ("charging","ready","available"),"Этот статус не допускает зарядку.")
            require(item.charge_required,"Для этой вещи зарядка не предусмотрена.")
            already_charging = item.charging_connected and item.charge_ready_at and item.charge_ready_at > t
            item.charging_connected=True
            if item.charge_level >= 80:
                item.charge_ready_at=None
                if item.status == "charging":
                    item.status=available(item)
                message="Заряда достаточно. Ожидание зарядки не требуется."
            else:
                if not already_charging:
                    item.charge_ready_at=t+timedelta(minutes=30)
                if item.status != "ready":
                    item.status="charging"
                message="Зарядка подключена. Готовность через 30 минут от первого подключения."
            item.save()
            event(user,"charge_connected",message,item)
            return {"message":message,"item":item.pk}
        elif kind=="withdraw":
            live=item.rental_set.filter(state__in=Rental.ACTIVE).first()
            if live:
                require(live.state=="reserved","После явки клиента дождитесь завершения заказа.")
                staff(user)
                require(str(data.get("reason","")).strip(),"Оператор должен указать причину срыва.")
                cancel(user,live,"Оператор согласовал отзыв владельца.")
                item.refresh_from_db()
            require(item.status in ("available","ready","paused","charging","quarantine"),"Вывоз пока недоступен.")
            require(not item.claim_set.exclude(status__in=["dismissed","resolved"]).exists(),"Предмет находится в разборе. Нужен разрешённый вывод оператором.")
            cell=item.cell
            require(cell and cell.present and not cell.door_open and not cell.fault,"Нужно подтвердить изъятие и исправность ячейки.")
            forced=bool(item.owner_collect_due)
            if not forced:
                Withdrawal.objects.create(item=item,at=t)
                count=Withdrawal.objects.filter(item=item,at__gte=t-timedelta(days=30)).count()
                if count>=3:item.publish_after=t+timedelta(days=7)
            cell.present=False;cell.save()
            item.cell=None;item.status="withdrawn";item.save()
            event(user,"owner_collected","Симулятор подтвердил вывоз владельцем.",item)
        elif kind=="relist":
            require(item.status=="withdrawn","Повторное размещение после вывоза.")
            item.status="draft";item.save()
            event(user,"relist_requested","Повторный приём с сохранением прежнего паспорта и метки.",item)
        elif kind=="cell":
            staff(user);require(settings.POLKA_SIMULATOR,"Симулятор отключён.")
            require(item.cell,"У вещи нет ячейки.")
            mode=data.get("mode")
            require(mode in ("open","close","steal","fault","repair"),"Неизвестное событие.")
            cell=item.cell
            if mode=="open": cell.door_open=True
            if mode=="close":
                require(not cell.fault,"Замок неисправен.")
                cell.door_open=False
            if mode=="fault": cell.fault=True
            if mode=="repair": cell.fault=False
            if mode=="steal":
                require(cell.door_open,"Кража в симуляторе требует открытой дверцы.")
                cell.present=False
                open_claim(user,item,None,"Предмет исчез из открытой ячейки. Ответственный не установлен.")
            cell.save();event(user,"cell_"+mode,"Изменение датчиков ячейки",item,cell=cell.pk)
        return {"message":"Действие выполнено","item":item.pk}
    if kind=="book":
        item=Item.objects.select_related("cell__locker").get(pk=data.get("item"))
        require(item.owner!=user,"Свою вещь арендовать нельзя.")
        require(data.get("rules_accepted") is True,"Подтвердите общие правила осмотра и обращения.")
        require(item.status=="available" and item.cell and item.cell.present,"Вещь недоступна.")
        failures=Rating.objects.filter(user=item.owner,role="owner",score=3,reviewed=True,disputed=False,created_at__gte=t-timedelta(days=90),rental__state="cancelled").order_by("-created_at")
        require(failures.count()<3 and not (failures.count()>=2 and failures.first().created_at+timedelta(days=7)>t),"Новые брони владельца временно ограничены после срывов.")
        require(not Rating.objects.filter(user=item.owner,role="owner",score=1,reviewed=True,disputed=False).exists(),"Размещение владельца ограничено до пересмотра.")
        require(not Rating.objects.filter(user=user,role="renter",score=1,reviewed=True,disputed=False).exists(),"Новые выдачи ограничены до разбора оператором.")
        require(item.cell.locker.online and not item.cell.fault and not item.cell.door_open,"Ячейка сейчас недоступна.")
        days=int(data.get("days",1));require(1<=days<=30,"Срок от 1 до 30 дней.")
        r=Rental.objects.create(item=item,renter=user,days=days,total=item.daily_price*days,reserved_until=t+timedelta(minutes=15))
        item.status="reserved";item.save();payment(r,"hold",r.total)
        event(user,"booking_created","Бронь создана, сумма зарезервирована в симуляторе.",item,r)
        return {"message":"Бронь на 15 минут","rental":r.pk}
    if kind=="refund":
        staff(user)
        r=Rental.objects.get(pk=data.get("rental"))
        require(r.started_at and r.state=="returned","Денежный возврат после оплаченной завершённой аренды.")
        require(not r.payment_set.filter(kind="refund").exists(),"Возврат уже выполнен. Второй перевод не создаём.")
        amount=Decimal(str(data.get("amount",0)))
        require(0<amount<=r.total,"Возврат в пределах оплаченной суммы.")
        payment(r,"refund",amount)
        payment(r,"commission_adjustment",-(amount*Decimal(settings.COMMISSION)).quantize(Decimal(".01")))
        payment(r,"owner_adjustment",-(amount*(1-Decimal(settings.COMMISSION))).quantize(Decimal(".01")))
        event(user,"refund_simulated","Денежный возврат и пересчёт долей в симуляторе.",r.item,r,amount=str(amount))
        return {"message":"Возврат выполнен, комиссии пересчитаны"}
    if kind in ("claim_decide","claim_agree","claim_pay","claim_appeal"):
        c=Claim.objects.select_related("item","rental").get(pk=data.get("claim"))
        if kind=="claim_decide":
            staff(user);require(c.status in ("open","appealed"),"Решение уже принято.")
            c.decision=str(data.get("decision","")).strip();require(len(c.decision)>=10,"Опишите основания решения.")
            if data.get("dismiss"):
                c.status="dismissed";c.proposed_amount=0
            else:
                amount=Decimal(str(data.get("amount",0)));require(0<=amount<=1000000,"Некорректная сумма.")
                require(c.rental,"Без связи с заказом денежное требование вручную не создаём.")
                require(data.get("liable_role") in ("renter","owner"),"Укажите ответственного.")
                c.liable_user=c.rental.renter if data["liable_role"]=="renter" else c.item.owner
                c.proposed_amount=amount;c.status="proposed"
        elif kind=="claim_appeal":
            require(user.is_staff or user.pk in (c.reporter_id,c.item.owner_id,c.liable_user_id) or (c.rental and user==c.rental.renter),"Чужой спор.")
            require(c.status in ("proposed","agreed","resolved"),"Это решение ещё нельзя оспорить.")
            require(not c.paid_at,"После уже оплаченного требования нужен отдельный денежный пересмотр оператором.")
            reason=str(data.get("reason","")).strip();require(len(reason)>=5,"Добавьте основания возражения.")
            c.status="appealed"
            event(user,"claim_appealed",reason,c.item,c.rental)
        else:
            require(user==c.liable_user,"Согласиться и оплатить может только получатель требования.")
            if kind=="claim_agree":
                require(c.status=="proposed","Нет предложения для согласования.")
                c.status="agreed";c.agreement_at=t
            else:
                require(c.status=="agreed","Сначала согласуйте сумму.")
                c.status="resolved";c.paid_at=t
                event(user,"compensation_simulated",f"Симулятор оплаты ущерба {c.proposed_amount} руб.",c.item,c.rental)
        c.save();event(user,kind,c.decision or c.description,c.item,c.rental,claim=c.pk)
        return {"message":"Статус обращения изменён"}
    if kind in ("rate","rating_appeal","rating_review"):
        if kind!="rate":
            rating=Rating.objects.select_related("rental__item").get(pk=data.get("rating"))
            if kind=="rating_appeal":
                require(user==rating.user,"Можно оспорить только свою оценку.")
                require(str(data.get("reason","")).strip(),"Добавьте основания.")
                rating.disputed=True;rating.save();event(user,"rating_appeal",str(data["reason"])[:2000],rating.rental.item,rating.rental)
            else:
                staff(user);score=int(data.get("score",5));require(1<=score<=5,"Балл от 1 до 5.")
                note=str(data.get("reason","")).strip();require(len(note)>=5,"Нужно основание пересмотра.")
                rating.score=score;rating.reason=note;rating.disputed=False;rating.reviewed=True;rating.save()
                event(user,"rating_reviewed",note,rating.rental.item,rating.rental)
        else:
            staff(user)
            r=Rental.objects.select_related("item").get(pk=data.get("rental"))
            require(r.state in ("returned","closed","cancelled","lost"),"Оценка после завершения или отмены.")
            require(data.get("role") in ("renter","owner"),"Выберите роль.")
            score=int(data.get("score",5));require(1<=score<=5,"Балл от 1 до 5.")
            note=str(data.get("reason","")).strip();require(len(note)>=5,"Нужно проверенное основание.")
            target=r.renter if data["role"]=="renter" else r.item.owner
            obj,created=Rating.objects.get_or_create(user=target,rental=r,role=data["role"],
                defaults={"score":score,"reason":note,"reviewed":True,"created_at":t})
            require(created,"По этому заказу и роли уже есть балл. Используйте пересмотр.")
            event(user,"rating_confirmed",note,r.item,r,score=score,role=data["role"])
        return {"message":"Оценка записана"}
    r=Rental.objects.select_related("item__cell__locker","renter").get(pk=data.get("rental"))
    rental_access(user,r)
    item=r.item;cell=item.cell;locker=cell.locker if cell else None
    if kind=="cancel": cancel(user,r)
    elif kind=="arrive":
        require(r.state in ("reserved","active","return_due"),"Этот заказ не ожидает явку.")
        require(locker is not None,"Ячейка не найдена.")
        op="issue" if r.state=="reserved" else "return"
        if op=="issue":r.state="waiting";r.arrived_at=t
        else:
            require(not r.return_requested_at,"Вы уже в очереди на возврат.")
            r.return_requested_at=t
        r.save()
        Ticket.objects.get_or_create(rental=r,active=True,defaults={"locker":locker,"operation":op,"joined_at":t})
        event(user,"queue_joined","Клиент подтвердил явку и занял очередь.",item,r,operation=op)
    elif kind=="open":
        ticket=Ticket.objects.filter(rental=r,active=True).first()
        require(ticket,"Сначала подтвердите явку.")
        require(locker.online and not locker.post_fault and not cell.fault,"Пост неисправен или без связи. Ваше время явки сохранено.")
        head=Ticket.objects.filter(locker=locker,active=True).order_by("joined_at","pk").first()
        require(head==ticket,"Дождитесь своей очереди.")
        require(not locker.post_rental_id or locker.post_rental_id==r.pk,"Пост занят. Дождитесь окончания проверки.")
        require(not cell.door_open,"Дверца уже открыта.")
        require(not locker.cable_connected and locker.cable_parked,"Дождитесь отключения и уборки кабеля предыдущей сессии.")
        locker.post_rental=r;locker.save();cell.door_open=True;cell.save()
        event(user,"door_opened","Симулятор подтвердил открытие.",item,r,operation=ticket.operation)
    elif kind=="take":
        require(r.state=="waiting" and cell and cell.door_open and cell.present,"Сначала открыть ячейку с вещью.")
        require(locker.online and not cell.fault and locker.post_rental_id==r.pk,"Нельзя подтвердить изъятие.")
        cell.present=False;cell.save()
        r.taken_at=t;r.inspection_due=t+timedelta(seconds=300);r.state="checking";r.save()
        item.status="checking";item.save()
        event(user,"item_taken","Зафиксировано физическое изъятие. Начался осмотр.",item,r)
    elif kind=="close_door":
        require(cell and cell.door_open,"Дверца уже закрыта.")
        require(not cell.fault,"Замок неисправен.")
        cell.door_open=False;cell.save()
        event(user,"door_closed","Замок подтвердил закрытие.",item,r)
        if r.state=="waiting" and cell.present:cancel(user,r,"Закрыл ячейку, не забрав вещь.")
    elif kind in ("accept","reject"):
        require(r.state=="checking","Осмотр уже завершён.")
        require(cell and not cell.door_open and not cell.fault,"Сначала подтвердить закрытие дверцы.")
        require(locker.online and not locker.post_fault,"Нет подтверждения исправности поста.")
        require(t<r.inspection_due,"Время осмотра истекло.")
        locker.power=False;locker.save()
        answer=data.get("charge_answer","unknown");require(answer in ("yes","no","unknown"),"Некорректный ответ о заряде.")
        r.charged_answer=answer
        if kind=="accept":
            require(not item.charge_required or answer=="yes","Если заряд не подтверждён, выберите возврат.")
            r.started_at=t;r.due_at=t+timedelta(days=r.days);r.state="active";item.status="rented"
            payment(r,"capture",r.total)
            release_post(r)
            event(user,"rental_started","Аренда принята до окончания осмотра.",item,r)
        else:
            r.state="return_due";r.due_at=t+timedelta(minutes=5)
            description=str(data.get("description","")).strip()
            if description:open_claim(user,item,r,description)
            event(user,"inspection_rejected","Открыт возврат без начала аренды.",item,r)
        r.save()
        if kind=="accept":item.save()
    elif kind=="report":
        require(r.state in ("checking","active","return_due"),"Сообщить о симптоме можно во время осмотра и аренды.")
        open_claim(user,item,r,str(data.get("description","")))
        locker.power=False;locker.save()
        if r.state=="checking":r.state="return_due";r.due_at=t+timedelta(minutes=5);r.save()
    elif kind=="power":
        require(r.state=="checking" and t<r.inspection_due,"Питание доступно только в пределах осмотра.")
        require(locker.online and not locker.post_fault and not cell.door_open and locker.post_rental_id==r.pk,"Пост не готов.")
        on=data.get("on") is True
        if on:require(not locker.cable_connected,"Кабель уже подключён. Сначала остановите и отсоедините.")
        locker.power=on;locker.cable_connected=on or locker.cable_connected;locker.cable_parked=False;locker.save()
        event(user,"power_on" if on else "power_off","Питание в симуляторе",item,r)
    elif kind=="return":
        require(r.state in ("active","return_due"),"Заказ ещё не ожидает возврат.")
        require(cell and locker.online and not cell.fault and cell.door_open,"Откройте ячейку возврата. При сбое сохранена попытка.")
        require(locker.post_rental_id==r.pk,"Сначала дождитесь поста.")
        require(data.get("placed") is True and data.get("closed") is True,"Подтвердите закладку и закрытие.")
        cell.present=True;cell.door_open=False;cell.save()
        r.returned_at=t;r.state="returned";r.save();release_post(r);settle(r)
        observed=str(data.get("observed_tag","")).strip()
        components=data.get("components",[])
        mismatch=observed!=item.tag or sorted(components)!=sorted(item.components)
        if mismatch:
            open_claim(user,item,r,"Расхождение метки или комплекта при возврате. Нужна сверка.")
        elif item.status!="quarantine":
            item.charging_connected=bool(data.get("connected",False))
            if item.charge_required:
                item.charge_level=max(0,min(100,int(data.get("charge_level",0))))
                item.charge_ready_at=t+timedelta(minutes=30) if item.charging_connected and item.charge_level<80 else None
            item.status=available(item);item.save()
        event(user,"return_receipt","Вещь и замок подтверждены. Выдана квитанция.",item,r,identity_match=not mismatch)
    else: raise ValidationError("Неизвестное действие.")
    return {"message":"Действие выполнено","rental":r.pk}
