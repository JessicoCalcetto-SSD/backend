from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsAdminOrReadOnlyAuthenticated(BasePermission):
    """Allow read access to authenticated users and write access only to staff/admins."""

    def has_permission(self, request, view) -> bool:
        if not request.user or not request.user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user.is_staff)


class IsMatchOrganizerOrAdmin(BasePermission):
    """Allow read access to authenticated users; only the match organizer or staff can cancel."""

    def has_permission(self, request, view) -> bool:
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj) -> bool:
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user.is_staff or obj.organizer_id == request.user.id)


class IsRegistrationOwnerOrAdmin(BasePermission):
    """Allow read access to authenticated users; only the registered player's user or staff can delete."""

    def has_permission(self, request, view) -> bool:
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj) -> bool:
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user.is_staff or obj.player.user_id == request.user.id)
