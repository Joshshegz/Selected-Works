from django import forms
from django.core.validators import FileExtensionValidator

from experience.forms import EntryForm
from experience.models import Achievement

from .services import CVReadError, extract_text


class CVUploadForm(forms.Form):
    file = forms.FileField(
        label="CV file",
        validators=[FileExtensionValidator(["pdf", "docx"])],
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,.docx"}),
        help_text="Choose a PDF or DOCX up to 5 MB.",
    )
    ai_consent = forms.BooleanField(
        label="I’ve removed any private client details and agree to send the extracted CV text to the AI service for processing.",
    )

    def clean_file(self):
        upload = self.cleaned_data["file"]
        if upload.size > 5_000_000:
            raise forms.ValidationError("Choose a file up to 5 MB.")
        try:
            self.extracted_text = extract_text(upload)
        except CVReadError as error:
            raise forms.ValidationError(str(error)) from error
        return upload


class TextBlockForm(forms.Form):
    text = forms.CharField(label="Content", widget=forms.Textarea, max_length=100_000)


class ProfileBlockForm(forms.Form):
    candidate_name = forms.CharField(label="Candidate name", max_length=200)
    contact = forms.CharField(label="Contact details", required=False, max_length=1000, widget=forms.Textarea(attrs={"rows": 2}))

    def __init__(self, data=None, *, text, prefix=None):
        name, _, contact = text.partition("\n")
        super().__init__(data, prefix=prefix, initial={"candidate_name": name, "contact": contact})

    def clean(self):
        data = super().clean()
        if "candidate_name" in data and "contact" in data:
            data["text"] = "\n".join(filter(None, (data["candidate_name"], data["contact"])))
        return data


class ImportedEntryForm(EntryForm):
    achievement_types = [
        ("personal", "My contribution"), ("team", "Team result"), ("skip", "Leave out"),
    ]
    max_extra_achievements = 12

    def __init__(self, *args, suggestions, **kwargs):
        super().__init__(*args, **kwargs)
        self.suggestion_count = len(suggestions)
        self.fields["extra_count"] = forms.IntegerField(
            initial=0, required=False, min_value=0, max_value=self.max_extra_achievements,
            widget=forms.HiddenInput(attrs={"data-extra-count": ""}),
        )
        extra_count = 0
        if self.is_bound:
            try:
                extra_count = self.fields["extra_count"].clean(self["extra_count"].data) or 0
            except forms.ValidationError:
                pass
        self.achievement_count = self.suggestion_count + extra_count
        self.fields["responsibilities"].widget.attrs["rows"] = 2
        for index, text in enumerate([*suggestions, *([""] * extra_count)]):
            self.fields[f"achievement_{index}"] = forms.CharField(
                label=f"Achievement {index + 1}", initial=text, required=False,
                widget=forms.Textarea(attrs={"rows": 2}),
            )
            self.fields[f"classification_{index}"] = forms.ChoiceField(
                label=f"Type of achievement {index + 1}",
                choices=self.achievement_types,
                initial="personal",
            )

    def achievement_fields(self):
        return [
            (self[f"achievement_{index}"], self[f"classification_{index}"])
            for index in range(self.achievement_count)
        ]

    def clean(self):
        data = super().clean()
        for index in range(self.suggestion_count):
            field = f"achievement_{index}"
            if data.get(f"classification_{index}") in ("personal", "team") and not data.get(field):
                self.add_error(field, "Enter the achievement text or choose Leave out.")
        return data

    def save_achievements(self, entry):
        achievements = []
        for index in range(self.achievement_count):
            category = self.cleaned_data[f"classification_{index}"]
            text = self.cleaned_data[f"achievement_{index}"]
            if category == "skip" or not text:
                continue
            field = "contribution" if category == "personal" else "team_outcome"
            achievements.append(Achievement(entry=entry, **{field: text}))
        Achievement.objects.bulk_create(achievements)
