from django.urls import include, path
from rest_framework.routers import DefaultRouter

from core.views import (
    MatchViewSet,
    PitchViewSet,
    PlayerViewSet,
    RegistrationViewSet,
)

router = DefaultRouter()
router.register("pitches", PitchViewSet)
router.register("players", PlayerViewSet)
router.register("matches", MatchViewSet)
router.register("registrations", RegistrationViewSet)

urlpatterns = [
    path("", include(router.urls)),
]