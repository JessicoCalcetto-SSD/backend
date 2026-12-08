from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import PermissionDenied, ValidationError

from core.models import Match, Pitch, Player, Registration
from core.validators import validate_future_booking_window, validate_match_slot

User = get_user_model()


def _validate_registration_rules(match: Match, player: Player) -> None:
    if not player.active:
        raise ValidationError({"detail": "Inactive players cannot join a match."})
    if match.scheduled_at <= timezone.now():
        raise ValidationError({"detail": "Cannot register for a match scheduled in the past."})
    if match.is_full:
        raise ValidationError({"detail": "Match has already reached the maximum number of players."})


@transaction.atomic()
def register_user_with_player(*, username: str, email: str, password: str, name: str) -> tuple:
    if User.objects.filter(username__iexact=username).exists():
        raise ValidationError({"username": ["A user with this username already exists."]})
    if User.objects.filter(email__iexact=email).exists():
        raise ValidationError({"email": ["A user with this email already exists."]})

    try:
        user = User.objects.create_user(username=username, email=email, password=password)
        player = Player(user=user, name=name, active=True)
        player.full_clean()
        player.save()
        token, _ = Token.objects.get_or_create(user=user)
    except DjangoValidationError as exc:
        raise ValidationError(exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}) from exc
    except IntegrityError as exc:
        raise ValidationError({"detail": "Username or email is already in use."}) from exc

    return user, token


@transaction.atomic()
def update_pitch(pitch_id: int, validated_data: dict) -> Pitch:
    pitch = Pitch.objects.select_for_update().get(pk=pitch_id)
    changed_fields = {
        field
        for field, value in validated_data.items()
        if field != "available" and getattr(pitch, field) != value
    }
    if changed_fields and pitch.matches.exists():
        raise ValidationError(
            {"detail": "Cannot modify pitch details while it has scheduled matches (only availability can change)."}
        )
    for attr, value in validated_data.items():
        setattr(pitch, attr, value)
    try:
        pitch.full_clean()
    except DjangoValidationError as exc:
        raise ValidationError(exc.message_dict if hasattr(exc, "message_dict") else {"detail": exc.messages}) from exc
    pitch.save()
    return pitch


@transaction.atomic()
def delete_pitch(pitch_id: int) -> None:
    pitch = Pitch.objects.select_for_update().get(pk=pitch_id)
    if pitch.matches.exists():
        raise ValidationError({"detail": "Cannot delete a pitch which has scheduled matches."})
    pitch.delete()


@transaction.atomic()
def delete_player(player_id: int) -> None:
    player = Player.objects.select_for_update().get(pk=player_id)
    if player.registrations.exists():
        raise ValidationError({"detail": "Cannot delete a player registered in existing matches."})
    player.delete()


@transaction.atomic()
def create_match(*, organizer, pitch_id: int, scheduled_at) -> Match:
    pitch = Pitch.objects.select_for_update().get(pk=pitch_id)
    if not pitch.available:
        raise ValidationError({"detail": "Selected pitch is not available."})

    if not organizer.is_staff:
        player = Player.objects.filter(user=organizer).first()
        if player is None or not player.active:
            raise ValidationError({"detail": "Only active players or staff can schedule a match."})

    try:
        validate_match_slot(scheduled_at)
        validate_future_booking_window(scheduled_at)
    except DjangoValidationError as exc:
        raise ValidationError({"scheduled_at": exc.messages}) from exc

    try:
        return Match.objects.create(pitch=pitch, organizer=organizer, scheduled_at=scheduled_at)
    except IntegrityError as exc:
        raise ValidationError({"detail": "Selected pitch is already booked for this time slot."}) from exc


@transaction.atomic()
def cancel_match(*, match_id: int, actor) -> None:
    match = Match.objects.select_for_update().get(pk=match_id)
    if not actor.is_staff and match.organizer_id != actor.id:
        raise PermissionDenied("Only the match organizer or staff can cancel this match.")
    if not actor.is_staff and match.scheduled_at <= timezone.now():
        raise ValidationError({"detail": "Cannot cancel a match that has already started or passed."})
    match.delete()


@transaction.atomic()
def create_registration(*, user, match_id: int) -> Registration:
    player = Player.objects.select_for_update().filter(user=user).first()
    if player is None:
        raise ValidationError({"detail": "Current user does not have an associated player profile."})

    match = Match.objects.select_for_update().select_related("pitch").get(pk=match_id)
    _validate_registration_rules(match, player)
    try:
        return Registration.objects.create(match=match, player=player)
    except IntegrityError as exc:
        raise ValidationError({"detail": "Player is already registered for this match."}) from exc


@transaction.atomic()
def delete_registration(*, registration_id: int, actor) -> None:
    registration = Registration.objects.select_for_update().select_related("match", "player").get(pk=registration_id)
    if not actor.is_staff and registration.player.user_id != actor.id:
        raise PermissionDenied("Cannot remove another player's registration.")
    if not actor.is_staff and registration.match.scheduled_at <= timezone.now():
        raise ValidationError({"detail": "Cannot leave a match that has already started or passed."})
    registration.delete()
