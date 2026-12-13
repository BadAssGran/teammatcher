"""Profile updates: /student/edit/ after signing in."""

from django.test import TestCase

from student_side.forms import AVAILABILITY_FIELDS
from student_side.models import StudentProfile, Task

from .helpers import (
    checked_values,
    make_profile,
    page_post_data,
    profile_post_data,
    sign_in,
    snapshot,
    url,
)


# NEW from Sonia: tests for changing a saved profile on the edit page (/student/edit/)
class ProfileUpdateTests(TestCase):
    # NEW from Sonia: runs before every test: creates 3 tasks and a learner with full answers, then signs in
    def setUp(self):
        self.backend = Task.objects.create(name="Backend")
        self.frontend = Task.objects.create(name="Frontend")
        self.testing = Task.objects.create(name="Testing")
        self.profile = make_profile(
            availability_monday="Morning 06:00-12:00 (UTC), Evening 18:00-24:00 (UTC)",
            availability_friday="Night 00:00-06:00 (UTC)",
            commitment="regular",
            educational_background="bachelor_cs",
            professional_background="industry_it",
            age=25,
            gender="male",
            experience_level="intermediate",
            lead_preference="support",
            preferred_tasks=[self.backend, self.testing],
        )
        self.assertRedirects(sign_in(self.client), url("edit"))

    # NEW from Sonia: submits the edit form
    def save(self, data):
        return self.client.post(url("edit"), data)

    # NEW from Sonia: signs in again (saving signs you out) and opens the edit page
    def reopen(self):
        """Sign in again (saving signs the learner out) and open the edit page."""
        self.assertRedirects(sign_in(self.client), url("edit"))
        return self.client.get(url("edit"))

    # NEW from Sonia: saving changes the same database row (same ID), it does not make a new one
    def test_editing_updates_the_existing_profile_and_keeps_its_id(self):
        pk = self.profile.pk
        data = profile_post_data(self.profile)
        data.update(age="26", commitment="high")

        self.assertRedirects(self.save(data), url("done"))

        profile = StudentProfile.objects.get(pk=pk)
        self.assertEqual(profile.age, 26)
        self.assertEqual(profile.commitment, "high")

    # NEW from Sonia: saving does not add or remove profiles
    def test_profile_count_is_unchanged_after_an_update(self):
        count = StudentProfile.objects.count()
        data = profile_post_data(self.profile)
        data["gender"] = "female"

        self.assertRedirects(self.save(data), url("done"))
        self.assertEqual(StudentProfile.objects.count(), count)

    # NEW from Sonia: saved time slots show up as ticked boxes when the edit page opens
    def test_saved_availability_shows_as_ticked_checkboxes(self):
        response = self.client.get(url("edit"))

        self.assertEqual(checked_values(response, "availability_monday"), ["evening", "morning"])
        self.assertEqual(checked_values(response, "availability_friday"), ["night"])
        self.assertEqual(checked_values(response, "availability_tuesday"), [])

    # NEW from Sonia: new time slots and tasks are saved, and are still ticked after signing in again
    def test_availability_and_task_changes_persist_after_saving_and_reopening(self):
        data = profile_post_data(self.profile)
        data.update(
            availability_monday=["afternoon"],
            availability_sunday=["morning", "evening"],
            preferred_tasks=[str(self.frontend.pk)],
        )
        self.assertRedirects(self.save(data), url("done"))

        self.profile.refresh_from_db()
        self.assertEqual(self.profile.availability_monday, "Afternoon 12:00-18:00 (UTC)")
        self.assertEqual(
            self.profile.availability_sunday,
            "Morning 06:00-12:00 (UTC), Evening 18:00-24:00 (UTC)",
        )
        self.assertEqual(list(self.profile.preferred_tasks.all()), [self.frontend])

        response = self.reopen()
        self.assertEqual(checked_values(response, "availability_monday"), ["afternoon"])
        self.assertEqual(checked_values(response, "availability_sunday"), ["evening", "morning"])
        self.assertEqual(checked_values(response, "preferred_tasks"), [str(self.frontend.pk)])

    # NEW from Sonia: pressing Save without changing anything keeps every answer exactly the same
    def test_saving_without_changes_keeps_all_answers_and_selections(self):
        before = snapshot(self.profile)
        page = self.client.get(url("edit"))

        self.assertRedirects(self.save(page_post_data(page)), url("done"))
        self.assertEqual(snapshot(self.profile), before)

    # NEW from Sonia: unticking all time slots and tasks saves them as empty, other answers stay
    def test_clearing_availability_and_tasks_saves_empty_selections(self):
        data = profile_post_data(self.profile)
        for name in AVAILABILITY_FIELDS:
            data[name] = []
        data["preferred_tasks"] = []

        self.assertRedirects(self.save(data), url("done"))

        self.profile.refresh_from_db()
        for name in AVAILABILITY_FIELDS:
            self.assertEqual(getattr(self.profile, name), "", name)
        self.assertFalse(self.profile.preferred_tasks.exists())
        self.assertEqual(self.profile.age, 25)  # other answers untouched

        response = self.reopen()
        for name in AVAILABILITY_FIELDS + ["preferred_tasks"]:
            self.assertEqual(checked_values(response, name), [], name)

    # NEW from Sonia: a wrong value (e.g. age 150) shows an error and nothing is saved, not even the valid changes
    def test_invalid_input_shows_errors_and_leaves_the_profile_unchanged(self):
        before = snapshot(self.profile)
        bad_inputs = {
            "age too high": {"age": "150"},
            "age not a number": {"age": "abc"},
            "unknown commitment": {"commitment": "extreme"},
            "unknown time slot": {"availability_monday": ["brunch"]},
            "unknown task": {"preferred_tasks": ["99999"]},
        }
        for label, bad in bad_inputs.items():
            with self.subTest(label):
                data = profile_post_data(self.profile)
                data["gender"] = "female"  # a valid change that must not be saved either
                data.update(bad)

                response = self.save(data)
                self.assertEqual(response.status_code, 400)
                self.assertTrue(response.context["form"].errors)
                self.assertContains(response, "sp-errors", status_code=400)
                self.assertEqual(snapshot(self.profile), before)

    # NEW from Sonia: TEAM DECISION: a task switched off by staff is hidden and removed on the next save (what the code does today)
    def test_previously_selected_inactive_task(self):
        """TEAM DECISION: this checks what the code does today. An inactive task
        is hidden from the edit page and removed from the profile on the next save.
        If the team agreed on something else (for example, keep it), change this test."""
        self.testing.active = False
        self.testing.save()

        response = self.client.get(url("edit"))
        self.assertEqual(checked_values(response, "preferred_tasks"), [str(self.backend.pk)])
        self.assertNotContains(response, f'value="{self.testing.pk}" id="id_preferred_tasks')

        # Submitting the inactive task's ID by hand is rejected.
        data = profile_post_data(self.profile)  # still contains the inactive task
        self.assertEqual(self.save(data).status_code, 400)

        # Saving the page as shown drops the inactive task and keeps the active one.
        page = self.client.get(url("edit"))
        self.assertRedirects(self.save(page_post_data(page)), url("done"))
        self.profile.refresh_from_db()
        self.assertEqual(list(self.profile.preferred_tasks.all()), [self.backend])
