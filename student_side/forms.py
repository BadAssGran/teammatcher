from django import forms
from .models import StudentProfile, Task


# Availability time slots in UTC.
TIME_SLOT_CHOICES = [
    ("night", "Night 00:00-06:00 (UTC)"),
    ("morning", "Morning 06:00-12:00 (UTC)"),
    ("afternoon", "Afternoon 12:00-18:00 (UTC)"),
    ("evening", "Evening 18:00-24:00 (UTC)"),
]

# NEW: educational background options
EDUCATION_CHOICES = [
    ("none_yet", "No degree yet / Bachelor in progress"),
    ("bachelor_business", "Bachelor – Business / Management / Economics"),
    ("bachelor_cs", "Bachelor – Computer Science / IT"),
    ("bachelor_engineering", "Bachelor – Engineering"),
    ("bachelor_social", "Bachelor – Social Sciences / Humanities"),
    ("master_business", "Master – Business / Management / Economics"),
    ("master_other", "Master – other field"),
    ("other", "Other / different background"),
]

# NEW: professional background options
PROFESSIONAL_CHOICES = [
    ("none", "No professional experience yet"),
    ("internship", "Internships only"),
    ("working_student", "Working student / part-time job"),
    ("industry_business", "Industry – Business / Management"),
    ("industry_it", "Industry – IT / Software / Data"),
    ("industry_other", "Industry – other field"),
]

EXPERIENCE_CHOICES = [
    ("beginner", "Beginner"),
    ("intermediate", "Intermediate"),
    ("advanced", "Advanced"),
]

LEAD_CHOICES = [
    ("lead", "Lead"),
    ("support", "Support"),
]

SEX_CHOICES = [
    ("female", "Female"),
    ("male", "Male"),
    ("other", "Other / prefer not to say"),
]

COMMITMENT_CHOICES = [
    ("minimal", "Minimal"),
    ("regular", "Regular"),
    ("high", "High"),
]


def _join_slots(codes):
    """Convert selected slot codes into a readable string."""
    label_map = dict(TIME_SLOT_CHOICES)
    labels = [label_map[c] for c in codes]
    return ", ".join(labels)


# Create a consistent checkbox field for a day's availability.
def _availability_field(day):
    return forms.MultipleChoiceField(
        required=False,
        choices=TIME_SLOT_CHOICES,
        widget=forms.CheckboxSelectMultiple,
        label=f"{day} availability (UTC)",
    )


# Create a consistent styled dropdown for optional choices.
def _choice_field(label, choices):
    return forms.ChoiceField(
        required=False,
        choices=choices,
        label=label,
        widget=forms.Select(attrs={"class": "form-control"}),
    )


class StudentProfileForm(forms.ModelForm):
    student_id = forms.CharField(
        label="Student ID",
        widget=forms.TextInput(attrs={
            "class": "form-control",
        }),
    )

    # Availability fields as multi-select checkboxes
    availability_monday = _availability_field("Monday")
    availability_tuesday = _availability_field("Tuesday")
    availability_wednesday = _availability_field("Wednesday")
    availability_thursday = _availability_field("Thursday")
    availability_friday = _availability_field("Friday")
    availability_saturday = _availability_field("Saturday")
    availability_sunday = _availability_field("Sunday")

    # NEW: override age field – numbers only, 0–99
    age = forms.IntegerField(
        required=False,
        min_value=0,
        max_value=99,
        label="Age",
        widget=forms.NumberInput(attrs={
            "min": 0, 
            "max": 99,
            "class": "form-control"
        }),

    )
    gender = _choice_field("Gender", SEX_CHOICES)
    commitment = _choice_field("Commitment", COMMITMENT_CHOICES)
    experience_level = _choice_field("Experience Level", EXPERIENCE_CHOICES)
    lead_preference = _choice_field("Lead Preference", LEAD_CHOICES)
    educational_background = _choice_field(
        "Educational background", EDUCATION_CHOICES
    )
    professional_background = _choice_field(
        "Professional background", PROFESSIONAL_CHOICES
    )

    # Tasks from admin, multi-select
    preferred_tasks = forms.ModelMultipleChoiceField(
        queryset=Task.objects.filter(active=True),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Preferred tasks",
    )

    class Meta:
        model = StudentProfile
        fields = [
            "student_id",
            "availability_monday",
            "availability_tuesday",
            "availability_wednesday",
            "availability_thursday",
            "availability_friday",
            "availability_saturday",
            "availability_sunday",
            "commitment",
            "educational_background",
            "professional_background",
            "age",
            "gender",
            "experience_level",
            "lead_preference",
            "preferred_tasks",
        ]

    # Store selected availability slots as readable strings.
    def clean(self):
        cleaned_data = super().clean()
        for day in (
            "monday",
            "tuesday",
            "wednesday",
            "thursday",
            "friday",
            "saturday",
            "sunday",
        ):
            field_name = f"availability_{day}"
            if field_name in cleaned_data:
                cleaned_data[field_name] = _join_slots(cleaned_data[field_name])
        return cleaned_data

    # Extra safety: age validation (two digits)
    def clean_age(self):
        age = self.cleaned_data.get("age")
        if age is None:
            return age
        if age < 0 or age > 99:
            raise forms.ValidationError("Please enter an age between 0 and 99.")
        return age
