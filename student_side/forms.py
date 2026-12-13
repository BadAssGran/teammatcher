from django import forms
from django.contrib.auth.password_validation import validate_password

from .models import StudentProfile, Task, is_valid_student_id, normalize_student_id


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



# ---------------------------------------------------------------------------
# Learner pages: register / sign in ("unlock") / edit.
# Used by student_side/views.py. StudentProfileForm above is left as it is;
# these forms extend it.
#
# Credentials (password, password_confirm) are declared only here, never in
# Meta.fields, so form.save() cannot put them on StudentProfile. The views
# store the password through LearnerCredential.set_for().
# ---------------------------------------------------------------------------

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
AVAILABILITY_FIELDS = [f"availability_{day}" for day in DAYS]
DETAIL_FIELDS = [
    "commitment",
    "educational_background",
    "professional_background",
    "age",
    "gender",
    "experience_level",
    "lead_preference",
]
STUDENT_ID_HELP = "Like s-123456: small s, a dash, then 5 or 6 digits."
UNIVERSITY_EMAIL_DOMAIN = "student.german-uds.de"


def _split_slots(value):
    """Turn saved text ("Night 00:00-06:00 (UTC), Evening ...") back into
    checkbox codes, so the edit page shows the learner's saved ticks.
    Matches on the first word, the same way the matcher's encoder reads it."""
    value = value or ""
    return [code for code, label in TIME_SLOT_CHOICES if label.split()[0] in value]


def _student_id_field(help_text=STUDENT_ID_HELP):
    return forms.CharField(
        label="Student ID",
        max_length=200,
        help_text=help_text,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "autocomplete": "username",
            "autocapitalize": "none",
            "spellcheck": "false",
            "placeholder": "s-123456",
        }),
        error_messages={"required": "Enter your student ID."},
    )


def _password_field(label, autocomplete, help_text=""):
    return forms.CharField(
        label=label,
        strip=False,
        help_text=help_text,
        # render_value=False: after an invalid submit the box comes back empty,
        # so a password is never written into the page.
        widget=forms.PasswordInput(
            attrs={"class": "form-control", "autocomplete": autocomplete},
            render_value=False,
        ),
        error_messages={"required": "Please fill this in."},
    )


class AccessibleFormMixin:
    """Makes errors visible to everyone (Bootstrap is-invalid + ARIA) and gives
    the templates a few helpers to lay out field groups and the error summary."""

    CHOICE_WIDGETS = (forms.CheckboxSelectMultiple, forms.RadioSelect, forms.CheckboxInput)
    CREDENTIAL_FIELDS = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, forms.Select) and not isinstance(widget, forms.SelectMultiple):
                # form-select draws the dropdown arrow, so it reads as a menu.
                widget.attrs["class"] = "form-select"
            if field.help_text and not isinstance(widget, self.CHOICE_WIDGETS):
                widget.attrs["aria-describedby"] = f"{self[name].auto_id}_help"

    def full_clean(self):
        super().full_clean()
        for name in self.errors:
            if name not in self.fields:
                continue
            field = self.fields[name]
            if isinstance(field.widget, self.CHOICE_WIDGETS):
                continue
            bound_id = self[name].auto_id
            describedby = [f"{bound_id}_error"] + ([f"{bound_id}_help"] if field.help_text else [])
            field.widget.attrs["aria-invalid"] = "true"
            field.widget.attrs["aria-describedby"] = " ".join(describedby)
            css = field.widget.attrs.get("class", "")
            if "is-invalid" not in css:
                field.widget.attrs["class"] = f"{css} is-invalid".strip()

    # --- helpers used by the templates ----------------------------------
    def _group(self, names):
        return [self[n] for n in names if n in self.fields]

    def availability_fields(self):
        return self._group(AVAILABILITY_FIELDS)

    def detail_fields(self):
        return self._group(DETAIL_FIELDS)

    def credential_fields(self):
        return self._group(self.CREDENTIAL_FIELDS)

    def error_summary(self):
        """[(anchor, text), ...] for the error box at the top of the page."""
        items = [("", msg) for msg in self.non_field_errors()]
        for name, errors in self.errors.items():
            if name not in self.fields:
                continue
            bf = self[name]
            is_group = isinstance(bf.field.widget, self.CHOICE_WIDGETS)
            anchor = f"{bf.auto_id}_group" if is_group else bf.auto_id
            items.extend((anchor, f"{bf.label}: {msg}") for msg in errors)
        return items


class _LearnerProfileForm(AccessibleFormMixin, StudentProfileForm):
    """StudentProfileForm plus learner guidance. Same fields, same rules."""

    student_id = _student_id_field()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Same 0-99 rule as StudentProfileForm, but one clear message for every case.
        age_message = "Please enter an age between 0 and 99."
        self.fields["age"].error_messages.update(
            {"invalid": "Enter a whole number.", "min_value": age_message, "max_value": age_message}
        )
        self.fields["age"].help_text = "Optional. Only used to balance teams."
        self.fields["age"].widget.attrs["aria-describedby"] = f"{self['age'].auto_id}_help"


class RegisterForm(_LearnerProfileForm):
    """Create a profile: student ID + university e-mail + new password + all
    profile answers. The e-mail is only used to catch student ID typos
    (compared against the ID below) and is never saved on the profile."""

    CREDENTIAL_FIELDS = ["password", "password_confirm"]

    email = forms.EmailField(
        label="University e-mail address",
        help_text=f"Must be your @{UNIVERSITY_EMAIL_DOMAIN} address, matching your student ID.",
        widget=forms.EmailInput(attrs={
            "class": "form-control",
            "autocomplete": "email",
            "placeholder": f"s-123456@{UNIVERSITY_EMAIL_DOMAIN}",
        }),
        error_messages={
            "required": "Enter your university e-mail address.",
            "invalid": "Enter a valid e-mail address.",
        },
    )
    password = _password_field(
        "Choose a password", "new-password",
        "At least 8 characters, not only numbers. You\u2019ll need it with your "
        "student ID to update your profile later.",
    )
    password_confirm = _password_field("Repeat password", "new-password")

    field_order = ["student_id", "email", "password", "password_confirm"]

    def clean_password(self):
        password = self.cleaned_data.get("password")
        if password:
            validate_password(password)  # uses AUTH_PASSWORD_VALIDATORS in settings
        return password

    def clean(self):
        cleaned = super().clean()
        password, repeat = cleaned.get("password"), cleaned.get("password_confirm")
        if password and repeat and password != repeat:
            self.add_error("password_confirm", "The two passwords don\u2019t match.")

        email = cleaned.get("email")
        student_id = cleaned.get("student_id")
        if email and "@" in email:
            email_local_part, _, email_domain = email.partition("@")
            email_local_part = email_local_part.strip().lower()
            if email_domain.lower() != UNIVERSITY_EMAIL_DOMAIN:
                self.add_error(
                    "email",
                    f"Use your @{UNIVERSITY_EMAIL_DOMAIN} university e-mail address.",
                )
            elif student_id and email_local_part != normalize_student_id(student_id):
                self.add_error(
                    "email",
                    "This doesn\u2019t match your student ID. Check both for typos.",
                )
        return cleaned


class UnlockForm(AccessibleFormMixin, forms.Form):
    """Step 1 of updating. The view checks the password with
    LearnerCredential.check_login() and adds the "don't match" error."""

    CREDENTIAL_FIELDS = ["password"]

    student_id = _student_id_field()
    password = _password_field(
        "Password", "current-password",
        "The password you chose when you created your profile.",
    )

    def clean_student_id(self):
        student_id = normalize_student_id(self.cleaned_data.get("student_id"))
        if not is_valid_student_id(student_id):
            raise forms.ValidationError(
                "Enter your student ID like s-123456 (small s, dash, 5 or 6 digits)."
            )
        return student_id


class UpdateForm(_LearnerProfileForm):
    """Step 2 of updating: the saved profile, pre-filled. The student ID is
    shown but locked, so it can't be changed by editing the request."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["student_id"].disabled = True
        self.fields["student_id"].help_text = "Your student ID can\u2019t be changed."
        if self.instance and self.instance.pk:
            for name in AVAILABILITY_FIELDS:
                self.initial[name] = _split_slots(getattr(self.instance, name, ""))
