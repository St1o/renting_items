from django.contrib import admin
from django.urls import path
from core import views

urlpatterns = [
    path("admin/",admin.site.urls),
    path("api/health/",views.health),
    path("api/login/",views.login),path("api/register/",views.register),path("api/logout/",views.logout),
    path("api/state/",views.snapshot),path("api/action/",views.mutate),
    path("api/photos/",views.upload),path("api/photos/<int:pk>/<str:variant>/",views.photo),
]
