"""Logique des comptes : inscription, OTP, connexion, CGU, auto-exclusion, appareils."""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.audit.services import record
from apps.core.exceptions import BusinessError
from apps.core.models import Page, PageVersion, PlatformSettings
from apps.wallet.services import get_or_create_wallet

from . import roles
from .models import Device, OTPChallenge, TermsAcceptance
from .phone import normalize_phone
from .sms import SmsProviderError, get_sms_provider

User = get_user_model()

ACCEPTANCE_REQUIRED_KINDS = [Page.Kind.TERMS, Page.Kind.RULES]
SELF_EXCLUSION_DAYS = (7, 30, 90, 180, 365)


class AccountError(BusinessError):
    """Erreur métier des comptes (code stable, message traduit)."""


# --- CGU ------------------------------------------------------------------------------------


def current_terms_versions() -> list[PageVersion]:
    """Versions en vigueur des pages à accepter (CGU, Règlement), si elles sont publiées."""
    versions = []
    pages = Page.objects.filter(
        kind__in=ACCEPTANCE_REQUIRED_KINDS, is_published=True, current_version__gt=0
    )
    for page in pages:
        version = page.versions.filter(number=page.current_version).first()
        if version:
            versions.append(version)
    return versions


def terms_up_to_date(user) -> bool:
    required = {v.pk for v in current_terms_versions()}
    accepted = set(
        user.terms_acceptances.filter(page_version_id__in=required).values_list(
            "page_version_id", flat=True
        )
    )
    return required <= accepted


def accept_current_terms(user, ip_address=None) -> list[PageVersion]:
    versions = current_terms_versions()
    for version in versions:
        TermsAcceptance.objects.get_or_create(
            user=user, page_version=version, defaults={"ip_address": ip_address}
        )
    return versions


# --- OTP ------------------------------------------------------------------------------------


def send_otp(phone_number, purpose, *, user=None, language="fr") -> OTPChallenge:
    phone_number = normalize_phone(phone_number)
    provider = get_sms_provider()
    OTPChallenge.objects.filter(
        phone_number=phone_number, purpose=purpose, status=OTPChallenge.Status.PENDING
    ).update(status=OTPChallenge.Status.EXPIRED)
    try:
        ref = provider.send(phone_number, purpose, language)
    except SmsProviderError as exc:
        raise AccountError(
            "sms_unavailable", _("Le service SMS est momentanément indisponible."), 503
        ) from exc
    return OTPChallenge.objects.create(
        user=user,
        phone_number=phone_number,
        purpose=purpose,
        provider=provider.name,
        provider_ref=ref,
        expires_at=OTPChallenge.default_expiry(),
    )


def verify_otp(phone_number, code, purpose) -> OTPChallenge:
    phone_number = normalize_phone(phone_number)
    with transaction.atomic():
        challenge = (
            OTPChallenge.objects.select_for_update()
            .filter(phone_number=phone_number, purpose=purpose, status=OTPChallenge.Status.PENDING)
            .order_by("-created_at")
            .first()
        )
        if challenge is None or challenge.expires_at <= timezone.now():
            if challenge:
                challenge.status = OTPChallenge.Status.EXPIRED
                challenge.save(update_fields=["status"])
            raise AccountError("otp_expired", _("Code expiré. Demandez un nouveau code."))
        challenge.attempts += 1
        try:
            ok = get_sms_provider().check(phone_number, str(code).strip(), challenge.provider_ref)
        except SmsProviderError as exc:
            raise AccountError(
                "sms_unavailable", _("Le service SMS est momentanément indisponible."), 503
            ) from exc
        if ok:
            challenge.status = OTPChallenge.Status.VERIFIED
            challenge.verified_at = timezone.now()
        elif challenge.attempts >= settings.OTP_MAX_ATTEMPTS:
            challenge.status = OTPChallenge.Status.FAILED
        challenge.save(update_fields=["attempts", "status", "verified_at"])
    if not ok:
        raise AccountError("otp_invalid", _("Code incorrect."))
    return challenge


# --- Inscription ------------------------------------------------------------------------------


def tokens_for(user) -> dict:
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


@transaction.atomic
def register(
    *,
    phone_number,
    password,
    first_name,
    last_name,
    date_of_birth,
    department,
    preferred_language="fr",
    email="",
    accept_terms=False,
    ip_address=None,
):
    """Crée le compte joueur, son wallet et enregistre l'acceptation des CGU en vigueur."""
    phone_number = normalize_phone(phone_number)
    if User.objects.filter(phone_number=phone_number).exists():
        raise AccountError("phone_taken", _("Un compte existe déjà avec ce numéro."))
    versions = current_terms_versions()
    if versions and not accept_terms:
        raise AccountError(
            "terms_required", _("Vous devez accepter les conditions générales et le règlement.")
        )
    otp_required = PlatformSettings.load().otp_required
    user = User.objects.create_user(
        phone_number,
        password,
        first_name=first_name,
        last_name=last_name,
        email=email,
        date_of_birth=date_of_birth,
        department=department,
        preferred_language=preferred_language,
        is_active=not otp_required,
    )
    user.groups.add(Group.objects.get(name=roles.PLAYER))
    get_or_create_wallet(user)
    if versions:
        accept_current_terms(user, ip_address)
    record(
        "account.registered",
        obj=user,
        actor=user,
        after={"otp_required": otp_required, "department": department.code},
    )
    return user


def complete_registration(phone_number, code) -> "User":
    challenge = verify_otp(phone_number, code, OTPChallenge.Purpose.REGISTER)
    user = User.objects.get(phone_number=challenge.phone_number)
    user.is_active = True
    user.phone_verified_at = timezone.now()
    user.save(update_fields=["is_active", "phone_verified_at"])
    challenge.user = user
    challenge.save(update_fields=["user"])
    return user


# --- Connexion --------------------------------------------------------------------------------


def login(phone_number, password, *, ip_address=None) -> "User":
    """Vérifie les identifiants avec verrouillage après échecs répétés."""
    try:
        phone_number = normalize_phone(phone_number)
    except Exception as exc:
        raise AccountError(
            "invalid_credentials", _("Numéro ou mot de passe incorrect."), 401
        ) from exc
    user = User.objects.filter(phone_number=phone_number).first()
    if user is None:
        User().set_password(password)  # temps constant, limite l'énumération
        raise AccountError("invalid_credentials", _("Numéro ou mot de passe incorrect."), 401)
    if user.is_locked:
        raise AccountError(
            "account_locked", _("Compte verrouillé temporairement. Réessayez plus tard."), 423
        )
    if not user.check_password(password):
        user.failed_login_attempts += 1
        fields = ["failed_login_attempts"]
        if user.failed_login_attempts >= settings.LOGIN_MAX_FAILED_ATTEMPTS:
            user.locked_until = timezone.now() + timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
            user.failed_login_attempts = 0
            fields.append("locked_until")
            record("account.locked", obj=user, after={"ip": ip_address})
        user.save(update_fields=fields)
        raise AccountError("invalid_credentials", _("Numéro ou mot de passe incorrect."), 401)
    if not user.is_active:
        if user.phone_verified_at is None and PlatformSettings.load().otp_required:
            raise AccountError(
                "phone_not_verified", _("Vérifiez votre numéro avec le code reçu par SMS."), 403
            )
        raise AccountError("account_disabled", _("Ce compte est désactivé."), 403)
    if user.failed_login_attempts or user.locked_until:
        user.failed_login_attempts = 0
        user.locked_until = None
        user.save(update_fields=["failed_login_attempts", "locked_until"])
    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])
    return user


def register_device(user, device_id, *, platform="", app_version="", ip_address=None):
    if not device_id:
        return None
    device, _created = Device.objects.update_or_create(
        user=user,
        device_id=device_id[:128],
        defaults={
            "platform": platform[:20],
            "app_version": app_version[:20],
            "last_ip": ip_address,
        },
    )
    return device


def blacklist_all_tokens(user):
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


# --- Mot de passe oublié ---------------------------------------------------------------------


def request_password_reset(phone_number, language="fr"):
    """Envoie un code si le compte existe ; la réponse API reste identique dans tous les cas."""
    try:
        phone_number = normalize_phone(phone_number)
    except Exception:
        return
    user = User.objects.filter(phone_number=phone_number, is_active=True).first()
    if user:
        send_otp(phone_number, OTPChallenge.Purpose.PASSWORD_RESET, user=user, language=language)


@transaction.atomic
def confirm_password_reset(phone_number, code, new_password):
    challenge = verify_otp(phone_number, code, OTPChallenge.Purpose.PASSWORD_RESET)
    user = User.objects.get(phone_number=challenge.phone_number)
    user.set_password(new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    user.save(update_fields=["password", "failed_login_attempts", "locked_until"])
    blacklist_all_tokens(user)
    record("account.password_reset", obj=user, actor=user)
    return user


# --- Jeu responsable -------------------------------------------------------------------------


def set_self_exclusion(user, days: int):
    """Auto-exclusion : ne peut être que prolongée, jamais raccourcie."""
    if days not in SELF_EXCLUSION_DAYS:
        raise AccountError("invalid_period", _("Durée d'auto-exclusion invalide."))
    until = timezone.now() + timedelta(days=days)
    if user.self_excluded_until and user.self_excluded_until > until:
        raise AccountError(
            "exclusion_cannot_shorten",
            _("Une auto-exclusion en cours ne peut pas être raccourcie."),
        )
    user.self_excluded_until = until
    user.save(update_fields=["self_excluded_until"])
    record("account.self_excluded", obj=user, actor=user, after={"until": until.isoformat()})
    return until
