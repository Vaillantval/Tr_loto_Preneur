import re
from unittest import mock

import pytest
import requests
from django.core import mail
from django.utils.translation import gettext_noop

from apps.notifications import services
from apps.notifications.channels import (
    FcmPushSender,
    PermanentError,
    PushResult,
    ResendEmailBackend,
    TransientError,
)
from apps.notifications.events import CHANNELS, EVENTS
from apps.notifications.models import (
    Notification,
    NotificationPreference,
    NotificationTemplate,
    PushToken,
)
from apps.notifications.services import Text, htg, notify, render

pytestmark = pytest.mark.django_db
VARIABLE = re.compile(r"\{(\w+)\}")


@pytest.fixture
def ht_player(make_player):
    user = make_player(preferred_language="ht", email="joueur@example.com")
    PushToken.objects.create(user=user, token="fid-1")
    return user


def by_channel(notifications):
    """Notifications par canal, relues en base (l'envoi a eu lieu après leur création)."""
    return {n.channel: Notification.objects.get(pk=n.pk) for n in notifications}


# --- Gabarits ----------------------------------------------------------------------------------


def test_every_event_has_templates_in_three_languages():
    for code, event in EVENTS.items():
        for channel in event.channels:
            template = NotificationTemplate.objects.get(event=code, channel=channel)
            fr_vars = set(VARIABLE.findall(template.subject_fr + template.body_fr))
            for lang in ("ht", "en"):
                text = getattr(template, f"subject_{lang}") + getattr(template, f"body_{lang}")
                assert text, (code, channel, lang)
                assert set(VARIABLE.findall(text)) == fr_vars, (code, channel, lang)
    assert {c for e in EVENTS.values() for c in e.channels} <= set(CHANNELS)


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("fr", "Félicitations, vous avez gagné !"),
        ("ht", "Felisitasyon, ou genyen !"),
        ("en", "Congratulations, you won!"),
    ],
)
def test_rendering_in_the_player_language(make_player, language, expected):
    user = make_player(preferred_language=language)
    claim = Text(gettext_noop("Le gain est déjà dans votre LotoWallet."))
    created = notify(
        "prize.won",
        user,
        {"amount": htg("2500"), "draw": "Tirage du dimanche", "ticket": "LP-1", "claim": claim},
    )
    in_app = by_channel(created)["in_app"]
    assert in_app.title == expected
    assert "2 500 HTG" in in_app.body and "LP-1" in in_app.body
    assert in_app.language == language
    if language == "ht":
        assert "Lajan an deja nan LotoWallet ou." in in_app.body
    if language == "en":
        assert "already in your LotoWallet" in in_app.body


def test_render_keeps_unknown_variables_and_no_attribute_access():
    assert render("{a} {b} {a.__class__}", {"a": 1}) == "1 {b} {a.__class__}"
    assert htg("12.5") == "12,50 HTG"


# --- Canaux, préférences, envoi ------------------------------------------------------------------


def test_channels_follow_available_targets(make_player, outboxes):
    user = make_player(email="")
    created = by_channel(notify("prize.won", user, {"amount": "1", "draw": "D", "ticket": "T"}))
    assert set(created) == {"in_app", "sms"}  # ni email ni appareil enregistré
    assert created["in_app"].status == Notification.Status.SENT
    assert created["sms"].status == Notification.Status.SENT
    assert outboxes["sms"][0]["to"] == user.phone_number


def test_all_channels_are_delivered(ht_player, outboxes):
    created = by_channel(
        notify(
            "prize.won",
            ht_player,
            {"amount": "1", "draw": "D", "ticket": "T", "claim": ""},
            data={"route": "/tickets"},
        )
    )
    assert set(created) == {"push", "in_app", "email", "sms"}
    assert all(n.status == Notification.Status.SENT for n in created.values())
    push = outboxes["push"][0]
    assert push["token"] == "fid-1" and push["data"]["route"] == "/tickets"
    assert mail.outbox[0].to == ["joueur@example.com"]
    assert mail.outbox[0].subject == "Felisitasyon, ou genyen !"


def test_preferences_apply_to_non_critical_events_only(ht_player):
    NotificationPreference.objects.create(user=ht_player, push=False, email=False, sms=False)
    plain = by_channel(
        notify("fund.application_selected", ht_player, {"project": "P", "amount": "1"})
    )
    assert set(plain) == {"in_app"}
    critical = by_channel(notify("withdrawal.failed", ht_player, {"amount": "1", "reason": "x"}))
    assert set(critical) == {"push", "in_app", "sms"}


def test_inactive_template_and_inactive_user(ht_player, make_player):
    NotificationTemplate.objects.filter(event="deposit.confirmed", channel="push").update(
        is_active=False
    )
    assert set(by_channel(notify("deposit.confirmed", ht_player, {"amount": "1"}))) == {"in_app"}
    inactive = make_player(is_active=False)
    assert notify("deposit.confirmed", inactive, {"amount": "1"}) == []
    assert notify("deposit.confirmed", None) == []


def test_transient_errors_are_retried_then_failed(ht_player):
    with mock.patch("apps.notifications.services.get_push_sender") as sender:
        sender.return_value.send.side_effect = TransientError("FCM indisponible")
        created = by_channel(notify("deposit.confirmed", ht_player, {"amount": "1"}))
    push = Notification.objects.get(pk=created["push"].pk)
    assert push.status == Notification.Status.FAILED
    assert push.attempts == services.MAX_ATTEMPTS
    assert push.error == "FCM indisponible"


def test_retry_succeeds_on_second_attempt(ht_player, outboxes):
    calls = []

    def flaky(tokens, title, body, data):
        calls.append(1)
        if len(calls) == 1:
            raise TransientError("timeout")
        return PushResult(len(tokens), [])

    with mock.patch("apps.notifications.services.get_push_sender") as sender:
        sender.return_value.send.side_effect = flaky
        created = by_channel(notify("deposit.confirmed", ht_player, {"amount": "1"}))
    push = Notification.objects.get(pk=created["push"].pk)
    assert push.status == Notification.Status.SENT and push.attempts == 2


def test_unregistered_devices_are_removed(ht_player):
    PushToken.objects.create(user=ht_player, token="fid-old")
    with mock.patch("apps.notifications.services.get_push_sender") as sender:
        sender.return_value.send.return_value = PushResult(1, ["fid-old"])
        notify("deposit.confirmed", ht_player, {"amount": "1"})
    assert list(PushToken.objects.values_list("token", flat=True)) == ["fid-1"]


def test_permanent_errors_are_not_retried(ht_player):
    with mock.patch("apps.notifications.services.send_mail", side_effect=PermanentError("422")):
        created = by_channel(
            notify(
                "order.paid", ht_player, {"quantity": 1, "draw": "D", "amount": "1", "codes": "C"}
            )
        )
    email = Notification.objects.get(pk=created["email"].pk)
    assert email.status == Notification.Status.FAILED and email.attempts == 1


def test_sms_provider_errors_are_transient(ht_player):
    from apps.accounts.sms import SmsProviderError

    with mock.patch(
        "apps.accounts.sms.ConsoleSmsProvider.send_text", side_effect=SmsProviderError("down")
    ):
        created = by_channel(notify("withdrawal.failed", ht_player, {"amount": "1", "reason": "x"}))
    assert Notification.objects.get(pk=created["sms"].pk).status == Notification.Status.FAILED


def test_device_removed_between_creation_and_delivery(ht_player):
    notification = Notification.objects.create(
        user=ht_player,
        event="deposit.confirmed",
        channel="push",
        language="ht",
        title="t",
        body="b",
    )
    PushToken.objects.all().delete()
    assert services.deliver(notification).status == Notification.Status.FAILED
    assert services.deliver(notification).status == Notification.Status.FAILED  # déjà traitée


def test_delivery_task_ignores_missing_notification():
    from apps.notifications.tasks import deliver_notification

    assert deliver_notification(999999) is None


# --- Fournisseurs réels (HTTP simulé) ------------------------------------------------------------


def _email():
    return mail.EmailMessage("Sujet", "Corps", "noreply@test", ["a@test"])


@pytest.mark.parametrize(
    ("status", "error"),
    [(200, None), (500, TransientError), (429, TransientError), (422, PermanentError)],
)
def test_resend_backend(settings, status, error):
    settings.RESEND_API_KEY = "re_test"
    response = mock.Mock(status_code=status, text="{}")
    with mock.patch("apps.notifications.channels.requests.post", return_value=response) as post:
        backend = ResendEmailBackend()
        if error:
            with pytest.raises(error):
                backend.send_messages([_email()])
        else:
            assert backend.send_messages([_email()]) == 1
    payload = post.call_args.kwargs["json"]
    assert payload["to"] == ["a@test"] and payload["subject"] == "Sujet"
    assert post.call_args.kwargs["headers"]["Authorization"] == "Bearer re_test"


def test_resend_network_error_and_fail_silently(settings):
    settings.RESEND_API_KEY = "re_test"
    with mock.patch(
        "apps.notifications.channels.requests.post", side_effect=requests.ConnectionError
    ):
        with pytest.raises(TransientError):
            ResendEmailBackend().send_messages([_email()])
        assert ResendEmailBackend(fail_silently=True).send_messages([_email()]) == 0
    html = mail.EmailMultiAlternatives("S", "texte", "f@test", ["a@test"])
    html.attach_alternative("<p>html</p>", "text/html")
    with mock.patch(
        "apps.notifications.channels.requests.post", return_value=mock.Mock(status_code=200)
    ) as post:
        ResendEmailBackend().send_messages([html])
    assert post.call_args.kwargs["json"]["html"] == "<p>html</p>"


def test_fcm_sender_targets_installation_ids():
    from firebase_admin import messaging

    ok = mock.Mock(success=True, exception=None)
    gone = mock.Mock(success=False, exception=messaging.UnregisteredError("gone"))
    response = mock.Mock(success_count=1, responses=[ok, gone])
    sender = FcmPushSender()
    with (
        mock.patch.object(FcmPushSender, "_firebase", return_value=None),
        mock.patch(
            "firebase_admin.messaging.send_each_for_multicast", return_value=response
        ) as send,
    ):
        result = sender.send(["fid-a", "fid-b"], "Titre", "Corps", {"route": "/", "n": 1})
    message = send.call_args.args[0]
    assert message.fids == ["fid-a", "fid-b"] and message.tokens is None
    assert message.data == {"route": "/", "n": "1"}
    assert result.sent == 1 and result.invalid == ["fid-b"]


def test_fcm_sender_transient_failures():
    from firebase_admin import exceptions, messaging

    sender = FcmPushSender()
    with mock.patch.object(FcmPushSender, "_firebase", return_value=None):
        with (
            mock.patch(
                "firebase_admin.messaging.send_each_for_multicast",
                side_effect=exceptions.UnavailableError("503"),
            ),
            pytest.raises(TransientError),
        ):
            sender.send(["fid-a"], "T", "B", {})
        failed = mock.Mock(success=False, exception=messaging.QuotaExceededError("quota"))
        with (
            mock.patch(
                "firebase_admin.messaging.send_each_for_multicast",
                return_value=mock.Mock(success_count=0, responses=[failed]),
            ),
            pytest.raises(TransientError),
        ):
            sender.send(["fid-a"], "T", "B", {})


def test_push_sender_selection(settings):
    from apps.notifications.channels import ConsolePushSender, get_push_sender

    assert isinstance(get_push_sender(), ConsolePushSender)
    settings.IS_DEMO_ENVIRONMENT = False
    settings.FIREBASE_CREDENTIALS_JSON = '{"type": "service_account"}'
    assert isinstance(get_push_sender(), FcmPushSender)


def test_twilio_transactional_sms(settings):
    from apps.accounts.sms import SmsProviderError, TwilioVerifyProvider

    settings.TWILIO_ACCOUNT_SID = "AC1"
    settings.TWILIO_AUTH_TOKEN = "tok"  # noqa: S105
    settings.TWILIO_VERIFY_SERVICE_SID = "VA1"
    settings.TWILIO_MESSAGING_SERVICE_SID = "MG1"
    provider = TwilioVerifyProvider()
    response = mock.Mock(status_code=201, json=lambda: {"sid": "SM1"})
    with mock.patch("apps.accounts.sms.requests.post", return_value=response) as post:
        assert provider.send_text("50937123456", "Bonjour") == "SM1"
    assert post.call_args.kwargs["data"]["To"] == "+50937123456"
    assert post.call_args.kwargs["data"]["MessagingServiceSid"] == "MG1"
    with (
        mock.patch("apps.accounts.sms.requests.post", return_value=mock.Mock(status_code=400)),
        pytest.raises(SmsProviderError),
    ):
        provider.send_text("50937123456", "x")
    with (
        mock.patch("apps.accounts.sms.requests.post", side_effect=requests.Timeout),
        pytest.raises(SmsProviderError),
    ):
        provider.send_text("50937123456", "x")
    settings.TWILIO_MESSAGING_SERVICE_SID = ""
    with pytest.raises(SmsProviderError):
        provider.send_text("50937123456", "x")


# --- API ----


def test_push_token_api(auth_client, player, make_player):
    response = auth_client.post(
        "/api/v1/me/push-token/", {"token": "fid-9", "platform": "android"}, format="json"
    )
    assert response.status_code == 201
    other = make_player()
    services.register_push_token(other, "fid-9")  # l'appareil change de compte
    assert PushToken.objects.get(token="fid-9").user == other
    services.register_push_token(player, "fid-9")
    assert (
        auth_client.delete("/api/v1/me/push-token/", {"token": "fid-9"}, format="json").status_code
        == 204
    )
    assert not PushToken.objects.exists()
    assert auth_client.post("/api/v1/me/push-token/", {}, format="json").status_code == 400


def test_in_app_notifications_api(auth_client, player):
    notify("deposit.confirmed", player, {"amount": "500 HTG"})
    notify("withdrawal.succeeded", player, {"amount": "100 HTG", "recipient": "••••3456"})
    data = auth_client.get("/api/v1/notifications/").json()
    assert data["unread"] == 2 and len(data["results"]) == 2
    first = data["results"][0]
    assert first["event"] == "withdrawal.succeeded" and first["is_read"] is False
    assert first["data"] == {"event": "withdrawal.succeeded"}
    auth_client.post(f"/api/v1/notifications/{first['id']}/read/")
    assert auth_client.get("/api/v1/notifications/").json()["unread"] == 1
    auth_client.post("/api/v1/notifications/read-all/")
    assert auth_client.get("/api/v1/notifications/").json()["unread"] == 0


def test_preferences_api(auth_client, player):
    assert auth_client.get("/api/v1/me/notification-preferences/").json() == {
        "push": True,
        "email": True,
        "sms": True,
    }
    response = auth_client.patch(
        "/api/v1/me/notification-preferences/", {"sms": False}, format="json"
    )
    assert response.json()["sms"] is False
    assert not NotificationPreference.objects.get(user=player).sms


def test_notifications_require_authentication(api_client):
    assert api_client.get("/api/v1/notifications/").status_code == 401
