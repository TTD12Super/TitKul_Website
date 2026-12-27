import unittest

import app as public_api


class PublicLocalizationTests(unittest.TestCase):
    def test_english_columns_fall_back_to_vietnamese_when_empty(self):
        self.assertEqual(
            public_api.localized_column("tenvi", "tenen", "en"),
            "COALESCE(NULLIF(TRIM(`tenen`), ''), NULLIF(TRIM(`tenvi`), ''))",
        )

    def test_vietnamese_selection_keeps_existing_column(self):
        self.assertEqual(public_api.localized_column("tenvi", "tenen", "vi"), "NULLIF(TRIM(`tenvi`), '')")

    def test_product_select_uses_fallback_for_english_text(self):
        query = public_api.product_select("en")
        self.assertIn("COALESCE(NULLIF(TRIM(`tenen`), ''), NULLIF(TRIM(`tenvi`), '')) AS title", query)
        self.assertIn("COALESCE(NULLIF(TRIM(`motaen`), ''), NULLIF(TRIM(`motavi`), '')) AS summary", query)


if __name__ == "__main__":
    unittest.main()
