from django.contrib.auth.models import AnonymousUser
from rest_framework.test import APIRequestFactory

from core.models import Registration
from core.permissions import (
    IsAdminOrReadOnlyAuthenticated,
    IsMatchOrganizerOrAdmin,
    IsRegistrationOwnerOrAdmin,
)


def _make_request(method: str, user):
    factory = APIRequestFactory()
    req = getattr(factory, method.lower())("/api/test/")
    req.user = user
    return req


def test_is_admin_or_read_only_authenticated(player_user, staff_user):
    perm = IsAdminOrReadOnlyAuthenticated()
    anon = AnonymousUser()

    assert perm.has_permission(_make_request("GET", anon), None) is False
    assert perm.has_permission(_make_request("POST", anon), None) is False
    assert perm.has_permission(_make_request("GET", player_user), None) is True
    assert perm.has_permission(_make_request("POST", player_user), None) is False
    assert perm.has_permission(_make_request("POST", staff_user), None) is True


def test_is_match_organizer_or_admin(scheduled_match, player_user, second_player_user, staff_user):
    perm = IsMatchOrganizerOrAdmin()
    anon = AnonymousUser()

    assert perm.has_permission(_make_request("GET", anon), None) is False
    assert perm.has_permission(_make_request("GET", player_user), None) is True

    assert perm.has_object_permission(_make_request("GET", second_player_user), None, scheduled_match) is True
    assert perm.has_object_permission(_make_request("DELETE", second_player_user), None, scheduled_match) is False
    assert perm.has_object_permission(_make_request("DELETE", player_user), None, scheduled_match) is True
    assert perm.has_object_permission(_make_request("DELETE", staff_user), None, scheduled_match) is True


def test_is_registration_owner_or_admin(
    db, scheduled_match, player_user, second_player_user, staff_user
):
    perm = IsRegistrationOwnerOrAdmin()
    anon = AnonymousUser()
    reg = Registration.objects.create(match=scheduled_match, player=player_user.player)

    assert perm.has_permission(_make_request("GET", anon), None) is False
    assert perm.has_permission(_make_request("GET", player_user), None) is True

    assert perm.has_object_permission(_make_request("GET", second_player_user), None, reg) is True
    assert perm.has_object_permission(_make_request("DELETE", second_player_user), None, reg) is False
    assert perm.has_object_permission(_make_request("DELETE", player_user), None, reg) is True
    assert perm.has_object_permission(_make_request("DELETE", staff_user), None, reg) is True
