"""Sign-in and authorization: /student/sign-in/ and /student/edit/"""

from django.test import Client, TestCase

from student_side.models import StudentProfile, Task
from student_side.views import EDIT_SESSION_KEY

from .helpers import (
    STRONG_PASSWORD,
    STUDENT_ID,
    checked_values,
    make_profile,
    profile_post_data,
    sign_in,
    snapshot,
    url,
)


# NEW from Sonia: tests for signing in (/student/sign-in/) and who may open the edit page
class SignInTests(TestCase):
    # NEW from Sonia: runs before every test: creates one learner (s-123456) with a saved answer, a task and a password
    def setUp(self):
        self.task = Task.objects.create(name="Backend")
        self.profile = make_profile(
            availability_monday="Morning 06:00-12:00 (UTC)",
            age=27,
            gender="female",
            preferred_tasks=[self.task],
        )

    # NEW from Sonia: checks this browser is not signed in and gets sent back to the sign-in page
    def assertNoEditAccess(self, client):
        self.assertNotIn(EDIT_SESSION_KEY, client.session)
        self.assertRedirects(client.get(url("edit")), url("unlock"))

    # NEW from Sonia: the right ID and password lead to the edit page with the learner's saved answers filled in
    def test_correct_credentials_open_the_prefilled_edit_page(self):
        self.assertRedirects(sign_in(self.client), url("edit"))

        response = self.client.get(url("edit"))
        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertEqual(form.instance.pk, self.profile.pk)
        self.assertEqual(form["student_id"].value(), STUDENT_ID)
        self.assertEqual(form["age"].value(), 27)
        self.assertEqual(form["gender"].value(), "female")
        self.assertEqual(checked_values(response, "availability_monday"), ["morning"])
        self.assertEqual(checked_values(response, "preferred_tasks"), [str(self.task.pk)])

    # NEW from Sonia: a wrong password and an unknown ID show the same message, so nobody can find out which IDs exist
    def test_wrong_password_and_unknown_id_get_the_same_generic_error(self):
        wrong_password, unknown_id = Client(), Client()
        r1 = sign_in(wrong_password, STUDENT_ID, "Wrong-Password-1")
        r2 = sign_in(unknown_id, "s-999999", STRONG_PASSWORD)

        self.assertEqual(r1.status_code, 400)
        self.assertEqual(r2.status_code, 400)
        for response in (r1, r2):
            self.assertEqual(list(response.context["form"].errors), ["__all__"])
        self.assertEqual(
            r1.context["form"].non_field_errors(), r2.context["form"].non_field_errors()
        )
        self.assertNoEditAccess(wrong_password)
        self.assertNoEditAccess(unknown_id)

    # NEW from Sonia: opening or submitting the edit page without signing in sends you to sign-in and saves nothing
    def test_edit_page_without_signing_in_redirects_and_changes_nothing(self):
        before = snapshot(self.profile)
        data = profile_post_data(self.profile)
        data.update(age="55", gender="male", availability_monday=["night"])

        self.assertRedirects(self.client.get(url("edit")), url("unlock"))
        self.assertRedirects(self.client.post(url("edit"), data), url("unlock"))
        self.assertEqual(snapshot(self.profile), before)

    # NEW from Sonia: typing another learner's ID into the edit form still only changes your own profile
    def test_changing_the_submitted_student_id_cannot_switch_profiles(self):
        other = make_profile("s-222222", password="Other-Pass-91", age=40)
        other_before = snapshot(other)
        sign_in(self.client)

        data = profile_post_data(self.profile)
        data.update(student_id="s-222222", age="31")
        self.assertRedirects(self.client.post(url("edit"), data), url("done"))

        self.profile.refresh_from_db()
        self.assertEqual(self.profile.student_id, STUDENT_ID)
        self.assertEqual(self.profile.age, 31)
        self.assertEqual(snapshot(other), other_before)
        self.assertEqual(StudentProfile.objects.count(), 2)

    # NEW from Sonia: a failed sign-in after a good one takes away the edit access you had
    def test_failed_sign_in_clears_previous_edit_authorization(self):
        failed_attempts = {
            "wrong password": {"student_id": STUDENT_ID, "password": "Wrong-Password-1"},
            "blank form": {"student_id": "", "password": ""},
        }
        for label, data in failed_attempts.items():
            with self.subTest(label):
                client = Client()
                sign_in(client)
                self.assertEqual(client.get(url("edit")).status_code, 200)

                self.assertEqual(client.post(url("unlock"), data).status_code, 400)
                self.assertNoEditAccess(client)

    # NEW from Sonia: after saving, the learner is signed out and must sign in again to edit
    def test_after_a_successful_update_editing_again_requires_sign_in(self):
        sign_in(self.client)
        response = self.client.post(url("edit"), profile_post_data(self.profile))
        self.assertRedirects(response, url("done"))

        self.assertNoEditAccess(self.client)
