from __future__ import annotations

import os

from social_providers.base import (
    ALL_SOCIAL_PLATFORMS,
    OAUTH_PLATFORMS,
    AccountInfo,
    ActionResult,
    CapabilitySet,
    FakeTestSocialProvider,
    MediaAssetRef,
    PublishPayload,
    PublishResult,
    SecretStr,
    SocialAccount,
    SocialAccountRecord,
    SocialHTTPResponse,
    SocialProvider,
    TokenResult,
    build_public_media_url,
    build_signed_public_media_url,
    env_bool,
    get_oauth_redirect_allowlist,
    get_social_media_public_base_url,
    get_verified_tiktok_prefixes,
    is_public_https_url,
    safe_download_public_image_bytes,
    safe_provider_chunk_put_request,
    safe_provider_json_request,
    validate_public_https_url,
)
from social_providers.facebook_page import FacebookPageProvider
from social_providers.tiktok import TikTokProvider, verify_tiktok_webhook_signature
from social_providers.zalo_oa import ZaloOAProvider, derive_zalo_oa_description, derive_zalo_oa_title
from social_security import SocialAPIError


def get_real_social_provider(platform: str) -> SocialProvider:
    clean = str(platform or "").strip().lower()
    if clean == "zalo_personal":
        raise SocialAPIError(
            status_code=409,
            code="manual_share_only",
            message="Zalo cá nhân chỉ hỗ trợ tạo gói chia sẻ thủ công, không hỗ trợ OAuth hoặc đăng tự động.",
            retryable=False,
            platform="zalo_personal",
        )
    if clean == "zalo_oa":
        return ZaloOAProvider()
    if clean == "facebook_page":
        return FacebookPageProvider()
    if clean == "tiktok":
        return TikTokProvider()
    raise SocialAPIError(
        status_code=404,
        code="unsupported_platform",
        message="Nền tảng mạng xã hội không được hỗ trợ.",
        retryable=False,
        platform=clean or None,
    )


def get_social_provider(platform: str) -> SocialProvider:
    clean = str(platform or "").strip().lower()
    if clean == "zalo_personal":
        raise SocialAPIError(
            status_code=409,
            code="manual_share_only",
            message="Zalo cá nhân chỉ hỗ trợ tạo gói chia sẻ thủ công, không hỗ trợ OAuth hoặc đăng tự động.",
            retryable=False,
            platform="zalo_personal",
        )
    if clean not in OAUTH_PLATFORMS:
        raise SocialAPIError(
            status_code=404,
            code="unsupported_platform",
            message="Nền tảng mạng xã hội không được hỗ trợ.",
            retryable=False,
            platform=clean or None,
        )
    if os.getenv("SOTA_SOCIAL_ENABLE_TEST_PROVIDER", "").strip().lower() == "true":
        return FakeTestSocialProvider(clean)
    return get_real_social_provider(clean)


__all__ = [
    "ALL_SOCIAL_PLATFORMS",
    "OAUTH_PLATFORMS",
    "AccountInfo",
    "ActionResult",
    "CapabilitySet",
    "FacebookPageProvider",
    "FakeTestSocialProvider",
    "MediaAssetRef",
    "PublishPayload",
    "PublishResult",
    "SecretStr",
    "SocialAccount",
    "SocialAccountRecord",
    "SocialHTTPResponse",
    "SocialProvider",
    "TikTokProvider",
    "TokenResult",
    "ZaloOAProvider",
    "build_public_media_url",
    "build_signed_public_media_url",
    "derive_zalo_oa_description",
    "derive_zalo_oa_title",
    "env_bool",
    "get_oauth_redirect_allowlist",
    "get_real_social_provider",
    "get_social_media_public_base_url",
    "get_social_provider",
    "get_verified_tiktok_prefixes",
    "is_public_https_url",
    "safe_provider_chunk_put_request",
    "safe_provider_json_request",
    "validate_public_https_url",
    "verify_tiktok_webhook_signature",
]
