from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render

from experience.forms import EntryForm
from resume.groq import GroqError
from resume.tailoring import private_client_pattern

from .forms import CVUploadForm, ImportedEntryForm, ProfileBlockForm, TextBlockForm
from .models import CVImport, ImportBlock
from .services import ai_blocks, entry_initial, split_achievement_suggestions


WORK_KINDS = (ImportBlock.Kind.EXPERIENCE, ImportBlock.Kind.PROJECT)


def text_block_form(block, data, *, text, prefix=None):
    if block.kind == ImportBlock.Kind.PROFILE:
        return ProfileBlockForm(data, prefix=prefix, text=text)
    return TextBlockForm(data, prefix=prefix, initial={"text": text})


def pending_block(block):
    return ImportBlock.objects.filter(pk=block.pk, approved=False, discarded=False)


def save_reviewed_block(block, form, owner):
    if not pending_block(block).update(approved=True):
        return
    if block.kind in WORK_KINDS:
        entry = form.save(commit=False)
        entry.owner = owner
        entry.save()
        block.entry = entry
        block.save(update_fields=["entry"])
        if isinstance(form, ImportedEntryForm):
            form.save_achievements(entry)
    else:
        block.reviewed_text = form.cleaned_data["text"]
        block.save(update_fields=["reviewed_text"])


@login_required
def import_list(request):
    imports = CVImport.objects.filter(owner=request.user).annotate(
        entry_count=Count("blocks"),
        pending_count=Count("blocks", filter=Q(blocks__approved=False, blocks__discarded=False)),
    ).order_by("-pk")
    return render(request, "cv_import/list.html", {
        "imports": imports, "upload_max_mb": settings.CV_UPLOAD_MAX_MB,
    })


@login_required
def upload(request):
    if not settings.CV_UPLOAD_STORAGE_READY:
        return render(
            request, "cv_import/upload.html",
            {"storage_unavailable": True},
            status=503 if request.method == "POST" else 200,
        )
    form = CVUploadForm(
        request.POST if request.method == "POST" else None,
        request.FILES if request.method == "POST" else None,
    )
    if request.method == "POST" and form.is_valid():
        text = form.extracted_text
        private = private_client_pattern(request.user)
        if private:
            text = private.sub("[redacted]", text)
        try:
            blocks = ai_blocks(text)
        except GroqError as error:
            form.add_error("file", str(error))
            return render(request, "cv_import/upload.html", {"form": form})
        file = form.cleaned_data["file"]
        cv_import = CVImport(owner=request.user, filename=file.name, file=file)
        try:
            with transaction.atomic():
                cv_import.save()
                cv_import.blocks.bulk_create([
                    ImportBlock(cv_import=cv_import, kind=kind, source_text=text, parsed_data=parsed)
                    for kind, text, parsed in blocks
                ])
        except Exception:
            if cv_import.file._committed:
                cv_import.file.delete(save=False)
            raise
        return redirect("cv_import:review", import_id=cv_import.pk)
    return render(request, "cv_import/upload.html", {"form": form})


@login_required
def review(request, import_id):
    cv_import = get_object_or_404(CVImport, pk=import_id, owner=request.user)
    data = request.POST if request.method == "POST" else None
    blocks = list(cv_import.blocks.select_related("entry"))
    sections = {"Name and contact": [], "Experience": [], "Projects": [], "Qualifications": []}
    rows = []
    for block in blocks:
        if block.approved or block.discarded:
            continue
        prefix = f"block-{block.pk}"
        skip = data is not None and data.get(f"{prefix}-skip") == "on"
        bound_data = None if skip else data
        if block.kind in WORK_KINDS:
            initial = entry_initial(block)
            if block.parsed_data:
                suggestions = block.parsed_data["achievements"]
            else:
                initial["responsibilities"], suggestions = split_achievement_suggestions(initial["responsibilities"])
            form = ImportedEntryForm(bound_data, prefix=prefix, initial=initial, suggestions=suggestions)
            section = "Projects" if block.kind == ImportBlock.Kind.PROJECT else "Experience"
            header = block.source_text.partition("\n")[0].casefold()
            needs_dates = not initial.get("start_date") or (
                " to " in header and not initial.get("end_date")
                and not header.endswith(("present", "current", "ongoing"))
            )
        else:
            form = text_block_form(block, bound_data, prefix=prefix, text=block.source_text)
            section = "Name and contact" if block.kind == ImportBlock.Kind.PROFILE else "Qualifications"
            needs_dates = False
        row = {"block": block, "form": form, "skip": skip, "needs_dates": needs_dates}
        sections[section].append(row)
        rows.append(row)

    if data is not None:
        valid = [row["skip"] or row["form"].is_valid() for row in rows]
        if all(valid):
            with transaction.atomic():
                for row in rows:
                    if row["skip"]:
                        pending_block(row["block"]).update(discarded=True)
                    else:
                        save_reviewed_block(row["block"], row["form"], request.user)
            return redirect("cv_import:review", import_id=import_id)

    return render(request, "cv_import/review.html", {
        "cv_import": cv_import,
        "sections": sections,
        "pending_count": len(rows),
        "selected_count": sum(not row["skip"] for row in rows),
        "checks": sum(row["needs_dates"] and not row["skip"] for row in rows),
        "saved_blocks": [block for block in blocks if block.approved],
        "discarded_count": sum(block.discarded for block in blocks),
        "has_errors": data is not None,
    })


@login_required
def review_block(request, import_id, block_id):
    block = get_object_or_404(
        ImportBlock, pk=block_id, cv_import_id=import_id, cv_import__owner=request.user
    )
    if block.approved or block.discarded:
        return redirect("cv_import:review", import_id=import_id)

    data = request.POST if request.method == "POST" else None
    if block.kind in WORK_KINDS:
        if block.parsed_data:
            return redirect("cv_import:review", import_id=import_id)
        form = EntryForm(data, initial=entry_initial(block))
    else:
        form = text_block_form(block, data, text=block.source_text)

    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            save_reviewed_block(block, form, request.user)
        return redirect("cv_import:review", import_id=import_id)

    return render(request, "cv_import/block.html", {"import_block": block, "form": form})


@login_required
def edit_saved_block(request, import_id, block_id):
    block = get_object_or_404(
        ImportBlock, pk=block_id, cv_import_id=import_id, cv_import__owner=request.user,
        approved=True, kind__in=[
            ImportBlock.Kind.EDUCATION, ImportBlock.Kind.SKILLS, ImportBlock.Kind.CERTIFICATION,
            ImportBlock.Kind.PROFILE, ImportBlock.Kind.LANGUAGES,
        ],
    )
    data = request.POST if request.method == "POST" else None
    form = text_block_form(block, data, text=block.reviewed_text)
    if request.method == "POST" and form.is_valid():
        block.reviewed_text = form.cleaned_data["text"]
        block.save(update_fields=["reviewed_text"])
        return redirect("experience:entry_list")
    return render(request, "cv_import/block.html", {
        "import_block": block, "form": form, "editing": True,
    })
