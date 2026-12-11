from django.conf import settings
from django.contrib import admin
from django.contrib.admin.forms import AdminAuthenticationForm
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm

from .models import User


class TeamFinderAdminAuthenticationForm(AdminAuthenticationForm):
    def clean_username(self):
        username = self.cleaned_data["username"]
        if settings.DEBUG and username == "admin":
            return "admin@test.ru"
        return username


admin.site.login_form = TeamFinderAdminAuthenticationForm


class TeamFinderUserCreationForm(AdminUserCreationForm):
    class Meta(AdminUserCreationForm.Meta):
        model = User
        fields = ("email", "name", "surname")


class AdminUserChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User
        fields = "__all__"


@admin.register(User)
class TeamFinderUserAdmin(UserAdmin):
    add_form = TeamFinderUserCreationForm
    form = AdminUserChangeForm
    ordering = ("email",)
    search_fields = ("email", "name", "surname")
    list_display = ("email", "name", "surname", "is_active", "is_staff")
    list_filter = ("is_active", "is_staff", "is_superuser")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Профиль", {"fields": ("name", "surname", "avatar", "phone", "github_url", "about")}),
        (
            "Права доступа",
            {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Активность", {"fields": ("last_login",)}),
    )
    add_fieldsets = (
        (
            None,
            {"fields": ("email", "name", "surname", "usable_password", "password1", "password2")},
        ),
    )
