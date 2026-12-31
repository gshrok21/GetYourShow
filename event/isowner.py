from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsOwner(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            if obj.status == 'published':
                return True
            return request.user.is_authenticated and (
                obj.organizer == request.user or request.user.is_staff
            )

        return request.user.is_authenticated and (
            obj.organizer == request.user or request.user.is_staff
        )


class myregistered(BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS and request.user.is_authenticated:
            return obj.user == request.user
        return False