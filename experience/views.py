from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.forms import inlineformset_factory
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from CVImport.models import ImportBlock

from .forms import AchievementForm, CredentialForm, EntryEditForm, ProfileItemForm
from .models import Achievement, Credential, Entry, ProfileItem

EntryAchievements = inlineformset_factory(
    Entry, Achievement, form=AchievementForm, extra=0, can_delete=True,
)


PROFILE_SUGGESTIONS = {
    ProfileItem.Kind.SKILL: (
        "Writing", "Data analysis", "Excel", "Canva", "Python", "SQL", "Project management",
    ),
    ProfileItem.Kind.LANGUAGE: (
        "English", "Yoruba", "Igbo", "Hausa", "French", "Spanish", "Arabic",
    ),
}


@login_required
def entry_list(request):
    filters = {
        "all": "All", "jobs": "Jobs", "projects": "Projects",
        "education": "Education", "skills": "Skills",
    }
    category = request.GET.get("category", "all")
    if category not in filters:
        category = "all"

    entries = Entry.objects.filter(owner=request.user).annotate(
        achievement_count=Count("achievements"),
        personal_count=Count("achievements", filter=~Q(achievements__contribution="")),
        team_outcome_count=Count("achievements", filter=~Q(achievements__team_outcome="")),
    )
    kinds = ImportBlock.Kind
    imported = ImportBlock.objects.filter(
        cv_import__owner=request.user, approved=True,
        kind__in=[kinds.EDUCATION, kinds.CERTIFICATION, kinds.SKILLS, kinds.LANGUAGES],
    )
    if category == "jobs":
        entries = entries.exclude(kind=Entry.Kind.PROJECT)
    if category == "projects":
        entries = entries.filter(kind=Entry.Kind.PROJECT)
    if category in ("jobs", "projects"):
        imported = imported.none()
    if category in ("education", "skills"):
        entries = entries.none()
        imported = (
            imported.filter(kind__in=[kinds.SKILLS, kinds.LANGUAGES]) if category == "skills"
            else imported.filter(kind__in=[kinds.EDUCATION, kinds.CERTIFICATION])
        )
    profile_groups = {}
    if category in ("all", "skills"):
        profile_groups = {kind.label: [] for kind in ProfileItem.Kind}
        for item in ProfileItem.objects.filter(owner=request.user):
            profile_groups[item.get_kind_display()].append(item)
    sections = {}
    if category in ("all", "education"):
        sections = {
            kind: {"title": kind.label, "add_url": reverse("experience:credential_add", args=[kind]), "items": []}
            for kind in Credential.Kind
        }
        for item in Credential.objects.filter(owner=request.user).order_by("-pk"):
            sections[item.kind]["items"].append({
                "text": item.text, "credential": item,
                "edit_url": reverse("experience:credential_edit", args=[item.kind, item.pk]),
                "remove_url": reverse("experience:remove_item", args=["credential", item.pk]),
            })
    profile_imports = {kinds.SKILLS: [], kinds.LANGUAGES: []}
    for item in imported:
        detail = {
            "text": item.reviewed_text, "edit_url": reverse("cv_import:block_edit", args=[item.cv_import_id, item.pk]),
            "remove_url": reverse("experience:remove_item", args=["imported", item.pk]),
        }
        if item.kind in profile_imports:
            profile_imports[item.kind].append(detail)
        else:
            sections[item.kind]["items"].append(detail)
    entries = list(entries)
    work_groups = []
    if category in ("all", "jobs"):
        work_groups.append({
            "title": "Experience", "kind": "employment",
            "entries": [entry for entry in entries if entry.kind != Entry.Kind.PROJECT],
        })
    if category in ("all", "projects"):
        work_groups.append({
            "title": "Projects", "kind": "project",
            "entries": [entry for entry in entries if entry.kind == Entry.Kind.PROJECT],
        })
    profiles = [
        {"title": title, "items": items, "imports": profile_imports[title.lower()]}
        for title, items in profile_groups.items()
    ]
    return render(request, "experience/entry_list.html", {
        "entries": entries, "sections": sections.values(), "filters": filters, "category": category,
        "has_details": any(section["items"] for section in sections.values()),
        "work_groups": work_groups, "profiles": profiles,
    })


@login_required
def remove_item(request, kind, item_id):
    models = {"entry": Entry, "credential": Credential, "profile": ProfileItem}
    if kind == "imported":
        item = get_object_or_404(
            ImportBlock, pk=item_id, cv_import__owner=request.user, approved=True,
            kind__in=[ImportBlock.Kind.EDUCATION, ImportBlock.Kind.CERTIFICATION, ImportBlock.Kind.SKILLS, ImportBlock.Kind.LANGUAGES],
        )
        title = item.reviewed_text
    elif kind in models:
        item = get_object_or_404(models[kind], pk=item_id, owner=request.user)
        title = {"entry": "title", "credential": "text", "profile": "label"}[kind]
        title = getattr(item, title)
        if kind == "credential" and item.title:
            title = item.title
    else:
        raise Http404

    if request.method == "POST":
        if kind == "imported":
            item.approved = False
            item.discarded = True
            item.save(update_fields=["approved", "discarded"])
        else:
            item.delete()
        return redirect("experience:entry_list")
    return render(request, "experience/remove_item.html", {"item_title": title, "kind": kind})


@login_required
def credential_form(request, kind, credential_id=None):
    if kind not in Credential.Kind.values:
        raise Http404
    credential = None
    if credential_id is not None:
        credential = get_object_or_404(Credential, pk=credential_id, owner=request.user, kind=kind)
    form = CredentialForm(request.POST if request.method == "POST" else None, instance=credential, kind=kind)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.owner = request.user
        item.kind = kind
        item.save()
        return redirect(reverse("experience:entry_list") + "?category=education")
    label = "education entry" if kind == Credential.Kind.EDUCATION else "certification"
    title = f"{'Edit' if credential else 'Add'} {label}"
    return render(request, "experience/form.html", {
        "form": form, "title": title, "previous_details": credential.text if credential else "",
    })


@login_required
def profile_items(request):
    items = ProfileItem.objects.filter(owner=request.user)
    form = ProfileItemForm(request.POST if request.method == "POST" else None)
    wants_json = request.headers.get("Accept") == "application/json"
    if request.method == "POST" and form.is_valid():
        kind = form.cleaned_data["kind"]
        label = form.cleaned_data["label"]
        key = label.casefold()
        selected = form.cleaned_data["action"] == "add"
        if selected:
            items.get_or_create(
                owner=request.user, kind=kind, normalized=key, defaults={"label": label},
            )
        else:
            items.filter(kind=kind, normalized=key).delete()
        if wants_json:
            return JsonResponse({"selected": selected})
        return redirect(f"{reverse('experience:profile_items')}#{kind}")
    if request.method == "POST" and wants_json:
        return JsonResponse({"errors": form.errors.get_json_data()}, status=400)

    saved = {kind: {} for kind in ProfileItem.Kind}
    for item in items:
        saved[item.kind][item.normalized] = item.label
    sections = []
    for kind in ProfileItem.Kind:
        choices = {label.casefold(): label for label in PROFILE_SUGGESTIONS[kind]}
        choices.update(saved[kind])
        sections.append({
            "kind": kind,
            "choices": [(label, key in saved[kind]) for key, label in choices.items()],
        })
    return render(request, "experience/profile_items.html", {"sections": sections, "form": form})


@login_required
def entry_detail(request, entry_id):
    entry = get_object_or_404(Entry, pk=entry_id, owner=request.user)
    return render(request, "experience/entry_detail.html", {"entry": entry})


@login_required
def entry_form(request, entry_id=None):
    entry = None
    if entry_id is not None:
        entry = get_object_or_404(Entry, pk=entry_id, owner=request.user)

    initial = {"kind": request.GET.get("kind")} if entry is None else None
    form = EntryEditForm(request.POST if request.method == "POST" else None, instance=entry, initial=initial)
    data = request.POST if "achievements-TOTAL_FORMS" in request.POST else None
    achievements = EntryAchievements(data, instance=form.instance, prefix="achievements")

    if request.method == "POST" and form.is_valid() and (
        not achievements.is_bound or achievements.is_valid()
    ):
        with transaction.atomic():
            entry = form.save(commit=False)
            entry.owner = request.user
            entry.save()
            if achievements.is_bound:
                achievements.save()
        return redirect("experience:entry_detail", entry_id=entry.pk)

    return render(request, "experience/entry_edit.html", {
        "form": form,
        "title": "Edit Entry" if entry else "Add Entry",
        "entry": entry,
        "achievement_forms": achievements,
    })


@login_required
def achievement_form(request, entry_id, achievement_id=None):
    entry = get_object_or_404(Entry, pk=entry_id, owner=request.user)
    achievement = None
    if achievement_id is not None:
        achievement = get_object_or_404(entry.achievements, pk=achievement_id)

    form = AchievementForm(
        request.POST if request.method == "POST" else None, instance=achievement
    )
    if request.method == "POST" and form.is_valid():
        achievement = form.save(commit=False)
        achievement.entry = entry
        achievement.save()
        return redirect("experience:entry_detail", entry_id=entry.pk)

    return render(request, "experience/form.html", {
        "form": form,
        "title": "Edit Achievement" if achievement else "Add Achievement",
        "entry": entry,
    })
