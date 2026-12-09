import hashlib

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.audit.models import AuditLog as AuditEntry
from apps.core.models import SiteSettings
from apps.releases import services
from apps.releases.models import AppRelease, version_key

pytestmark = pytest.mark.django_db

ANDROID_UA = "Mozilla/5.0 (Linux; Android 13; SM-A145F) AppleWebKit/537.36 Chrome/120 Mobile"
WEBVIEW_UA = "Mozilla/5.0 (Linux; Android 13; SM-A145F; wv) AppleWebKit/537.36 Chrome/120"
IPHONE_UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 Safari"
DESKTOP_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120"
APK = b"PK\x03\x04" + b"\x00" * 64


@pytest.fixture(autouse=True)
def media_root(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"


def default_release():
    return AppRelease.objects.get(platform="android", version="1.0.0")


def test_initial_android_release_points_to_latest_github_apk(settings):
    release = default_release()
    assert release.is_published
    assert release.external_url == settings.DEFAULT_ANDROID_DOWNLOAD_URL
    assert release.external_url.endswith("/releases/latest/download/lotopreneur.apk")


def test_unique_link_redirects_to_current_android_release_and_counts(client):
    response = client.get("/app/", HTTP_USER_AGENT=ANDROID_UA)
    assert response.status_code == 302
    assert response["Location"] == default_release().external_url
    assert client.get("/app/android/").status_code == 302
    assert default_release().download_count == 2


def test_uploaded_apk_becomes_current_with_fingerprint_and_audit(client, superuser):
    release = AppRelease(
        platform="android",
        version="1.1.0",
        build_number=2,
        file=SimpleUploadedFile("lotopreneur.apk", APK),
        is_published=True,
    )
    release.full_clean()
    services.save_release(release, superuser, changed_file=True)
    release.refresh_from_db()
    assert release.sha256 == hashlib.sha256(APK).hexdigest()
    assert release.file_size == len(APK)
    assert release.published_at is not None
    assert services.current_release("android") == release
    response = client.get("/app/android/")
    assert response["Location"] == release.file.url
    download = client.get(release.file.url)
    assert download.status_code == 200
    assert download["Content-Type"] == "application/vnd.android.package-archive"
    assert "attachment" in download["Content-Disposition"]
    entry = AuditEntry.objects.filter(action="app_release.created").latest("id")
    assert entry.after["sha256"] == release.sha256


def test_current_release_compares_versions_numerically_and_ignores_drafts(superuser):
    for version, published in (("1.9.0", True), ("1.10.0", True), ("2.0.0", False)):
        services.save_release(
            AppRelease(
                platform="android",
                version=version,
                external_url=f"https://example.org/{version}.apk",
                is_published=published,
            ),
            superuser,
        )
    assert version_key("1.10.0") > version_key("1.9.0")
    assert services.current_release("android").version == "1.10.0"
    draft = AppRelease.objects.get(version="2.0.0")
    assert draft.published_at is None


def test_unpublishing_falls_back_to_github(superuser, settings):
    release = default_release()
    release.is_published = False
    services.save_release(release, superuser)
    assert services.current_release("android") is None
    assert services.download_url("android") == settings.DEFAULT_ANDROID_DOWNLOAD_URL


def test_ios_without_release_goes_to_download_page(client):
    assert client.get("/app/ios/")["Location"] == "/telecharger/"
    assert client.get("/app/", HTTP_USER_AGENT=IPHONE_UA)["Location"] == "/telecharger/"
    assert client.get("/app/", HTTP_USER_AGENT=DESKTOP_UA)["Location"] == "/telecharger/"
    assert client.get("/app/windows/").status_code == 404


def test_ios_release_link(client, superuser):
    services.save_release(
        AppRelease(
            platform="ios",
            version="1.0.0",
            external_url="https://testflight.apple.com/join/abcd",
            is_published=True,
        ),
        superuser,
    )
    response = client.get("/app/", HTTP_USER_AGENT=IPHONE_UA)
    assert response["Location"] == "https://testflight.apple.com/join/abcd"


@pytest.mark.parametrize(
    ("platform", "file", "url", "field"),
    [
        ("android", None, "", "__all__"),
        ("android", "apk", "https://example.org/a.apk", "__all__"),
        ("ios", "apk", "", "file"),
    ],
)
def test_release_needs_exactly_one_source(platform, file, url, field):
    release = AppRelease(
        platform=platform,
        version="3.0.0",
        external_url=url,
        file=SimpleUploadedFile("a.apk", APK) if file else None,
    )
    with pytest.raises(ValidationError) as error:
        release.full_clean()
    assert field in error.value.message_dict


def test_fake_apk_and_bad_version_are_rejected():
    release = AppRelease(
        platform="android",
        version="v2",
        file=SimpleUploadedFile("lotopreneur.apk", b"<html>pas un apk</html>"),
    )
    with pytest.raises(ValidationError) as error:
        release.full_clean()
    assert {"file", "version"} <= set(error.value.message_dict)


def test_download_page_shows_versions_and_qr_code(client):
    response = client.get("/ht/telecharger/")
    assert response.status_code == 200
    html = response.content.decode()
    assert "1.0.0" in html
    assert "/app/android/" in html
    assert "data:image/svg+xml;base64," in html
    assert "http://testserver/app/" in html


def test_banner_follows_device_and_can_be_hidden(client):
    home = client.get("/", HTTP_USER_AGENT=ANDROID_UA).content.decode()
    assert 'class="app-banner"' in home and 'href="/app/android/"' in home
    desktop = client.get("/", HTTP_USER_AGENT=DESKTOP_UA).content.decode()
    assert 'href="/telecharger/"' in desktop
    assert 'class="app-banner"' not in client.get("/", HTTP_USER_AGENT=IPHONE_UA).content.decode()
    assert 'class="app-banner"' not in client.get("/", HTTP_USER_AGENT=WEBVIEW_UA).content.decode()

    response = client.get("/app/masquer/?next=/ht/")
    assert response["Location"] == "/ht/"
    assert client.cookies["app_banner"].value == "hidden"
    assert 'class="app-banner"' not in client.get("/", HTTP_USER_AGENT=ANDROID_UA).content.decode()


def test_banner_hide_rejects_external_redirects(client):
    assert client.get("/app/masquer/?next=https://evil.example/")["Location"] == "/"


def test_banner_disabled_and_custom_text(client):
    site = SiteSettings.load()
    site.app_banner_text = "Telechaje aplikasyon an!"
    site.save()
    assert (
        "Telechaje aplikasyon an!" in client.get("/", HTTP_USER_AGENT=ANDROID_UA).content.decode()
    )
    site.app_banner_enabled = False
    site.save()
    assert 'class="app-banner"' not in client.get("/", HTTP_USER_AGENT=ANDROID_UA).content.decode()


def test_config_api_exposes_unique_link_and_versions(client, superuser):
    services.save_release(
        AppRelease(
            platform="android",
            version="1.2.0",
            build_number=3,
            external_url="https://example.org/1.2.0.apk",
            is_published=True,
            min_os="Android 7.0",
        ),
        superuser,
    )
    for url in ("/api/v1/config/", "/api/v1/app-version/"):
        data = client.get(url).json()
        app = data.get("app", data)
        assert app["latest_version"] == "1.2.0"
        assert app["apk_url"] == "http://testserver/app/android/"
        assert app["android"]["build_number"] == 3
        assert app["ios"]["available"] is False
        assert app["download_page_url"] == "http://testserver/telecharger/"


def test_admin_creates_release_with_upload(client, superuser):
    client.force_login(superuser)
    assert client.get("/gestion/releases/apprelease/add/").status_code == 200
    response = client.post(
        "/gestion/releases/apprelease/add/",
        {
            "platform": "android",
            "version": "1.3.0",
            "build_number": 4,
            "is_published": "on",
            "file": SimpleUploadedFile("lotopreneur.apk", APK),
            "external_url": "",
            "min_os": "Android 7.0",
            "notes_fr": "Correctifs",
            "notes_ht": "Koreksyon",
            "notes_en": "Fixes",
        },
    )
    assert response.status_code == 302, response.content.decode()[:2000]
    release = AppRelease.objects.get(version="1.3.0")
    assert release.created_by == superuser
    assert release.sha256 == hashlib.sha256(APK).hexdigest()
    assert release.published_at <= timezone.now()
    assert client.get("/gestion/releases/apprelease/").status_code == 200
    client.post(f"/gestion/releases/apprelease/{release.pk}/delete/", {"post": "yes"})
    assert not AppRelease.objects.filter(pk=release.pk).exists()
    assert AuditEntry.objects.filter(action="app_release.deleted").exists()
