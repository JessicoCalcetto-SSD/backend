from rest_framework import viewsets
from rest_framework.permissions import IsAdminUser, IsAuthenticated

from core.models import Match, Pitch, Player, Registration
from core.serializers import (
    MatchSerializer,
    PitchSerializer,
    PlayerSerializer,
    RegistrationSerializer,
)
from core.services import (
    create_registration,
    delete_pitch,
    delete_player,
    update_pitch,
    update_registration,
)


class PitchViewSet(viewsets.ModelViewSet):
    queryset = Pitch.objects.all()
    serializer_class = PitchSerializer

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in {"list", "retrieve"} else [IsAdminUser()]

    def perform_update(self, serializer):
        serializer.instance = update_pitch(serializer.instance.pk, serializer.validated_data)

    def perform_destroy(self, instance):
        delete_pitch(instance.pk)


class PlayerViewSet(viewsets.ModelViewSet):
    queryset = Player.objects.all()
    serializer_class = PlayerSerializer

    def get_permissions(self):
        return [IsAuthenticated()] if self.action in {"list", "retrieve"} else [IsAdminUser()]

    def perform_destroy(self, instance):
        delete_player(instance.pk)


class MatchViewSet(viewsets.ModelViewSet):
    queryset = Match.objects.select_related("pitch").prefetch_related("registrations")
    serializer_class = MatchSerializer
    permission_classes = [IsAuthenticated]


class RegistrationViewSet(viewsets.ModelViewSet):
    queryset = Registration.objects.select_related("match", "player")
    serializer_class = RegistrationSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        serializer.instance = create_registration(serializer.validated_data)

    def perform_update(self, serializer):
        serializer.instance = update_registration(serializer.instance.pk, serializer.validated_data)