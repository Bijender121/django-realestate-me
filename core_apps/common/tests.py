from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from core_apps.users.models import User

from .models import ContentView


class ContentViewTests(TestCase):
    def setUp(self):
        self.target = User.objects.create_user("owner", "owner@example.com")
        self.viewer = User.objects.create_user(
            "asha", "asha@example.com", first_name="Asha", last_name="Kumar"
        )
        self.ip = "192.0.2.1"

    def test_repeat_view_updates_the_same_record(self):
        ContentView.record_view(self.target, self.viewer, self.ip)
        view = ContentView.objects.get()
        self.assertEqual(view.content_object, self.target)
        self.assertIn("viewed by Asha Kumar", str(view))

        yesterday = timezone.now() - timedelta(days=1)
        ContentView.objects.filter(pk=view.pk).update(last_viewed=yesterday)
        ContentView.record_view(self.target, self.viewer, self.ip)

        self.assertEqual(ContentView.objects.count(), 1)
        view.refresh_from_db()
        self.assertGreater(view.last_viewed, yesterday)

    def test_distinct_viewers_and_ips_are_recorded_separately(self):
        ContentView.record_view(self.target, self.viewer, self.ip)
        ContentView.record_view(self.target, self.viewer, "192.0.2.2")
        ContentView.record_view(self.target, None, self.ip)
        ContentView.record_view(self.target, None, self.ip)

        self.assertEqual(ContentView.objects.count(), 3)
        anonymous = ContentView.objects.get(user=None)
        self.assertIn("viewed by Anonymous", str(anonymous))
