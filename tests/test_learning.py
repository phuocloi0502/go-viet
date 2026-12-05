import stat
import tempfile
import unittest
from pathlib import Path

from vietkey.learning import LearnedWords, match_case, normalize_word


class LearnedWordsTests(unittest.TestCase):
    def test_suggests_a_previously_learned_next_word(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            self.assertIsNone(model.suggest("phát"))

            model.record("phát", "triển")

            self.assertEqual(model.suggest("PHÁT"), "triển")

    def test_prefers_the_most_frequent_continuation(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
            model.record("go", "nhanh")
            model.record("go", "chậm")
            model.record("go", "nhanh")

            self.assertEqual(model.suggest("go"), "nhanh")

    def test_clear_removes_learned_pairs(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            model = LearnedWords(Path(temporary_directory) / "learning.sqlite3")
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


if __name__ == "__main__":
    unittest.main()
