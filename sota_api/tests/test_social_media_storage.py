from __future__ import annotations

import io
import unittest
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import social_config_store
from social_media_storage import (
    R2StorageConfig,
    R2StorageConfigurationError,
    build_r2_public_media_url,
    ensure_16x9_image_bytes,
    get_r2_storage_config,
    is_16x9_aspect,
    upload_media_to_r2,
)


class MissingObjectError(Exception):
    response = {
        "Error": {"Code": "404"},
        "ResponseMetadata": {"HTTPStatusCode": 404},
    }


class FakeR2Client:
    def __init__(self, *, exists: bool = False) -> None:
        self.exists = exists
        self.head_calls: list[dict[str, str]] = []
        self.put_calls: list[dict[str, object]] = []

    def head_object(self, **kwargs: str) -> dict[str, str]:
        self.head_calls.append(kwargs)
        if not self.exists:
            raise MissingObjectError()
        return {}

    def put_object(self, **kwargs: object) -> dict[str, str]:
        self.put_calls.append(kwargs)
        return {}

    def generate_presigned_url(self, client_method: str, *, Params: dict[str, str], ExpiresIn: int) -> str:
        return f"https://0999216341c022f37969469ef696d992.r2.cloudflarestorage.com/{Params['Bucket']}/{Params['Key']}?X-Amz-Expires={ExpiresIn}"


class SocialMediaStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config_values = {
            "R2_ENDPOINT_URL": "https://0999216341c022f37969469ef696d992.r2.cloudflarestorage.com",
            "R2_BUCKET_NAME": "titkul-social-media",
            "R2_ACCESS_KEY_ID": "test-access-key-id-value",
            "R2_SECRET_ACCESS_KEY": "test-secret-access-key-value",
            "SOCIAL_MEDIA_PUBLIC_BASE_URL": "https://media.example.test",
        }

    def _mock_config(self):
        return patch(
            "social_media_storage.social_cfg",
            side_effect=lambda name: self.config_values.get(name, ""),
        )

    def test_config_is_disabled_when_no_r2_credentials_exist(self) -> None:
        with patch("social_media_storage.social_cfg", return_value=""):
            self.assertIsNone(get_r2_storage_config())

    def test_endpoint_and_bucket_can_be_saved_before_credentials(self) -> None:
        values = {
            "R2_ENDPOINT_URL": self.config_values["R2_ENDPOINT_URL"],
            "R2_BUCKET_NAME": self.config_values["R2_BUCKET_NAME"],
            "R2_ACCESS_KEY_ID": "",
            "R2_SECRET_ACCESS_KEY": "",
            "SOCIAL_MEDIA_PUBLIC_BASE_URL": "https://media.example.test",
        }
        with patch("social_media_storage.social_cfg", side_effect=lambda name: values.get(name, "")):
            self.assertIsNone(get_r2_storage_config())

    def test_partial_r2_configuration_is_rejected(self) -> None:
        values = dict(self.config_values)
        values["R2_SECRET_ACCESS_KEY"] = ""
        with patch("social_media_storage.social_cfg", side_effect=lambda name: values.get(name, "")):
            with self.assertRaises(R2StorageConfigurationError):
                get_r2_storage_config()

    def test_public_url_matches_object_key_for_r2_bucket(self) -> None:
        config = R2StorageConfig(
            endpoint_url=self.config_values["R2_ENDPOINT_URL"],
            bucket_name=self.config_values["R2_BUCKET_NAME"],
            access_key_id=self.config_values["R2_ACCESS_KEY_ID"],
            secret_access_key=self.config_values["R2_SECRET_ACCESS_KEY"],
            public_base_url=self.config_values["SOCIAL_MEDIA_PUBLIC_BASE_URL"],
        )
        self.assertEqual(
            build_r2_public_media_url("social", "image-1.jpg", config),
            "https://media.example.test/upload/social/image-1.jpg",
        )
        self.assertNotIn(self.config_values["R2_ACCESS_KEY_ID"], repr(config))
        self.assertNotIn(self.config_values["R2_SECRET_ACCESS_KEY"], repr(config))

    def test_missing_object_is_uploaded_to_expected_bucket_and_key(self) -> None:
        client = FakeR2Client(exists=False)
        with self._mock_config():
            uploaded = upload_media_to_r2(
                "social",
                "image-1.jpg",
                b"image-bytes",
                "image/jpeg",
                client_factory=lambda _config: client,
            )
        self.assertTrue(uploaded)
        self.assertEqual(client.head_calls, [{"Bucket": "titkul-social-media", "Key": "upload/social/image-1.jpg"}])
        self.assertEqual(len(client.put_calls), 1)
        self.assertEqual(client.put_calls[0]["Body"], b"image-bytes")
        self.assertEqual(client.put_calls[0]["ContentType"], "image/jpeg")

    def test_existing_object_is_not_uploaded_again(self) -> None:
        client = FakeR2Client(exists=True)
        with self._mock_config():
            uploaded = upload_media_to_r2(
                "social",
                "image-1.jpg",
                b"image-bytes",
                "image/jpeg",
                client_factory=lambda _config: client,
            )
        self.assertTrue(uploaded)
        self.assertEqual(client.put_calls, [])

    def test_saved_r2_credentials_are_encrypted_and_never_returned(self) -> None:
        access_key_id = "unit-test-access-key-id"
        secret_access_key = "unit-test-secret-access-key"
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "social-provider-config.enc"
            with (
                patch.object(social_config_store, "SOCIAL_CONFIG_PATH", config_path),
                patch.object(social_config_store, "_CACHE", {"mtime_ns": None, "data": {}}),
                patch.dict(os.environ, {"JWT_SECRET": "local-unit-test-secret-key-value-long-enough"}),
            ):
                response = social_config_store.save_social_provider_config(
                    {
                        "social_media_public_base_url": "https://media.example.test",
                        "r2_endpoint_url": self.config_values["R2_ENDPOINT_URL"],
                        "r2_bucket_name": self.config_values["R2_BUCKET_NAME"],
                        "r2_access_key_id": access_key_id,
                        "r2_secret_access_key": secret_access_key,
                    },
                    is_public_https_url_fn=lambda value: str(value).startswith("https://"),
                )
                storage_config = get_r2_storage_config()
                serialized_response = repr(response)
                encrypted_file = config_path.read_bytes()

        self.assertTrue(response["general"]["r2_storage"]["credentials_configured"])
        self.assertEqual(
            response["general"]["r2_storage"]["configured"],
            response["general"]["r2_storage"]["sdk_available"],
        )
        self.assertIsNotNone(storage_config)
        self.assertNotIn(access_key_id, serialized_response)
        self.assertNotIn(secret_access_key, serialized_response)
        self.assertNotIn(access_key_id.encode(), encrypted_file)
        self.assertNotIn(secret_access_key.encode(), encrypted_file)

    def test_presigned_url_used_when_public_domain_is_blank_or_ngrok(self) -> None:
        values = dict(self.config_values)
        values["SOCIAL_MEDIA_PUBLIC_BASE_URL"] = "https://navy-fade-motivate.ngrok-free.dev"
        with patch("social_media_storage.social_cfg", side_effect=lambda name: values.get(name, "")):
            cfg = get_r2_storage_config()
        self.assertIsNotNone(cfg)
        assert cfg is not None
        self.assertEqual(cfg.public_base_url, "")
        url = build_r2_public_media_url(
            "social",
            "image-1.jpg",
            cfg,
            client_factory=lambda _c: FakeR2Client(),
        )
        self.assertTrue(
            url.startswith(
                "https://0999216341c022f37969469ef696d992.r2.cloudflarestorage.com/titkul-social-media/upload/social/image-1.jpg?"
            )
        )

    def test_already_16x9_image_is_kept_untouched(self) -> None:
        buf = io.BytesIO()
        Image.new("RGB", (1280, 720), (20, 90, 160)).save(buf, format="JPEG", quality=90)
        original = buf.getvalue()
        out_bytes, reshaped, w, h = ensure_16x9_image_bytes(original)
        self.assertFalse(reshaped)
        self.assertEqual(out_bytes, original)
        self.assertEqual((w, h), (1280, 720))

    def test_non_16x9_images_are_reshaped_to_16x9(self) -> None:
        for src_size in ((800, 800), (720, 1280), (2000, 500)):
            buf = io.BytesIO()
            Image.new("RGBA", src_size, (220, 80, 40, 255)).save(buf, format="PNG")
            out_bytes, reshaped, w, h = ensure_16x9_image_bytes(buf.getvalue())
            self.assertTrue(reshaped, f"Expected {src_size} to be reshaped to 16:9")
            self.assertTrue(is_16x9_aspect(w, h), f"Expected 16:9 dimensions, got {(w, h)}")
            with Image.open(io.BytesIO(out_bytes)) as verified:
                self.assertEqual(verified.format, "JPEG")
                self.assertEqual(verified.size, (w, h))


if __name__ == "__main__":
    unittest.main()
