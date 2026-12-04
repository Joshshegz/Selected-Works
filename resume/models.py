from django.conf import settings
from django.db import models


class JobPosting(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="job_postings"
    )
    title = models.CharField(max_length=200, blank=True)
    employer = models.CharField(max_length=200, blank=True)
    description = models.TextField("Job description")

    def __str__(self):
        return self.title or "Untitled job posting"


class ResumeDraft(models.Model):
    posting = models.ForeignKey(JobPosting, on_delete=models.CASCADE, related_name="drafts")
    content = models.JSONField()
    saved = models.BooleanField(default=False)
    is_copy = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-pk"]
