from io import BytesIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from experience.models import Entry

from .models import CVImport, ImportBlock
from .services import entry_initial, split_achievement_suggestions


class CVImportTests(TestCase):
    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        self.enterContext(self.settings(MEDIA_ROOT=media.name))
        users = get_user_model().objects
        self.owner = users.create_user(username="owner")
        self.other = users.create_user(username="other")
        self.client.force_login(self.owner)

    @override_settings(CV_UPLOAD_STORAGE_READY=False)
    def test_upload_is_unavailable_without_private_storage(self):
        url = reverse("cv_import:upload")
        response = self.client.get(url)
        self.assertContains(response, "CV upload is unavailable")
        self.assertNotContains(response, 'enctype="multipart/form-data"')
        with patch("CVImport.forms.extract_text") as extract:
            upload = SimpleUploadedFile("cv.pdf", b"test file")
            response = self.client.post(url, {"file": upload, "ai_consent": "on"})
            extract.assert_not_called()
        self.assertContains(response, "CV upload is unavailable", status_code=503)
        self.assertFalse(CVImport.objects.exists())

    @override_settings(CV_UPLOAD_MAX_MB=4)
    def test_rejects_files_above_the_deployment_upload_limit(self):
        url = reverse("cv_import:upload")
        self.assertContains(self.client.get(url), 'data-max-bytes="4000000"')
        upload = SimpleUploadedFile("oversized.pdf", b"x" * 4_000_001)
        with patch("CVImport.forms.extract_text") as extract:
            response = self.client.post(url, {"file": upload, "ai_consent": "on"})
            extract.assert_not_called()
        self.assertContains(response, "Choose a PDF or DOCX up to 4 MB.")
        self.assertFalse(CVImport.objects.exists())

    def test_review_word_document_before_saving_entries(self):
        from docx import Document

        document = Document()
        for line in [
            "Alex Morgan", "alex@example.com", "Work Experience", "Backend Developer, Acme, 2022-01-10 to 2024-01-10",
            "Built APIs.", "Projects", "Portal, Acme, 2023", "Added reporting.",
            "Education", "BSc Computing", "Skills", "Python", "Certifications", "Example Cert",
        ]:
            document.add_paragraph(line)
        buffer = BytesIO()
        document.save(buffer)
        upload = SimpleUploadedFile("cv.docx", buffer.getvalue())
        with patch("CVImport.services.generate_json") as generate:
            generate.return_value = {
                "name": "Alex Morgan", "contact": ["alex@example.com"],
                "education": ["BSc Computing"], "certifications": ["Example Cert"],
                "skills": ["Python"], "languages": [],
                "work": [
                    {
                        "kind": "experience", "title": "Backend Developer", "role": "Backend Developer",
                        "organization": "Acme", "dates": "2022-01-10 to 2024-01-10",
                        "start_date": "2022-01-10", "end_date": "2024-01-10",
                        "achievements": [{"first_line": 5, "last_line": 5}],
                    },
                    {
                        "kind": "project", "title": "Portal", "role": "", "organization": "Acme",
                        "dates": "2023", "start_date": "", "end_date": "",
                        "achievements": [{"first_line": 8, "last_line": 8}],
                    },
                ],
            }
            response = self.client.post(reverse("cv_import:upload"), {"file": upload, "ai_consent": "on"})
            self.assertIn("Alex Morgan", generate.call_args.args[1])
        cv_import = CVImport.objects.get(owner=self.owner)
        review = reverse("cv_import:review", args=[cv_import.pk])
        self.assertRedirects(response, review)
        self.assertFalse(Entry.objects.exists())
        self.assertEqual(
            list(cv_import.blocks.values_list("kind", flat=True)),
            ["profile", "experience", "project", "education", "certification", "skills"],
        )

        work = cv_import.blocks.get(kind="experience")
        block_url = review
        self.assertContains(self.client.get(block_url), 'value="Acme"')
        self.assertContains(self.client.get(block_url), 'value="2022-01-10"')
        data = {
            f"block-{work.pk}-{key}": value for key, value in {
                "kind": "employment", "title": "Backend Engineer", "role": "Developer",
                "organization": "Acme", "start_date": "2022-01-10", "end_date": "2024-01-10",
                "achievement_0": "Built APIs.", "classification_0": "personal",
            }.items()
        }
        for block in cv_import.blocks.exclude(pk=work.pk):
            if block.kind == "skills":
                data[f"block-{block.pk}-text"] = "Python and Django"
            elif block.kind == "profile":
                self.assertContains(self.client.get(review), "Candidate name")
                data[f"block-{block.pk}-candidate_name"] = "Alex Taylor"
                data[f"block-{block.pk}-contact"] = "alex.taylor@example.com"
            else:
                data[f"block-{block.pk}-skip"] = "on"

        self.client.force_login(self.other)
        self.assertEqual(self.client.get(review).status_code, 404)
        self.assertEqual(self.client.post(block_url, data).status_code, 404)
        self.assertFalse(Entry.objects.exists())

        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(block_url, data), review)
        self.assertRedirects(self.client.post(block_url, data), review)
        self.assertEqual(Entry.objects.get(owner=self.owner).title, "Backend Engineer")
        self.assertEqual(cv_import.blocks.get(kind="profile").reviewed_text, "Alex Taylor\nalex.taylor@example.com")
        self.assertContains(self.client.get(reverse("experience:entry_list")), "Backend Engineer")

        skills = cv_import.blocks.get(kind="skills")
        self.assertContains(self.client.get(review), "Python and Django")

        experience = reverse("experience:entry_list")
        skills_page = self.client.get(experience, {"category": "skills"})
        self.assertContains(skills_page, "Python and Django")
        self.assertNotContains(skills_page, "Backend Engineer")
        jobs_page = self.client.get(experience, {"category": "jobs"})
        self.assertContains(jobs_page, "Backend Engineer")
        self.assertNotContains(jobs_page, "Python and Django")

        edit = reverse("cv_import:block_edit", args=[cv_import.pk, skills.pk])
        self.assertContains(skills_page, f'href="{edit}"')
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(experience), "Python and Django")
        self.assertEqual(self.client.post(edit, {"text": "Changed"}).status_code, 404)
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(edit, {"text": "Python, Django, and SQLite"}), experience)
        self.assertContains(self.client.get(experience), "Python, Django, and SQLite")

    def test_rejects_corrupt_upload(self):
        response = self.client.post(reverse("cv_import:upload"), {
            "file": SimpleUploadedFile("bad.docx", b"not a Word document"), "ai_consent": "on",
        })
        self.assertContains(response, "This Word document could not be read.")
        self.assertFalse(CVImport.objects.exists())

    def test_old_import_blocks_are_still_readable(self):
        first = entry_initial(ImportBlock(
            kind=ImportBlock.Kind.EXPERIENCE,
            source_text="EXAMPLE CONSULTANCY\nContent Strategist | 2026\n* Wrote campaign reports that included\nweekly metrics.",
        ))
        second = entry_initial(ImportBlock(
            kind=ImportBlock.Kind.EXPERIENCE,
            source_text="EXAMPLE AGENCY, CITY\nSocial Media Manager | May 2025 to July 2025\n* Published campaign updates.",
        ))
        self.assertEqual(first["organization"], "EXAMPLE CONSULTANCY")
        self.assertEqual(first["role"], "Content Strategist")
        self.assertEqual(second["organization"], "EXAMPLE AGENCY, CITY")
        self.assertEqual(second["role"], "Social Media Manager")
        self.assertNotIn("start_date", second)
        self.assertEqual(split_achievement_suggestions(first["responsibilities"]), (
            "", ["Wrote campaign reports that included weekly metrics."],
        ))

    def test_batch_review_classifies_achievements_and_omits_unwanted_entries(self):
        cv_import = CVImport.objects.create(owner=self.owner, filename="old-cv.pdf")
        work = cv_import.blocks.create(
            kind=ImportBlock.Kind.EXPERIENCE,
            source_text="Developer, Acme, 2022-01-10 to 2024-01-10\n• Built APIs.\n• Launched the portal.",
        )
        project = cv_import.blocks.create(kind=ImportBlock.Kind.PROJECT, source_text="Example project")
        education = cv_import.blocks.create(kind=ImportBlock.Kind.EDUCATION, source_text="Computing")
        review = reverse("cv_import:review", args=[cv_import.pk])
        page = self.client.get(review)
        self.assertContains(page, "3 entries to review")
        self.assertContains(page, "Achievements found: 2")
        self.assertContains(page, '<option value="personal" selected>')
        self.assertContains(page, "+ Add achievement")
        self.assertContains(page, "Check dates")
        self.assertContains(page, 'value="Acme"')
        data = {
            f"block-{work.pk}-kind": "employment",
            f"block-{work.pk}-title": "Backend Engineer",
            f"block-{work.pk}-role": "Developer",
            f"block-{work.pk}-start_date": "2022-01-10",
            f"block-{work.pk}-end_date": "2024-01-10",
            f"block-{work.pk}-achievement_0": "Built the account API.",
            f"block-{work.pk}-classification_0": "personal",
            f"block-{work.pk}-achievement_1": "Launched the portal.",
            f"block-{work.pk}-extra_count": "2",
            f"block-{work.pk}-achievement_2": "Documented the endpoints.",
            f"block-{work.pk}-classification_2": "personal",
            f"block-{work.pk}-classification_3": "personal",
            f"block-{project.pk}-skip": "on",
            f"block-{education.pk}-text": "BSc Computing",
        }

        errors = self.client.post(review, data)
        self.assertContains(errors, "Correct the highlighted fields")
        self.assertContains(errors, "Documented the endpoints.")
        self.assertFalse(Entry.objects.exists())
        self.assertFalse(cv_import.blocks.filter(approved=True).exists())
        data[f"block-{work.pk}-classification_1"] = "team"

        self.client.force_login(self.other)
        self.assertEqual(self.client.post(review, data).status_code, 404)
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.post(review, data), review)
        self.assertRedirects(self.client.post(review, data), review)
        entry = Entry.objects.get(owner=self.owner)
        self.assertEqual(entry.title, "Backend Engineer")
        self.assertEqual(
            list(entry.achievements.values_list("contribution", "team_outcome")),
            [("Built the account API.", ""), ("", "Launched the portal."), ("Documented the endpoints.", "")],
        )
        education.refresh_from_db()
        project.refresh_from_db()
        self.assertTrue(project.discarded)
        self.assertEqual(education.reviewed_text, "BSc Computing")
        self.assertContains(self.client.get(review), "2 saved")
