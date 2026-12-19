from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import CategoryViewSet, EventViewSet, RegistrationViewSet, obtain_email_token, register_account

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("events", EventViewSet, basename="event")
router.register("registrations", RegistrationViewSet, basename="registration")

urlpatterns = [
    path("auth/register/", register_account, name="register"),
    path("auth/token/", obtain_email_token, name="token_obtain"),
    path("", include(router.urls)),
]
