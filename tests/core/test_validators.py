from datetime import datetime, timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from core.validators import (
    CLOSING_LAST_SLOT_HOUR,
    MAX_BOOKING_DAYS_AHEAD,
    MAX_NAME_LENGTH,
    MAX_USERNAME_LENGTH,
    MIN_NAME_LENGTH,
    MIN_USERNAME_LENGTH,
    OPENING_HOUR,
    validate_entity_name,
    validate_future_booking_window,
    validate_match_slot,
    validate_username_format,
)


@pytest.mark.parametrize(
    "valid_name",
    [
        "A" * MIN_NAME_LENGTH,
        "A" * MAX_NAME_LENGTH,
        "Campo Centrale 1",
        "Mario D'Amico - Nord",
    ],
)
def test_validate_entity_name_accepts_valid_values(valid_name):
    validate_entity_name(valid_name)


@pytest.mark.parametrize(
    "invalid_name",
    [
        None,
        123,
        "",
        "ab",
        "A" * (MAX_NAME_LENGTH + 1),
        "   ",
        "Nicolò",
        "<script>alert(1)</script>",
        "Campo@1",
        "Campo Alfa\n",
    ],
)
def test_validate_entity_name_rejects_invalid_values(invalid_name):
    with pytest.raises(ValidationError):
        validate_entity_name(invalid_name)


@pytest.mark.parametrize(
    "valid_username",
    [
        "a" * MIN_USERNAME_LENGTH,
        "a" * MAX_USERNAME_LENGTH,
        "mario.rossi_1-2",
        "User99",
    ],
)
def test_validate_username_format_accepts_valid_values(valid_username):
    validate_username_format(valid_username)


@pytest.mark.parametrize(
    "invalid_username",
    [
        None,
        42,
        "",
        "ab",
        "a" * (MAX_USERNAME_LENGTH + 1),
        "mario rossi",
        "mario@rossi",
        "mario\n",
    ],
)
def test_validate_username_format_rejects_invalid_values(invalid_username):
    with pytest.raises(ValidationError):
        validate_username_format(invalid_username)


def test_validate_match_slot_accepts_opening_and_closing_boundaries():
    local_now = timezone.localtime(timezone.now())
    opening_aware = local_now.replace(hour=OPENING_HOUR, minute=0, second=0, microsecond=0)
    closing_aware = local_now.replace(hour=CLOSING_LAST_SLOT_HOUR, minute=0, second=0, microsecond=0)
    naive_slot = datetime(2026, 12, 12, 15, 0, 0, 0)

    validate_match_slot(opening_aware)
    validate_match_slot(closing_aware)
    validate_match_slot(naive_slot)


@pytest.mark.parametrize(
    "bad_slot",
    [
        "2026-12-12T18:00:00",
        None,
        datetime(2026, 12, 12, 18, 30, 0, 0),
        datetime(2026, 12, 12, 18, 0, 1, 0),
        datetime(2026, 12, 12, 18, 0, 0, 500),
        datetime(2026, 12, 12, OPENING_HOUR - 1, 0, 0, 0),
        datetime(2026, 12, 12, CLOSING_LAST_SLOT_HOUR + 1, 0, 0, 0),
    ],
)
def test_validate_match_slot_rejects_invalid_values(bad_slot):
    with pytest.raises(ValidationError):
        validate_match_slot(bad_slot)


def test_validate_future_booking_window_accepts_aware_and_naive_within_window():
    local_now = timezone.localtime(timezone.now())
    tomorrow_aware = (local_now + timedelta(days=1)).replace(hour=18, minute=0, second=0, microsecond=0)
    last_day_aware = (local_now + timedelta(days=MAX_BOOKING_DAYS_AHEAD)).replace(
        hour=22, minute=0, second=0, microsecond=0
    )
    tomorrow_naive = tomorrow_aware.replace(tzinfo=None)

    validate_future_booking_window(tomorrow_aware)
    validate_future_booking_window(last_day_aware)
    validate_future_booking_window(tomorrow_naive)


def test_validate_future_booking_window_rejects_non_datetime_past_and_too_far():
    local_now = timezone.localtime(timezone.now())
    past_dt = local_now - timedelta(hours=1)
    too_far_dt = (local_now + timedelta(days=MAX_BOOKING_DAYS_AHEAD + 1)).replace(
        hour=10, minute=0, second=0, microsecond=0
    )

    with pytest.raises(ValidationError):
        validate_future_booking_window("2026-12-12T18:00:00")
    with pytest.raises(ValidationError):
        validate_future_booking_window(past_dt)
    with pytest.raises(ValidationError):
        validate_future_booking_window(too_far_dt)
