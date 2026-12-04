"""Django admin registrations for accounts."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import AdminProfile, SubAdminScope, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("-date_joined",)
    list_display = ("email", "role", "is_active", "is_suspended", "is_staff", "date_joined")
    list_filter = ("role", "is_active", "is_suspended", "is_staff")
    search_fields = ("email", "phone")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Role & Contact", {"fields": ("role", "phone")}),
        ("Status", {"fields": ("is_active", "is_suspended", "suspension_reason", "suspended_at")}),
        ("Permissions", {"fields": ("is_staff", "is_superuser", "groups", "user_permissions")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "role", "password1", "password2")}),
    )


admin.site.register(AdminProfile)
admin.site.register(SubAdminScope)
