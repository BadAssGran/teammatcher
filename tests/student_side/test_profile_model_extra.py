import re

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase

from student_side.models import (
    LearnerCredential,
    SetupCode,
    StudentProfile,
    is_valid_student_id,
    normalize_student_id,
)

class StudentIdTests(TestCase):

    # NEW from Sonia: an empty value (None) becomes an empty text
    def test_none_becomes_empty(self):
        self.assertEqual(normalize_student_id(None), "")

    # NEW from Sonia: IDs starting with zeros are allowed
    def test_leading_zeros_are_valid(self):
        self.assertTrue(is_valid_student_id("s-00000"))

    # NEW from Sonia: an underscore instead of a dash is not allowed
    def test_underscore_is_invalid(self):
        self.assertFalse(is_valid_student_id("s_12345"))

    # NEW from Sonia: an empty ID shows the "Enter your student ID." message
    def test_empty_id_shows_message(self):
        profile = StudentProfile(student_id="")
        with self.assertRaises(ValidationError) as error:
            profile.clean()
        self.assertEqual(error.exception.message_dict["student_id"], ["Enter your student ID."])

    # NEW from Sonia: two different IDs can both be saved
    def test_two_different_ids_can_be_saved(self):
        StudentProfile.objects.create(student_id="s-12345")
        StudentProfile.objects.create(student_id="s-12346")
        self.assertEqual(StudentProfile.objects.count(), 2)


class PasswordTests(TestCase):

    # NEW from Sonia: a new profile has no password yet
    def test_new_profile_has_no_password(self):
        profile = StudentProfile.objects.create(student_id="s-12345")
        self.assertFalse(profile.has_password)

    # NEW from Sonia: the password is case sensitive
    def test_password_is_case_sensitive(self):
        profile = StudentProfile.objects.create(student_id="s-12345")
        LearnerCredential.set_for(profile, "Secret-123")
        self.assertIsNone(LearnerCredential.check_login("s-12345", "secret-123"))

    # NEW from Sonia: deleting a profile also deletes its password
    def test_deleting_profile_deletes_password(self):
        profile = StudentProfile.objects.create(student_id="s-12345")
        LearnerCredential.set_for(profile, "Secret-123")
        profile.delete()
        self.assertEqual(LearnerCredential.objects.count(), 0)


class SetupCodeTests(TestCase):

    # NEW from Sonia: the setup code is 8 characters long
    def test_code_has_8_characters(self):
        code = SetupCode.issue("s-12345")
        self.assertEqual(len(code), 8)

    # NEW from Sonia: giving a code twice to the same student keeps only one
    def test_issuing_twice_keeps_one_code(self):
        SetupCode.issue("s-12345")
        SetupCode.issue("s-12345")
        self.assertEqual(SetupCode.objects.count(), 1)

    # NEW from Sonia: one student's code does not work for another student
    def test_code_only_works_for_its_student(self):
        code = SetupCode.issue("s-11111")
        SetupCode.issue("s-22222")
        self.assertFalse(SetupCode.verify("s-22222", code))

    # NEW from Sonia: a used code can be replaced with a new working one
    def test_new_code_works_after_old_one_is_used(self):
        SetupCode.issue("s-12345")
        SetupCode.objects.get(student_id="s-12345").mark_used()
        new_code = SetupCode.issue("s-12345")
        self.assertTrue(SetupCode.verify("s-12345", new_code))
