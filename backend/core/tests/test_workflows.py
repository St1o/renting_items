import io
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
import pytest
from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection,close_old_connections,connections
from rest_framework.test import APIClient
from core.models import *
from core.services import now

pytestmark=pytest.mark.django_db

@pytest.fixture
def demo(settings,tmp_path):
    settings.MEDIA_ROOT=tmp_path/"media"
    U=get_user_model()
    owner=U.objects.create_user("owner",password="test-password")
    renter=U.objects.create_user("renter",password="test-password")
    other=U.objects.create_user("other",password="test-password")
    admin=U.objects.create_user("admin",password="test-password",is_staff=True)
    Clock.objects.create(pk=1)
    locker=Locker.objects.create(name="Lab")
    cell=Cell.objects.create(locker=locker,number=1,present=True)
    item=Item.objects.create(name="GoPro",owner=owner,tag="PLK-0001",daily_price=500,
        identity_confirmed=True,cell=cell,status="available",components=["Camera","Battery A","Battery B"])
    def client(u):
        c=APIClient();c.force_authenticate(u);return c
    return dict(owner=owner,renter=renter,other=other,admin=admin,locker=locker,cell=cell,item=item,
                c=client(renter),a=client(admin),o=client(owner),other_c=client(other))

def act(client,kind,data=None,key=None):
    return client.post("/api/action/",{"kind":kind,"data":data or {}},format="json",
        HTTP_IDEMPOTENCY_KEY=str(key or uuid.uuid4()))

def book(d):
    response=act(d["c"],"book",{"item":d["item"].pk,"rules_accepted":True,"days":1})
    assert response.status_code==200,response.data
    return response.data["rental"]

def take(d,r):
    for kind in ["arrive","open","take","close_door"]:
        response=act(d["c"],kind,{"rental":r});assert response.status_code==200,(kind,response.data)

def accept(d,r):
    response=act(d["c"],"accept",{"rental":r,"charge_answer":"yes"})
    assert response.status_code==200,response.data

def return_item(d,r,**kw):
    for kind in ["arrive","open"]:
        response=act(d["c"],kind,{"rental":r});assert response.status_code==200,(kind,response.data)
    response=act(d["c"],"return",{"rental":r,"observed_tag":d["item"].tag,"components":d["item"].components,
        "placed":True,"closed":True,**kw})
    assert response.status_code==200,response.data

def test_full_rental_receipt_and_settlement(demo):
    d=demo;r=book(d);take(d,r);accept(d,r);return_item(d,r)
    order=Rental.objects.get(pk=r);d["item"].refresh_from_db()
    assert order.returned_at and order.state=="returned" and d["item"].status=="available"
    assert Payment.objects.get(rental=order,kind="commission").amount==100
    assert Payment.objects.get(rental=order,kind="owner_payout").amount==400

def test_reject_is_free(demo):
    d=demo;r=book(d);take(d,r)
    assert act(d["c"],"reject",{"rental":r}).status_code==200
    return_item(d,r)
    assert not Payment.objects.filter(rental_id=r,kind="capture").exists()
    assert Payment.objects.get(rental_id=r,kind="release").amount==500

def test_repeated_request_does_not_duplicate(demo):
    d=demo;key=uuid.uuid4();data={"item":d["item"].pk,"rules_accepted":True}
    assert act(d["c"],"book",data,key).status_code==200
    assert act(d["c"],"book",data,key).status_code==200
    assert Rental.objects.count()==1 and Payment.objects.count()==1
    assert act(d["c"],"book",{**data,"days":2},key).status_code==400

def test_cannot_reserve_twice(demo):
    d=demo;book(d)
    assert act(d["other_c"],"book",{"item":d["item"].pk,"rules_accepted":True}).status_code==400

def test_owner_cannot_rent_own_item(demo):
    assert act(demo["o"],"book",{"item":demo["item"].pk,"rules_accepted":True}).status_code==400

def test_300_second_boundary_and_persisted_sweep(demo,monkeypatch):
    d=demo;r=book(d);take(d,r)
    instant=now();Rental.objects.filter(pk=r).update(inspection_due=instant)
    monkeypatch.setattr("core.services.now",lambda:instant)
    assert act(d["c"],"accept",{"rental":r}).status_code==400
    assert Rental.objects.get(pk=r).state=="return_due"
    assert not Payment.objects.filter(rental_id=r,kind="capture").exists()

def test_299_seconds_allows_acceptance(demo,monkeypatch):
    d=demo;r=book(d);take(d,r)
    instant=now();Rental.objects.filter(pk=r).update(inspection_due=instant+timedelta(seconds=1))
    monkeypatch.setattr("core.services.now",lambda:instant)
    accept(d,r)

def test_waiting_freezes_no_show_deadline(demo):
    d=demo;r=book(d)
    assert act(d["c"],"arrive",{"rental":r}).status_code==200
    assert act(d["a"],"advance",{"seconds":900}).status_code==200
    assert Rental.objects.get(pk=r).state=="waiting"

def test_no_show_releases_reserve(demo):
    d=demo;r=book(d)
    act(d["a"],"advance",{"seconds":900})
    assert Rental.objects.get(pk=r).state=="cancelled"
    assert Payment.objects.get(rental_id=r,kind="release")

def test_open_door_cannot_cancel_or_accept(demo):
    d=demo;r=book(d)
    for kind in ["arrive","open"]:assert act(d["c"],kind,{"rental":r}).status_code==200
    assert act(d["c"],"cancel",{"rental":r}).status_code==400
    act(d["c"],"take",{"rental":r})
    assert act(d["c"],"accept",{"rental":r}).status_code==400

def test_close_without_taking(demo):
    d=demo;r=book(d)
    for kind in ["arrive","open","close_door"]:assert act(d["c"],kind,{"rental":r}).status_code==200
    assert Rental.objects.get(pk=r).state=="cancelled"
    d["cell"].refresh_from_db();assert d["cell"].present and not d["cell"].door_open

def test_first_noise_quarantines_item_and_is_free(demo):
    d=demo;r=book(d);take(d,r)
    act(d["c"],"report",{"rental":r,"description":"Strange engine noise"})
    d["item"].refresh_from_db()
    assert d["item"].status=="quarantine"
    assert Rental.objects.get(pk=r).state=="return_due"
    return_item(d,r)
    assert act(d["other_c"],"book",{"item":d["item"].pk,"rules_accepted":True}).status_code==400
    assert not Payment.objects.filter(rental_id=r,kind="capture").exists()

def test_second_report_requires_independent_diagnosis(demo):
    d=demo;d["item"].safety_reports=1;d["item"].save()
    r=book(d);take(d,r);act(d["c"],"report",{"rental":r,"description":"Same noise"});return_item(d,r)
    assert act(d["a"],"diagnose",{"item":d["item"].pk,"note":"Checked the engine under load"}).status_code==400
    assert act(d["a"],"diagnose",{"item":d["item"].pk,"note":"Checked by independent technician","independent":True}).status_code==200

@pytest.mark.parametrize("kw",[{"observed_tag":"OTHER"},{"components":["Camera"]}])
def test_substitution_and_missing_parts(demo,kw):
    d=demo;r=book(d);take(d,r);accept(d,r);return_item(d,r,**kw)
    d["item"].refresh_from_db();assert d["item"].status=="quarantine"
    assert Claim.objects.count()==1 and Rental.objects.get(pk=r).returned_at
    assert Rating.objects.count()==0

def test_low_charge_and_connection(demo):
    d=demo;d["item"].charge_required=True;d["item"].save()
    r=book(d);take(d,r);accept(d,r);return_item(d,r,charge_level=10,connected=True)
    d["item"].refresh_from_db();assert d["item"].status=="charging"
    act(d["a"],"advance",{"seconds":1800});d["item"].refresh_from_db()
    assert d["item"].status=="available" and d["item"].charge_level==100
    assert Rating.objects.count()==0

def test_customer_has_no_simulator_or_other_order_access(demo):
    d=demo;r=book(d)
    assert act(d["c"],"advance",{"seconds":300}).status_code==403
    assert act(d["other_c"],"cancel",{"rental":r}).status_code==403
    assert act(d["c"],"cell",{"item":d["item"].pk,"mode":"steal"}).status_code==403

def test_simulator_power_stops_offline(demo):
    d=demo;r=book(d);take(d,r)
    assert act(d["c"],"power",{"rental":r,"on":True}).status_code==200
    act(d["a"],"locker",{"locker":d["locker"].pk,"mode":"offline"})
    d["locker"].refresh_from_db();assert not d["locker"].power
    assert act(d["c"],"accept",{"rental":r}).status_code==400

def test_simulator_retract_requires_unplug(demo):
    d=demo;r=book(d);take(d,r);act(d["c"],"power",{"rental":r,"on":True});act(d["c"],"power",{"rental":r,"on":False})
    assert act(d["a"],"locker",{"locker":d["locker"].pk,"mode":"retract"}).status_code==400
    act(d["a"],"locker",{"locker":d["locker"].pk,"mode":"disconnect"})
    assert act(d["a"],"locker",{"locker":d["locker"].pk,"mode":"retract"}).status_code==200

def test_three_free_withdrawals_pause_only_republication(demo):
    d=demo;i=d["item"];t=now()
    Withdrawal.objects.create(item=i,at=t-timedelta(days=3));Withdrawal.objects.create(item=i,at=t-timedelta(days=1))
    assert act(d["o"],"withdraw",{"item":i.pk}).status_code==200
    i.refresh_from_db();assert i.status=="withdrawn" and i.publish_after>t and i.cell is None
    assert Rating.objects.count()==0
    assert act(d["o"],"relist",{"item":i.pk}).status_code==200
    i.refresh_from_db();assert i.tag=="PLK-0001"

def test_cannot_withdraw_active_rental(demo):
    d=demo;r=book(d);take(d,r);accept(d,r)
    assert act(d["o"],"withdraw",{"item":d["item"].pk}).status_code==400

def png():
    f=io.BytesIO();Image.new("RGB",(900,600),"green").save(f,"PNG")
    return f.getvalue()

def test_photo_variants_private_and_original_unchanged(demo):
    d=demo;r=book(d)
    raw=png()
    res=d["c"].post("/api/photos/",{"item":d["item"].pk,"rental":r,"kind":"issue","file":SimpleUploadedFile("photo.png",raw,content_type="image/png")})
    assert res.status_code==201,res.data
    p=Photo.objects.get(pk=res.data["id"])
    assert p.original.read()==raw
    with Image.open(p.thumbnail.path) as im:assert im.width<=360
    response=d["c"].get(f"/api/photos/{p.pk}/preview/")
    assert response.status_code==200 and "Authorization" in response["Vary"]
    assert d["other_c"].get(f"/api/photos/{p.pk}/preview/").status_code==403
    assert APIClient().get(f"/api/photos/{p.pk}/preview/").status_code==401

def test_bad_image_rejected(demo):
    d=demo
    res=d["o"].post("/api/photos/",{"item":d["item"].pk,"kind":"catalog","file":SimpleUploadedFile("evil.png",b"not an image")})
    assert res.status_code==400 and Photo.objects.count()==0

def test_initialization_needs_photo_and_second_read(demo):
    d=demo
    new=act(d["o"],"new_item",{"name":"Vacuum","daily_price":200,"components":["Unit"]}).data["item"]
    cell=Cell.objects.create(locker=d["locker"],number=2)
    data={"item":new,"tag":"SCAN-22","observed_tag":"WRONG","cell":cell.pk}
    assert act(d["o"],"initialize",data).status_code==400
    d["o"].post("/api/photos/",{"item":new,"kind":"baseline","file":SimpleUploadedFile("scan.png",png())})
    assert act(d["o"],"initialize",data).status_code==400
    data["observed_tag"]="SCAN-22"
    assert act(d["o"],"initialize",data).status_code==200
    assert act(d["o"],"publish",{"item":new}).status_code==200
    assert Item.objects.get(pk=new).status=="available"

def test_damaged_claim_agreement_and_compensation_is_separate(demo):
    d=demo;r=book(d);take(d,r);accept(d,r)
    act(d["c"],"report",{"rental":r,"description":"Screen is broken"})
    claim=Claim.objects.get()
    assert act(d["a"],"claim_decide",{"claim":claim.pk,"decision":"Before and after evidence verified","amount":4000,"liable_role":"renter"}).status_code==200
    assert act(d["c"],"claim_pay",{"claim":claim.pk}).status_code==400
    assert act(d["c"],"claim_agree",{"claim":claim.pk}).status_code==200
    assert act(d["c"],"claim_pay",{"claim":claim.pk}).status_code==200
    assert Payment.objects.filter(kind="commission").count()==0

def test_ratings_separate_roles_and_appeal(demo):
    d=demo;r=book(d);take(d,r);accept(d,r);return_item(d,r)
    assert act(d["a"],"rate",{"rental":r,"role":"renter","score":3,"reason":"Scratch confirmed by review"}).status_code==200
    rating=Rating.objects.get()
    assert act(d["c"],"rating_appeal",{"rating":rating.pk,"reason":"The scratch already existed"}).status_code==200
    me=d["c"].get("/api/state/").data["me"]
    assert me["renter_rating"]["count"]==0 and me["owner_rating"]["count"]==0
    assert act(d["a"],"rating_review",{"rating":rating.pk,"score":5,"reason":"Old photo confirms no violation"}).status_code==200
    assert d["c"].get("/api/state/").data["me"]["renter_rating"]["value"]==5

@pytest.mark.parametrize("amount,commission,payout",[(100,80,320),(500,0,0)])
def test_refund_changes_commission_without_double_payment(demo,amount,commission,payout):
    d=demo;r=book(d);take(d,r);accept(d,r);return_item(d,r)
    assert act(d["a"],"refund",{"rental":r,"amount":amount}).status_code==200
    def total(kinds):return sum(Payment.objects.filter(rental_id=r,kind__in=kinds).values_list("amount",flat=True))
    assert total(["commission","commission_adjustment"])==commission
    assert total(["owner_payout","owner_adjustment"])==payout
    assert act(d["a"],"refund",{"rental":r,"amount":amount}).status_code==400

@pytest.mark.django_db(transaction=True)
def test_parallel_bookings_one_winner(demo):
    if connection.vendor!="postgresql":pytest.skip("Requires PostgreSQL row locks.")
    d=demo;uid=[d["renter"].pk,d["other"].pk];iid=d["item"].pk
    def attempt(user_id):
        close_old_connections()
        c=APIClient();c.force_authenticate(get_user_model().objects.get(pk=user_id))
        try:return act(c,"book",{"item":iid,"rules_accepted":True}).status_code
        finally:connections.close_all()
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(attempt,uid))
    assert sorted(results)==[200,400] and Rental.objects.count()==1

def test_second_order_waits_while_post_is_occupied(demo):
    d=demo;r=book(d);take(d,r)
    cell=Cell.objects.create(locker=d["locker"],number=2,present=True)
    second=Item.objects.create(name="Drill",owner=d["owner"],tag="PLK-0002",daily_price=100,identity_confirmed=True,cell=cell,status="available",components=["Drill"])
    response=act(d["other_c"],"book",{"item":second.pk,"rules_accepted":True});r2=response.data["rental"]
    assert act(d["other_c"],"arrive",{"rental":r2}).status_code==200
    assert act(d["other_c"],"open",{"rental":r2}).status_code==400
    accept(d,r)
    assert act(d["other_c"],"open",{"rental":r2}).status_code==200

def test_charge_fault_does_not_reduce_previous_rating(demo):
    d=demo;r=book(d);take(d,r);accept(d,r)
    act(d["a"],"locker",{"locker":d["locker"].pk,"mode":"offline"})
    assert act(d["c"],"arrive",{"rental":r}).status_code==200
    assert act(d["c"],"open",{"rental":r}).status_code==400
    act(d["a"],"advance",{"seconds":259200})
    assert Rental.objects.get(pk=r).state=="active"
    assert Rating.objects.count()==0

def test_full_backup_has_original_and_database(demo,tmp_path):
    import zipfile,json
    from django.core.management import call_command
    d=demo
    d["o"].post("/api/photos/",{"item":d["item"].pk,"kind":"catalog","file":SimpleUploadedFile("sample.png",png())})
    path=tmp_path/"backup.zip"
    call_command("backup_local",str(path))
    with zipfile.ZipFile(path) as z:
        data=json.loads(z.read("database.json"))
        assert any(row["model"]=="core.item" for row in data)
        assert any(n.startswith("media/originals/") for n in z.namelist())

def test_other_users_do_not_see_private_drafts(demo):
    d=demo
    item=Item.objects.create(name='Unpublished personal item',owner=d['owner'],daily_price=1)
    visible=d['other_c'].get('/api/state/').data['items']
    assert item.pk not in [i['id'] for i in visible]
    own=d['o'].get('/api/state/').data['items']
    assert item.pk in [i['id'] for i in own]


def test_snapshot_has_stable_cell_and_order_sorting(demo):
    d=demo
    third=Cell.objects.create(locker=d["locker"],number=3)
    second=Cell.objects.create(locker=d["locker"],number=2)
    d["cell"].door_open=True;d["cell"].save()
    snapshot=d["a"].get("/api/state/").data
    assert [c["number"] for c in snapshot["cells"]]==[1,2,3]


@pytest.mark.parametrize("level", [80, 100])
def test_charging_ready_item_does_not_block_rental(demo, level):
    d=demo
    item=d["item"]
    item.charge_required=True
    item.charge_level=level
    item.save()
    assert act(d["o"],"charge",{"item":item.pk}).status_code==200
    item.refresh_from_db()
    assert item.status=="available" and item.charge_ready_at is None
    assert item.charge_level==level
    book(d)

def test_repeated_charge_does_not_restart_deadline(demo):
    d=demo
    item=d["item"]
    item.charge_required=True
    item.charge_level=10
    item.save()
    assert act(d["o"],"charge",{"item":item.pk}).status_code==200
    item.refresh_from_db()
    due=item.charge_ready_at
    assert item.status=="charging" and due is not None
    act(d["a"],"advance",{"seconds":300})
    assert act(d["o"],"charge",{"item":item.pk}).status_code==200
    item.refresh_from_db()
    assert item.charge_ready_at==due
    snapshot=d["o"].get("/api/state/").data
    row=next(i for i in snapshot["items"] if i["id"]==item.pk)
    assert row["charge_ready_at"]==due
    act(d["a"],"advance",{"seconds":1500})
    item.refresh_from_db()
    assert item.status=="available" and item.charge_level==100

def test_charging_before_publication_keeps_owner_approval(demo):
    d=demo
    item=d["item"]
    item.charge_required=True
    item.charge_level=10
    item.status="ready"
    item.save()
    assert act(d["o"],"charge",{"item":item.pk}).status_code==200
    act(d["a"],"advance",{"seconds":1800})
    item.refresh_from_db()
    assert item.status=="ready" and item.charge_level==100
    assert act(d["c"],"book",{"item":item.pk,"rules_accepted":True}).status_code==400
    assert act(d["o"],"publish",{"item":item.pk}).status_code==200
    book(d)


@pytest.mark.parametrize("published, expected", [(True,"available"),(False,"ready")])
def test_legacy_full_charge_is_recovered_without_publishing_drafts(demo,published,expected):
    d=demo
    item=d["item"]
    item.charge_required=True
    item.charge_level=100
    item.charging_connected=True
    item.charge_ready_at=now()+timedelta(minutes=30)
    item.status="charging"
    item.save()
    Event.objects.create(actor=d["owner"],item=item,kind="published" if published else "identity_bound",
        description="Previous state",at=now())
    assert d["o"].get("/api/state/").status_code==200
    item.refresh_from_db()
    assert item.status==expected and item.charge_ready_at is None
