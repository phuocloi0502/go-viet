import stat
import tempfile
import unittest
from pathlib import Path

from vietkey.learning import LearnedWords, match_case, normalize_word


class LearnedWordsTests(unittest.TestCase):
    def test_one_off_pair_does_not_become_a_suggestion(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            self.assertIsNone(model.suggest("phát"))

            model.record("phát", "triển")

            self.assertIsNone(model.suggest("PHÁT"))

    def test_repeated_pair_becomes_a_suggestion(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            model.record("phát", "triển")
            model.record("phát", "triển")
            model.record("phát", "triển")

            self.assertEqual(model.suggest("PHÁT"), "triển")

    def test_accepted_pair_is_immediately_personalized(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            model.learn_suggestions(
                [{"previous": "phát", "following": "triển", "score": 0.8}],
                source="seed",
            )
            model.record("phát", "minh", accepted=True)

            self.assertEqual(model.suggest("phát"), "minh")

    def test_prefers_the_most_frequent_continuation(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            model.record("go", "nhanh")
            model.record("go", "chậm")
            model.record("go", "nhanh")
            model.record("go", "chậm")
            model.record("go", "nhanh")

            self.assertEqual(model.suggest("go"), "nhanh")

    def test_clear_removes_learned_pairs(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            model.record("phát", "triển")
            model.record("phát", "triển")

            model.clear()

            self.assertIsNone(model.suggest("phát"))

    def test_learned_data_file_is_private_to_the_user(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            model.record("phát", "triển")

            self.assertEqual(stat.S_IMODE(model.path.stat().st_mode), 0o600)

    def test_ignores_empty_or_nonword_pairs(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            model.record("phát", "")
            model.record("phát", "triển!")

            self.assertIsNone(model.suggest("phát"))

    def test_normalization_and_case_matching(self):
        self.assertEqual(normalize_word("Phát"), "phát")
        self.assertEqual(match_case("Phát", "triển"), "Triển")
        self.assertEqual(match_case("PHÁT", "triển"), "TRIỂN")

    def test_pending_batch_only_contains_repeated_or_accepted_pairs(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            model.record("một", "lần")
            self.assertEqual(model.take_pending_batch(), [])

            model.record("một", "lần")
            batch = model.take_pending_batch()
            self.assertEqual(len(batch), 1)
            self.assertEqual(batch[0]["count"], 2)

    def test_eligible_count_ignores_one_off_pairs(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            model.record("một", "lần")
            self.assertEqual(model.eligible_pending_count(), 0)

            model.record("một", "lần")
            self.assertEqual(model.eligible_pending_count(), 2)

            model.record("đã", "nhận", accepted=True)
            self.assertEqual(model.eligible_pending_count(), 3)

    def test_pending_pair_list_marks_pairs_that_are_ready(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            model.record("mới", "một")
            model.record("đúng", "cặp")
            model.record("đúng", "cặp")

            rows = model.pending_pairs()

            self.assertEqual(rows[0][:4], ("đúng", "cặp", 2, 0))
            self.assertTrue(rows[0][4])
            self.assertEqual(rows[1][:4], ("mới", "một", 1, 0))
            self.assertFalse(rows[1][4])

    def test_api_usage_records_and_summarizes_estimated_cost(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            model.record_api_usage(
                purpose="seed",
                model="gpt-6-luna",
                input_tokens=10000,
                cached_input_tokens=1000,
                output_tokens=2000,
                estimated_cost_usd=0.0019,
            )

            self.assertEqual(
                model.api_usage_totals()["seed"], (1, 10000, 1000, 2000, 0.0019)
            )
            self.assertEqual(len(model.api_usage_rows()), 1)

    def test_seed_and_profile_survive_clear_personal_history(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            model.learn_suggestions(
                [{"previous": "phát", "following": "triển", "score": 0.8}],
                source="seed",
            )
            model.record("phát", "minh", accepted=True)

            model.clear()

            self.assertEqual(model.suggest("phát"), "triển")

    def test_ai_refinement_filters_unreviewed_personal_pairs(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            for _ in range(3):
                model.record("phát", "sai")

            self.assertEqual(model.suggest("phát", ai_refined=True), None)

    def test_replacing_profile_can_remove_an_old_bad_candidate(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            model.learn_suggestions(
                [{"previous": "phát", "following": "sai", "score": 0.9}],
                source="profile",
            )
            model.learn_suggestions(
                [{"previous": "phát", "following": "triển", "score": 0.7}],
                source="profile",
                replace_previous={"phát"},
            )

            self.assertEqual(model.suggest("phát", ai_refined=True), "triển")


if __name__ == "__main__":
    unittest.main()
