import json
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from vietkey.ai import _request_pairs, format_vnd
from vietkey.learning import LearnedWords


class AiUsageTests(unittest.TestCase):
    def test_usd_cost_is_formatted_as_vietnamese_dong(self):
        self.assertEqual(format_vnd(1.0), "26.280 ₫")
        self.assertEqual(format_vnd(0.1), "2.628 ₫")

    def test_response_token_usage_is_saved_with_estimated_cost(self):
        response_body = {
            "status": "completed",
            "usage": {
                "input_tokens": 10000,
                "input_tokens_details": {"cached_tokens": 1000},
                "output_tokens": 2000,
            },
            "output": [
                {
                    "type": "message",
                    "content": [
                        {
                            "type": "output_text",
                            "text": json.dumps(
                                {
                                    "items": [
                                        {
                                            "previous": "phát",
                                            "following": "triển",
                                            "score": 0.9,
                                        }
                                    ]
                                }
                            ),
                        }
                    ],
                }
            ],
        }
        mock_response = MagicMock()
        mock_response.__enter__.return_value.read.return_value = json.dumps(
            response_body
        ).encode("utf-8")

        with tempfile.TemporaryDirectory() as temporary_directory:
            with patch.dict(os.environ, {"XDG_DATA_HOME": temporary_directory}):
                with patch("vietkey.ai.load_api_key", return_value="test-key"):
                    with patch(
                        "vietkey.ai.urllib.request.urlopen",
                        return_value=mock_response,
                    ):
                        items = _request_pairs("test", {}, purpose="seed")

                totals = LearnedWords().api_usage_totals()["seed"]

        self.assertEqual(len(items), 1)
        self.assertEqual(totals[:4], (1, 10000, 1000, 2000))
        self.assertAlmostEqual(totals[4], 0.00191)


if __name__ == "__main__":
    unittest.main()
