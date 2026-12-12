from django import forms
from django.test import TestCase

from student_side.forms import (
    COMMITMENT_CHOICES,
    EDUCATION_CHOICES,
    EXPERIENCE_CHOICES,
    LEAD_CHOICES,
    PROFESSIONAL_CHOICES,
    SEX_CHOICES,
    TIME_SLOT_CHOICES,
    StudentProfileForm,
)


class StudentProfileFormTests(TestCase):
    def test_availability_fields_use_checkbox_configuration(self):
        for day in (
            "monday",
            "tuesday",
            "wednesday",
            "thursday",
            "friday",
            "saturday",
            "sunday",
        ):
            with self.subTest(day=day):
                field = StudentProfileForm.base_fields[f"availability_{day}"]
                self.assertIsInstance(field, forms.MultipleChoiceField)
                self.assertFalse(field.required)
                self.assertEqual(field.choices, TIME_SLOT_CHOICES)
                self.assertIsInstance(field.widget, forms.CheckboxSelectMultiple)
                self.assertEqual(field.label, f"{day.title()} availability (UTC)")

    def test_choice_fields_use_optional_styled_select_configuration(self):
        fields = {
            "gender": ("Gender", SEX_CHOICES),
            "commitment": ("Commitment", COMMITMENT_CHOICES),
            "experience_level": ("Experience Level", EXPERIENCE_CHOICES),
            "lead_preference": ("Lead Preference", LEAD_CHOICES),
            "educational_background": (
                "Educational background",
                EDUCATION_CHOICES,
            ),
            "professional_background": (
                "Professional background",
                PROFESSIONAL_CHOICES,
            ),
        }

        for name, (label, choices) in fields.items():
            with self.subTest(field=name):
                field = StudentProfileForm.base_fields[name]
                self.assertIsInstance(field, forms.ChoiceField)
                self.assertFalse(field.required)
                self.assertEqual(field.choices, choices)
                self.assertEqual(field.label, label)
                self.assertIsInstance(field.widget, forms.Select)
                self.assertEqual(field.widget.attrs["class"], "form-control")

    def test_availability_selections_are_cleaned_to_readable_labels(self):
        form = StudentProfileForm(
            data={
                "student_id": "s-12345",
                "availability_monday": ["night", "morning", "evening"],
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(
            form.cleaned_data["availability_monday"],
            "Night 00:00-06:00 (UTC), Morning 06:00-12:00 (UTC), "
            "Evening 18:00-24:00 (UTC)",
        )
        self.assertEqual(form.cleaned_data["availability_tuesday"], "")
