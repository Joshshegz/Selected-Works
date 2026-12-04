from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Credential, Entry, ProfileItem


class ExperienceWorkflowTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.owner = users.create_user(username="owner", password="owner-password")
        self.other = users.create_user(username="other")

    def test_subsection_add_links_save_owner_scoped_credentials(self):
        self.client.force_login(self.owner)
        overview = reverse("experience:entry_list") + "?category=education"
        for kind, text in [("education", "BSc Computing"), ("certification", "Project certificate")]:
            add = reverse("experience:credential_add", args=[kind])
            self.assertContains(self.client.get(overview), f'href="{add}"')
            self.assertContains(self.client.post(add, {"title": text}), "This field is required.")
            self.assertFalse(Credential.objects.filter(kind=kind).exists())
            data = {"title": text, "institution": "Example Institution", "year": 2024,
                    "link": "https://example.com/credential"}
            self.assertRedirects(self.client.post(add, data), overview)
            item = Credential.objects.get(kind=kind, owner=self.owner)
            self.assertContains(self.client.get(overview), text)
            self.assertContains(self.client.get(overview), "Example Institution")
            self.assertContains(self.client.get(overview), 'href="https://example.com/credential"')
            edit = reverse("experience:credential_edit", args=[kind, item.pk])
            self.assertContains(self.client.get(edit), text)
            self.assertRedirects(self.client.post(edit, {**data, "title": f"{text} updated"}), overview)
            self.client.force_login(self.other)
            self.assertEqual(self.client.get(edit).status_code, 404)
            self.assertNotContains(self.client.get(overview), text)
            self.client.force_login(self.owner)

    def test_remove_from_overview_requires_owner_and_post(self):
        item = Credential.objects.create(owner=self.owner, kind="education", text="BSc Computing")
        url = reverse("experience:remove_item", args=["credential", item.pk])
        overview = reverse("experience:entry_list")
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(overview), f'href="{url}"')
        self.assertContains(self.client.get(url), item.text)
        self.assertTrue(Credential.objects.filter(pk=item.pk).exists())
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(url).status_code, 404)
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(url), overview)
        self.assertFalse(Credential.objects.filter(pk=item.pk).exists())

    def test_edit_entry_includes_prefilled_achievement_blocks(self):
        entry = Entry.objects.create(owner=self.owner, kind="project", title="Portal", role="Developer",
                                     start_date="2024-01-01", responsibilities="Maintained the portal")
        achievement = entry.achievements.create(contribution="Built the API", team_outcome="Launched the portal")
        self.client.force_login(self.owner)
        edit = reverse("experience:entry_edit", args=[entry.pk])
        page = self.client.get(edit)
        for text in ("Maintained the portal", "Built the API", "Launched the portal"):
            self.assertContains(page, text)
        response = self.client.post(edit, {
            "kind": "project", "title": "Portal", "role": "Developer", "start_date": "2024-01-01",
            "achievements-TOTAL_FORMS": 1, "achievements-INITIAL_FORMS": 1,
            "achievements-0-id": achievement.pk,
            "achievements-0-contribution": "Built the reporting API",
            "achievements-0-team_outcome": "Launched the portal",
        })
        self.assertRedirects(response, reverse("experience:entry_detail", args=[entry.pk]))
        achievement.refresh_from_db()
        self.assertEqual(achievement.contribution, "Built the reporting API")
        self.assertEqual(entry.achievements.count(), 1)

    def test_edit_entry_can_save_new_achievement_and_remove_old_one(self):
        entry = Entry.objects.create(
            owner=self.owner, kind="employment", title="Support", role="Support assistant",
            start_date="2024-01-01", end_date="2024-12-31",
        )
        existing = entry.achievements.create(contribution="Answered customer questions")
        self.client.force_login(self.owner)
        edit = reverse("experience:entry_edit", args=[entry.pk])
        self.assertContains(self.client.get(edit), "Save changes")

        response = self.client.post(edit, {
            "kind": "employment", "title": "Support", "role": "Support assistant",
            "start_date": "2024-01-01", "end_date": "2024-12-31", "ongoing": "on",
            "achievements-TOTAL_FORMS": 2, "achievements-INITIAL_FORMS": 1,
            "achievements-0-id": existing.pk, "achievements-0-contribution": existing.contribution,
            "achievements-0-DELETE": "on", "achievements-1-contribution": "Documented common issues",
            "achievements-1-team_outcome": "Improved team handoffs",
        })

        self.assertRedirects(response, reverse("experience:entry_detail", args=[entry.pk]))
        entry.refresh_from_db()
        self.assertIsNone(entry.end_date)
        self.assertFalse(entry.achievements.filter(pk=existing.pk).exists())
        achievement = entry.achievements.get()
        self.assertEqual(achievement.contribution, "Documented common issues")
        self.assertEqual(achievement.team_outcome, "Improved team handoffs")

    def test_new_entry_saves_achievement_from_the_same_form(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse("experience:entry_add"), {
            "kind": "volunteer", "title": "Workshop helper", "role": "Volunteer",
            "start_date": "2024-01-01", "ongoing": "on",
            "achievements-TOTAL_FORMS": 1, "achievements-INITIAL_FORMS": 0,
            "achievements-0-contribution": "Prepared registration materials",
        })
        entry = Entry.objects.get(owner=self.owner)
        self.assertRedirects(response, reverse("experience:entry_detail", args=[entry.pk]))
        self.assertEqual(entry.achievements.get().contribution, "Prepared registration materials")

    def test_user_can_add_checklist_and_custom_items(self):
        self.client.force_login(self.owner)
        url = reverse("experience:profile_items")
        add_entry = reverse("experience:entry_add")
        self.assertContains(self.client.get(add_entry), f'href="{url}"')
        self.assertContains(self.client.get(url), "Yoruba")
        language = {"kind": "language", "label": "Yoruba", "action": "add"}
        self.assertRedirects(self.client.post(url, language), f"{url}#language")
        skill = {"kind": "skill", "label": "Newsletter strategy", "action": "add"}
        self.assertRedirects(self.client.post(url, skill), f"{url}#skill")
        self.client.post(url, {**skill, "label": " newsletter   STRATEGY "})
        self.assertEqual(ProfileItem.objects.filter(owner=self.owner).count(), 2)

        overview = reverse("experience:entry_list")
        page = self.client.get(overview, {"category": "skills"})
        self.assertContains(page, "Yoruba")
        self.assertContains(page, "Newsletter strategy")
        self.assertContains(self.client.get(url), 'value="remove" aria-pressed="true"')

        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(overview), "Newsletter strategy")
        self.client.post(url, {**language, "action": "remove"})
        self.assertTrue(ProfileItem.objects.filter(owner=self.owner, label="Yoruba").exists())

        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(url, {**language, "action": "remove"}), f"{url}#language")
        self.assertNotContains(self.client.get(overview), "Yoruba")

        response = self.client.post(url, language, HTTP_ACCEPT="application/json")
        self.assertEqual(response.json(), {"selected": True})
        self.assertContains(self.client.get(overview), "Yoruba")
        response = self.client.post(url, {**language, "action": "remove"}, HTTP_ACCEPT="application/json")
        self.assertEqual(response.json(), {"selected": False})
        self.assertNotContains(self.client.get(overview), "Yoruba")

    def test_owner_can_create_project_and_revisit_and_edit_both_achievements(self):
        home = reverse("experience:entry_list")
        login = reverse("login")
        self.assertRedirects(self.client.get(home), f"{login}?next={home}")
        self.assertRedirects(
            self.client.post(login, {"username": "owner", "password": "owner-password"}),
            home,
        )
        add_entry = reverse("experience:entry_add")
        self.assertContains(self.client.get(home), f'href="{add_entry}"')
        project = {
            "kind": "project",
            "title": "Client portal",
            "role": "Backend developer",
            "organization": "Example Client",
            "start_date": "2025-03-01",
            "client_details_private": "on",
        }
        response = self.client.post(add_entry, project)
        entry = Entry.objects.get(owner=self.owner, title="Client portal")
        self.assertTrue(entry.client_details_private)
        detail = reverse("experience:entry_detail", args=[entry.pk])
        self.assertRedirects(response, detail)
        edit_entry = reverse("experience:entry_edit", args=[entry.pk])
        self.assertContains(self.client.get(detail), f'href="{edit_entry}"')
        project["role"] = "API developer"
        self.assertRedirects(self.client.post(edit_entry, project), detail)
        add_achievement = reverse("experience:achievement_add", args=[entry.pk])
        self.assertContains(self.client.get(detail), f'href="{add_achievement}"')

        for contribution in ("Built the API integration", "Wrote integration tests"):
            self.assertRedirects(self.client.post(add_achievement, {
                "contribution": contribution,
                "team_outcome": "Launched the portal",
            }), detail)

        self.assertContains(self.client.get(home), f'href="{detail}"')
        page = self.client.get(detail)
        self.assertContains(page, "API developer")
        self.assertEqual(entry.achievements.count(), 2)
        for achievement in entry.achievements.all():
            edit = reverse("experience:achievement_edit", args=[entry.pk, achievement.pk])
            self.assertContains(page, f'href="{edit}"')
            self.assertContains(self.client.get(edit), achievement.contribution)
            revised = f"{achievement.contribution} for the portal"
            self.assertRedirects(self.client.post(edit, {
                "contribution": revised,
                "team_outcome": achievement.team_outcome,
            }), detail)
            achievement.refresh_from_db()
            self.assertEqual(achievement.contribution, revised)

    def test_another_account_cannot_read_or_change_project_or_its_achievement(self):
        entry = Entry.objects.create(
            owner=self.owner, kind=Entry.Kind.PROJECT, title="Private portal",
            role="Developer", start_date="2025-03-01",
        )
        achievement = entry.achievements.create(contribution="Built the integration")
        other_entry = Entry.objects.create(
            owner=self.other, kind=Entry.Kind.PROJECT, title="Another portal",
            role="Developer", start_date="2025-03-01",
        )
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse("experience:entry_list")), entry.title)
        for name, args in [
            ("entry_detail", [entry.pk]),
            ("entry_edit", [entry.pk]),
            ("achievement_add", [entry.pk]),
            ("achievement_edit", [entry.pk, achievement.pk]),
            ("achievement_edit", [other_entry.pk, achievement.pk]),
        ]:
            url = reverse(f"experience:{name}", args=args)
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(self.client.post(url, {
                    "kind": "project", "title": "Changed", "role": "Engineer",
                    "start_date": "2025-03-01", "contribution": "Changed",
                }).status_code, 404)
        entry.refresh_from_db()
        achievement.refresh_from_db()
        self.assertEqual(entry.title, "Private portal")
        self.assertEqual(achievement.contribution, "Built the integration")
        self.assertEqual(entry.achievements.count(), 1)
