from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from .exports import document_lines, export_docx, export_pdf
from .forms import DraftEditForm, JobPostingForm
from .groq import GroqError
from .models import JobPosting, ResumeDraft
from .tailoring import build_draft, private_client_pattern, public_qualifications


@login_required
def posting_list(request):
    return posting_editor(request)


def posting_editor(request, posting=None, *, use_saved_description=False, default_action="generate"):
    postings = JobPosting.objects.filter(owner=request.user).order_by("-pk")
    ai_consent = request.POST.get("ai_consent") == "1"
    data = request.POST if request.method == "POST" else None
    if use_saved_description:
        data = {"title": posting.title, "employer": posting.employer, "description": posting.description}
    form = JobPostingForm(data, instance=posting)
    if request.method == "POST" and form.is_valid():
        if posting and form.has_changed() and posting.drafts.exists():
            posting = JobPosting(owner=request.user, **form.cleaned_data)
        else:
            posting = form.save(commit=False)
            posting.owner = request.user
        if request.POST.get("action", default_action) == "save":
            posting.save()
            return redirect("resume:posting_detail", posting_id=posting.pk)
        if not ai_consent:
            form.add_error(None, "Confirm AI processing to generate a draft.")
        else:
            try:
                content = build_draft(posting)
            except GroqError as error:
                form.add_error(None, str(error))
            else:
                with transaction.atomic():
                    posting.save()
                    draft = posting.drafts.create(content=content)
                return redirect("resume:draft", draft_id=draft.pk)
    return render(request, "resume/workspace.html", {
        "postings": postings, "job_form": form, "active_posting": posting if posting and posting.pk else None,
        "review_draft": posting.drafts.order_by("-pk").first() if posting and posting.pk else None,
        "groq_available": bool(settings.GROQ_API_KEY), "ai_consent": ai_consent,
    })


@login_required
def posting_add(request):
    return posting_editor(request, default_action="save")


@login_required
def posting_detail(request, posting_id):
    posting = get_object_or_404(JobPosting, pk=posting_id, owner=request.user)
    return posting_editor(request, posting)


@login_required
@require_POST
def generate_existing(request, posting_id):
    posting = get_object_or_404(JobPosting, pk=posting_id, owner=request.user)
    return posting_editor(request, posting, use_saved_description=True)


@login_required
def draft_detail(request, draft_id):
    draft = get_object_or_404(
        ResumeDraft.objects.select_related("posting"), pk=draft_id, posting__owner=request.user,
    )
    data = request.POST if request.method == "POST" else None
    available = public_qualifications(request.user, private_client_pattern(request.user))
    form = DraftEditForm(data, draft=draft.content, available_qualifications=available.values())
    if request.method == "POST" and draft.content["groups"] and form.is_valid():
        version = draft.posting.drafts.create(content=form.snapshot(draft.content), saved=True)
        messages.success(request, "Saved to Saved Versions.")
        return redirect("resume:draft", draft_id=version.pk)
    match_groups = {}
    for match in draft.content.get("matches", []):
        match_groups.setdefault(match.get("topic") or "Requirements", []).append(match)
    return render(request, "resume/workspace.html", {
        "draft": draft,
        "job_form": JobPostingForm(instance=draft.posting),
        "active_posting": draft.posting,
        "groups": form.review_groups(draft.content),
        "match_groups": match_groups,
        "document_form": form,
        "groq_available": bool(settings.GROQ_API_KEY),
    })


@login_required
def saved_versions(request):
    versions = ResumeDraft.objects.filter(saved=True, posting__owner=request.user).select_related("posting")
    draft = versions.first()
    return render(request, "resume/saved_versions.html", {
        "versions": versions, "draft": draft, "lines": document_lines(draft.content) if draft else (),
    })


@login_required
def export_preview(request, draft_id):
    draft = get_object_or_404(ResumeDraft, pk=draft_id, posting__owner=request.user, saved=True)
    file_type = request.GET.get("format")
    if file_type in ("docx", "pdf"):
        return redirect("resume:download", draft_id=draft.pk, file_type=file_type)
    versions = ResumeDraft.objects.filter(saved=True, posting__owner=request.user).select_related("posting")
    return render(request, "resume/saved_versions.html", {
        "versions": versions, "draft": draft, "lines": document_lines(draft.content),
    })


@login_required
@require_POST
def duplicate_version(request, draft_id):
    draft = get_object_or_404(ResumeDraft, pk=draft_id, posting__owner=request.user, saved=True)
    duplicate = draft.posting.drafts.create(content=draft.content, saved=True, is_copy=True)
    return redirect("resume:export_preview", draft_id=duplicate.pk)


@login_required
def download(request, draft_id, file_type):
    draft = get_object_or_404(
        ResumeDraft.objects.select_related("posting"), pk=draft_id, posting__owner=request.user, saved=True,
    )
    if file_type == "docx":
        response = HttpResponse(
            export_docx(draft.content),
            content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    elif file_type == "pdf":
        response = HttpResponse(export_pdf(draft.content), content_type="application/pdf")
    else:
        raise Http404
    role = slugify(draft.posting.title)[:72].rstrip("-")
    filename = f"{role}-resume-{draft.pk}" if role else f"resume-{draft.pk}"
    response["Content-Disposition"] = f'attachment; filename="{filename}.{file_type}"'
    return response
