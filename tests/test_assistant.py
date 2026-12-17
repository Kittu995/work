import unittest

from assistant import AssistantError, parse_plan


class ParsePlanTests(unittest.TestCase):
    def test_accepts_valid_actions(self):
        response = (
            '{"actions":['
            '{"type":"open_url","url":"https://example.com"},'
            '{"type":"click","x":5,"y":8},'
            '{"type":"type_text","text":"hello"},'
            '{"type":"scroll","direction":"down","amount":2},'
            '{"type":"press_key","key":"space"}]}'
        )
        actions = parse_plan(response, (100, 100))
        self.assertEqual(len(actions), 5)

    def test_rejects_submission_and_unsupported_actions(self):
        response = '{"actions":[{"type":"press_key","key":"enter"}]}'
        with self.assertRaises(AssistantError):
            parse_plan(response, (100, 100))

    def test_rejects_out_of_bounds_click(self):
        response = '{"actions":[{"type":"click","x":100,"y":0}]}'
        with self.assertRaises(AssistantError):
            parse_plan(response, (100, 100))

    def test_rejects_credential_urls(self):
        response = '{"actions":[{"type":"open_url","url":"https://user:pass@example.com"}]}'
        with self.assertRaises(AssistantError):
            parse_plan(response, (100, 100))

    def test_rejects_unhashable_key_value(self):
        response = '{"actions":[{"type":"press_key","key":[]}]}'
        with self.assertRaises(AssistantError):
            parse_plan(response, (100, 100))

    def test_rejects_malformed_url(self):
        response = '{"actions":[{"type":"open_url","url":"http://["}]}'
        with self.assertRaises(AssistantError):
            parse_plan(response, (100, 100))

    def test_rejects_too_many_actions(self):
        response = '{"actions":[' + ",".join(
            '{"type":"press_key","key":"space"}' for _ in range(9)
        ) + "]}"
        with self.assertRaises(AssistantError):
            parse_plan(response, (100, 100))


if __name__ == "__main__":
    unittest.main()
