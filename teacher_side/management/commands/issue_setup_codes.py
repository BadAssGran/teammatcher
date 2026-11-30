import csv
import os
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, transaction

from student_side.models import (
    LearnerCredential,
    SetupCode,
    is_valid_student_id,
    normalize_student_id,
)


class Command(BaseCommand):
    help = "Issue learner setup codes from a CSV with a student_id column."

    def add_arguments(self, parser):
        parser.add_argument("roster", type=Path)
        parser.add_argument("--output", required=True, type=Path)
        parser.add_argument(
            "--replace",
            action="store_true",
            help="Replace unused codes for learners who do not have a password.",
        )

    def handle(self, *args, **options):
        roster = options["roster"]
        output = options["output"]
        try:
            student_ids = self.read_roster(roster)
        except (OSError, UnicodeError, csv.Error) as exc:
            raise CommandError(f"Could not read roster: {exc}") from exc

        issued = 0
        skipped = 0
        created_output = False
        try:
            with transaction.atomic():
                # Exclusive creation protects previous exports and the input roster.
                with open(
                    output, "x", encoding="utf-8", newline="",
                    opener=lambda path, flags: os.open(path, flags, 0o600),
                ) as handle:
                    created_output = True
                    writer = csv.writer(handle)
                    writer.writerow(["student_id", "setup_code"])
                    for student_id in sorted(student_ids):
                        if LearnerCredential.objects.filter(
                            profile__student_id=student_id
                        ).exists():
                            skipped += 1
                            continue
                        setup, created = SetupCode.objects.select_for_update().get_or_create(
                            student_id=student_id
                        )
                        if not created and setup.used_at is None and not options["replace"]:
                            skipped += 1
                            continue
                        writer.writerow([student_id, SetupCode.issue(student_id)])
                        issued += 1
        except Exception as exc:
            if created_output:
                output.unlink()
            if isinstance(exc, (OSError, DatabaseError, csv.Error)):
                raise CommandError(f"Could not issue setup codes: {exc}") from exc
            raise

        self.stdout.write(f"Issued {issued} setup code(s), skipped {skipped}. Output: {output}")

    @staticmethod
    def read_roster(path):
        student_ids = set()
        errors = []
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, strict=True)
            if not reader.fieldnames or reader.fieldnames.count("student_id") != 1:
                raise CommandError("Roster must contain exactly one student_id column.")
            for row in reader:
                raw_id = row["student_id"]
                if raw_id is None or None in row:
                    errors.append(f"Line {reader.line_num}: incorrect column count.")
                    continue
                student_id = normalize_student_id(raw_id)
                if not is_valid_student_id(student_id):
                    errors.append(f"Line {reader.line_num}: expected an ID like s-123456.")
                elif student_id in student_ids:
                    errors.append(f"Line {reader.line_num}: duplicate student ID {student_id}.")
                else:
                    student_ids.add(student_id)
        if errors:
            raise CommandError("Invalid roster:\n" + "\n".join(errors))
        if not student_ids:
            raise CommandError("Roster contains no student IDs.")
        return student_ids
