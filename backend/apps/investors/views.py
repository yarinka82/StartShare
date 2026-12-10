from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from rest_framework import status
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import LegalDocument, LegalDocumentCode, UserConsent
from apps.analytics.events import track
from apps.analytics.models import EventName
from apps.investors.services.intro_emails import send_intro_request_to_startup
from apps.investors.services.mandate import _card_dto, _current_mandate
from apps.investors.services.matching import (
    PAGE_SIZE,
    FeedFilters,
    candidates_qs,
    ensure_introduction,
    get_feed_page,
)
from common.models import Country, PlatformConfig
from apps.investors.models import DeclineReason

from .models import Digest, DigestCard, Introduction, InvestorProfile, Mandate, MandateSource
from .permissions import IsConfirmedInvestor, IsVerifiedInvestor, is_status_confirmed
from .serializers import (
    ConfirmStatusSerializer,
    InvestorProfileSerializer,
    MandateOutSerializer,
    MandateSerializer,
    RespondSerializer,
)
from .services import intros as intro_service
from .services.intro_state_machine import InvalidTransition, transition_introduction
from .validators import validate_investor_message

# Актуальный список полей новой модели
MANDATE_FIELDS = (
    "sector_codes",
    "stage_codes",
    "country_codes",
    "business_model_codes",
    "check_min_eur",
    "check_max_eur",
)


def snapshot(data_or_instance) -> dict:
    """
    Приводит параметры мандата (из модели или словаря) к каноническому виду для сравнения.
    Списки сортируются, Decimal форматируются в строки с 2 знаками.
    """
    out = {}
    is_model = isinstance(data_or_instance, Mandate)

    for field in MANDATE_FIELDS:
        val = getattr(data_or_instance, field) if is_model else data_or_instance.get(field)

        if field.startswith("check_"):
            # Приводим к строке вида '10000.00'
            out[field] = f"{Decimal(str(val)):.2f}" if val is not None else "0.00"
        else:
            # Сортируем списки кодов, чтобы сравнение ['AI', 'B2B'] == ['B2B', 'AI'] было равным
            out[field] = sorted(list(val)) if val else []

    return out


def build_state(user) -> dict:
    """Формирует текущее состояние инвестора: подтверждение Текста C, профиль и активный мандат."""
    # импорт внутри функции: сериализатор профиля может импортировать этот модуль
    from .serializers import InvestorProfileSerializer  # поправь путь на свой

    consent = (
        UserConsent.objects.filter(
            user=user,
            context=UserConsent.Context.INVESTOR_STATUS,
        )
        .order_by("accepted_at")
        .first()
    )

    # Ищем профиль и его текущий активный мандат
    profile = getattr(user, "investor_profile", None)
    mandate = (
        Mandate.objects.filter(investor_profile=profile, is_current=True).first()
        if profile
        else None
    )

    return {
        "status_confirmed": consent is not None,
        "status_confirmed_at": consent.accepted_at if consent else None,
        "profile": InvestorProfileSerializer(profile).data if profile else None,
        "mandate": MandateOutSerializer(mandate).data if mandate else None,
    }



class InvestorStateView(APIView):
    """Кабинет инвестора: подтвержден ли статус и параметры активного мандата."""

    permission_classes = [IsVerifiedInvestor]

    def get(self, request):
        return Response(build_state(request.user))



class ConfirmStatusView(APIView):
    """Подтверждение статуса инвестора (Текст C)."""

    permission_classes = [IsVerifiedInvestor]

    def post(self, request):
        s = ConfirmStatusSerializer(data=request.data)
        s.is_valid(raise_exception=True)

        if not is_status_confirmed(request.user):
            with transaction.atomic():
                doc_c, _ = LegalDocument.objects.get_or_create(
                    code=getattr(LegalDocumentCode, "C", getattr(LegalDocumentCode, "INVESTOR_STATUS", "c")),
                    language="de",
                    defaults={"version": 1, "title": "Text C", "body": "Investor Status Text"},
                )
                consent = UserConsent.objects.create(
                    user=request.user,
                    legal_document=doc_c,
                    context=UserConsent.Context.INVESTOR_STATUS,
                )

                # Если в профиле есть поле status_consent, привязываем его
                profile = getattr(request.user, "investor_profile", None)
                if profile and hasattr(profile, "status_consent"):
                    profile.status_consent = consent
                    profile.save(update_fields=["status_consent"])

                track(EventName.STATUS_CONFIRMED, request.user)

        return Response(build_state(request.user))



class MandateView(APIView):
    """
    GET: Отримання діючого мандату (is_current=True).
    PUT: Збереження мандату з версіонуванням [B].
    """
    permission_classes = [IsConfirmedInvestor]
    
    def get(self, request):
        profile = getattr(request.user, "investor_profile", None)
        if not profile:
            return Response({"detail": "profile_required"}, status=status.HTTP_409_CONFLICT)
        current = Mandate.objects.filter(investor_profile=profile, is_current=True).first()
        if not current:
            return Response(None)
        return Response(MandateOutSerializer(current).data)
    
    def put(self, request):
        serializer = MandateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        profile, _ = InvestorProfile.objects.get_or_create(
            user=request.user,
            defaults={
                "organization_name": getattr(request.user, "first_name", "") or "Individual Investor",
                "investor_type": None,
                "country": Country.objects.first(),
                "contact_person_name": getattr(request.user, "first_name", "") or request.user.email,
                "contact_email": request.user.email,
            },
        )
        # -------------------------------------------------------------

        with transaction.atomic():
            current_mandate = (
                Mandate.objects.select_for_update()
                .filter(investor_profile=profile, is_current=True)
                .first()
            )

            after = snapshot(data)
            
            # 1. ПЕРВОЕ СОЗДАНИЕ (версия 1)
            if current_mandate is None:
                mandate = Mandate.objects.create(
                    investor_profile=profile,
                    version=1,
                    is_current=True,
                    source=MandateSource.MANUAL,
                    **data,
                )
                track(EventName.MANDATE_SAVED, request.user, **after)

                return Response(MandateOutSerializer(mandate).data, status=status.HTTP_201_CREATED)

            # 2. ПРОВЕРКА ИЗМЕНЕНИЙ
            before = snapshot(current_mandate)

            # Если данные не изменились — не плодим версии, просто отдаем текущий мандат
            if before == after:
                return Response(MandateOutSerializer(current_mandate).data)

            # 3. ДАННЫЕ ИЗМЕНИЛИСЬ — СОЗДАЕМ НОВУЮ ВЕРСИЮ
            # Архивация предыдущего мандата
            current_mandate.is_current = False
            current_mandate.save(update_fields=["is_current"])

            # Создание новой версии
            new_mandate = Mandate.objects.create(
                investor_profile=profile,
                version=current_mandate.version + 1,
                is_current=True,
                source=MandateSource.MANUAL,
                **data,
            )

            changed = [f for f in MANDATE_FIELDS if before[f] != after[f]]
            track(EventName.MANDATE_CHANGED, request.user, source="self", changed=changed, **after)

        return Response(MandateOutSerializer(new_mandate).data)



class MandateHistoryView(APIView):
    """GET /api/investor/mandate/history/: список усіх версій мандату інвестора."""
    permission_classes = [IsConfirmedInvestor]
    
    def get(self, request):
        profile = request.user.investor_profile
        # Віддаємо історію від найновішої до найстарішої
        mandates = Mandate.objects.filter(investor_profile=profile).order_by("-version")
        
        data = [
            {
                "version": m.version,
                "is_current": m.is_current,
                "created_at": m.created_at,
                "check_min_eur": str(m.check_min_eur),
                "check_max_eur": str(m.check_max_eur),
                "sector_codes": m.sector_codes,
                "stage_codes": m.stage_codes,
                "country_codes": m.country_codes,
                "business_model_codes": m.business_model_codes,
            }
            for m in mandates
        ]
        return Response(data)



class InvestorFeedView(APIView):
    """GET /api/investor/feed/?sector=&stage=&country=&only_new=1&only_digest=1&cursor=&limit="""
    permission_classes = [IsConfirmedInvestor]
    
    def get(self, request):
        digest_enabled = PlatformConfig.get_solo().digest_enabled
        
        mandate = _current_mandate(request.user.investor_profile)
        if mandate is None:
            return Response({
                "items": [], "next_cursor": None,
                "has_mandate": False, "digest_enabled": digest_enabled,
            })
        
        q = request.query_params
        filters = FeedFilters(
            sectors=q.getlist("sector"),
            stages=q.getlist("stage"),
            countries=q.getlist("country"),
            only_new=q.get("only_new") == "1",
            # при выключенном дайджесте фильтр игнорируем, иначе старая ссылка
            # с ?only_digest=1 даст пустую ленту
            only_digest=digest_enabled and q.get("only_digest") == "1",
        )
        try:
            limit = max(1, min(int(q.get("limit", PAGE_SIZE)), 20))
        except ValueError:
            limit = PAGE_SIZE
        
        try:
            page = get_feed_page(
                mandate, filters,
                cursor=q.get("cursor"), limit=limit,
                digest_enabled=digest_enabled,
            )
        except (ValueError, UnicodeDecodeError):
            return Response({"detail": "invalid_cursor"}, status=status.HTTP_400_BAD_REQUEST)
        
        return Response({
            "items": [_card_dto(mandate, sp, digest_enabled=digest_enabled) for sp in page.items],
            "next_cursor": page.next_cursor,
            "has_mandate": True,
            "digest_enabled": digest_enabled,
        })



class FeedRespondView(APIView):
    """POST /api/investor/feed/<startup_public_id>/respond/"""
    permission_classes = [IsConfirmedInvestor]

    def post(self, request, startup_public_id):
        s = RespondSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data

        inv_profile = request.user.investor_profile
        mandate = _current_mandate(inv_profile)
        if mandate is None:
            return Response({"detail": "mandate_required"}, status=status.HTTP_409_CONFLICT)

        # Отвечать можно только тому, кто сейчас в пуле инвестора
        startup = candidates_qs(mandate).filter(public_id=startup_public_id).first()
        if startup is None:
            return Response({"detail": "not_in_feed"}, status=status.HTTP_404_NOT_FOUND)

        try:
            with transaction.atomic():
                intro = ensure_introduction(mandate, startup)
                if d["action"] == "interested":
                    intro_service.interest(
                        intro.pk, message=d.get("investor_message", ""), user=request.user)
                else:
                    intro_service.decline_by_investor(
                        intro.pk, decline_reason=d.get("decline_reason"), user=request.user)
        except InvalidTransition:
            return Response({"detail": "already_answered"}, status=status.HTTP_409_CONFLICT)

        return Response({"id": str(startup_public_id), "action": d["action"]})



class FeedSummaryView(APIView):
    """GET /api/investor/feed/summary/ — числа для бейджа в меню + флаг дайджеста."""
    permission_classes = [IsConfirmedInvestor]

    def get(self, request):
        digest_enabled = PlatformConfig.get_solo().digest_enabled
        mandate = _current_mandate(request.user.investor_profile)
        if mandate is None:
            return Response({"total": 0, "new": 0, "digest_enabled": digest_enabled})
        qs = candidates_qs(mandate)
        return Response({
            "total": qs.count(),
            "new": qs.filter(is_new=True).count(),
            "digest_enabled": digest_enabled,
        })



class CardActionView(APIView):
    """
    POST /api/investor/cards/action/
    Фіксує рішення інвестора: INTERESTED або DECLINED.
    """
    permission_classes = [IsConfirmedInvestor]
    
    def post(self, request):
        card_id = request.data.get("card_id")
        action = request.data.get("action")
        confirm_notice = request.data.get("confirm_notice", True)
        
        if not confirm_notice and action == "interested":
            return Response(
                {"confirm_notice": "Необхідно підтвердити згоду на передачу даних стартапу."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        
        # Знаходимо картку (використовуємо .filter().first() для безпеки)
        card = DigestCard.objects.select_related("introduction", "digest").filter(
            id=card_id,
            digest__investor_profile__user=request.user,
        ).first()
        
        if not card:
            return Response({"detail": "Card not found."}, status=status.HTTP_404_NOT_FOUND)
        
        intro = card.introduction
        
        try:
            if action == "interested":
                # 1. Валідація повідомлення
                raw_message = request.data.get("investor_message", "")
                # Перехоплюємо можливу ValidationError, щоб не було 500
                try:
                    message = validate_investor_message(raw_message)
                except Exception as e:
                    raise DRFValidationError({"investor_message": str(e)})
                
                # 2. Зміна статусу через State Machine
                transition_introduction(
                    intro.id,
                    Introduction.Status.INTERESTED,
                    user=request.user,
                    message=message
                )
                
                # 3. Надсилання Тексту D (після успішного коміту в БД)
                transaction.on_commit(lambda: send_intro_request_to_startup(intro))
            
            elif action == "declined":
                reason_code = request.data.get("decline_reason", "other")
                
                # Знаходимо причину відмови
                decline_obj = None
                if reason_code:
                    decline_obj, _ = DeclineReason.objects.get_or_create(
                        code=reason_code,
                        defaults={"name": reason_code.capitalize()}
                    )
                
                transition_introduction(
                    intro.id,
                    Introduction.Status.DECLINED,
                    user=request.user,
                    declined_by=Introduction.DeclinedBy.INVESTOR,
                    decline_reason=decline_obj,
                )
            
            return Response({"status": "ok", "action": action}, status=status.HTTP_200_OK)
        
        except Exception as e:
            # Якщо виникла непередбачена помилка, Django виведе її в консоль
            import logging
            logging.getLogger(__name__).error(f"Error in CardActionView: {e}", exc_info=True)
            return Response({"detail": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    

    
class InvestorProfileView(APIView):
    permission_classes = [IsConfirmedInvestor]

    def get(self, request):
        profile = getattr(request.user, "investor_profile", None)
        return Response(InvestorProfileSerializer(profile).data if profile else None)

    def put(self, request):
        profile = getattr(request.user, "investor_profile", None)
        ser = InvestorProfileSerializer(profile, data=request.data, partial=profile is not None)
        ser.is_valid(raise_exception=True)
        ser.save(user=request.user)
        return Response(ser.data)
    

    
class DigestOpenedView(APIView):
    """POST /api/investor/digests/<public_id>/opened/ — первое открытие из письма."""
    permission_classes = [IsConfirmedInvestor]

    def post(self, request, public_id):
        updated = Digest.objects.filter(
            public_id=public_id,
            investor_profile=request.user.investor_profile,   # только свой дайджест
            first_opened_at__isnull=True,                      # записываем один раз
        ).update(first_opened_at=timezone.now(), first_open_channel=Digest.Channel.EMAIL)
        if not updated and not Digest.objects.filter(
            public_id=public_id, investor_profile=request.user.investor_profile
        ).exists():
            return Response(status=status.HTTP_404_NOT_FOUND)
        return Response(status=status.HTTP_204_NO_CONTENT)
    