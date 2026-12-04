from django.conf import settings
from django.db import models


class Entry(models.Model):
    class Kind(models.TextChoices):
        PROJECT = "project", "Project"
        EMPLOYMENT = "employment", "Employment"
        CONTRACT = "contract", "Contract"
        VOLUNTEER = "volunteer", "Volunteer"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="experience_entries"
    )
    kind = models.CharField(max_length=16, choices=Kind.choices)
    title = models.CharField(max_length=200, help_text="Project or position name.")
    role = models.CharField(max_length=200)
    organization = models.CharField("Organization or client", max_length=200, blank=True)
    client_details_private = models.BooleanField(
        default=False, help_text="Mark this entry's client details as private."
    )
    start_date = models.DateField(null=True)
    end_date = models.DateField(blank=True, null=True, help_text="Leave blank if ongoing.")
    source_dates = models.CharField(max_length=200, blank=True)
    responsibilities = models.TextField(blank=True)

    class Meta:
        ordering = ["-start_date", "-pk"]

    def __str__(self):
        return self.title

    @property
    def display_dates(self):
        if self.source_dates and (not self.start_date or not self.end_date):
            return self.source_dates
        if not self.start_date:
            return ""
        end = self.end_date.strftime("%b %Y") if self.end_date else "Present"
        return f"{self.start_date:%b %Y} to {end}"


class Achievement(models.Model):
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name="achievements")
    contribution = models.TextField("What you personally did", blank=True)
    team_outcome = models.TextField(
        "Team outcome", blank=True, help_text="Describe what the wider team achieved, if relevant."
    )

    class Meta:
        ordering = ["pk"]


class ProfileItem(models.Model):
    class Kind(models.TextChoices):
        SKILL = "skill", "Skills"
        LANGUAGE = "language", "Languages"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    kind = models.CharField(max_length=8, choices=Kind.choices)
    label = models.CharField(max_length=80)
    normalized = models.CharField(max_length=240, editable=False)

    class Meta:
        ordering = ["normalized"]
        constraints = [
            models.UniqueConstraint(fields=["owner", "kind", "normalized"], name="unique_profile_item"),
        ]


class Credential(models.Model):
    class Kind(models.TextChoices):
        EDUCATION = "education", "Education"
        CERTIFICATION = "certification", "Certifications"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    kind = models.CharField(max_length=16, choices=Kind.choices)
    text = models.TextField(max_length=1000, blank=True)
    title = models.CharField(max_length=200, blank=True)
    institution = models.CharField(max_length=200, blank=True)
    year = models.PositiveSmallIntegerField(null=True, blank=True)
    ongoing = models.BooleanField(default=False)
    link = models.URLField(blank=True)
