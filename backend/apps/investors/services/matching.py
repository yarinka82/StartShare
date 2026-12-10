from django.db import transaction
from django.utils import timezone
from apps.startups.models import StartupProfile
from apps.documents.models import Teaser
from apps.investors.models import Introduction, Mandate, DigestCard, Digest
import base64
from dataclasses import dataclass, field
from datetime import timedelta

from django.db.models import (
    BooleanField, Case, Exists, IntegerField, OuterRef, Prefetch, Q, Value, When,
)


NEW_DAYS = 7          # «Нове» = вышел в LIVE за последние 7 дней
PAGE_SIZE = 10


@dataclass
class FeedFilters:
    """Фильтры только сужают подборку внутри мандата, не расширяют."""
    sectors: list[str] = field(default_factory=list)
    stages: list[str] = field(default_factory=list)
    countries: list[str] = field(default_factory=list)
    only_new: bool = False
    only_digest: bool = False


@dataclass
class FeedPage:
    items: list
    next_cursor: str | None



def candidates_qs(mandate, *, digest=None, now=None):
    """Все стартапы, подходящие под жёсткие критерии мандата, без ответа инвестора."""
    now = now or timezone.now()
    if not mandate.country_codes:          # страна обязательна
        return StartupProfile.objects.none()

    # Исключаем только те пары, где инвестор уже ответил (SUGGESTED остаётся в пуле)
    answered = (
        Introduction.objects
        .filter(investor_profile=mandate.investor_profile)
        .exclude(status=Introduction.Status.SUGGESTED)
        .values("startup_profile_id")
    )
    approved = Teaser.objects.filter(
        startup_profile=OuterRef("pk"), status=Teaser.Status.APPROVED, is_current=True,
    )

    qs = (
        StartupProfile.objects.filter(
            status="LIVE",
            moderation_hidden_at__isnull=True,
            sector_id__in=mandate.sector_codes,
            country_id__in=mandate.country_codes,
        )
        .filter(Exists(approved))
        .exclude(id__in=answered)
    )
    if mandate.stage_codes:                # стадия необязательна: пусто = любая
        qs = qs.filter(stage_id__in=mandate.stage_codes)
    if mandate.check_min_eur is not None:
        qs = qs.filter(round_amount_eur__gte=mandate.check_min_eur)
    if mandate.check_max_eur is not None:
        qs = qs.filter(round_amount_eur__lte=mandate.check_max_eur)

    soft = (
        Case(When(business_model_id__in=mandate.business_model_codes, then=1),
             default=0, output_field=IntegerField())
        if mandate.business_model_codes else Value(0, output_field=IntegerField())
    )
    in_digest = (
        Exists(DigestCard.objects.filter(digest=digest, introduction__startup_profile=OuterRef("pk")))
        if digest else Value(False, output_field=BooleanField())
    )
    return qs.annotate(
        soft_match_count=soft,
        is_new=Case(When(went_live_at__gte=now - timedelta(days=NEW_DAYS), then=True),
                    default=False, output_field=BooleanField()),
        in_digest=in_digest,
    )



def build_reason_codes(mandate, startup) -> list[str]:
    codes = ["sector"]
    if mandate.stage_codes:                # без выбранных стадий причины «stage» нет
        codes.append("stage")
    codes += ["check_size", "country"]
    if mandate.business_model_codes and startup.business_model_id in mandate.business_model_codes:
        codes.append("business_model")
    return codes


def _encode(sp) -> str:
    return base64.urlsafe_b64encode(f"{sp.went_live_at.isoformat()}|{sp.id}".encode()).decode()


def _decode(cursor: str):
    ts, pk = base64.urlsafe_b64decode(cursor.encode()).decode().split("|")
    return ts, int(pk)



def get_feed_page(mandate, filters: FeedFilters | None = None, *, cursor=None,
                  limit=PAGE_SIZE, digest_enabled: bool = True) -> FeedPage:
    """Лента: все подходящие, новые сверху, курсорная пагинация (keyset по went_live_at, id)."""
    filters = filters or FeedFilters()
    # при выключенном дайджесте не ходим в таблицу дайджестов вообще
    digest = None
    if digest_enabled:
        digest = (Digest.objects.filter(investor_profile=mandate.investor_profile)
                  .order_by("-period_start").first())

    qs = candidates_qs(mandate, digest=digest)

    if filters.sectors:
        qs = qs.filter(sector_id__in=filters.sectors)
    if filters.stages:
        qs = qs.filter(stage_id__in=filters.stages)
    if filters.countries:
        qs = qs.filter(country_id__in=filters.countries)
    if filters.only_new:
        qs = qs.filter(is_new=True)
    if filters.only_digest and digest_enabled:
        qs = qs.filter(in_digest=True)

    qs = qs.order_by("-went_live_at", "-id")
    if cursor:
        ts, pk = _decode(cursor)
        qs = qs.filter(Q(went_live_at__lt=ts) | Q(went_live_at=ts, id__lt=pk))

    qs = qs.select_related("country", "sector", "stage", "business_model").prefetch_related(
        Prefetch(
            "teasers",
            queryset=Teaser.objects.filter(status=Teaser.Status.APPROVED, is_current=True)
                                   .prefetch_related("fields"),
            to_attr="current_teasers",
        )
    )

    rows = list(qs[: limit + 1])
    has_more = len(rows) > limit
    rows = rows[:limit]
    return FeedPage(items=rows, next_cursor=_encode(rows[-1]) if has_more and rows else None)


def pick_digest(mandate, limit=5):
    """Дайджест: топ-N из того же пула; больше мягких совпадений, потом свежее."""
    return list(
        candidates_qs(mandate)
        .order_by("-soft_match_count", "-went_live_at", "-id")
        .select_related("country", "sector", "stage", "business_model")[:limit]
    )



def save_weekly_digest(mandate, startups, week_start):
    now = timezone.now()
    with transaction.atomic():
        digest, created = Digest.objects.get_or_create(
            investor_profile=mandate.investor_profile, period_start=week_start,
            defaults={"card_count": len(startups)},
        )
        if not created:
            return digest                      # повторный запуск задачи безопасен
        for pos, sp in enumerate(startups, start=1):
            DigestCard.objects.create(
                digest=digest,
                introduction=ensure_introduction(mandate, sp),
                position=pos,
                match_reason_codes=build_reason_codes(mandate, sp),
                soft_match_count=sp.soft_match_count,
                profile_age_days=(now - sp.went_live_at).days,
            )
    return digest



def ensure_introduction(mandate, startup) -> Introduction:
    teaser = Teaser.objects.filter(
        startup_profile=startup, status=Teaser.Status.APPROVED, is_current=True
    ).first()
    if teaser is None:
        raise ValueError("no approved teaser")      # стартап не должен был попасть в пул
    intro, _ = Introduction.objects.get_or_create(
        investor_profile=mandate.investor_profile,
        startup_profile=startup,
        defaults={"teaser": teaser, "mandate": mandate, "status": Introduction.Status.SUGGESTED},
    )
    return intro


def find_matches_for_mandate(mandate: Mandate, limit: int = 5):
    """
    1. Відсікає за жорсткими фільтрами (SQL): сектор, стадія, країна, чек.
    2. Виключає стартапи, з якими інвестор уже має Introduction.
    3. Залишає лише стартапи із затвердженим актуальним тизером.
    4. Рахує soft_match_count та profile_age_days.
    5. Сортує: -soft_match_count -> profile_age_days.
    """
    investor_profile = mandate.investor_profile
    now = timezone.now()

    # Без обраних країн жорсткий фільтр не має сенсу
    if not mandate.country_codes:
        return []

    # 1. Стартапи, з якими інвестор уже контактував
    existing_intro_startup_ids = Introduction.objects.filter(
        investor_profile=investor_profile
    ).values("startup_profile_id")

    # 2. Затверджений актуальний сліпий тизер (перевірка прямо в SQL)
    approved_teasers = Teaser.objects.filter(
        startup_profile=OuterRef("pk"),
        status=Teaser.Status.APPROVED,
        is_current=True,
    )

    # 3. ЖОРСТКІ ФІЛЬТРИ (SQL)
    candidates_qs = (
        StartupProfile.objects.filter(
            status="LIVE",
            moderation_hidden_at__isnull=True,
            sector_id__in=mandate.sector_codes,
            country_id__in=mandate.country_codes,
        )
        .filter(Exists(approved_teasers))
        .exclude(id__in=existing_intro_startup_ids)
        .select_related("country", "sector", "stage", "business_model")
    )
    
    # Стадия необязательна: пустой список означает «любая стадия»
    if mandate.stage_codes:
        candidates_qs = candidates_qs.filter(stage_id__in=mandate.stage_codes)

    # Жорсткий фільтр за сумою чека (round_amount_eur)
    if mandate.check_min_eur is not None:
        candidates_qs = candidates_qs.filter(round_amount_eur__gte=mandate.check_min_eur)
    if mandate.check_max_eur is not None:
        candidates_qs = candidates_qs.filter(round_amount_eur__lte=mandate.check_max_eur)

    startups = list(candidates_qs)
    if not startups:
        return []

    # Тизери всіх кандидатів одним запитом (замість запиту на кожен стартап)
    teasers_by_startup = {}
    for teaser in Teaser.objects.filter(
        startup_profile_id__in=[s.id for s in startups],
        status=Teaser.Status.APPROVED,
        is_current=True,
    ).order_by("startup_profile_id", "-id"):
        teasers_by_startup.setdefault(teaser.startup_profile_id, teaser)

    scored_candidates = []

    # 4. М'ЯКІ КРИТЕРІЇ ТА СВІЖІСТЬ
    for startup in startups:
        teaser = teasers_by_startup.get(startup.id)
        if not teaser:  # страховка на випадок гонки між запитами
            continue

        # Жорсткі критерії пройдені, тому вони завжди є причинами збігу
        reason_codes = ["sector", "check_size", "country"]
        if mandate.stage_codes:
            reason_codes.insert(1, "stage")
        soft_count = 0

        # М'який критерій: бізнес-модель (+1 до soft_match_count)
        if mandate.business_model_codes and startup.business_model_id in mandate.business_model_codes:
            reason_codes.append("business_model")
            soft_count += 1

        # Свіжість профілю в днях
        age_days = (now - startup.created_at).days

        scored_candidates.append({
            "startup": startup,
            "teaser": teaser,  # обов'язково передаємо для Introduction!
            "match_reason_codes": reason_codes,
            "soft_match_count": soft_count,
            "profile_age_days": age_days,
        })

    # Сортуємо строго за ТЗ:
    # 1) За кількістю збігів м'яких критеріїв (більше -> вище)
    # 2) За свіжістю (менше днів -> вище)
    scored_candidates.sort(
        key=lambda x: (-x["soft_match_count"], x["profile_age_days"])
    )

    return scored_candidates[:limit]