from hashlib import sha256

from django import forms

from .models import JobPosting
from .qualifications import CREDENTIAL_SECTIONS, compact_qualifications, qualification_sections


class JobPostingForm(forms.ModelForm):
    description = forms.CharField(
        label="Job description", max_length=15_000,
        widget=forms.Textarea(attrs={"rows": 9, "placeholder": "Paste the job description here"}),
    )

    class Meta:
        model = JobPosting
        fields = ["title", "employer", "description"]
        labels = {"title": "Job title", "employer": "Company"}


class DraftEditForm(forms.Form):
    def __init__(self, *args, draft, available_qualifications=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.qualification_fields = {}
        current = compact_qualifications(draft.get("qualifications", []))
        options = qualification_sections([
            *((section, text) for section, values in current.items() for text in values),
            *available_qualifications,
        ])
        for index, option in enumerate(options):
            section = option["section"]
            field = f"qualification_section_{index}"
            choices = {
                sha256(f"{section}\0{text}".encode("utf-8")).hexdigest(): text for text in option["items"]
            }
            selected = current.get(section, [])
            if section in CREDENTIAL_SECTIONS and not draft.get("qualifications_reviewed"):
                selected = option["items"]
            self.qualification_fields[field] = (section, choices)
            self.fields[field] = forms.MultipleChoiceField(
                label=section, choices=list(choices.items()),
                initial=[key for key, text in choices.items() if text in selected],
                required=False, widget=forms.CheckboxSelectMultiple,
            )
        if "candidate_name" in draft:
            self.fields["candidate_name"] = forms.CharField(
                label="Full name", initial=draft["candidate_name"], max_length=200,
            )
            self.fields["contact"] = forms.CharField(
                label="Contact details", initial=draft["contact"], max_length=1000,
                required=False, widget=forms.Textarea(attrs={"rows": 2}),
            )
            self.fields["summary"] = forms.CharField(
                label="Professional summary", initial=draft["summary"], max_length=650,
                widget=forms.Textarea(attrs={"rows": 3}),
            )
        for group_index, group in enumerate(draft["groups"]):
            for bullet_index, bullet in enumerate(group["bullets"]):
                name = f"bullet_{group_index}_{bullet_index}"
                self.fields[name] = forms.CharField(
                    label=f"Bullet {bullet_index + 1} for {group['title']}",
                    initial=bullet["text"],
                    widget=forms.Textarea(attrs={"rows": 3}),
                )

    def review_groups(self, draft):
        groups = []
        for group_index, group in enumerate(draft["groups"]):
            bullets = []
            for bullet_index, bullet in enumerate(group["bullets"]):
                field = self[f"bullet_{group_index}_{bullet_index}"]
                bullets.append({**bullet, "field": field})
            groups.append({**group, "bullets": bullets})
        return groups

    def qualification_controls(self):
        return [self[field] for field in self.qualification_fields]

    def selected_qualifications(self):
        return qualification_sections(
            (section, choices[key])
            for field, (section, choices) in self.qualification_fields.items()
            for key in (self[field].value() or [])
            if key in choices
        )

    def snapshot(self, draft):
        groups = []
        for group_index, group in enumerate(draft["groups"]):
            bullets = []
            for bullet_index, bullet in enumerate(group["bullets"]):
                text = self.cleaned_data[f"bullet_{group_index}_{bullet_index}"]
                bullets.append({
                    **bullet, "text": text, "edited": text != bullet["source"],
                })
            groups.append({**group, "bullets": bullets})
        header = {
            field: self.cleaned_data[field]
            for field in ("candidate_name", "contact", "summary") if field in self.fields
        }
        if self.data.get("qualifications_present") == "1":
            header.update(
                qualifications=self.selected_qualifications(),
                qualifications_reviewed=True,
            )
        return {**draft, **header, "groups": groups}
