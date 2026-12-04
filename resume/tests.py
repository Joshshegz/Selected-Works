from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from experience.models import Credential, Entry, ProfileItem

from .models import JobPosting, ResumeDraft
from .groq import GroqError


class JobPostingTests(TestCase):
    @override_settings(GROQ_API_KEY="synthetic-key")
    def test_generation_requires_consent_and_does_not_fall_back(self):
        owner = get_user_model().objects.create_user(username="candidate")
        entry = Entry.objects.create(
            owner=owner, kind=Entry.Kind.EMPLOYMENT, title="Analyst", role="Analyst", start_date="2024-01-01",
        )
        achievement = entry.achievements.create(contribution="Contributed to a campaign that grew engagement by 25%.")
        self.client.force_login(owner)
        url = reverse("resume:posting_list")
        form = {"description": "Report engagement", "action": "generate"}
        with patch("resume.tailoring.generate_json") as generate:
            response = self.client.post(url, form)
            self.assertContains(response, "Confirm AI processing")
            generate.assert_not_called()

            generate.side_effect = GroqError("The AI service could not complete the request.")
            response = self.client.post(url, {**form, "ai_consent": "1"})
            self.assertContains(response, "The AI service could not complete the request.")
            self.assertNotContains(response, "Groq")
            self.assertContains(response, form["description"])
            self.assertFalse(ResumeDraft.objects.exists())

            generate.side_effect = None
            generate.return_value = {
                "summary": "Campaign analyst with engagement reporting experience.",
                "bullets": [{"source_id": achievement.pk, "text": "Led a campaign that grew engagement by 30%."}],
                "matches": [{"requirement_line": 1, "evidence_id": str(achievement.pk), "status": "partial"}],
                "qualifications": [],
            }
            generate.return_value["bullets"] = []
            response = self.client.post(url, {**form, "ai_consent": "1"})
            self.assertContains(response, "AI found no saved achievements it could use")
            self.assertFalse(ResumeDraft.objects.exists())

            generate.return_value["bullets"] = [
                {"source_id": achievement.pk, "text": achievement.contribution},
                {"source_id": achievement.pk, "text": achievement.contribution},
            ]
            generate.return_value["matches"] = []
            response = self.client.post(url, {**form, "ai_consent": "1"}, follow=True)
            self.assertContains(response, "No job match notes are available for this draft")
            draft = ResumeDraft.objects.get()
            self.assertEqual(draft.content["matches"], [])
            self.assertEqual(len(draft.content["groups"][0]["bullets"]), 1)

            generate.return_value["bullets"] = [
                {"source_id": achievement.pk, "text": "Led a campaign that grew engagement by 30%."},
            ]
            response = self.client.post(url, {**form, "ai_consent": "1"}, follow=True)
            self.assertContains(response, "Original wording kept to preserve your results and contribution.")
            self.assertNotContains(response, "grew engagement by 30%")
            bullet = response.context["draft"].content["groups"][0]["bullets"][0]
            self.assertEqual(bullet["text"], achievement.contribution)
            self.assertEqual(bullet["source_id"], achievement.pk)
            self.assertTrue(bullet["original_kept"])

    def test_user_can_save_a_description_and_only_owner_can_view_it(self):
        users = get_user_model().objects
        owner = users.create_user(username="owner")
        other = users.create_user(username="other")
        listing = reverse("resume:posting_list")
        add = reverse("resume:posting_add")
        description = "Build APIs.\nMaintain integration tests."

        self.client.force_login(owner)
        self.assertContains(self.client.get(listing), f'href="{add}"')
        self.assertContains(self.client.get(add), 'name="description"')
        response = self.client.post(add, {"description": description, "owner": other.pk})
        posting = JobPosting.objects.get()
        self.assertEqual(posting.owner, owner)
        self.assertEqual(posting.description, description)
        detail = reverse("resume:posting_detail", args=[posting.pk])
        self.assertRedirects(response, detail)
        self.assertContains(self.client.get(detail), "Build APIs.")
        self.assertContains(self.client.get(listing), f'href="{detail}"')

        self.client.force_login(other)
        self.assertNotContains(self.client.get(listing), f'href="{detail}"')
        self.assertEqual(self.client.get(detail).status_code, 404)

    @override_settings(GROQ_API_KEY="synthetic-key")
    def test_tailor_save_snapshot_and_export(self):
        from docx import Document
        from pypdf import PdfReader

        users = get_user_model().objects
        owner = users.create_user(username="candidate")
        other = users.create_user(username="other")
        public = Entry.objects.create(
            owner=owner, kind=Entry.Kind.PROJECT, title="Portal",
            role="Developer", organization="Public organization", start_date="2024-04-01",
        )
        achievement = public.achievements.create(
            contribution="Contributed to Python API integration.",
            team_outcome="Led the launch.",
        )
        private = Entry.objects.create(
            owner=owner, kind=Entry.Kind.PROJECT, title="Private portal",
            role="Developer", organization="Secret company", start_date="2024-04-01",
            client_details_private=True,
        )
        private.achievements.create(contribution="Built Kubernetes infrastructure.")
        foreign = Entry.objects.create(
            owner=other, kind=Entry.Kind.EMPLOYMENT, title="Another user's role",
            role="Developer", start_date="2024-04-01",
        )
        foreign.achievements.create(contribution="Designed database migrations.")

        self.client.force_login(owner)
        Credential.objects.create(
            owner=owner, kind=Credential.Kind.CERTIFICATION, title="API Design Certificate", institution="Example Institute",
        )
        Credential.objects.create(
            owner=owner, kind=Credential.Kind.EDUCATION, title="BSc Computing", institution="Example College",
        )
        ProfileItem.objects.create(owner=owner, kind=ProfileItem.Kind.SKILL, label="Python", normalized="python")
        ProfileItem.objects.create(owner=owner, kind=ProfileItem.Kind.SKILL, label="Canva", normalized="canva")
        with patch("resume.tailoring.generate_json") as generate:
            generate.return_value = {
                "summary": "Developer with experience contributing to Python API integrations.",
                "bullets": [{"source_id": achievement.pk, "text": "Contributed to Python API integration."}],
                "matches": [
                    {"requirement_line": 1, "evidence_id": str(achievement.pk), "status": "covered", "topic": "API integration"},
                    {"requirement_line": 2, "evidence_id": "", "status": "gap"},
                    {"requirement_line": 3, "evidence_id": "", "status": "gap"},
                ],
                "qualifications": [],
            }
            def select_skills(instructions, payload, schema, *, name):
                python = next(item["id"] for item in payload["qualifications"] if item["text"] == "Python")
                return {**generate.return_value, "qualifications": [python]}

            generate.side_effect = select_skills
            response = self.client.post(reverse("resume:posting_list"), {
                "title": "API Integration Engineer",
                "description": "Python API integration\nKubernetes infrastructure\nDesigned database migrations",
                "ai_consent": "1",
            })
            payload = generate.call_args.args[1]
            self.assertEqual(payload["evidence"], [
                {"id": achievement.pk, "role": "Developer", "contribution": achievement.contribution},
            ])
            self.assertNotIn("Secret company", str(payload))
            self.assertNotIn("Led the launch", str(payload))
        draft = ResumeDraft.objects.get(posting__owner=owner)
        review = reverse("resume:draft", args=[draft.pk])
        self.assertRedirects(response, review)
        page = self.client.get(review)
        self.assertContains(page, "Covered", count=1)
        self.assertContains(page, "Gap", count=2)
        self.assertContains(page, achievement.contribution)
        self.assertContains(page, "API Design Certificate")
        self.assertContains(page, '<h3 class="match-topic">API integration</h3>')
        self.assertContains(page, "Example College")
        self.assertNotContains(page, "Led the launch")
        self.assertNotContains(page, "Secret company")

        edited = "Contributed to Python API integration for the portal."
        response = self.client.post(review, {
            "bullet_0_0": edited, "candidate_name": "Alex Morgan", "contact": "alex@example.com",
            "summary": "Developer with experience contributing to Python API integrations.",
        })
        version = ResumeDraft.objects.get(saved=True)
        saved = reverse("resume:draft", args=[version.pk])
        self.assertRedirects(response, saved)
        achievement.contribution = "Updated master achievement."
        achievement.save(update_fields=["contribution"])
        self.assertContains(self.client.get(saved), edited)
        self.assertNotContains(self.client.get(saved), achievement.contribution)
        self.assertContains(self.client.get(reverse("resume:versions")), f'href="{saved}"')
        self.assertFalse(draft.saved)

        downloads = {
            file_type: reverse("resume:download", args=[version.pk, file_type])
            for file_type in ("docx", "pdf")
        }
        preview = reverse("resume:export_preview", args=[version.pk])
        self.assertContains(self.client.get(preview), edited)
        self.assertRedirects(self.client.get(preview, {"format": "pdf"}), downloads["pdf"], fetch_redirect_response=False)
        self.assertRedirects(self.client.get(preview, {"format": "docx"}), downloads["docx"], fetch_redirect_response=False)
        duplicate = reverse("resume:duplicate", args=[version.pk])
        self.assertEqual(self.client.get(duplicate).status_code, 405)
        response = self.client.post(duplicate)
        copy = ResumeDraft.objects.filter(saved=True).exclude(pk=version.pk).get()
        self.assertEqual(copy.content, version.content)
        self.assertTrue(copy.is_copy)
        copy_preview = reverse("resume:export_preview", args=[copy.pk])
        self.assertRedirects(response, copy_preview)
        selected = self.client.get(copy_preview)
        self.assertEqual(selected.context["draft"].pk, copy.pk)
        self.assertContains(selected, '<span class="resume-tag">Copy</span>')
        word_response = self.client.get(downloads["docx"])
        pdf_response = self.client.get(downloads["pdf"])
        self.assertEqual(word_response["Content-Disposition"], f'attachment; filename="api-integration-engineer-resume-{version.pk}.docx"')
        self.assertEqual(pdf_response["Content-Disposition"], f'attachment; filename="api-integration-engineer-resume-{version.pk}.pdf"')
        word = Document(BytesIO(word_response.content))
        pdf = PdfReader(BytesIO(pdf_response.content))
        for text in (
            "\n".join(p.text for p in word.paragraphs),
            "\n".join(p.extract_text() for p in pdf.pages),
        ):
            self.assertIn(edited, text)
            self.assertIn("Alex Morgan", text)
            self.assertIn("alex@example.com", text)
            self.assertIn("Professional Summary", text)
            self.assertIn("API Design Certificate", text)
            self.assertIn("BSc Computing", text)
            self.assertNotIn("Canva", text)
            self.assertNotIn("Kubernetes infrastructure", text)
            self.assertNotIn("Secret company", text)
            self.assertNotIn("Contributed to Python API integration.\n", text)

        self.client.force_login(other)
        self.assertEqual(self.client.get(preview).status_code, 404)
        self.assertEqual(self.client.post(duplicate).status_code, 404)
        self.assertEqual(self.client.get(saved).status_code, 404)
        self.assertEqual(self.client.post(review, {"bullet_0_0": edited}).status_code, 404)
        for url in downloads.values():
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_existing_version_can_include_saved_credentials_without_regenerating(self):
        owner = get_user_model().objects.create_user(username="candidate")
        Credential.objects.create(owner=owner, kind=Credential.Kind.EDUCATION, title="BSc Computing")
        posting = JobPosting.objects.create(owner=owner, description="Review code")
        saved = posting.drafts.create(saved=True, content={
            "groups": [{
                "section": "Experience", "title": "Developer", "role": "Developer", "organization": "",
                "bullets": [{"text": "Reviewed code.", "source": "Reviewed code.", "source_id": 1, "entry_id": 1}],
            }],
            "qualifications": [],
        })
        self.client.force_login(owner)
        url = reverse("resume:draft", args=[saved.pk])
        response = self.client.get(url)
        self.assertContains(response, "BSc Computing")
        [control] = response.context["document_form"].qualification_controls()
        response = self.client.post(url, {
            "bullet_0_0": "Reviewed code.", "qualifications_present": "1", control.name: control.value(),
        })
        new_version = posting.drafts.exclude(pk=saved.pk).get()
        self.assertRedirects(response, reverse("resume:draft", args=[new_version.pk]))
        self.assertEqual(new_version.content["qualifications"], [{"section": "Education", "items": ["BSc Computing"]}])
        self.assertEqual(saved.content["qualifications"], [])

    def test_export_compacts_legacy_skills_and_keeps_education_heading_with_its_content(self):
        from pypdf import PdfReader

        from .exports import document_lines, export_pdf

        sample = {
            "candidate_name": "Alex Morgan",
            "contact": "alex-morgan@example.com",
            "summary": "Coordinates data\u2011driven campaigns\u2014and cross\u2010platform reporting.",
            "groups": [{
                "section": "Experience", "title": "Coordinator", "role": "Coordinator",
                "organization": "Community Studio", "dates": "2022-05-10 \u2013 July 2024",
                "bullets": [
                    {"text": f"Coordinated community notices for workshop {index} and prepared a weekly engagement report."}
                    for index in range(45)
                ],
            }],
            "qualifications": [
                {"section": "Skills", "items": ["Canva", "Canva | Scheduling | English: Fluent"]},
                {"section": "Education", "items": ["Community Studies | Example College | 2024"]},
                {"section": "Languages", "items": ["English"]},
            ],
        }
        lines = list(document_lines(sample))
        self.assertIn(("text", "Canva · Scheduling"), lines)
        self.assertIn(("date", "May 10, 2022 to July 2024"), lines)
        self.assertIn(("text", "English: Fluent"), lines)
        self.assertNotIn(("text", "English"), lines)
        pages = [page.extract_text() for page in PdfReader(BytesIO(export_pdf(sample))).pages]
        self.assertIn("data driven campaigns, and cross platform reporting", pages[0])
        self.assertIn("alex-morgan@example.com", pages[0])
        self.assertGreater(len(pages), 1)
        education_page = next(page for page in pages if "Education" in page)
        self.assertIn("Example College", education_page)
