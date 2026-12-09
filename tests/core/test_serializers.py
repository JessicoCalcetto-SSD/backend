from datetime import timedelta

from core.models import Match, Registration
from core.serializers import (
    MatchSerializer,
    RegisterSerializer,
    RegistrationSerializer,
)
from core.services import register_user_with_player


def test_registration_serializer_rejects_past_match_and_full_match(
    db, pitch, player_user, past_slot, future_slot
):
    past_match = Match.objects.create(pitch=pitch, organizer=player_user, scheduled_at=past_slot)
    s_past = RegistrationSerializer(data={"match": past_match.pk})
    assert s_past.is_valid() is False
    assert "past" in str(s_past.errors).lower()

    full_match = Match.objects.create(pitch=pitch, organizer=player_user, scheduled_at=future_slot)
    for idx in range(pitch.max_players):
        u, _ = register_user_with_player(
            username=f"p_ser_{idx}",
            email=f"p_ser_{idx}@example.com",
            password="Password123!",
            name=f"Player Ser {idx}",
        )
        Registration.objects.create(match=full_match, player=u.player)

    s_full = RegistrationSerializer(data={"match": full_match.pk})
    assert s_full.is_valid() is False
    assert "maximum" in str(s_full.errors).lower()


def test_match_serializer_rejects_unavailable_pitch_and_invalid_slot(
    db, pitch, unavailable_pitch, future_slot
):
    s_unavail = MatchSerializer(
        data={"pitch": unavailable_pitch.pk, "scheduled_at": future_slot.isoformat()}
    )
    assert s_unavail.is_valid() is False
    assert "pitch" in s_unavail.errors

    bad_minute = future_slot.replace(minute=15)
    s_bad_slot = MatchSerializer(
        data={"pitch": pitch.pk, "scheduled_at": bad_minute.isoformat()}
    )
    assert s_bad_slot.is_valid() is False
    assert "scheduled_at" in s_bad_slot.errors

    too_far = future_slot + timedelta(days=10)
    s_too_far = MatchSerializer(
        data={"pitch": pitch.pk, "scheduled_at": too_far.isoformat()}
    )
    assert s_too_far.is_valid() is False
    assert "scheduled_at" in s_too_far.errors


def test_register_serializer_derives_name_and_validates_duplicates_and_passwords(
    db, player_user
):
    # Deriva automaticamente name da username sostituendo '_' e '.' con spazi
    s_derived = RegisterSerializer(
        data={
            "username": "marco_bianchi.1",
            "email": "marco@example.com",
            "password": "Password123!",
        }
    )
    assert s_derived.is_valid(), s_derived.errors
    assert s_derived.validated_data["name"] == "marco bianchi 1"

    # Se username è composto solo da underscore ('___'), il nome derivato è vuoto ("   ") e fallisce
    s_blank_derived = RegisterSerializer(
        data={
            "username": "___",
            "email": "blankname@example.com",
            "password": "Password123!",
        }
    )
    assert s_blank_derived.is_valid() is False
    assert "name" in s_blank_derived.errors

    # Duplicati username ed email case-insensitive
    s_dup = RegisterSerializer(
        data={
            "username": "MARIO",
            "email": "MARIO@EXAMPLE.COM",
            "password": "Password123!",
        }
    )
    assert s_dup.is_valid() is False
    assert "username" in s_dup.errors
    assert "email" in s_dup.errors

    # Password interamente numerica rifiutata da validate_password di Django
    s_weak_pw = RegisterSerializer(
        data={
            "username": "nuovo_utente",
            "email": "nuovo@example.com",
            "password": "123456789",
        }
    )
    assert s_weak_pw.is_valid() is False
    assert "password" in s_weak_pw.errors
