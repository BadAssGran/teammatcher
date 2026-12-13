# Team Matcher – notes for Claude Code

Django project. Students fill in a profile at `/student/`; teachers match teams on `teacher_side`.

## My part: learner forms and interface (Teammate 3)
I own the learner-facing pages. My teammates own the backend (views, URLs, models, credentials).
This folder is my teammates' branch with my part added. It has no Git history yet.

### Files that are mine (new)
- `student_side/templates/profiles/`: `student_base.html`, `start.html`, `register.html`,
  `unlock.html`, `edit.html`, `done.html`
- `student_side/templates/profiles/partials/`: `error_summary.html`, `field.html`,
  `profile_sections.html`, `slot_icon.html`, `lost_credentials.html`
- `app_teammatcher/static/js/student_profile.js`

### Shared files I changed
- `student_side/forms.py`: I added `AccessibleFormMixin`, `RegisterForm`, `UnlockForm`, `UpdateForm`
  at the bottom, and imported `is_valid_student_id` / `normalize_student_id` from `models.py`.
  The team's `StudentProfileForm` is unchanged.
- `app_teammatcher/static/css/style.css`: `.sp-*` styles appended at the end only.
- `README.md`: the "Student" section of the user guide.

### Files I deleted (unused)
`profiles/student_profile_form.html`, `profiles/thanks.html`, `profiles/includes/availability_field.html`

## Rules for working here
- Do NOT change my teammates' code: `student_side/views.py`, `urls.py`, `models.py`, `admin.py`,
  migrations, `teacher_side/`, settings, or `StudentProfileForm`. If a change there seems needed,
  explain it and ask me first.
- Do NOT write tests: a teammate writes the tests for the learner pages.
- Keep the team's decisions: no setup codes (removed in migration 0008); student IDs look like
  `s-12345`; all profile answers are optional; passwords stored only via `LearnerCredential`.
- Password values must never be rendered back into a page (`render_value=False`).

## How the pages connect
URL names (namespace `student_side`): `start` → `register` or `unlock` → `edit` → `done`.
Views render `profiles/<name>.html`; invalid forms re-render with HTTP 400 and the error summary.
`done.html` shows "created" or "updated" based on the message's `extra_tags`.

## Run
```
python manage.py migrate
python manage.py runserver   # then open http://127.0.0.1:8000/student/
```
