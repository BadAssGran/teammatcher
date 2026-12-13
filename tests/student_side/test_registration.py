"""Registration: /student/new/"""

from unittest import mock

from django.contrib.auth.hashers import check_password, identify_hasher
from django.db import DatabaseError
from django.test import TestCase

from student_side.models import LearnerCredential, StudentProfile

from .helpers import (
    EMAIL_DOMAIN,
    STRONG_PASSWORD,
    STUDENT_ID,
    make_profile,
    registration_data,
    sign_in,
    snapshot,
    url,
)


# NEW from Sonia: tests for the "Create my profile" page (/student/new/)
class RegistrationTests(TestCase):
    # NEW from Sonia: submits the sign-up form; any value passed in replaces the correct one
    def register(self, **overrides):
        return self.client.post(url("register"), registration_data(**overrides))

    # NEW from Sonia: checks that no profile and no password were saved
    def assertNothingCreated(self):
        self.assertEqual(StudentProfile.objects.count(), 0)
        self.assertEqual(LearnerCredential.objects.count(), 0)

    # NEW from Sonia: checks the page answered 400 and showed an error on the given field
    def assertRejected(self, response, field):
        self.assertEqual(response.status_code, 400)
        self.assertIn(field, response.context["form"].errors)

    # NEW from Sonia: a correct sign-up saves exactly 1 profile and 1 password, and the password is stored hashed, not as plain text
    def test_valid_registration_creates_one_profile_and_one_hashed_credential(self):
        response = self.register()

        self.assertRedirects(response, url("done"))
        self.assertEqual(StudentProfile.objects.count(), 1)
        self.assertEqual(LearnerCredential.objects.count(), 1)
        credential = LearnerCredential.objects.get()
        self.assertEqual(credential.profile.student_id, STUDENT_ID)
        self.assertNotIn(STRONG_PASSWORD, credential.password_hash)
        identify_hasher(credential.password_hash)  # raises if it is not a Django hash
        self.assertTrue(check_password(STRONG_PASSWORD, credential.password_hash))

    # NEW from Sonia: an e-mail that starts with someone else's ID is refused on the e-mail field and nothing is saved
    def test_email_prefix_different_from_student_id_is_a_field_error(self):
        response = self.register(email=f"s-654321@{EMAIL_DOMAIN}")

        self.assertRejected(response, "email")
        self.assertNothingCreated()

    # NEW from Sonia: an e-mail starting with your own ID is accepted only with the university domain; any other domain is refused
    def test_matching_email_prefix_needs_the_university_domain(self):
        response = self.register(email=f"{STUDENT_ID}@{EMAIL_DOMAIN}")
        self.assertRedirects(response, url("done"))
        self.assertTrue(StudentProfile.objects.filter(student_id=STUDENT_ID).exists())

        for number, domain in enumerate(["example.com", "mail.uni-example.org", "gmail.com"]):
            student_id = f"s-10000{number}"
            with self.subTest(domain=domain):
                response = self.register(student_id=student_id, email=f"{student_id}@{domain}")
                self.assertRejected(response, "email")
                self.assertFalse(StudentProfile.objects.filter(student_id=student_id).exists())

    # NEW from Sonia: an empty, broken or missing e-mail is refused and nothing is saved
    def test_missing_or_malformed_email_is_rejected(self):
        for email in ["", "   ", STUDENT_ID, f"{STUDENT_ID}@", f"@{EMAIL_DOMAIN}",
                      f"{STUDENT_ID}@@{EMAIL_DOMAIN}", f"{STUDENT_ID} @{EMAIL_DOMAIN}"]:
            with self.subTest(email=email):
                self.assertRejected(self.register(email=email), "email")
                self.assertNothingCreated()

        with self.subTest(email="(field left out of the request)"):
            data = registration_data()
            del data["email"]
            self.assertRejected(self.client.post(url("register"), data), "email")
            self.assertNothingCreated()

    # NEW from Sonia: "  S-123456 " is saved as "s-123456", and signing in works with any of those spellings
    def test_student_id_whitespace_and_capitals_are_normalized(self):
        response = self.register(student_id="  S-123456\t", email=f"S-123456@{EMAIL_DOMAIN}")

        self.assertRedirects(response, url("done"))
        self.assertEqual(list(StudentProfile.objects.values_list("student_id", flat=True)), [STUDENT_ID])
        # The same normalization applies when signing in.
        for typed in [STUDENT_ID, "S-123456", "  s-123456  "]:
            with self.subTest(sign_in_as=typed):
                self.assertRedirects(sign_in(self.client, typed), url("edit"))

    # NEW from Sonia: two different passwords are refused and nothing is saved
    def test_mismatched_passwords_are_rejected(self):
        response = self.register(confirm="Different-Horse-42")

        self.assertRejected(response, "password_confirm")
        self.assertNothingCreated()

    # NEW from Sonia: too short, only digits or too common passwords are refused by Django's password rules
    def test_passwords_failing_django_validation_are_rejected(self):
        for password in ["Ab1-x", "83920175634", "password123"]:  # too short, only digits, too common
            with self.subTest(password=password):
                self.assertRejected(self.register(password=password), "password")
                self.assertNothingCreated()

    # NEW from Sonia: signing up again with a used ID (any capitals or spaces) is refused and the old profile stays exactly as it was
    def test_existing_student_id_is_not_registered_twice(self):
        existing = make_profile(age=30, gender="female")
        before = snapshot(existing)

        for typed in [STUDENT_ID, "S-123456", "  s-123456 ", "\tS-123456  "]:
            with self.subTest(student_id=typed):
                response = self.register(
                    student_id=typed, email=f"{STUDENT_ID}@{EMAIL_DOMAIN}",
                    password="Another-Pass-77", age="19", gender="male",
                )
                self.assertRejected(response, "student_id")
                self.assertEqual(StudentProfile.objects.count(), 1)
                self.assertEqual(LearnerCredential.objects.count(), 1)
                self.assertEqual(snapshot(existing), before)

    # NEW from Sonia: we make the password save crash on purpose and check the profile is not left behind without a password
    def test_profile_is_rolled_back_if_credential_creation_fails(self):
        with mock.patch(
            "student_side.views.LearnerCredential.set_for",
            side_effect=DatabaseError("simulated failure"),
        ):
            # The failure is expected, so keep Django's error log out of the test output.
            with self.assertRaises(DatabaseError), self.assertLogs("django.request", "ERROR"):
                self.register()

        self.assertNothingCreated()
