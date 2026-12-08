from django.core.validators import (
    MaxLengthValidator,
    MaxValueValidator,
    MinLengthValidator,
    MinValueValidator,
    RegexValidator,
)
from django.db import models


class TeamFormat(models.IntegerChoices):
    FIVE = 5, "5 vs 5"
    SEVEN = 7, "7 vs 7"
    EIGHT = 8, "8 vs 8"
    ELEVEN = 11, "11 vs 11"


class Pitch(models.Model):
    name = models.CharField(
        max_length=50,
        unique=True,
        validators=[MinLengthValidator(3), MaxLengthValidator(50), RegexValidator(r"^[A-Za-z0-9 '\-]+$")],
    )
    team_size = models.PositiveSmallIntegerField(choices=TeamFormat.choices)
    price_per_player = models.IntegerField(validators=[MinValueValidator(4), MaxValueValidator(10)])
    available = models.BooleanField(default=True)

    @property
    def max_players(self):
        return self.team_size * 2


class Player(models.Model):
    name = models.CharField(
        max_length=50,
        validators=[MinLengthValidator(3), MaxLengthValidator(50), RegexValidator(r"^[A-Za-z0-9 '\-]+$")],
    )
    active = models.BooleanField(default=True)


class Match(models.Model):
    pitch = models.ForeignKey(Pitch, on_delete=models.PROTECT, related_name="matches")
    scheduled_at = models.DateTimeField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["pitch", "scheduled_at"], name="unique_pitch_slot")
        ]

    @property
    def is_full(self):
        return self.registrations.count() >= self.pitch.max_players


class Registration(models.Model):
    match = models.ForeignKey(Match, on_delete=models.CASCADE, related_name="registrations")
    player = models.ForeignKey(Player, on_delete=models.PROTECT, related_name="registrations")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["match", "player"], name="unique_player_per_match")
        ]