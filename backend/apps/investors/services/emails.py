import logging
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

from apps.investors.models import Digest
from apps.investors.services.intro_emails import get_active_legal_text

logger = logging.getLogger(__name__)



def send_digest_email(user, digest) -> bool:
    """Щотижневий дайджест інвестору (DE/EN) з Дисклеймером B. True, якщо лист пішов."""
    lang = user.preferred_language if user.preferred_language in ("de", "en") else "de"

    # ссылка с идентификатором дайджеста: по ней фронт отметит первое открытие (канал EMAIL)
    digest_url = f"{settings.FRONTEND_URL}/investor/feed?digest={digest.public_id}"

    n = digest.card_count
    subjects = {
        "de": f"StartShare: Neuer wöchentlicher Startup-Digest ({n} Teaser)",
        "en": f"StartShare: Your weekly startup digest ({n} teaser{'s' if n != 1 else ''})",
    }

    # Дисклеймер B из БД на языке получателя, как и остальные юридические тексты
    disclaimer_b = get_active_legal_text(code="B", language=lang)
    if not disclaimer_b:
        logger.error("Legal text B missing for lang=%s, digest=%s", lang, digest.pk)
        return False                      # письмо без обязательного дисклеймера не отправляем

    def name(obj):
        return (getattr(obj, f"name_{lang}", None) or obj.name_de) if obj else ""

    cards = []
    qs = (
        digest.cards
        .select_related("introduction__startup_profile__sector",
                        "introduction__startup_profile__stage",
                        "introduction__startup_profile__country",
                        "introduction__teaser")
        .prefetch_related("introduction__teaser__fields")
        .order_by("position")
    )
    for c in qs:
        sp = c.introduction.startup_profile
        fields = {f.field_name: f.final_text or f.ai_text or "" for f in c.introduction.teaser.fields.all()}
        cards.append({
            "position": c.position,
            "sector": name(sp.sector),
            "stage": name(sp.stage),
            "country": name(sp.country),
            "headline": fields.get("headline", ""),
            "reasons": c.match_reason_codes,
        })

    first_name = getattr(user, "first_name", None) or user.email.split("@")[0]
    context = {
        "first_name": first_name, "cards": cards, "card_count": n,
        "digest_url": digest_url, "disclaimer_b": disclaimer_b,
    }

    html = render_to_string(f"emails/digest_notification_{lang}.html", context)
    text = render_to_string(f"emails/digest_notification_{lang}.txt", context)

    try:
        msg = EmailMultiAlternatives(
            subject=subjects[lang], body=text,
            from_email=settings.DEFAULT_FROM_EMAIL, to=[user.email],
        )
        msg.attach_alternative(html, "text/html")
        msg.send(fail_silently=False)
    except Exception:
        logger.exception("Failed to send digest email, digest=%s", digest.pk)
        return False

    Digest.objects.filter(pk=digest.pk, sent_at__isnull=True).update(sent_at=timezone.now())
    logger.info("Digest email (%s) sent, digest=%s", lang, digest.pk)
    return True
        
        
