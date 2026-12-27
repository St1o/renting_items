import os
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from core.models import *
from core.services import event

class Command(BaseCommand):
    help = "Create local demo users and four initialized items. Does not reset existing data."
    @transaction.atomic
    def handle(self,*args,**options):
        password=os.getenv("POLKA_DEMO_PASSWORD")
        if not password or len(password)<10:raise CommandError("Set POLKA_DEMO_PASSWORD (at least 10 characters).")
        users={}
        for username,name,is_staff in [("admin","Оператор",True),("owner","Алексей · владелец",False),("renter","Мария · арендатор",False),("renter2","Иван · арендатор",False)]:
            u,created=get_user_model().objects.get_or_create(username=username,defaults={"first_name":name,"is_staff":is_staff,"is_superuser":is_staff})
            if created:u.set_password(password);u.save()
            users[username]=u
        Clock.objects.get_or_create(pk=1)
        locker,_=Locker.objects.get_or_create(name="Полка · мастерская")
        for n in range(1,9):Cell.objects.get_or_create(locker=locker,number=n)
        for n,(name,category,price,parts,charge) in enumerate([
            ("GoPro Hero 12","camera",900,["Камера","Аккумулятор A","Аккумулятор B","Крепление"],True),
            ("Дрель Bosch","drill",450,["Дрель","Кейс","Сверло"],False),
            ("Проектор Epson","projector",1200,["Проектор","Пульт","Кабель питания"],False),
            ("Пылесос Kärcher","vacuum",650,["Пылесос","Шланг","Насадка"],False),
        ],1):
            tag=f"PLK-{n:04}"
            if Item.objects.filter(tag=tag).exists():continue
            cell=Cell.objects.get(locker=locker,number=n)
            if Item.objects.filter(cell=cell).exists():continue
            item=Item.objects.create(owner=users["owner"],name=name,description="Демонстрационный экземпляр для проверки полного цикла аренды.",
                category=category,daily_price=Decimal(price),tag=tag,serial=f"DEMO-{n:03}",components=parts,
                cell=cell,identity_confirmed=True,status="available",charge_required=charge)
            cell.present=True;cell.save()
            event(users["admin"],"demo_initialized","Синтетический паспорт демо-вещи. Реальное сканирование не проводилось.",item,tag=tag)
        self.stdout.write(self.style.SUCCESS("Demo ready: admin, owner, renter, renter2. Existing accounts and orders preserved."))
