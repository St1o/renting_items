from django.contrib import admin
from .models import Item, Cell, Locker, Rental, Claim, Payment, Photo, Event, Rating, Ticket, Withdrawal, Mutation, Clock

@admin.register(Event, Payment, Photo, Mutation)
class EvidenceAdmin(admin.ModelAdmin):
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False

for model in [Item, Cell, Locker, Rental, Claim, Rating, Ticket, Withdrawal, Clock]:
    admin.site.register(model)
admin.site.site_header = "Полка · локальная администрация"
