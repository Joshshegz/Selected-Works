from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class AccountTests(TestCase):
    def test_signup_from_import_redirects_back_and_signout_clears_session(self):
        home = reverse("home")
        upload = reverse("cv_import:upload")
        signup = reverse("signup")
        query = urlencode({"next": upload})

        landing = self.client.get(home)
        self.assertContains(landing, f'href="{reverse("login")}"')
        self.assertNotContains(landing, f'href="{signup}"')
        self.assertContains(self.client.get(reverse("login")), f'href="{signup}"')
        login = self.client.get(upload, follow=True)
        self.assertContains(login, f'href="{signup}?{query}"')
        self.assertContains(self.client.get(f"{signup}?{query}"), f'value="{upload}"')

        password = "A-local-account-passphrase!42"
        response = self.client.post(signup, {
            "username": "new-member", "password1": password, "password2": password,
            "next": upload,
        })
        self.assertRedirects(response, upload)
        user = get_user_model().objects.get(username="new-member")
        self.assertFalse(user.is_staff)
        self.assertTrue(user.check_password(password))
        self.assertContains(self.client.get(home), "Sign out")

        confirmation = self.client.get(reverse("logout"))
        self.assertContains(confirmation, "Stay signed in")
        self.assertEqual(self.client.get(upload).status_code, 200)
        self.assertRedirects(self.client.post(reverse("logout")), home)
        self.assertContains(self.client.get(home), f'href="{reverse("login")}"')
        self.assertEqual(self.client.get(upload).status_code, 302)

    def test_signup_falls_back_to_experience_for_external_redirect(self):
        password = "Signup-redirect-passphrase!42"
        response = self.client.post(reverse("signup"), {
            "username": "another-member", "password1": password, "password2": password,
            "next": "https://example.com/",
        })
        self.assertRedirects(response, reverse("experience:entry_list"))
