import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import Request
from pydantic import ValidationError

import app as public_api


class PublicRegistrationTests(unittest.TestCase):
    def make_request(self, path: str) -> Request:
        return Request({
            "type": "http", "http_version": "1.1", "method": "POST", "scheme": "http",
            "path": path, "raw_path": path.encode(), "query_string": b"", "headers": [],
            "client": ("127.0.0.1", 12345), "server": ("localhost", 8102),
        })

    def test_consultation_maps_to_legacy_newsletter_fields(self) -> None:
        payload = public_api.RegistrationRequest(
            donvi="Trường Nguyễn Du",
            daidien="Nguyễn An",
            chucvu="Hiệu trưởng",
            diachi="TP.HCM",
            dienthoai="0901 234 567",
            email="an@example.com",
            soluong_hocsinh="800",
            soluong_canbo="42",
            dichvu=["Khác", "not-allowed"],
            dichvu_khac="Cổng thư viện",
            hinhthuc=["Demo trực tuyến"],
            ghichu="Xin liên hệ buổi sáng",
        )

        row = public_api.build_registration_newsletter(payload, created_at=123)

        self.assertEqual(row["type"], "dang-ky-tu-van")
        self.assertEqual(row["ten"], "Nguyễn An")
        self.assertEqual(row["chude"], "Trường Nguyễn Du")
        self.assertEqual(row["ngaytao"], 123)
        self.assertEqual((row["stt"], row["tinhtrang"], row["hienthi"]), (1, 0, 0))
        self.assertIn("Khác: Cổng thư viện", row["noidung"])
        self.assertIn("Demo trực tuyến", row["noidung"])
        self.assertNotIn("not-allowed", row["noidung"])

    def test_training_maps_required_schedule_and_service_list(self) -> None:
        payload = public_api.TrainingRequest(
            donvi="Trường Nguyễn Du",
            daidien="Nguyễn An",
            chucvu="Hiệu trưởng",
            diachi="TP.HCM",
            dienthoai="0901234567",
            soluong_hocsinh="800",
            soluong_canbo="42",
            dichvu=["Truy xuất nguồn gốc", "unknown"],
            thoigian_taphuan="2027-01-14",
            ghichu="Tập huấn tại trường",
        )

        row = public_api.build_training_newsletter(payload, created_at=456)

        self.assertEqual(row["type"], "dang-ky-tap-huan")
        self.assertEqual(row["email"], "")
        self.assertEqual(row["ngaytao"], 456)
        self.assertIn("14/01/2027", row["noidung"])
        self.assertIn("Truy xuất nguồn gốc", row["noidung"])
        self.assertNotIn("unknown", row["noidung"])

    def test_submission_text_is_escaped_before_legacy_storage(self) -> None:
        payload = public_api.RegistrationRequest(
            donvi="<img src=x onerror=alert(1)>",
            daidien="<script>alert(1)</script>",
            dienthoai="0901234567",
        )

        row = public_api.build_registration_newsletter(payload, created_at=1)

        self.assertEqual(row["chude"], "&lt;img src=x onerror=alert(1)&gt;")
        self.assertEqual(row["ten"], "&lt;script&gt;alert(1)&lt;/script&gt;")

    def test_payload_validators_reject_invalid_phone_email_and_calendar_date(self) -> None:
        with self.assertRaises(ValidationError):
            public_api.RegistrationRequest(donvi="Trường", daidien="Người gửi", dienthoai="abc")
        with self.assertRaises(ValidationError):
            public_api.RegistrationRequest(donvi="Trường", daidien="Người gửi", dienthoai="0901234567", email="invalid")
        with self.assertRaises(ValidationError):
            public_api.TrainingRequest(
                donvi="Trường", daidien="Người gửi", chucvu="Giáo viên", dienthoai="0901234567",
                soluong_hocsinh="10", soluong_canbo="2", thoigian_taphuan="2027-02-31",
            )

    def test_honeypot_returns_success_without_database_write(self) -> None:
        payload = public_api.RegistrationRequest(donvi="Trường", daidien="Người gửi", dienthoai="0901234567", website="bot")

        with patch.object(public_api, "insert_public_newsletter") as insert:
            result = public_api.create_registration(payload, self.make_request("/api/public/registration"))

        self.assertTrue(result["success"])
        insert.assert_not_called()

    def test_consultation_endpoint_uses_mocked_storage_and_mailer(self) -> None:
        payload = public_api.RegistrationRequest(donvi="Trường", daidien="Người gửi", dienthoai="0901234567")

        with patch.object(public_api, "enforce_registration_rate_limit") as rate_limit, \
                patch.object(public_api, "insert_public_newsletter") as insert, \
                patch.object(public_api, "notify_public_newsletter") as notify:
            result = public_api.create_registration(payload, self.make_request("/api/public/registration"))

        self.assertTrue(result["success"])
        rate_limit.assert_called_once_with("127.0.0.1")
        self.assertEqual(insert.call_args.args[0]["type"], "dang-ky-tu-van")
        self.assertEqual(notify.call_args.args[1], "Phiếu đăng ký dịch vụ TITKUL (QR)")

    def test_training_endpoint_uses_mocked_storage_and_mailer(self) -> None:
        payload = public_api.TrainingRequest(
            donvi="Trường", daidien="Người gửi", chucvu="Giáo viên", dienthoai="0901234567",
            soluong_hocsinh="20", soluong_canbo="4", thoigian_taphuan="2027-01-14",
        )

        with patch.object(public_api, "enforce_registration_rate_limit"), \
                patch.object(public_api, "insert_public_newsletter") as insert, \
                patch.object(public_api, "notify_public_newsletter") as notify:
            result = public_api.create_training_registration(payload, self.make_request("/api/public/training-registration"))

        self.assertTrue(result["success"])
        self.assertEqual(insert.call_args.args[0]["type"], "dang-ky-tap-huan")
        self.assertEqual(notify.call_args.args[1], "Phiếu đăng ký tập huấn TITKUL (QR)")

    def test_public_image_path_uses_existing_file_or_local_fallback(self) -> None:
        with TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            upload_file = root / "upload" / "news" / "existing photo.jpg"
            upload_file.parent.mkdir(parents=True)
            upload_file.write_bytes(b"image fixture")
            assets_file = root / "assets" / "fallback.png"
            assets_file.parent.mkdir(parents=True)
            assets_file.write_bytes(b"fallback fixture")

            with patch.object(public_api, "ROOT", root):
                self.assertEqual(
                    public_api.public_image_path("existing photo.jpg", "news", "/assets/fallback.png"),
                    "/upload/news/existing%20photo.jpg",
                )
                self.assertEqual(
                    public_api.public_image_path("missing.jpg", "news", "/assets/fallback.png"),
                    "/assets/fallback.png",
                )
                self.assertEqual(
                    public_api.public_image_path("../secret.jpg", "news", "/assets/fallback.png"),
                    "/assets/fallback.png",
                )
                self.assertEqual(
                    public_api.public_image_path("/assets/fallback.png", "news", "/assets/fallback.png"),
                    "/assets/fallback.png",
                )


if __name__ == "__main__":
    unittest.main()
