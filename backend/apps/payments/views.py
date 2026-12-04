"""Pages web du paiement : retour PlopPlop (aussi interceptée par la WebView de l'app) et,
en démo uniquement, page de paiement simulée."""

from django.conf import settings
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from . import services
from .gateway import FakeGateway
from .models import Deposit


def payment_return(request):
    """`lien_retour` configuré chez PlopPlop. Le paramètre `statut` n'est jamais cru :
    l'état affiché vient de la vérification auprès de l'API."""
    reference = request.GET.get("refference_id") or request.GET.get("reference_id") or ""
    transaction_id = request.GET.get("id_transaction", "")
    deposit = None
    if reference:
        deposit = Deposit.objects.filter(reference=reference).first()
    elif transaction_id:
        deposit = Deposit.objects.filter(transaction_id=transaction_id).first()
    if deposit is not None:
        deposit = services.refresh_deposit(deposit)
    return render(request, "payments/return.html", {"deposit": deposit})


def _demo_only():
    if not settings.IS_DEMO_ENVIRONMENT:
        raise Http404


@require_http_methods(["GET", "POST"])
def demo_checkout(request, reference):
    """Simule la page de paiement PlopPlop (environnement démo uniquement)."""
    _demo_only()
    deposit = Deposit.objects.filter(reference=reference).first()
    if deposit is None:
        raise Http404
    if request.method == "POST":
        if request.POST.get("action") == "pay":
            FakeGateway().mark_paid(reference)
            services.confirm_deposit(deposit)
        return redirect(
            f"{reverse('payments:return')}?refference_id={reference}"
            f"&id_transaction={deposit.transaction_id}"
        )
    return render(request, "payments/demo_checkout.html", {"deposit": deposit})
