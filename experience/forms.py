from django import forms
from django.core.validators import URLValidator

from .models import Achievement, Credential, Entry, ProfileItem


class EntryForm(forms.ModelForm):
    class Meta:
        model = Entry
        fields = [
            "kind", "title", "role", "organization", "client_details_private",
            "start_date", "end_date", "source_dates", "responsibilities",
        ]
        labels = {"source_dates": "Dates as written (when exact dates are unavailable)"}
        widgets = {
            "start_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "end_date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["start_date"].required = False

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get("start_date")
        if cleaned_data.get("ongoing") and "end_date" in cleaned_data:
            cleaned_data["end_date"] = None
        end_date = cleaned_data.get("end_date")
        if not cleaned_data.get("source_dates") and not start_date and "start_date" not in self.errors:
            self.add_error("start_date", "Enter a start date or the dates as written.")
        if start_date and end_date and end_date < start_date:
            self.add_error("end_date", "Enter an end date on or after the start date.")
        return cleaned_data


class EntryEditForm(EntryForm):
    ongoing = forms.BooleanField(label="Ongoing (Present)", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        source_dates = self.instance.source_dates.strip().casefold()
        self.initial["ongoing"] = not self.instance.end_date and (
            source_dates.endswith(("present", "current", "ongoing"))
            if source_dates else bool(self.instance.start_date)
        )

    def clean(self):
        data = super().clean()
        source_dates = data.get("source_dates", "").casefold()
        if data.get("ongoing") and source_dates and not source_dates.endswith(("present", "current", "ongoing")):
            self.add_error("source_dates", "End the written date range with Present, or clear it if you entered an exact start date.")
        return data


class AchievementForm(forms.ModelForm):
    class Meta:
        model = Achievement
        fields = ["contribution", "team_outcome"]
        widgets = {
            "contribution": forms.Textarea(attrs={"rows": 3}),
            "team_outcome": forms.Textarea(attrs={"rows": 2}),
        }

    def clean(self):
        data = super().clean()
        if not data.get("contribution") and not data.get("team_outcome"):
            raise forms.ValidationError("Enter a personal contribution or a team outcome.")
        return data


class ProfileItemForm(forms.Form):
    kind = forms.ChoiceField(choices=ProfileItem.Kind.choices)
    label = forms.CharField(max_length=80)
    action = forms.ChoiceField(choices=[("add", "Add"), ("remove", "Remove")])

    def clean_label(self):
        return " ".join(self.cleaned_data["label"].split())


class CredentialForm(forms.ModelForm):
    title = forms.CharField(max_length=200)
    institution = forms.CharField(max_length=200)
    year = forms.IntegerField(min_value=1900, max_value=2100, required=False)
    ongoing = forms.BooleanField(label="Currently studying", required=False)
    link = forms.URLField(
        label="Link (optional)", required=False, assume_scheme="https",
        validators=[URLValidator(schemes=["http", "https"])],
    )

    class Meta:
        model = Credential
        fields = ["title", "institution", "year", "ongoing", "link"]

    def __init__(self, *args, kind, **kwargs):
        super().__init__(*args, **kwargs)
        self.kind = kind
        if kind == Credential.Kind.EDUCATION:
            self.fields["title"].label = "Degree or course"
            self.fields["institution"].label = "School or institution"
            self.fields["year"].label = "Graduation or expected graduation year"
            self.fields["year"].help_text = "If you’re currently studying and don’t know the year, leave it blank."
        else:
            self.fields["title"].label = "Certificate title"
            self.fields["institution"].label = "Issuing organization"
            self.fields["year"].label = "Year awarded"
            self.fields["year"].required = True
            del self.fields["ongoing"]

    def clean(self):
        data = super().clean()
        if self.kind == Credential.Kind.EDUCATION and "year" in data and not data["year"] and not data.get("ongoing"):
            self.add_error("year", "Enter the graduation year or select Currently studying.")
        return data
