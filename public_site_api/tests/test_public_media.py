import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import app as public_api
from fastapi import HTTPException


class PublicMediaPathTests(unittest.TestCase):
    def test_public_news_media_allows_pdf_guides(self) -> None:
        self.assertTrue(public_api.public_media_path_allowed("manual.pdf", allow_documents=True))

    def test_document_extension_is_not_enabled_for_other_media_buckets(self) -> None:
        self.assertFalse(public_api.public_media_path_allowed("manual.pdf"))

    def test_pdf_path_rejects_private_or_traversal_segments(self) -> None:
        self.assertFalse(public_api.public_media_path_allowed("../manual.pdf", allow_documents=True))
        self.assertFalse(public_api.public_media_path_allowed(".tmb/manual.pdf", allow_documents=True))
        self.assertFalse(public_api.public_media_path_allowed("backup/manual.pdf", allow_documents=True))

    def test_guide_file_availability_checks_the_confined_upload_file(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            upload_directory = root / "upload" / "news"
            upload_directory.mkdir(parents=True)
            (upload_directory / "manual.pdf").write_bytes(b"local PDF fixture")

            with patch.object(public_api, "ROOT", root):
                self.assertTrue(public_api.public_guide_file_exists("manual.pdf"))
                self.assertFalse(public_api.public_guide_file_exists("missing.pdf"))
                self.assertFalse(public_api.public_guide_file_exists("../manual.pdf"))
                self.assertFalse(public_api.public_guide_file_exists("manual.docx"))

    def test_guide_file_availability_also_resolves_legacy_upload_file_bucket(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            file_bucket = root / "upload" / "file"
            file_bucket.mkdir(parents=True)
            pdf_path = file_bucket / "legacy-guide.pdf"
            pdf_path.write_bytes(b"legacy PDF fixture")

            with patch.object(public_api, "ROOT", root), patch.object(
                public_api, "one", side_effect=[{"id": 9}, {"id": 33}]
            ):
                self.assertTrue(public_api.public_guide_file_exists("legacy-guide.pdf"))
                response = public_api.get_public_guide_file("guide-slug", "legacy-guide.pdf")

            self.assertEqual(Path(response.path).resolve(), pdf_path.resolve())

    def test_guide_article_detail_reports_attachment_availability(self) -> None:
        attachments = [
            {"title": "Missing manual", "taptin": "missing.pdf"},
            {"title": "Present manual", "taptin": "present.pdf"},
        ]
        with patch.object(public_api, "one", return_value={"id": 7, "photo": ""}), patch.object(
            public_api, "rows", side_effect=[attachments, [], []]
        ), patch.object(public_api, "public_guide_file_exists", side_effect=[False, True]):
            response = public_api.get_article("guide-slug", type="huong-dan")

        self.assertEqual(
            [item["file_available"] for item in response["gallery"]],
            [False, True],
        )

    def test_backup_suffix_is_not_public(self) -> None:
        self.assertFalse(public_api.public_media_path_allowed("manual.pdf.bak", allow_documents=True))

    def test_guide_pdf_requires_published_article_attachment_and_local_file(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            upload_directory = root / "upload" / "news"
            upload_directory.mkdir(parents=True)
            guide_file = upload_directory / "manual.pdf"
            guide_file.write_bytes(b"local PDF fixture")

            with patch.object(public_api, "ROOT", root), patch.object(
                public_api, "one", side_effect=[{"id": 7}, {"id": 21}]
            ) as query:
                response = public_api.get_public_guide_file("public-guide", "manual.pdf")

            self.assertEqual(Path(response.path).resolve(), guide_file.resolve())
            self.assertEqual(response.media_type, "application/pdf")
            self.assertEqual(query.call_count, 2)

    def test_unreferenced_guide_pdf_returns_not_found(self) -> None:
        with patch.object(public_api, "one", return_value=None) as query:
            with self.assertRaises(HTTPException) as error:
                public_api.get_public_guide_file("private-guide", "manual.pdf")

        self.assertEqual(error.exception.status_code, 404)
        query.assert_called_once()

    def test_guide_pdf_rejects_path_segments_before_database_read(self) -> None:
        with patch.object(public_api, "one") as query:
            with self.assertRaises(HTTPException) as error:
                public_api.get_public_guide_file("public-guide", "../manual.pdf")

        self.assertEqual(error.exception.status_code, 404)
        query.assert_not_called()


if __name__ == "__main__":
    unittest.main()
