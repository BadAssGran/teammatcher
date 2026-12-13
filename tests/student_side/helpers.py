"""Shared helpers for the learner-page tests (register / sign in / edit / done).

Not a test module itself (no ``test_`` prefix), so Django's runner won't collect it.
"""

import re

from django.forms import CheckboxSelectMultiple
from django.urls import reverse

from student_side.forms import AVAILABILITY_FIELDS, DETAIL_FIELDS, _split_slots
from student_side.models import LearnerCredential, StudentProfile

try:
    from student_side.forms import UNIVERSITY_EMAIL_DOMAIN as EMAIL_DOMAIN
except ImportError:  # use the university domain if forms.py doesn't define it
    EMAIL_DOMAIN = "student.german-uds.de"

STUDENT_ID = "s-123456"
STRONG_PASSWORD = "Correct-Horse-42"


# NEW from Sonia: turns a page name like "register" into its address, e.g. /student/new/
def url(name):
    return reverse(f"student_side:{name}")


# NEW from Sonia: builds the form data of a correct sign-up; pass a value to break one part of it
def registration_data(student_id=STUDENT_ID, email=None, password=STRONG_PASSWORD,
                      confirm=None, **extra):
    """POST data for a valid registration; override any part to break it."""
    if email is None:
        email = f"{student_id.strip().lower()}@{EMAIL_DOMAIN}"
    data = {
        "student_id": student_id,
        "email": email,
        "password": password,
        "password_confirm": password if confirm is None else confirm,
    }
    data.update(extra)
    return data


# NEW from Sonia: saves a learner profile plus a hashed password straight in the database, like a finished sign-up
def make_profile(student_id=STUDENT_ID, password=STRONG_PASSWORD, preferred_tasks=(), **fields):
    """Create a profile with a password, the way a finished registration leaves it."""
    profile = StudentProfile.objects.create(student_id=student_id, **fields)
    profile.preferred_tasks.set(preferred_tasks)
    LearnerCredential.set_for(profile, password)
    return profile


# NEW from Sonia: sends student ID and password to the sign-in page, like a learner pressing "Continue"
def sign_in(client, student_id=STUDENT_ID, password=STRONG_PASSWORD):
    return client.post(url("unlock"), {"student_id": student_id, "password": password})


# NEW from Sonia: builds edit-page form data from what is saved in the database (re-sends the saved answers)
def profile_post_data(profile):
    """Edit-page POST data that re-submits exactly what is saved for ``profile``."""
    profile = StudentProfile.objects.get(pk=profile.pk)
    data = {"student_id": profile.student_id}
    for name in AVAILABILITY_FIELDS:
        data[name] = _split_slots(getattr(profile, name))
    for name in DETAIL_FIELDS:
        value = getattr(profile, name)
        data[name] = "" if value is None else value
    data["preferred_tasks"] = [str(pk) for pk in profile.preferred_tasks.values_list("pk", flat=True)]
    return data


# NEW from Sonia: builds the form data a browser would send if the learner pressed Save without changing anything
def page_post_data(response):
    """POST data a browser would send for the page as rendered, without any change.

    Checkboxes are read from the HTML, so only the ticks the learner can see are
    sent. The student ID box is disabled on the edit page, and browsers don't
    send disabled inputs, so it is left out."""
    form = response.context["form"]
    data = {}
    for name, field in form.fields.items():
        if field.disabled:
            continue
        if isinstance(field.widget, CheckboxSelectMultiple):
            data[name] = checked_values(response, name, sort=False)
            continue
        value = form[name].value()
        data[name] = "" if value is None else value
    return data


# NEW from Sonia: copies everything stored for a profile (answers, tasks, password hash) so we can prove nothing changed
def snapshot(profile):
    """Everything stored for a profile, to prove that nothing changed."""
    profile = StudentProfile.objects.get(pk=profile.pk)
    data = {f.attname: getattr(profile, f.attname) for f in StudentProfile._meta.concrete_fields}
    data["preferred_tasks"] = sorted(profile.preferred_tasks.values_list("pk", flat=True))
    credential = LearnerCredential.objects.filter(profile=profile).first()
    data["password_hash"] = credential.password_hash if credential else None
    return data


# NEW from Sonia: finds every <input> tag in the page's HTML
def _inputs(html):
    return re.findall(r"<input\b[^>]*>", html)


# NEW from Sonia: lists the values of the ticked checkboxes with a given name in the page
def checked_values(response, name, sort=True):
    """Values of the ticked checkboxes called ``name`` in the page
    (sorted, or in page order like a browser sends them with sort=False)."""
    html = response.content.decode()
    values = []
    for tag in _inputs(html):
        if f'name="{name}"' in tag and re.search(r"\schecked(?=[\s>/=])", tag):
            values.append(re.search(r'value="([^"]*)"', tag).group(1))
    return sorted(values) if sort else values


# NEW from Sonia: finds the password boxes in the page, to check they come back empty
def password_inputs(response):
    return [tag for tag in _inputs(response.content.decode()) if 'type="password"' in tag]
