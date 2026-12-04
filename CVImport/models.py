from django.conf import settings
from django.db import models


class CVImport(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    file = models.FileField(upload_to="cvs/")
    filename = models.CharField(max_length=255)


class ImportBlock(models.Model):
    class Kind(models.TextChoices):
        EXPERIENCE = "experience", "Experience"
        PROJECT = "project", "Project"
        EDUCATION = "education", "Education"
        SKILLS = "skills", "Skills"
        CERTIFICATION = "certification", "Certification"
        PROFILE = "profile", "Name and contact"
        LANGUAGES = "languages", "Languages"

    cv_import = models.ForeignKey(CVImport, on_delete=models.CASCADE, related_name="blocks")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    source_text = models.TextField()
    parsed_data = models.JSONField(default=dict, blank=True)
    reviewed_text = models.TextField(blank=True)
    approved = models.BooleanField(default=False)
    discarded = models.BooleanField(default=False)
    entry = models.OneToOneField(
        "experience.Entry", on_delete=models.SET_NULL, null=True, blank=True
    )

    class Meta:
        ordering = ["pk"]
