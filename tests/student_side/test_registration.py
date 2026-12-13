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


class RegistrationTests(TestCase):
    def register(self, **overrides):
        return self.client.post(url("register"), registration_data(**overrides))

    def assertNothingCreated(self):
        self.assertEqual(StudentProfile.objects.count(), 0)
        self.assertEqual(LearnerCredential.objects.count(), 0)

    def assertRejected(self, response, field):
        self.assertEqual(response.status_code, 400)
        self.assertIn(field, response.context["form"].errors)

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

    def test_email_prefix_different_from_student_id_is_a_field_error(self):
        response = self.register(email=f"s-654321@{EMAIL_DOMAIN}")

        self.assertRejected(response, "email")
        self.assertNothingCreated()

    def test_matching_email_prefix_with_any_valid_domain_is_accepted(self):
        for number, domain in enumerate([EMAIL_DOMAIN, "example.com", "mail.uni-example.org"]):
            student_id = f"s-10000{number}"
            with self.subTest(domain=domain):
                response = self.register(student_id=student_id, email=f"{student_id}@{domain}")
                self.assertRedirects(response, url("done"))
                self.assertTrue(StudentProfile.objects.filter(student_id=student_id).exists())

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

    def test_student_id_whitespace_and_capitals_are_normalized(self):
        response = self.register(student_id="  S-123456\t", email=f"S-123456@{EMAIL_DOMAIN}")

        self.assertRedirects(response, url("done"))
        self.assertEqual(list(StudentProfile.objects.values_list("student_id", flat=True)), [STUDENT_ID])
        # The same normalization applies when signing in.
        for typed in [STUDENT_ID, "S-123456", "  s-123456  "]:
            with self.subTest(sign_in_as=typed):
                self.assertRedirects(sign_in(self.client, typed), url("edit"))

    def test_mismatched_passwords_are_rejected(self):
        response = self.register(confirm="Different-Horse-42")

        self.assertRejected(response, "password_confirm")
        self.assertNothingCreated()

    def test_passwords_failing_django_validation_are_rejected(self):
        for password in ["Ab1-x", "83920175634", "password123"]:  # too short, only digits, too common
            with self.subTest(password=password):
                self.assertRejected(self.register(password=password), "password")
                self.assertNothingCreated()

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

    def test_profile_is_rolled_back_if_credential_creation_fails(self):
        with mock.patch(
            "student_side.views.LearnerCredential.set_for",
            side_effect=DatabaseError("simulated failure"),
        ):
            # The failure is expected, so keep Django's error log out of the test output.
            with self.assertRaises(DatabaseError), self.assertLogs("django.request", "ERROR"):
                self.register()

        self.assertNothingCreated()
