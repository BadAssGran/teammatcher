from django.contrib import messages
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from .forms import RegisterForm, UnlockForm, UpdateForm
from .models import DUPLICATE_ID_MESSAGE, LearnerCredential, SetupCode, StudentProfile

EDIT_SESSION_KEY = "learner_edit_profile_id"
INVALID_CODE = "That setup code is invalid or has already been used."


@require_safe
def start(request):
    return render(request, "profiles/start.html")


@never_cache
@require_http_methods(["GET", "POST"])
def register(request):
    form = RegisterForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        student_id = form.instance.student_id
        setup = SetupCode.objects.filter(student_id=student_id).first()
        if setup is None or not setup.check_code(form.cleaned_data["setup_code"]):
            form.add_error("setup_code", INVALID_CODE)
        else:
            try:
                with transaction.atomic():
                    # Claim the exact code that was checked. A concurrent submission
                    # or teacher replacement makes this update match no rows.
                    claimed = SetupCode.objects.filter(
                        pk=setup.pk, used_at__isnull=True, code_hash=setup.code_hash
                    ).update(used_at=timezone.now())
                    if claimed:
                        profile = form.save()
                        LearnerCredential.set_for(profile, form.cleaned_data["password"])
            except IntegrityError:
                if not StudentProfile.objects.filter(student_id=student_id).exists():
                    raise
                form.add_error("student_id", DUPLICATE_ID_MESSAGE)
            else:
                if claimed:
                    request.session.pop(EDIT_SESSION_KEY, None)
                    messages.success(request, "Profile created.", extra_tags="created")
                    return redirect("student_side:done")
                form.add_error("setup_code", INVALID_CODE)

    return render(
        request, "profiles/register.html", {"form": form, "mode": "register"},
        status=400 if form.errors else 200,
    )


@never_cache
@require_http_methods(["GET", "POST"])
def unlock(request):
    form = UnlockForm(request.POST if request.method == "POST" else None)
    if request.method == "POST":
        request.session.pop(EDIT_SESSION_KEY, None)
        if form.is_valid():
            profile = LearnerCredential.check_login(
                form.cleaned_data["student_id"], form.cleaned_data["password"]
            )
            if profile is not None:
                request.session.cycle_key()
                request.session[EDIT_SESSION_KEY] = profile.pk
                return redirect("student_side:edit")
            form.add_error(None, "That student ID and password don’t match.")

    return render(
        request, "profiles/unlock.html", {"form": form, "mode": "update"},
        status=400 if form.errors else 200,
    )


@never_cache
@require_http_methods(["GET", "POST"])
def edit(request):
    profile_id = request.session.get(EDIT_SESSION_KEY)
    profile = StudentProfile.objects.filter(pk=profile_id).first() if profile_id else None
    if profile is None:
        request.session.pop(EDIT_SESSION_KEY, None)
        return redirect("student_side:unlock")

    form = UpdateForm(request.POST if request.method == "POST" else None, instance=profile)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            form.save()
        request.session.pop(EDIT_SESSION_KEY, None)
        messages.success(request, "Profile updated.", extra_tags="updated")
        return redirect("student_side:done")

    return render(
        request, "profiles/edit.html", {"form": form, "mode": "update"},
        status=400 if form.errors else 200,
    )


@never_cache
@require_safe
def done(request):
    return render(request, "profiles/done.html")
