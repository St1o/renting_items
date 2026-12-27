import uuid
from django.conf import settings
from django.db import models
from django.db.models import Q

UserRef = settings.AUTH_USER_MODEL

class Clock(models.Model):
    offset = models.BigIntegerField(default=0)

class Locker(models.Model):
    name = models.CharField(max_length=100)
    address = models.CharField(max_length=200, default="Локальная лаборатория")
    online = models.BooleanField(default=True)
    post_fault = models.BooleanField(default=False)
    post_rental = models.ForeignKey("Rental", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    power = models.BooleanField(default=False)
    cable_connected = models.BooleanField(default=False)
    cable_parked = models.BooleanField(default=True)

class Cell(models.Model):
    locker = models.ForeignKey(Locker, on_delete=models.CASCADE)
    number = models.PositiveIntegerField()
    door_open = models.BooleanField(default=False)
    present = models.BooleanField(default=False)
    fault = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["locker", "number"], name="cell_number")]

class Item(models.Model):
    owner = models.ForeignKey(UserRef, on_delete=models.PROTECT)
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=30, default="other")
    daily_price = models.DecimalField(max_digits=10, decimal_places=2)
    replacement_value = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    serial = models.CharField(max_length=120, blank=True)
    tag = models.CharField(max_length=80, null=True, blank=True, unique=True)
    identity_confirmed = models.BooleanField(default=False)
    components = models.JSONField(default=list)
    cell = models.OneToOneField(Cell, null=True, blank=True, on_delete=models.PROTECT)
    status = models.CharField(max_length=24, default="draft")
    charge_required = models.BooleanField(default=False)
    charge_level = models.PositiveSmallIntegerField(default=100)
    charging_connected = models.BooleanField(default=False)
    charge_ready_at = models.DateTimeField(null=True, blank=True)
    publish_after = models.DateTimeField(null=True, blank=True)
    owner_collect_due = models.DateTimeField(null=True, blank=True)
    safety_reports = models.PositiveIntegerField(default=0)
    independent_check = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

class Rental(models.Model):
    ACTIVE = ["reserved", "waiting", "checking", "active", "return_due"]
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    renter = models.ForeignKey(UserRef, on_delete=models.PROTECT)
    state = models.CharField(max_length=24, default="reserved")
    days = models.PositiveSmallIntegerField(default=1)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    reserved_until = models.DateTimeField()
    taken_at = models.DateTimeField(null=True, blank=True)
    inspection_due = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    arrived_at = models.DateTimeField(null=True, blank=True)
    returned_at = models.DateTimeField(null=True, blank=True)
    return_requested_at = models.DateTimeField(null=True, blank=True)
    charged_answer = models.CharField(max_length=12, blank=True)
    rules_version = models.CharField(max_length=30, default="general-v1")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["item"], condition=Q(state__in=["reserved", "waiting", "checking", "active", "return_due"]), name="one_live_rental"),
        ]

class Ticket(models.Model):
    rental = models.ForeignKey(Rental, on_delete=models.CASCADE)
    locker = models.ForeignKey(Locker, on_delete=models.CASCADE)
    operation = models.CharField(max_length=12)
    active = models.BooleanField(default=True)
    joined_at = models.DateTimeField()
    class Meta:
        constraints = [models.UniqueConstraint(fields=["rental"], condition=Q(active=True), name="one_active_ticket")]

class Payment(models.Model):
    rental = models.ForeignKey(Rental, on_delete=models.PROTECT)
    kind = models.CharField(max_length=30)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=12, default="confirmed")
    operation_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField()
    class Meta:
        constraints = [models.UniqueConstraint(fields=["rental", "kind"], name="one_payment_kind")]

class Claim(models.Model):
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    rental = models.ForeignKey(Rental, null=True, blank=True, on_delete=models.PROTECT)
    reporter = models.ForeignKey(UserRef, on_delete=models.PROTECT)
    description = models.TextField()
    status = models.CharField(max_length=24, default="open")
    decision = models.TextField(blank=True)
    proposed_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    agreement_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    liable_user = models.ForeignKey(UserRef, null=True, blank=True, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField()

class Rating(models.Model):
    user = models.ForeignKey(UserRef, on_delete=models.PROTECT)
    rental = models.ForeignKey(Rental, on_delete=models.PROTECT)
    role = models.CharField(max_length=10)
    score = models.PositiveSmallIntegerField()
    reason = models.TextField()
    reviewed = models.BooleanField(default=False)
    disputed = models.BooleanField(default=False)
    created_at = models.DateTimeField()
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "rental", "role"], name="one_role_score"),
            models.CheckConstraint(condition=Q(score__gte=1, score__lte=5), name="score_range"),
        ]

class Withdrawal(models.Model):
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    at = models.DateTimeField()

class Photo(models.Model):
    item = models.ForeignKey(Item, on_delete=models.PROTECT)
    rental = models.ForeignKey(Rental, null=True, blank=True, on_delete=models.PROTECT)
    uploader = models.ForeignKey(UserRef, on_delete=models.PROTECT)
    kind = models.CharField(max_length=20)
    original = models.FileField(upload_to="originals/%Y/%m")
    preview = models.FileField(upload_to="previews/%Y/%m")
    thumbnail = models.FileField(upload_to="thumbnails/%Y/%m")
    digest = models.CharField(max_length=64)
    byte_size = models.PositiveIntegerField()
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    created_at = models.DateTimeField()

class Event(models.Model):
    actor = models.ForeignKey(UserRef, null=True, blank=True, on_delete=models.PROTECT)
    item = models.ForeignKey(Item, null=True, blank=True, on_delete=models.PROTECT)
    rental = models.ForeignKey(Rental, null=True, blank=True, on_delete=models.PROTECT)
    kind = models.CharField(max_length=60)
    description = models.TextField()
    data = models.JSONField(default=dict)
    at = models.DateTimeField(db_index=True)

class Mutation(models.Model):
    actor = models.ForeignKey(UserRef, on_delete=models.CASCADE)
    key = models.UUIDField()
    fingerprint = models.CharField(max_length=64)
    response = models.JSONField()
    class Meta:
        constraints = [models.UniqueConstraint(fields=["actor", "key"], name="request_once")]
