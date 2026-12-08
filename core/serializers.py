from django.utils import timezone
from rest_framework import serializers
from core.models import Match, Pitch, Player, Registration


class PitchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Pitch
        fields = ["id", "name", "max_players", "price_per_player", "available"]
        read_only_fields = ["id"]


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
        match = attrs["match"]
        player = attrs["player"]

        if not player.active:
            raise serializers.ValidationError("Inactive players cannot join a match.")
        if match.is_full:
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
        if not attrs["pitch"].available:
            raise serializers.ValidationError("Selected pitch is not available.")
        if attrs["scheduled_at"] <= timezone.now():
            raise serializers.ValidationError("Match must be scheduled in the future.")
        return attrs