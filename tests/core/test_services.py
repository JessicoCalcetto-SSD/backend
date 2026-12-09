from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from rest_framework.exceptions import PermissionDenied, ValidationError

from core.models import Match, Pitch, Player, Registration, TeamFormat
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

User = get_user_model()


def test_register_user_with_player_atomic_and_error_branches(db, player_user):
    # Duplicati case-insensitive
    with pytest.raises(ValidationError) as exc_u:
        register_user_with_player(
            username="MARIO",
            email="altro@example.com",
            password="Password123!",
            name="Mario Due",
        )
    assert "username" in exc_u.value.detail

    with pytest.raises(ValidationError) as exc_e:
        register_user_with_player(
            username="mario_due",
            email="MARIO@EXAMPLE.COM",
            password="Password123!",
            name="Mario Due",
        )
    assert "email" in exc_e.value.detail

    # Nome invalido -> rollback atomico: nessun User orfano salvato nel DB
    with pytest.raises(ValidationError):
        register_user_with_player(
            username="utente_rollback",
            email="rollback@example.com",
            password="Password123!",
            name="Nome@Invalido!",
        )
    assert not User.objects.filter(username="utente_rollback").exists()

    # Copertura ramo DjangoValidationError senza message_dict
    with patch.object(Player, "full_clean", side_effect=DjangoValidationError("Errore generico")):
        with pytest.raises(ValidationError) as exc_plain:
            register_user_with_player(
                username="utente_plain_err",
                email="plainerr@example.com",
                password="Password123!",
                name="Nome Valido",
            )
        assert "detail" in exc_plain.value.detail

    # Copertura ramo IntegrityError concorrente
    with patch("core.services.User.objects.create_user", side_effect=IntegrityError("race")):
        with pytest.raises(ValidationError) as exc_race:
            register_user_with_player(
                username="utente_race",
                email="race@example.com",
                password="Password123!",
                name="Nome Race",
            )
        assert "detail" in exc_race.value.detail


def test_update_and_delete_pitch_rules(db, pitch, scheduled_match):
    # Con partite programmate non si possono cambiare dettagli strutturali del campo
    with pytest.raises(ValidationError):
        update_pitch(pitch.pk, {"price_per_player": 8})

    # Con partite programmate è però consentito cambiare la disponibilità
    updated = update_pitch(pitch.pk, {"available": False})
    assert updated.available is False

    # Non si può eliminare un campo con partite programmate
    with pytest.raises(ValidationError):
        delete_pitch(pitch.pk)

    # Su un campo senza partite si possono modificare tutti i campi validi ed eliminarlo
    free_pitch = Pitch.objects.create(
        name="Campo Libero",
        team_size=TeamFormat.SEVEN,
        price_per_player=7,
        available=True,
    )
    updated_free = update_pitch(free_pitch.pk, {"name": "Campo Rinnovato", "price_per_player": 9})
    assert updated_free.name == "Campo Rinnovato"
    assert updated_free.price_per_player == 9

    # Validazione full_clean in update_pitch (sia con message_dict sia senza)
    with pytest.raises(ValidationError):
        update_pitch(free_pitch.pk, {"price_per_player": 99})

    with patch.object(Pitch, "full_clean", side_effect=DjangoValidationError("Errore pitch")):
        with pytest.raises(ValidationError):
            update_pitch(free_pitch.pk, {"available": True})

    free_id = free_pitch.pk
    delete_pitch(free_id)
    assert not Pitch.objects.filter(pk=free_id).exists()


def test_delete_player_rules(db, scheduled_match, player_user, second_player_user):
    Registration.objects.create(match=scheduled_match, player=player_user.player)

    with pytest.raises(ValidationError):
        delete_player(player_user.player.pk)

    second_player_id = second_player_user.player.pk
    delete_player(second_player_id)
    assert not Player.objects.filter(pk=second_player_id).exists()


def test_create_and_cancel_match_rules(
    db,
    pitch,
    unavailable_pitch,
    player_user,
    second_player_user,
    inactive_player_user,
    user_without_player,
    staff_user,
    future_slot,
    past_slot,
):
    # Campo non disponibile
    with pytest.raises(ValidationError):
        create_match(organizer=player_user, pitch_id=unavailable_pitch.pk, scheduled_at=future_slot)

    # Utente non-staff privo di Player o con Player disattivato
    with pytest.raises(ValidationError):
        create_match(organizer=user_without_player, pitch_id=pitch.pk, scheduled_at=future_slot)
    with pytest.raises(ValidationError):
        create_match(organizer=inactive_player_user, pitch_id=pitch.pk, scheduled_at=future_slot)

    # Slot invalido o passato
    with pytest.raises(ValidationError):
        create_match(
            organizer=player_user,
            pitch_id=pitch.pk,
            scheduled_at=future_slot.replace(minute=30),
        )
    with pytest.raises(ValidationError):
        create_match(organizer=player_user, pitch_id=pitch.pk, scheduled_at=past_slot)

    # Lo staff può creare una partita anche senza avere un profilo Player
    match = create_match(organizer=staff_user, pitch_id=pitch.pk, scheduled_at=future_slot)
    assert match.organizer_id == staff_user.id

    # Doppio slot sullo stesso campo -> IntegrityError convertito in ValidationError
    with pytest.raises(ValidationError):
        create_match(organizer=player_user, pitch_id=pitch.pk, scheduled_at=future_slot)

    # Un altro giocatore non-staff non può cancellare la partita altrui
    with pytest.raises(PermissionDenied):
        cancel_match(match_id=match.pk, actor=second_player_user)

    cancel_match(match_id=match.pk, actor=staff_user)
    assert not Match.objects.filter(pk=match.pk).exists()

    # Una partita già iniziata/passata non può essere cancellata dall'organizzatore, ma dallo staff sì
    past_match = Match.objects.create(pitch=pitch, organizer=player_user, scheduled_at=past_slot)
    with pytest.raises(ValidationError):
        cancel_match(match_id=past_match.pk, actor=player_user)

    cancel_match(match_id=past_match.pk, actor=staff_user)
    assert not Match.objects.filter(pk=past_match.pk).exists()


def test_create_and_delete_registration_rules(
    db,
    pitch,
    scheduled_match,
    player_user,
    second_player_user,
    inactive_player_user,
    staff_user,
    past_slot,
):
    # Utente senza profilo Player (es. staff_user)
    with pytest.raises(ValidationError):
        create_registration(user=staff_user, match_id=scheduled_match.pk)

    # Giocatore inattivo
    with pytest.raises(ValidationError):
        create_registration(user=inactive_player_user, match_id=scheduled_match.pk)

    # Iscrizione valida e blocco doppia iscrizione
    reg = create_registration(user=player_user, match_id=scheduled_match.pk)
    assert reg.player_id == player_user.player.id

    with pytest.raises(ValidationError):
        create_registration(user=player_user, match_id=scheduled_match.pk)

    # Un altro giocatore non può cancellare l'iscrizione altrui
    with pytest.raises(PermissionDenied):
        delete_registration(registration_id=reg.pk, actor=second_player_user)

    # Il proprietario può disiscriversi da una partita futura
    delete_registration(registration_id=reg.pk, actor=player_user)
    assert not Registration.objects.filter(pk=reg.pk).exists()

    # Partita nel passato: né iscrizione né disiscrizione per giocatore normale, ma staff può rimuovere
    past_match = Match.objects.create(pitch=pitch, organizer=player_user, scheduled_at=past_slot)
    with pytest.raises(ValidationError):
        create_registration(user=player_user, match_id=past_match.pk)

    past_reg = Registration.objects.create(match=past_match, player=player_user.player)
    with pytest.raises(ValidationError):
        delete_registration(registration_id=past_reg.pk, actor=player_user)

    delete_registration(registration_id=past_reg.pk, actor=staff_user)
    assert not Registration.objects.filter(pk=past_reg.pk).exists()

    # Partita piena rifiuta ulteriori iscrizioni in create_registration
    for idx in range(pitch.max_players):
        u, _ = register_user_with_player(
            username=f"full_srv_{idx}",
            email=f"full_srv_{idx}@example.com",
            password="Password123!",
            name=f"Full Srv {idx}",
        )
        Registration.objects.create(match=scheduled_match, player=u.player)

    with pytest.raises(ValidationError):
        create_registration(user=second_player_user, match_id=scheduled_match.pk)
