"""Gabarits par défaut (ht, fr, en), modifiables dans le back-office."""

from django.db import migrations

# événement → canaux, puis (titre, message) en fr, ht, en.
TEMPLATES = {
    "deposit.confirmed": (
        ("push", "in_app"),
        ("Dépôt confirmé", "{amount} ont été ajoutés à votre LotoWallet."),
        ("Depo konfime", "Nou mete {amount} nan LotoWallet ou."),
        ("Deposit confirmed", "{amount} was added to your LotoWallet."),
    ),
    "order.paid": (
        ("in_app", "email"),
        ("Vos billets — {draw}",
         "Merci ! {quantity} billet(s) pour « {draw} » ({amount}) :\n{codes}\nBonne chance !"),
        ("Tikè ou yo — {draw}",
         "Mèsi ! {quantity} tikè pou « {draw} » ({amount}) :\n{codes}\nBòn chans !"),
        ("Your tickets — {draw}",
         "Thank you! {quantity} ticket(s) for “{draw}” ({amount}):\n{codes}\nGood luck!"),
    ),
    "draw.results": (
        ("push", "in_app"),
        ("Résultats : {draw}", "Les résultats de « {draw} » sont publiés. Consultez-les dans l'app."),
        ("Rezilta : {draw}", "Rezilta « {draw} » yo pibliye. Gade yo nan aplikasyon an."),
        ("Results: {draw}", "The results of “{draw}” are out. Check them in the app."),
    ),
    "draw.decision": (
        ("push", "in_app", "email"),
        ("{draw} : seuil non atteint",
         "Le nombre minimum de billets n'a pas été atteint pour « {draw} ». Décision : {decision}."),
        ("{draw} : kantite minimòm lan pa rive",
         "Kantite tikè minimòm lan pa t rive pou « {draw} ». Desizyon : {decision}."),
        ("{draw}: threshold not reached",
         "The minimum number of tickets was not reached for “{draw}”. Decision: {decision}."),
    ),
    "draw.cancelled": (
        ("push", "in_app", "email", "sms"),
        ("Tirage annulé : {draw}", "« {draw} » est annulé ({reason}). Vos billets : {outcome}."),
        ("Tiraj anile : {draw}", "« {draw} » anile ({reason}). Tikè ou yo : {outcome}."),
        ("Draw cancelled: {draw}", "“{draw}” is cancelled ({reason}). Your tickets: {outcome}."),
    ),
    "prize.won": (
        ("push", "in_app", "email", "sms"),
        ("Félicitations, vous avez gagné !",
         "Votre billet {ticket} gagne {amount} au tirage « {draw} ». {claim}"),
        ("Felisitasyon, ou genyen !",
         "Tikè {ticket} ou a genyen {amount} nan tiraj « {draw} ». {claim}"),
        ("Congratulations, you won!",
         "Your ticket {ticket} wins {amount} in the “{draw}” draw. {claim}"),
    ),
    "prize.cheque_ready": (
        ("push", "in_app", "sms"),
        ("Votre chèque est prêt",
         "Votre chèque de {amount} ({bank}) est prêt. Présentez votre pièce d'identité pour le retirer."),
        ("Chèk ou a pare",
         "Chèk {amount} ou a ({bank}) pare. Pote pyès idantite ou pou w vin pran l."),
        ("Your cheque is ready",
         "Your {amount} cheque ({bank}) is ready. Bring your ID to collect it."),
    ),
    "withdrawal.succeeded": (
        ("push", "in_app"),
        ("Retrait envoyé", "{amount} ont été envoyés au {recipient}."),
        ("Retrè a voye", "Nou voye {amount} nan {recipient}."),
        ("Withdrawal sent", "{amount} was sent to {recipient}."),
    ),
    "withdrawal.failed": (
        ("push", "in_app", "sms"),
        ("Retrait non abouti",
         "Le retrait de {amount} n'a pas abouti ({reason}). Le montant est revenu dans votre LotoWallet."),
        ("Retrè a pa pase",
         "Retrè {amount} an pa pase ({reason}). Lajan an retounen nan LotoWallet ou."),
        ("Withdrawal failed",
         "Your {amount} withdrawal failed ({reason}). The money is back in your LotoWallet."),
    ),
    "fund.application_submitted": (
        ("in_app", "email"),
        ("Candidature reçue : {project}", "Votre candidature « {project} » est enregistrée. {result}"),
        ("Nou resevwa kandidati a : {project}", "Kandidati « {project} » ou a anrejistre. {result}"),
        ("Application received: {project}", "Your application “{project}” is registered. {result}"),
    ),
    "fund.application_selected": (
        ("push", "in_app", "email"),
        ("Projet retenu : {project}",
         "Bonne nouvelle : « {project} » est retenu par le Fonds LotoPreneur pour {amount}."),
        ("Pwojè a chwazi : {project}",
         "Bon nouvèl : Fon LotoPreneur chwazi « {project} » pou {amount}."),
        ("Project selected: {project}",
         "Good news: “{project}” has been selected by the LotoPreneur Fund for {amount}."),
    ),
    "fund.application_rejected": (
        ("in_app", "email"),
        ("Candidature non retenue : {project}",
         "« {project} » n'a pas été retenu cette fois. Vous pourrez candidater aux prochains appels."),
        ("Kandidati a pa chwazi : {project}",
         "« {project} » pa t chwazi fwa sa a. Ou ka poze kandidati nan pwochen apèl yo."),
        ("Application not selected: {project}",
         "“{project}” was not selected this time. You can apply to future calls."),
    ),
    "fund.disbursement_paid": (
        ("push", "in_app", "email", "sms"),
        ("Versement reçu : {project}",
         "La tranche {tranche} de {amount} pour « {project} » a été envoyée sur votre numéro."),
        ("Ou resevwa yon vèsman : {project}",
         "Nou voye tranch {tranche} lan, {amount}, pou « {project} » sou nimewo ou."),
        ("Payment sent: {project}",
         "Instalment {tranche} of {amount} for “{project}” was sent to your number."),
    ),
    "admin.alert": (
        ("email", "push", "in_app"),
        ("[{site}] Alerte : {title}", "{message}"),
        ("[{site}] Alèt : {title}", "{message}"),
        ("[{site}] Alert: {title}", "{message}"),
    ),
}


def seed(apps, schema_editor):
    model = apps.get_model("notifications", "NotificationTemplate")
    for event, (channels, fr, ht, en) in TEMPLATES.items():
        for channel in channels:
            model.objects.update_or_create(
                event=event,
                channel=channel,
                defaults={
                    "subject": fr[0], "body": fr[1],
                    "subject_fr": fr[0], "body_fr": fr[1],
                    "subject_ht": ht[0], "body_ht": ht[1],
                    "subject_en": en[0], "body_en": en[1],
                },
            )


def unseed(apps, schema_editor):
    apps.get_model("notifications", "NotificationTemplate").objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [("notifications", "0001_initial")]

    operations = [migrations.RunPython(seed, unseed)]
