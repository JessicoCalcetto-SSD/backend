from django.db import transaction
from rest_framework.exceptions import ValidationError

from core.models import Pitch, Player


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