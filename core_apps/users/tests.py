from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from .models import User


class UserModelTests(TestCase):
    def test_custom_user_supports_django_full_name(self):
        self.assertIs(get_user_model(), User)
        user = User.objects.create_user(
            username="asha.k_1+test@example",
            email="asha@example.com",
            first_name="Asha",
            last_name="Kumar",
        )
        user.full_clean()
        self.assertEqual(user.get_full_name(), "Asha Kumar")

    def test_invalid_username_fails_model_validation(self):
        user = User(first_name="Asha", last_name="Kumar", email="asha@example.com")
        user.set_unusable_password()
        for username in ("asha kumar", "asha!", "asha\n"):
            with self.subTest(username=username):
                user.username = username
                with self.assertRaises(ValidationError) as error:
                    user.full_clean()
                self.assertIn("username", error.exception.message_dict)
