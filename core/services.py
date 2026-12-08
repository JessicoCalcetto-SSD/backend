from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.models import Match, Pitch, Player, Registration


def _validate_registration_rules(match: Match, player: Player, current_match_id: int | None = None) -> None:
        raise ValidationError({"detail": "Inactive players cannot join a match."})
    if match.scheduled_at <= timezone.now():
        raise ValidationError({"detail": "Cannot register for a match scheduled in the past."})
    if current_match_id != match.pk and match.is_full:
        raise ValidationError({"detail": "Match has already reached the maximum number of players."})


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
def create_registration(validated_data: dict) -> Registration:
    match = Match.objects.select_for_update().select_related("pitch").get(pk=validated_data["match"].pk)
    player = Player.objects.select_for_update().get(pk=validated_data["player"].pk)
    _validate_registration_rules(match, player)
    try:
        return Registration.objects.create(match=match, player=player)
    except IntegrityError as exc:
        raise ValidationError({"detail": "Player is already registered for this match."}) from exc


@transaction.atomic()
def update_registration(registration_id: int, validated_data: dict) -> Registration:
    registration = Registration.objects.select_for_update().get(pk=registration_id)
    target_match_id = validated_data.get("match", registration.match).pk
    target_player_id = validated_data.get("player", registration.player).pk

    match = Match.objects.select_for_update().select_related("pitch").get(pk=target_match_id)
    player = Player.objects.select_for_update().get(pk=target_player_id)
    _validate_registration_rules(match, player, current_match_id=registration.match_id)

    registration.match = match
    registration.player = player
    try:
        registration.save()
    except IntegrityError as exc:
        raise ValidationError({"detail": "Player is already registered for this match."}) from exc
    return registration