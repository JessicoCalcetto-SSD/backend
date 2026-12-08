import re
from datetime import datetime, timedelta

from django.core.exceptions import ValidationError
from django.utils import timezone

MIN_NAME_LENGTH = 3
MAX_NAME_LENGTH = 50
MIN_USERNAME_LENGTH = 3
MAX_USERNAME_LENGTH = 30

OPENING_HOUR = 9
CLOSING_LAST_SLOT_HOUR = 22
MAX_BOOKING_DAYS_AHEAD = 7

# Anchored with \Z so trailing newlines cannot bypass lexical validation
_ENTITY_NAME_PATTERN = re.compile(r"^[A-Za-z0-9 '\-]+\Z")
_USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+\Z")


def validate_entity_name(value: str) -> None:
    """Validate pitch/player display names (order: type/size -> lexical/syntax)."""
    if not isinstance(value, str):
        raise ValidationError("Name must be a string.")
    if len(value) < MIN_NAME_LENGTH or len(value) > MAX_NAME_LENGTH:
        raise ValidationError("Name length must be between 3 and 50 characters.")
    if not value.strip():
        raise ValidationError("Name cannot be blank.")
    if not _ENTITY_NAME_PATTERN.fullmatch(value):
        raise ValidationError("Name contains invalid characters.")


def validate_username_format(value: str) -> None:
    """Validate usernames (order: type/size -> lexical/syntax)."""
    if not isinstance(value, str):
        raise ValidationError("Username must be a string.")
    if len(value) < MIN_USERNAME_LENGTH or len(value) > MAX_USERNAME_LENGTH:
        raise ValidationError("Username length must be between 3 and 30 characters.")
    if not _USERNAME_PATTERN.fullmatch(value):
        raise ValidationError("Username may only contain letters, digits, '.', '_' or '-'.")


def validate_match_slot(value: datetime) -> None:
    """Ensure match datetime aligns to an exact 1-hour slot within opening hours (09:00..22:00)."""
    if not isinstance(value, datetime):
        raise ValidationError("Invalid datetime value.")
    local_dt = timezone.localtime(value) if timezone.is_aware(value) else value
    if local_dt.minute != 0 or local_dt.second != 0 or local_dt.microsecond != 0:
        raise ValidationError("Match time must align to an exact hourly slot (HH:00:00).")
    if not (OPENING_HOUR <= local_dt.hour <= CLOSING_LAST_SLOT_HOUR):
        raise ValidationError("Match hour must be within opening slots (09:00 to 22:00).")


def validate_future_booking_window(value: datetime) -> None:
    """Ensure a new match is strictly in the future and within the 7-day booking window."""
    if not isinstance(value, datetime):
        raise ValidationError("Invalid datetime value.")
    now = timezone.localtime(timezone.now())
    local_dt = timezone.localtime(value) if timezone.is_aware(value) else timezone.make_aware(value)
    if local_dt <= now:
        raise ValidationError("Match must be scheduled in the future.")
    max_date = now.date() + timedelta(days=MAX_BOOKING_DAYS_AHEAD)
    if local_dt.date() > max_date:
        raise ValidationError("Match cannot be scheduled more than 7 days in advance.")
