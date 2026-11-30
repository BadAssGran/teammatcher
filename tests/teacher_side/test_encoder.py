import unittest
from types import SimpleNamespace

import numpy as np

from teacher_side.matcher.encoder import (
    AVAILABILITY_FEATURE_COUNT,
    col_idx,
    encode_student,
)
from teacher_side.matcher.fitness_function import calculate_availability_score


class AvailabilityEncodingTests(unittest.TestCase):
    def test_night_slot_is_encoded_and_offsets_follow_availability(self):
        days = (
            "monday",
            "tuesday",
            "wednesday",
            "thursday",
            "friday",
            "saturday",
            "sunday",
        )
        student = SimpleNamespace(
            **{f"availability_{day}": "" for day in days},
            commitment="",
            educational_background="",
            professional_background="",
            age=None,
            gender="",
            experience_level="",
            lead_preference="",
            preferred_tasks=SimpleNamespace(
                values_list=lambda *args, **kwargs: []
            ),
        )
        student.availability_monday = "Night 00:00-06:00 (UTC)"
        student.availability_tuesday = "Night 00:00-06:00 (UTC)"

        encoded = encode_student(student, ["Task A", "Task B"])

        self.assertEqual(len(encoded), AVAILABILITY_FEATURE_COUNT + 2 + 7)
        self.assertEqual(
            np.flatnonzero(encoded[:AVAILABILITY_FEATURE_COUNT]).tolist(),
            [0, 4],
        )
        indices = col_idx(encoded.reshape(1, -1))
        self.assertEqual(indices.tasks_start, AVAILABILITY_FEATURE_COUNT)
        self.assertEqual(indices.idx_commit, AVAILABILITY_FEATURE_COUNT + 2)

    def test_three_shared_slots_give_a_perfect_score(self):
        team_matrix = np.zeros((2, AVAILABILITY_FEATURE_COUNT))
        team_matrix[:, :3] = 1

        self.assertEqual(calculate_availability_score(team_matrix, current_n=2), 1.0)
        team_matrix[:, 2] = 0
        self.assertAlmostEqual(
            calculate_availability_score(team_matrix, current_n=2),
            2 / 3,
        )
