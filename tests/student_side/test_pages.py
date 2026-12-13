"""Learner pages and validation messages."""

import re

from django.test import TestCase

from student_side.models import StudentProfile, Task

from .helpers import (
    EMAIL_DOMAIN,
    STRONG_PASSWORD,
    checked_values,
    make_profile,
    password_inputs,
    profile_post_data,
    registration_data,
    sign_in,
    url,
)


# NEW from Sonia: tests for the five learner pages and how errors are shown
class LearnerPageTests(TestCase):
    # NEW from Sonia: each page name points to the address we agreed on
    def test_all_five_pages_have_their_intended_routes(self):
        expected = {
            "start": "/student/",
            "register": "/student/new/",
            "unlock": "/student/sign-in/",
            "edit": "/student/edit/",
            "done": "/student/done/",
        }
        for name, path in expected.items():
            with self.subTest(name):
                self.assertEqual(url(name), path)

    # NEW from Sonia: start, register, sign-in and done pages open (200) with the right template
    def test_public_pages_render(self):
        templates = {
            "start": "profiles/start.html",
            "register": "profiles/register.html",
            "unlock": "profiles/unlock.html",
            "done": "profiles/done.html",
        }
        for name, template in templates.items():
            with self.subTest(name):
                response = self.client.get(url(name))
                self.assertEqual(response.status_code, 200)
                self.assertTemplateUsed(response, template)

    # NEW from Sonia: the edit page sends you to sign-in first, and opens after signing in
    def test_edit_page_renders_only_after_signing_in(self):
        self.assertRedirects(self.client.get(url("edit")), url("unlock"))

        make_profile()
        sign_in(self.client)
        response = self.client.get(url("edit"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "profiles/edit.html")

    # NEW from Sonia: the sign-up page shows Student ID, University e-mail address, Choose a password and Repeat password
    def test_registration_shows_the_four_sign_in_fields(self):
        response = self.client.get(url("register"))

        for label in ["Student ID", "University e-mail address", "Choose a password", "Repeat password"]:
            with self.subTest(label):
                self.assertContains(response, label)
        for name in ["student_id", "email", "password", "password_confirm"]:
            with self.subTest(input=name):
                self.assertContains(response, f'name="{name}"')

    # NEW from Sonia: an error on one field shows in the summary box at the top and next to the field
    def test_field_errors_are_visible(self):
        response = self.client.post(url("register"), registration_data(confirm="Different-Horse-42"))

        self.assertContains(response, "sp-errors", status_code=400)  # error summary box
        self.assertContains(response, 'id="id_password_confirm_error"', status_code=400)
        self.assertContains(response, 'aria-invalid="true"', status_code=400)
        for message in response.context["form"].errors["password_confirm"]:
            self.assertContains(response, message, count=2, status_code=400)  # summary + field

    # NEW from Sonia: a general error ("ID and password don't match") shows in the summary box
    def test_non_field_errors_are_visible(self):
        make_profile()
        response = sign_in(self.client, password="Wrong-Password-1")

        self.assertContains(response, "sp-errors", status_code=400)
        for message in response.context["form"].non_field_errors():
            self.assertContains(response, message, status_code=400)

    # NEW from Sonia: after an error, the learner's answers are still filled in but the password boxes are empty
    def test_invalid_submission_keeps_answers_and_clears_passwords(self):
        task = Task.objects.create(name="Design")
        data = registration_data(
            confirm="Different-Horse-42",
            age="33",
            gender="female",
            availability_tuesday=["evening"],
            preferred_tasks=[str(task.pk)],
        )
        response = self.client.post(url("register"), data)

        self.assertEqual(response.status_code, 400)
        form = response.context["form"]
        self.assertEqual(form["student_id"].value(), data["student_id"])
        self.assertEqual(form["email"].value(), data["email"])
        self.assertContains(response, 'value="33"', status_code=400)
        self.assertContains(response, '<option value="female" selected>', status_code=400)
        self.assertEqual(checked_values(response, "availability_tuesday"), ["evening"])
        self.assertEqual(checked_values(response, "preferred_tasks"), [str(task.pk)])
        inputs = password_inputs(response)
        self.assertEqual(len(inputs), 2)
        for tag in inputs:
            self.assertNotIn("value=", tag)

    # NEW from Sonia: no typed password is ever written back into the page
    def test_submitted_passwords_never_appear_in_the_html(self):
        make_profile()
        first, second, wrong = "Zebra-Quartz-9182", "Lemon-Violet-5531", "Mango-Tundra-4471"

        responses = {
            "register, passwords differ": self.client.post(
                url("register"), registration_data(password=first, confirm=second)),
            "register, other field invalid": self.client.post(
                url("register"), registration_data(password=first, age="150")),
            "sign in, wrong password": sign_in(self.client, password=wrong),
        }
        sign_in(self.client)
        responses["edit page after sign in"] = self.client.get(url("edit"))

        for label, response in responses.items():
            with self.subTest(label):
                for password in (first, second, wrong, STRONG_PASSWORD):
                    self.assertNotIn(password, response.content.decode())

    # NEW from Sonia: the done page says "created" after sign-up and "saved" after an update
    def test_confirmation_page_distinguishes_created_from_updated(self):
        created = self.client.post(url("register"), registration_data(), follow=True)
        self.assertContains(created, "Your profile is created")
        self.assertNotContains(created, "Your changes are saved")

        sign_in(self.client)
        profile = StudentProfile.objects.get()
        updated = self.client.post(url("edit"), profile_post_data(profile), follow=True)
        self.assertContains(updated, "Your changes are saved")
        self.assertNotContains(updated, "Your profile is created")

        # Opening the page directly confirms neither.
        direct = self.client.get(url("done"))
        self.assertNotContains(direct, "Your profile is created")
        self.assertNotContains(direct, "Your changes are saved")

    # NEW from Sonia: every link in the error box jumps to a field that exists on the page
    def test_error_summary_links_point_to_existing_fields(self):
        """Automated half of the manual check: every link in the error summary
        targets an element that exists. (Focus itself needs a browser.)"""
        data = registration_data(
            student_id="", email="not-an-email", confirm="Different-Horse-42",
            age="150", availability_monday=["brunch"],
        )
        response = self.client.post(url("register"), data)
        html = response.content.decode()
        summary = re.search(r'<div class="alert alert-danger sp-errors".*?</div>', html, re.S).group(0)
        anchors = re.findall(r'href="#([^"]+)"', summary)

        self.assertGreaterEqual(len(anchors), 4)
        for anchor in anchors:
            with self.subTest(anchor):
                self.assertIn(f'id="{anchor}"', html)
