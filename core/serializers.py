from django.utils import timezone
from rest_framework import serializers
from core.models import Match, Pitch, Player, Registration


class PitchSerializer(serializers.ModelSerializer):
    max_players = serializers.IntegerField(read_only=True)

    class Meta:
        model = Pitch
        fields = ["id", "name", "team_size", "max_players", "price_per_player", "available"]
        read_only_fields = ["id", "max_players"]


class PlayerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Player
        fields = ["id", "name", "active"]
        read_only_fields = ["id"]


class RegistrationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Registration
        fields = ["id", "match", "player"]
        read_only_fields = ["id"]

    def validate(self, attrs):
        match = attrs.get("match", getattr(self.instance, "match", None))
        player = attrs.get("player", getattr(self.instance, "player", None))

        if player is not None and not player.active:
            raise serializers.ValidationError("Inactive players cannot join a match.")
        if match is not None:
            if match.scheduled_at <= timezone.now():
                raise serializers.ValidationError("Cannot register for a match scheduled in the past.")
            is_same_match = self.instance is not None and self.instance.match_id == match.pk
            if not is_same_match and match.is_full:
                raise serializers.ValidationError("Match has already reached the maximum number of players.")
        return attrs


class MatchSerializer(serializers.ModelSerializer):
    price_per_player = serializers.IntegerField(source="pitch.price_per_player", read_only=True)
    is_full = serializers.BooleanField(read_only=True)
    registrations = RegistrationSerializer(many=True, read_only=True)

    class Meta:
        model = Match
        fields = ["id", "pitch", "scheduled_at", "price_per_player", "is_full", "registrations"]
        read_only_fields = ["id", "is_full", "registrations"]

    def validate(self, attrs):
        pitch = attrs.get("pitch", getattr(self.instance, "pitch", None))
        scheduled_at = attrs.get("scheduled_at", getattr(self.instance, "scheduled_at", None))

        if pitch is not None and not pitch.available:
            raise serializers.ValidationError("Selected pitch is not available.")
        if scheduled_at is not None and scheduled_at <= timezone.now():
            raise serializers.ValidationError("Match must be scheduled in the future.")
        if self.instance is not None and pitch is not None and pitch.pk != self.instance.pitch_id:
            if self.instance.registrations.count() > pitch.max_players:
                raise serializers.ValidationError("Selected pitch cannot accommodate the already registered players.")
        return attrs