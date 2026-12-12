import csv

from django.contrib import admin
from django.http import HttpResponse

from .models import StudentProfile, Task


def _export_profiles(queryset, filename):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    writer.writerow([
        "Student ID",
        "Commitment",
        "Experience level",
        "Lead preference",
        "Tasks",
    ])

    for profile in queryset.prefetch_related("preferred_tasks"):
        writer.writerow([
            profile.student_id,
            profile.commitment,
            profile.experience_level,
            profile.lead_preference,
            ", ".join(task.name for task in profile.preferred_tasks.all()),
        ])

    return response


@admin.action(description="Download selected profiles (CSV)", permissions=["view"])
def export_selected_profiles(modeladmin, request, queryset):
    return _export_profiles(queryset, "selected_profiles.csv")


@admin.action(description="Download ALL profiles (CSV)", permissions=["view"])
def export_all_profiles(modeladmin, request, queryset):
    return _export_profiles(modeladmin.get_queryset(request), "all_profiles.csv")


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ("student_id", "commitment", "experience_level", "lead_preference")
    actions = [export_selected_profiles, export_all_profiles]


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("name", "active")
