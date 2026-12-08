from django.contrib.auth import authenticate
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.models import Match, Pitch, Player, Registration
from core.permissions import (
    IsAdminOrReadOnlyAuthenticated,
    IsMatchOrganizerOrAdmin,
    IsRegistrationOwnerOrAdmin,
)
from core.serializers import (
    AuthTokenResponseSerializer,
    LoginSerializer,
    MatchSerializer,
    PitchSerializer,
    PlayerSerializer,
    RegisterSerializer,
    RegistrationSerializer,
    UserProfileSerializer,
)
from core.services import (
    cancel_match,
    create_match,
    create_registration,
    delete_pitch,
    delete_player,
    delete_registration,
    register_user_with_player,
    update_pitch,
)


class PitchViewSet(viewsets.ModelViewSet):
    queryset = Pitch.objects.all().order_by("id")
    serializer_class = PitchSerializer
    permission_classes = [IsAdminOrReadOnlyAuthenticated]

    def perform_update(self, serializer):
        serializer.instance = update_pitch(serializer.instance.pk, serializer.validated_data)

    def perform_destroy(self, instance):
        delete_pitch(instance.pk)


class PlayerViewSet(
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """Players are created atomically during user registration; only staff may modify/deactivate/delete."""

    queryset = Player.objects.select_related("user").all().order_by("id")
    serializer_class = PlayerSerializer
    permission_classes = [IsAdminOrReadOnlyAuthenticated]

    def perform_destroy(self, instance):
        delete_player(instance.pk)


class MatchViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """Matches cannot be arbitrarily mutated via PUT/PATCH; only the organizer or staff can cancel."""

    queryset = (
        Match.objects.select_related("pitch", "organizer")
        .prefetch_related("registrations__player")
        .order_by("scheduled_at", "id")
    )
    serializer_class = MatchSerializer
    permission_classes = [IsAuthenticated, IsMatchOrganizerOrAdmin]

    def perform_create(self, serializer):
        serializer.instance = create_match(
            organizer=self.request.user,
            pitch_id=serializer.validated_data["pitch"].pk,
            scheduled_at=serializer.validated_data["scheduled_at"],
        )

    def perform_destroy(self, instance):
        cancel_match(match_id=instance.pk, actor=self.request.user)


class RegistrationViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    """Registrations bind server-side to request.user's player and cannot be mutated via PUT/PATCH."""

    queryset = (
        Registration.objects.select_related("match", "player", "player__user")
        .order_by("id")
    )
    serializer_class = RegistrationSerializer
    permission_classes = [IsAuthenticated, IsRegistrationOwnerOrAdmin]

    def perform_create(self, serializer):
        serializer.instance = create_registration(
            user=self.request.user,
            match_id=serializer.validated_data["match"].pk,
        )

    def perform_destroy(self, instance):
        delete_registration(registration_id=instance.pk, actor=self.request.user)


class RegisterView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=RegisterSerializer, responses={201: AuthTokenResponseSerializer})
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, token = register_user_with_player(
            username=serializer.validated_data["username"],
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
            name=serializer.validated_data["name"],
        )
        return Response(
            {"token": token.key, "user": UserProfileSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(request=LoginSerializer, responses={200: AuthTokenResponseSerializer})
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(
            request=request,
            username=serializer.validated_data["username"],
            password=serializer.validated_data["password"],
        )
        if user is None or not user.is_active:
            raise AuthenticationFailed("Invalid credentials.")
        token, _ = Token.objects.get_or_create(user=user)
        return Response(
            {"token": token.key, "user": UserProfileSerializer(user).data},
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={204: None})
    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: UserProfileSerializer})
    def get(self, request):
        return Response(UserProfileSerializer(request.user).data, status=status.HTTP_200_OK)
