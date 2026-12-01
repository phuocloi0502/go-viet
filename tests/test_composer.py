import unittest

from vietkey.composer import TelexComposer, compose


class TelexComposerTests(unittest.TestCase):
    def test_standard_and_flexible_telex(self):
        cases = {
            "ddooij": "đội",
            "dduowcj": "được",
            "dduocwj": "được",
            "laij": "lại",
            "laji": "lại",
            "ana": "ân",
            "toio": "tôi",
            "khonog": "không",
            "luoiwf": "lười",
            "buwowng": "bương",
            "duowng": "dương",
            "duongw": "dương",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(compose(raw), expected)

    def test_incremental_composition_updates_like_ibus_key_events(self):
        composer = TelexComposer()
        previews = [composer.insert(char) for char in "ddooij"]
        self.assertEqual(previews, ["d", "đ", "đo", "đô", "đôi", "đội"])

    def test_invalid_syllable_restore_does_not_use_english_word_list(self):
        self.assertEqual(compose("internet"), "internet")
        self.assertEqual(compose("readme"), "readme")

    def test_repeating_shape_key_escapes(self):
        cases = {
            "aaa": "aa",
            "aaaa": "aaa",
            "eee": "ee",
            "ooo": "oo",
            "ddd": "dd",
            "aw": "ă",
            "aww": "aw",
            "awww": "aww",
            "aaw": "ă",
            "aaww": "aw",
            "aaaw": "aaw",
            "uuw": "ưu",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(compose(raw), expected)

    def test_repeating_tone_key_escapes(self):
        cases = {
            "coss": "cos",
            "cosss": "coss",
            "cossss": "cosss",
            "toansz": "toan",
            "toanz": "toanz",
            "aaz": "âz",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(compose(raw), expected)

    def test_invalid_tone_on_closed_stop_coda_stays_literal(self):
        self.assertEqual(compose("toatf"), "toatf")


if __name__ == "__main__":
    unittest.main()
