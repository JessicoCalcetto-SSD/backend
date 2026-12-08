from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.validators import validate_entity_name, validate_match_slot


class TeamFormat(models.IntegerChoices):
    FIVE = 5, "5 vs 5"
    SEVEN = 7, "7 vs 7"
    EIGHT = 8, "8 vs 8"
    ELEVEN = 11, "11 vs 11"


class Pitch(models.Model):
    name = models.CharField(
        max_length=50,
        unique=True,
        validators=[validate_entity_name],
    )
    team_size = models.PositiveSmallIntegerField(choices=TeamFormat.choices)
    price_per_player = models.IntegerField(validators=[MinValueValidator(4), MaxValueValidator(10)])
    available = models.BooleanField(default=True)

    @property
    def max_players(self) -> int:
        return self.team_size * 2

    def __str__(self) -> str:
        return self.name


class Player(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="player",
    )
    name = models.CharField(
        max_length=50,
        validators=[validate_entity_name],
    )
    active = models.BooleanField(default=True)

    def __str__(self) -> str:
        return self.name


class Match(models.Model):
    pitch = models.ForeignKey(Pitch, on_delete=models.PROTECT, related_name="matches")
    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="organized_matches",
    )
    scheduled_at = models.DateTimeField(validators=[validate_match_slot])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["pitch", "scheduled_at"], name="unique_pitch_slot")
        ]

    @property
    def is_full(self) -> bool:
        return self.registrations.count() >= self.pitch.max_players

    def __str__(self) -> str:
        return f"{self.pitch.name} @ {self.scheduled_at.isoformat()}"


class Registration(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="registrations")
    player = models.ForeignKey(Player, on_delete=models.PROTECT, related_name="registrations")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["match", "player"], name="unique_player_per_match")
        ]

    def __str__(self) -> str:
        return f"{self.player.name} -> {self.match_id}"
