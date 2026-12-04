"""Indicateurs publics d'impact (agrégats uniquement, aucune donnée personnelle) et rapport
mensuel de transparence."""

import io
from decimal import Decimal

from django.core.files.base import ContentFile
from django.db.models import Count, Max, Sum

from apps.accounting.services import month_bounds
from apps.core.models import Department
from apps.draws.models import Order, Ticket
from apps.fund.models import Application, Disbursement, ProjectFollowUp, Story
from apps.prizes.models import Prize
from apps.wallet.models import LedgerEntry, LedgerLine

from .models import ImpactSnapshot, TransparencyReport

ZERO = Decimal("0")
FUNDED = [Application.Status.FUNDED, Application.Status.FOLLOW_UP, Application.Status.CLOSED]


def _sum(queryset, field) -> Decimal:
    return queryset.aggregate(s=Sum(field))["s"] or ZERO


def _fund_inflow(code: str, start=None, end=None) -> Decimal:
    lines = LedgerLine.objects.filter(account__code=f"fund:{code}")
    if start:
        lines = lines.filter(entry__created_at__gte=start, entry__created_at__lt=end)
    inflow = _sum(lines, "credit")
    reversals = _sum(lines.filter(entry__kind=LedgerEntry.Kind.ALLOCATION), "debit")
    return inflow - reversals


def _jobs(applications) -> int:
    """Emplois déclarés : dernier cumul déclaré par projet."""
    total = 0
    for application in applications:
        latest = (
            ProjectFollowUp.objects.filter(application=application, jobs_created__isnull=False)
            .order_by("-created_at")
            .values_list("jobs_created", flat=True)
            .first()
        )
        total += latest or 0
    return total


def compute_snapshot() -> ImpactSnapshot:
    paid_orders = Order.objects.filter(status=Order.Status.PAID)
    funded = Application.objects.filter(status__in=FUNDED)
    disbursed = Disbursement.objects.filter(status=Disbursement.Status.PAID)
    paid_prizes = Prize.objects.filter(status__in=[Prize.Status.CREDITED, Prize.Status.PAID])
    departments = []
    for department in Department.objects.filter(is_active=True):
        dep_funded = funded.filter(department=department)
        departments.append(
            {
                "code": department.code,
                "name": department.name,
                "tickets_sold": Ticket.objects.filter(pool__department=department)
                .exclude(status=Ticket.Status.REFUNDED)
                .count(),
                "fund_collected": str(_fund_inflow(department.code.lower())),
                "projects_funded": dep_funded.count(),
                "amount_disbursed": str(
                    _sum(disbursed.filter(application__department=department), "amount")
                ),
                "jobs_declared": _jobs(dep_funded),
            }
        )
    data = {
        "tickets_sold": Ticket.objects.exclude(status=Ticket.Status.REFUNDED).count(),
        "sales_total": str(_sum(paid_orders, "amount")),
        "fund_collected": str(
            sum((Decimal(d["fund_collected"]) for d in departments), ZERO)
            + _fund_inflow("national")
        ),
        "prizes_paid": str(_sum(paid_prizes, "amount")),
        "winners": paid_prizes.count(),
        "projects_funded": funded.count(),
        "amount_disbursed": str(_sum(disbursed, "amount")),
        "jobs_declared": _jobs(funded),
        "stories_published": Story.objects.filter(is_published=True).count(),
        "departments": departments,
    }
    return ImpactSnapshot.objects.create(data=data)


def latest_snapshot() -> ImpactSnapshot:
    return ImpactSnapshot.objects.first() or compute_snapshot()


def monthly_figures(month) -> dict:
    start, end = month_bounds(month)
    orders = Order.objects.filter(
        status__in=[Order.Status.PAID, Order.Status.REFUNDED], paid_at__gte=start, paid_at__lt=end
    )
    allocations = LedgerLine.objects.filter(
        entry__kind=LedgerEntry.Kind.ALLOCATION,
        entry__created_at__gte=start,
        entry__created_at__lt=end,
    )
    breakdown = {}
    for code in ("prize_provision", "taxes", "operations", "reserve"):
        lines = allocations.filter(account__code=code)
        breakdown[code] = str(_sum(lines, "credit") - _sum(lines, "debit"))
    fund_lines = allocations.filter(account__code__startswith="fund:")
    breakdown["fund"] = str(_sum(fund_lines, "credit") - _sum(fund_lines, "debit"))
    prizes = Prize.objects.filter(created_at__gte=start, created_at__lt=end)
    disbursed = Disbursement.objects.filter(
        status=Disbursement.Status.PAID, paid_at__gte=start, paid_at__lt=end
    )
    return {
        "month": f"{month:%Y-%m}",
        "orders": orders.count(),
        "sales": str(_sum(orders.filter(status=Order.Status.PAID), "amount")),
        "refunds": str(_sum(orders.filter(status=Order.Status.REFUNDED), "amount")),
        "allocation": breakdown,
        "prizes_awarded": str(_sum(prizes, "amount")),
        "prizes_count": prizes.count(),
        "fund_disbursed": str(_sum(disbursed, "amount")),
        "projects_paid": disbursed.aggregate(n=Count("application", distinct=True))["n"],
        "draws": prizes.aggregate(n=Count("draw", distinct=True))["n"],
        "last_draw": str(prizes.aggregate(m=Max("draw__draw_at"))["m"] or ""),
    }


def build_monthly_report(month) -> TransparencyReport:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

    month = month.replace(day=1)
    figures = monthly_figures(month)
    labels = {
        "prize_provision": "Prix",
        "fund": "Fonds LotoPreneur",
        "taxes": "Taxes",
        "operations": "Exploitation",
        "reserve": "Réserve",
    }
    buffer = io.BytesIO()
    styles = getSampleStyleSheet()
    rows = [
        ["Indicateur", "Montant / nombre"],
        ["Commandes de billets", str(figures["orders"])],
        ["Ventes (HTG)", figures["sales"]],
        ["Remboursements (HTG)", figures["refunds"]],
        *[[f"Ventilation — {labels[k]}", v] for k, v in figures["allocation"].items()],
        ["Gains attribués (HTG)", figures["prizes_awarded"]],
        ["Nombre de gains", str(figures["prizes_count"])],
        ["Versements du Fonds (HTG)", figures["fund_disbursed"]],
        ["Projets ayant reçu un versement", str(figures["projects_paid"])],
    ]
    SimpleDocTemplate(buffer, pagesize=A4, title=f"Transparence {figures['month']}").build(
        [
            Paragraph(f"Rapport de transparence — {month:%m/%Y}", styles["Title"]),
            Spacer(1, 12),
            Table(rows, colWidths=[300, 160]),
        ]
    )
    report, _created = TransparencyReport.objects.update_or_create(
        month=month, defaults={"data": figures}
    )
    report.pdf.save(f"transparence-{month:%Y-%m}.pdf", ContentFile(buffer.getvalue()), save=True)
    return report
