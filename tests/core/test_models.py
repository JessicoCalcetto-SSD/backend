import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError

from core.models import Match, Pitch, Player, Registration, TeamFormat
from core.services import register_user_with_player


@pytest.mark.parametrize(
    ("team_size", "expected_max"),
    [
        (TeamFormat.FIVE, 10),
        (TeamFormat.SEVEN, 14),
        (TeamFormat.EIGHT, 16),
        (TeamFormat.ELEVEN, 22),
    ],
)
def test_pitch_max_players_and_str(db, team_size, expected_max):
    pitch = Pitch(name=f"Campo {team_size}", team_size=team_size, price_per_player=6)
    pitch.full_clean()
    pitch.save()
    assert pitch.max_players == expected_max
    assert str(pitch) == f"Campo {team_size}"


@pytest.mark.parametrize("bad_price", [3, 11, -1])
def test_pitch_price_bounds_enforced_by_full_clean(db, bad_price):
    pitch = Pitch(name="Campo Prezzo", team_size=TeamFormat.FIVE, price_per_player=bad_price)
    with pytest.raises(ValidationError):
        pitch.full_clean()


def test_pitch_invalid_team_size_and_invalid_name_rejected(db):
    bad_format = Pitch(name="Campo Formato", team_size=6, price_per_player=5)
    with pytest.raises(ValidationError):
        bad_format.full_clean()

    bad_name = Pitch(name="Campo@Invalido", team_size=TeamFormat.FIVE, price_per_player=5)
    with pytest.raises(ValidationError):
        bad_name.full_clean()


def test_player_str_and_full_clean(player_user):
    player = player_user.player
    assert str(player) == "Mario Rossi"

    player.name = "!!"
    with pytest.raises(ValidationError):
        player.full_clean()


def test_match_str_unique_constraint_and_is_full(db, pitch, player_user, future_slot):
    match = Match.objects.create(pitch=pitch, organizer=player_user, scheduled_at=future_slot)
    assert pitch.name in str(match)
    assert match.scheduled_at.isoformat() in str(match)
    assert match.is_full is False

    # Vincolo unique_pitch_slot sullo stesso campo e orario
    with pytest.raises(IntegrityError), transaction.atomic():
        Match.objects.create(pitch=pitch, organizer=player_user, scheduled_at=future_slot)

    # Riempie la partita fino a pitch.max_players (10 per un campo 5 vs 5)
    for idx in range(pitch.max_players):
        user, _ = register_user_with_player(
            username=f"giocatore_{idx}",
            email=f"giocatore_{idx}@example.com",
            password="Password123!",
            name=f"Giocatore {idx}",
        )
        reg = Registration.objects.create(match=match, player=user.player)
        if idx == 0:
            assert str(reg) == f"{user.player.name} -> {match.id}"

    assert match.is_full is True


def test_registration_unique_constraint_and_foreign_key_protections(
    db, scheduled_match, player_user
):
    reg = Registration.objects.create(match=scheduled_match, player=player_user.player)
    assert reg.pk is not None

    with pytest.raises(IntegrityError), transaction.atomic():
        Registration.objects.create(match=scheduled_match, player=player_user.player)

    with pytest.raises(ProtectedError):
        scheduled_match.pitch.delete()

    with pytest.raises(ProtectedError):
        player_user.player.delete()

    # Eliminando il Match, le registrazioni vengono rimosse in CASCADE
    match_id = scheduled_match.pk
    scheduled_match.delete()
    assert not Registration.objects.filter(match_id=match_id).exists()
