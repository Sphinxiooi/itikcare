"""Pressing Back after signing in must never look like a logout.

Back re-requests the page the farmer came from (login, signup or a Google sign-in
link), so each of those must send a signed-in farmer to the dashboard and leave the
session alone.
"""
from django.contrib.auth import get_user, get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

User = get_user_model()
PASSWORD = "Itik-pass-12345!"


class BackButtonKeepsSessionTests(TestCase):
    def setUp(self):
        cache.clear()  # rate-limit counters
        self.user = User.objects.create_user(username="backfarmer", password=PASSWORD)

    def assertSentToDashboardStillSignedIn(self, response):
        self.assertRedirects(response, reverse("dashboard"), fetch_redirect_response=False)
        self.assertEqual(get_user(self.client), self.user)

    def test_back_to_login_after_logging_in(self):
        self.client.post(reverse("login"), {"username": "backfarmer", "password": PASSWORD})
        self.assertSentToDashboardStillSignedIn(self.client.get(reverse("login")))

    def test_back_to_signup_while_signed_in(self):
        self.client.force_login(self.user)
        self.assertSentToDashboardStillSignedIn(self.client.get(reverse("signup")))

    def test_resubmitting_signup_creates_no_second_account(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("signup"), {"full_name": "Someone Else"})
        self.assertSentToDashboardStillSignedIn(response)
        self.assertEqual(User.objects.count(), 1)

    @override_settings(GOOGLE_OAUTH_CLIENT_ID="test-client-id")
    def test_back_to_google_login_link(self):
        self.client.force_login(self.user)
        self.assertSentToDashboardStillSignedIn(self.client.get(reverse("google_login")))

    def test_back_to_used_google_callback_shows_no_error(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("google_callback"), {"code": "used", "state": "used"})
        self.assertSentToDashboardStillSignedIn(response)
        self.assertNotIn("messages", response.cookies)

    def test_login_and_signup_pages_are_not_cached(self):
        for name in ("login", "signup"):
            self.assertIn("no-store", self.client.get(reverse(name))["Cache-Control"], name)

    def test_logging_out_still_shows_the_login_form(self):
        self.client.force_login(self.user)
        self.client.post(reverse("logout"))
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)
        self.assertFalse(get_user(self.client).is_authenticated)
