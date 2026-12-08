from django.urls import include, path
from rest_framework.routers import DefaultRouter

from core.views import (
    LoginView,
    LogoutView,
    MatchViewSet,
    MeView,
    PitchViewSet,
    PlayerViewSet,
    RegisterView,
    RegistrationViewSet,
)

router = DefaultRouter()
router.register("pitches", PitchViewSet)
router.register("players", PlayerViewSet)
router.register("matches", MatchViewSet)
router.register("registrations", RegistrationViewSet)

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/token/", LoginView.as_view(), name="auth-token"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("", include(router.urls)),
]
