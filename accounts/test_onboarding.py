"""First-login guided tour: shown only to farmers who haven't finished it."""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone


User = get_user_model()


class OnboardingTourTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("newbie", password="pw-12345-xyz")
        self.client.login(username="newbie", password="pw-12345-xyz")

    def test_new_account_sees_tour(self):
        response = self.client.get(reverse("account_settings"))
        self.assertContains(response, 'id="itik-tour"')

    def test_finished_account_does_not_see_tour(self):
        self.user.onboarding_completed_at = timezone.now()
        self.user.save()
        response = self.client.get(reverse("account_settings"))
        self.assertNotContains(response, 'id="itik-tour"')

    def test_tour_can_be_replayed_with_query_param(self):
        self.user.onboarding_completed_at = timezone.now()
        self.user.save()
        response = self.client.get(reverse("account_settings") + "?tour=1")
        self.assertContains(response, 'id="itik-tour"')

    def test_admin_never_sees_tour(self):
        self.user.role = User.Role.ADMIN
        self.user.save()
        response = self.client.get(reverse("account_settings"))
        self.assertNotContains(response, 'id="itik-tour"')

    def test_complete_marks_user_and_sends_new_farmer_to_flock_profile(self):
        response = self.client.post(reverse("complete_onboarding"))
        self.assertRedirects(response, reverse("flock_profile"), fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.onboarding_completed_at)

    def test_complete_sends_farmer_with_flock_to_dashboard(self):
        # Building a real Flock needs many required fields; patch the lookup instead.
        with patch("farm.services.get_active_flock", return_value=object()):
            response = self.client.post(reverse("complete_onboarding"))
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)

    def test_complete_requires_post(self):
        response = self.client.get(reverse("complete_onboarding"))
        self.assertEqual(response.status_code, 405)

    def test_complete_keeps_original_timestamp_on_replay(self):
        first = timezone.now() - timedelta(days=3)
        self.user.onboarding_completed_at = first
        self.user.save()
        self.client.post(reverse("complete_onboarding"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.onboarding_completed_at, first)


class TourHelpButtonTests(TestCase):
    """The header "?" button replays the tour; the final card no longer carries replay text."""

    def setUp(self):
        self.user = User.objects.create_user(username="helper", password="Str0ng!pass99", role="farmer")
        self.user.onboarding_completed_at = timezone.now()
        self.user.save()
        self.client.force_login(self.user)

    def test_farmer_sees_replay_button_after_finishing_tour(self):
        response = self.client.get(reverse("account_settings"))
        self.assertContains(response, 'id="tour-help"')
        self.assertContains(response, "?tour=1")

    def test_admin_does_not_see_replay_button(self):
        admin = User.objects.create_user(username="boss", password="Str0ng!pass99", role="admin")
        self.client.force_login(admin)
        response = self.client.get(reverse("account_settings"))
        self.assertNotContains(response, 'id="tour-help"')

    def test_final_card_has_no_replay_text_and_uses_logo(self):
        response = self.client.get(reverse("account_settings") + "?tour=1")
        self.assertNotContains(response, "You're all set")
        self.assertNotContains(response, "🥚")
        self.assertNotContains(response, "🦆")
        self.assertContains(response, "data-logo=")


class TourFilipinoTests(TestCase):
    """Picking Filipino must translate the whole tour (cards, buttons, step counter)."""

    def test_tour_renders_in_filipino(self):
        from django.conf import settings

        user = User.objects.create_user(username="tagalog", password="Str0ng!pass99", role="farmer")
        self.client.force_login(user)
        self.client.cookies[settings.LANGUAGE_COOKIE_NAME] = "fil"
        response = self.client.get(reverse("account_settings"))
        for text in (
            "Maligayang pagdating sa ItikCare!",   # welcome card title
            "Laktawan ang tour",                    # skip button
            "Simulan ang tour",                     # start button
            "Susunod",                              # next button
            "Hakbang {n} ng {total}",               # step counter
            "Handa ka na bang simulan ang iyong itik journey?",  # final card
            "Tara na!",                             # final button
        ):
            self.assertContains(response, text)
