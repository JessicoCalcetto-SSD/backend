from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from core.models import Match, Pitch, TeamFormat
from core.services import register_user_with_player

User = get_user_model()


@pytest.fixture()
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture()
def staff_user(db):
    return User.objects.create_user(
        username="gestore",
        email="gestore@jessicocalcetto.it",
        password="Password123!",
        is_staff=True,
    )


@pytest.fixture()
def player_user(db):
    user, _ = register_user_with_player(
        username="mario",
        email="mario@example.com",
        password="Password123!",
        name="Mario Rossi",
    )
    return user


@pytest.fixture()
def second_player_user(db):
    user, _ = register_user_with_player(
        username="luigi",
        email="luigi@example.com",
        password="Password123!",
        name="Luigi Verdi",
    )
    return user


@pytest.fixture()
def inactive_player_user(db):
    user, _ = register_user_with_player(
        username="sospeso",
        email="sospeso@example.com",
        password="Password123!",
        name="Giocatore Sospeso",
    )
    user.player.active = False
    user.player.save(update_fields=["active"])
    return user


@pytest.fixture()
def user_without_player(db):
    return User.objects.create_user(
        username="senza_profilo",
        email="senzaprofilo@example.com",
        password="Password123!",
        is_staff=False,
    )


@pytest.fixture()
def pitch(db) -> Pitch:
    return Pitch.objects.create(
        name="Campo Centrale",
        team_size=TeamFormat.FIVE,
        price_per_player=6,
        available=True,
    )


@pytest.fixture()
def unavailable_pitch(db) -> Pitch:
    return Pitch.objects.create(
        name="Campo Chiuso",
        team_size=TeamFormat.SEVEN,
        price_per_player=7,
        available=False,
    )


@pytest.fixture()
def future_slot():
    local_now = timezone.localtime(timezone.now())
    return (local_now + timedelta(days=1)).replace(hour=18, minute=0, second=0, microsecond=0)


@pytest.fixture()
def past_slot():
    local_now = timezone.localtime(timezone.now())
    return (local_now - timedelta(days=1)).replace(hour=18, minute=0, second=0, microsecond=0)


@pytest.fixture()
def scheduled_match(db, pitch, player_user, future_slot) -> Match:
    return Match.objects.create(
        pitch=pitch,
        organizer=player_user,
        scheduled_at=future_slot,
    )


def make_token_client(user) -> APIClient:
    client = APIClient()
    token, _ = Token.objects.get_or_create(user=user)
    client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
    return client
