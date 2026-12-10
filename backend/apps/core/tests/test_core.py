import pytest
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.core.markdown import render_markdown
from apps.core.models import Department, MenuLink, Page, PlatformSettings, SiteSettings

pytestmark = pytest.mark.django_db


def test_ten_departments_are_seeded():
    assert Department.objects.count() == 10
    assert set(Department.objects.values_list("code", flat=True)) >= {"OUE", "NRD", "SDE"}


def test_singletons_have_one_row():
    first = SiteSettings.load()
    first.name = "Bòlèt Pwogrè"
    first.save()
    second = SiteSettings()
    second.save()
    assert SiteSettings.objects.count() == 1
    assert SiteSettings.load().pk == 1
    assert PlatformSettings.load().pk == 1


def test_publish_new_version_freezes_all_languages(superuser):
    page = Page.objects.get(slug="conditions-generales")
    page.body_fr = "Article 1"
    page.body_ht = "Atik 1"
    page.save()
    v1 = page.publish_new_version(user=superuser)
    page.body_fr = "Article 1 modifié"
    page.save()
    v2 = page.publish_new_version(user=superuser)
    assert (v1.number, v2.number) == (1, 2)
    assert v1.content["fr"]["body"] == "Article 1"
    assert v1.content["ht"]["body"] == "Atik 1"
    assert page.is_published and page.current_version == 2


def test_markdown_is_sanitized():
    html = render_markdown("**gras** <script>alert(1)</script> [lien](https://x.ht)")
    assert "<strong>gras</strong>" in html
    assert "<script>" not in html
    assert 'rel="noopener noreferrer"' in html


def test_health_ok(client):
    response = client.get("/health/")
    assert response.status_code == 200
    data = response.json()
    assert data["database"] == "ok"
    assert data["status"] == "ok"


def test_heartbeat_makes_celery_ok(client):
    from apps.core.tasks import heartbeat

    heartbeat.delay()
    assert client.get("/health/").json()["celery"] == "ok"


def test_config_api(api_client):
    site = SiteSettings.load()
    site.name = "LotoPreneur Test"
    site.save()
    platform = PlatformSettings.load()
    platform.enabled_payment_methods = ["moncash", "natcash"]
    platform.save()
    response = api_client.get("/api/v1/config/")
    assert response.status_code == 200
    data = response.json()
    assert data["site"]["name"] == "LotoPreneur Test"
    assert data["payment_methods"] == ["moncash", "natcash"]
    assert data["demo_mode"] is True  # APP_ENVIRONMENT par défaut = demo
    assert [lang["code"] for lang in data["languages"]] == ["fr", "ht", "en"]


def test_config_follows_accept_language(api_client):
    site = SiteSettings.load()
    site.tagline_fr = "Jouez, financez"
    site.tagline_ht = "Jwe, finanse"
    site.save()
    response = api_client.get("/api/v1/config/", HTTP_ACCEPT_LANGUAGE="ht")
    assert response.json()["site"]["tagline"] == "Jwe, finanse"
    response = api_client.get("/api/v1/config/", HTTP_ACCEPT_LANGUAGE="en")
    assert response.json()["site"]["tagline"] == "Jouez, financez"  # repli sur le français


def test_pages_api_only_lists_published(api_client):
    assert api_client.get("/api/v1/pages/").json() == []
    page = Page.objects.get(slug="a-propos")
    page.is_published = True
    page.body_fr = "# Qui sommes-nous"
    page.save()
    listing = api_client.get("/api/v1/pages/").json()
    assert [p["slug"] for p in listing] == ["a-propos"]
    detail = api_client.get("/api/v1/pages/a-propos/").json()
    assert "<h1>" not in detail["body_html"]  # h1 retiré par l'assainissement
    assert api_client.get("/api/v1/pages/faq/").status_code == 404


def test_api_error_format(api_client):
    response = api_client.get("/api/v1/pages/inexistante/")
    assert response.status_code == 404
    assert set(response.json()) == {"code", "message", "details"}


def test_departments_api(api_client):
    data = api_client.get("/api/v1/departments/").json()
    assert len(data) == 10
    assert data[0] == {"code": "ART", "name": "Artibonite"}


def test_web_pages_render_in_three_languages(client):
    MenuLink.objects.create(
        location="footer",
        label="À propos",
        label_ht="Konsènan nou",
        page=Page.objects.get(slug="a-propos"),
    )
    Page.objects.filter(slug="a-propos").update(is_published=True)
    assert "DÉMO" in client.get("/").content.decode()
    ht = client.get("/ht/").content.decode()
    assert "Konsènan nou" in ht
    assert 'lang="ht"' in ht
    assert client.get("/en/p/a-propos/").status_code == 200
    assert client.get("/p/faq/").status_code == 404


def test_admin_changes_are_audited(client, superuser):
    client.force_login(superuser)
    url = reverse("admin:core_platformsettings_change", args=[PlatformSettings.load().pk])
    form = client.get(url).context["adminform"].form
    data = {name: form.initial.get(name, "") for name in form.fields}
    data.update({"otp_required": "on", "enabled_languages": "[]", "enabled_payment_methods": "[]"})
    data = {k: v for k, v in data.items() if v is not None and v is not False}
    response = client.post(url, data)
    assert response.status_code == 302, response.context["adminform"].form.errors
    entry = AuditLog.objects.get(action="platformsettings.updated")
    assert entry.before == {"otp_required": False}
    assert entry.after == {"otp_required": True}
    assert entry.actor == superuser


def test_platform_settings_hidden_from_non_superuser(client, django_user_model):
    staff = django_user_model.objects.create_user("50937000002", "x", is_staff=True)
    client.force_login(staff)
    url = reverse("admin:core_platformsettings_change", args=[PlatformSettings.load().pk])
    assert client.get(url).status_code in (302, 403)
