from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers
from rest_framework.validators import UniqueTogetherValidator

from core.models import Match, Pitch, Player, Registration
from core.validators import (
    validate_entity_name,
    validate_future_booking_window,
    validate_match_slot,
    validate_username_format,
)

User = get_user_model()


class PitchSerializer(serializers.ModelSerializer):
    max_players = serializers.IntegerField(read_only=True)

    class Meta:
        model = Pitch
        fields = ["id", "name", "team_size", "max_players", "price_per_player", "available"]
        read_only_fields = ["id", "max_players"]


class PlayerSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = Player
        fields = ["id", "username", "name", "active"]
        read_only_fields = ["id", "username"]


class RegistrationSerializer(serializers.ModelSerializer):
    player_name = serializers.CharField(source="player.name", read_only=True)

    class Meta:
        model = Registration
        fields = ["id", "match", "player", "player_name", "created_at"]
        read_only_fields = ["id", "player", "player_name", "created_at"]

    def validate(self, attrs):
        match = attrs.get("match")
        if match is not None:
            if match.scheduled_at <= timezone.now():
                raise serializers.ValidationError("Cannot register for a match scheduled in the past.")
            if match.is_full:
                raise serializers.ValidationError("Match has already reached the maximum number of players.")
        return attrs


class MatchSerializer(serializers.ModelSerializer):
    organizer_username = serializers.CharField(source="organizer.username", read_only=True)
    price_per_player = serializers.IntegerField(source="pitch.price_per_player", read_only=True)
    is_full = serializers.BooleanField(read_only=True)
    registrations = RegistrationSerializer(many=True, read_only=True)

    class Meta:
        model = Match
        fields = [
            "id",
            "pitch",
            "organizer",
            "organizer_username",
            "scheduled_at",
            "price_per_player",
            "is_full",
            "registrations",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "organizer",
            "organizer_username",
            "price_per_player",
            "is_full",
            "registrations",
            "created_at",
        ]
        validators = [
            UniqueTogetherValidator(
                queryset=Match.objects.all(),
                fields=["pitch", "scheduled_at"],
                message="Il campo selezionato è già prenotato per questa fascia oraria.",
            )
        ]

    def validate(self, attrs):
        pitch = attrs.get("pitch")
        scheduled_at = attrs.get("scheduled_at")

        if pitch is not None and not pitch.available:
            raise serializers.ValidationError({"pitch": "Selected pitch is not available."})
        if scheduled_at is not None:
            try:
                validate_match_slot(scheduled_at)
                validate_future_booking_window(scheduled_at)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({"scheduled_at": exc.messages}) from exc
        return attrs


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(
        min_length=3,
        max_length=30,
        validators=[validate_username_format],
    )
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(
        min_length=8,
        max_length=128,
        write_only=True,
        trim_whitespace=False,
    )
    name = serializers.CharField(
        min_length=3,
        max_length=50,
        required=False,
        validators=[validate_entity_name],
    )

    def validate_username(self, value: str) -> str:
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("A user with this username already exists.")
        return value

    def validate_email(self, value: str) -> str:
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def validate(self, attrs):
        display_name = attrs.get("name")
        if not display_name:
            candidate_name = attrs["username"].replace("_", " ").replace(".", " ")
            try:
                validate_entity_name(candidate_name)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({"name": exc.messages}) from exc
            attrs["name"] = candidate_name

        temp_user = User(username=attrs["username"], email=attrs["email"])
        try:
            validate_password(attrs["password"], user=temp_user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)}) from exc
        return attrs


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(min_length=1, max_length=150)
    password = serializers.CharField(
        min_length=1,
        max_length=128,
        write_only=True,
        trim_whitespace=False,
    )


class UserProfileSerializer(serializers.ModelSerializer):
    player = PlayerSerializer(read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "email", "is_staff", "player"]
        read_only_fields = ["id", "username", "email", "is_staff", "player"]


class AuthTokenResponseSerializer(serializers.Serializer):
    token = serializers.CharField(read_only=True)
    user = UserProfileSerializer(read_only=True)
