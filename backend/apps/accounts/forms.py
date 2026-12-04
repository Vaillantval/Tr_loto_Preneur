from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm

from .models import User
from .phone import normalize_phone


class StaffUserCreationForm(AdminUserCreationForm):
    class Meta:
        model = User
        fields = ("phone_number",)

    def clean_phone_number(self):
        return normalize_phone(self.cleaned_data["phone_number"])


class StaffUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"

    def clean_phone_number(self):
        return normalize_phone(self.cleaned_data["phone_number"])
