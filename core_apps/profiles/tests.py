from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.test import TestCase
from django.urls import reverse

from core_apps.users.models import User

from .models import Profile


class ProfileAdminTests(TestCase):
    def test_user_deletion_preview_includes_profile_and_preserves_both(self):
        user = User.objects.create_superuser(
            "admin", "admin@example.com", password=None
        )
        profile = Profile.objects.get(user=user)
        self.client.force_login(user)

        response = self.client.post(
            reverse("admin:users_user_changelist"),
            {"action": "delete_selected", ACTION_CHECKBOX_NAME: [user.pk]},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "admin/delete_selected_confirmation.html")
        profile_url = reverse("admin:profiles_profile_change", args=[profile.pk])
        self.assertContains(response, profile_url)
        self.assertTrue(User.objects.filter(pk=user.pk).exists())
        self.assertTrue(Profile.objects.filter(pk=profile.pk).exists())
