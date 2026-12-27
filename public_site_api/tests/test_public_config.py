import unittest
from unittest.mock import patch

import app as public_api


class PublicConfigTests(unittest.TestCase):
    def test_public_config_reads_only_the_public_contact_view(self) -> None:
        with patch.object(public_api, "one", return_value={"hotline": "02877787972", "zalo": "0942429989"}) as query:
            result = public_api.public_config()

        query.assert_called_once_with("SELECT hotline, zalo FROM `titkul_public_api_config` LIMIT 1")
        self.assertEqual(result["hotline"], "02877787972")
        self.assertEqual(result["zalo"], "0942429989")


if __name__ == "__main__":
    unittest.main()
