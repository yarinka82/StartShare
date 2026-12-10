from django.core.mail import send_mail
from django.db.models import Prefetch
from django.utils import timezone
from django.db import IntegrityError
from django.utils.dateparse import parse_date
from django.core.validators import validate_email
from django.core.exceptions import ValidationError as DjangoValidationError

from rest_framework import permissions, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.data_access import log_access
from apps.accounts.models import (User,
                                  UserConsent,
                                  UserRole,
                                  LegalDocument,
                                  Purpose,
                                  Action,
                                  DataAccessLog,
                                  Report,
                                  ReportDecision,
                                  ReportStatus,
                                  ReportType)

from common.models import  PlatformConfig
from apps.analytics.models import Event
from apps.investors.models import Mandate
from common.serializers import PlatformConfigSerializer
from config import settings
from apps.startups.models import StartupProfile

import logging

logger = logging.getLogger(__name__)


class IsStaff(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and (request.user.is_staff or request.user.role == "staff"))



class StaffReportsListView(APIView):
    """GET /api/staff/reports/ — список усіх скарг для модератора."""
    permission_classes = [IsStaff]
    
    def get(self, request):
        status_filter = request.query_params.get("status", "OPEN")
        reports = Report.objects.select_related("startup_profile", "reporter_user", "report_type").order_by(
            "-created_at")
        
        if status_filter != "ALL":
            reports = reports.filter(status=status_filter)
        
        data = []
        for r in reports:
            data.append({
                "id": r.id,
                "startup_public_id": str(r.startup_profile.public_id),
                "startup_sector": str(r.startup_profile.sector_id),
                "startup_stage": str(r.startup_profile.stage_id),
                "startup_status": r.startup_profile.status,
                "moderation_hidden": bool(r.startup_profile.moderation_hidden_at),
                "reporter_email": r.reporter_user.email if r.reporter_user else "Anonymous",
                "report_type": r.report_type.name if hasattr(r.report_type, "name") else str(r.report_type_id),
                "description": r.description,
                "status": r.status,
                "decision": r.decision,
                "created_at": r.created_at.isoformat(),
            })
        return Response(data)



class StaffReportDecisionView(APIView):
    """
    POST /api/staff/reports/<int:pk>/decide/
    Прийняття рішення модератором: 'no_action' | 'profile_hidden' | 'profile_removed'
    """
    permission_classes = [IsStaff]
    
    def post(self, request, pk):
        report = Report.objects.filter(pk=pk).first()
        if not report:
            return Response({"detail": "Report not found."}, status=status.HTTP_404_NOT_FOUND)
        
        decision = request.data.get("decision")  # "no_action", "profile_hidden", "profile_removed"
        note = (request.data.get("decision_note") or "").strip()
        
        if decision not in ReportDecision.values:
            return Response({"detail": "Invalid decision."}, status=status.HTTP_400_BAD_REQUEST)
        
        now = timezone.now()
        report.status = ReportStatus.RESOLVED
        report.decision = decision
        report.decision_note = note
        report.decided_by_user = request.user
        report.decided_at = now
        report.reporter_notified_at = now  # DSA Art. 16.6
        report.save()
        
        sp = report.startup_profile
        if decision == ReportDecision.PROFILE_HIDDEN:
            sp.moderation_hidden_at = now
            sp.save(update_fields=["moderation_hidden_at"])
        elif decision == ReportDecision.PROFILE_REMOVED:
            sp.status = "REMOVED"
            sp.removed_at = now
            sp.removed_by = "staff"
            sp.save(update_fields=["status", "removed_at", "removed_by"])
        
        return Response({"status": "resolved", "decision": decision})
    
    
# ТАБ: КОРИСТУВАЧІ ТА ІНВЕСТОРИ
class StaffUsersListView(APIView):
    """GET /api/staff/users/ — список користувачів, їхні ролі, статус та мандати."""
    permission_classes = [IsStaff]

    def get(self, request):
        role_filter = request.query_params.get("role")
        users = (
            User.objects
            .select_related("investor_profile")
            .prefetch_related(Prefetch(
                "investor_profile__mandates",
                queryset=Mandate.objects.filter(is_current=True),
                to_attr="current_mandates",
            ))
            .order_by("-created_at")
        )
        if role_filter:
            users = users.filter(role=role_filter)

        data = []
        for u in users:
            item = {
                "id": u.id,
                "email": u.email,
                "role": u.role,
                "is_active": u.is_active,
                "is_test": u.is_test,
                "preferred_language": u.preferred_language,
                "created_at": u.created_at.isoformat() ,
                "email_verified": bool(u.email_verified_at),
            }
            # Якщо це інвестор, додаємо інфо про профіль та діючий мандат
            inv_profile = getattr(u, "investor_profile", None)
            if inv_profile:
                item["organization_name"] = inv_profile.organization_name
                current_mandate = inv_profile.current_mandates[0] if inv_profile.current_mandates else None
                if current_mandate:
                    item["mandate"] = {
                        "version": current_mandate.version,
                        "check_range": f"€{int(current_mandate.check_min_eur):,} – €{int(current_mandate.check_max_eur):,}",
                        "sectors": current_mandate.sector_codes,
                        "stages": current_mandate.stage_codes,
                    }
            data.append(item)
        log_access(request.user, table="users", action=Action.VIEW,
                   purpose=Purpose.USER_LIST, ids=[item["id"] for item in data])
            
        return Response(data)



class StaffToggleUserActiveView(APIView):
    """
    POST /api/staff/users/<id>/toggle-active/
    Дозволяє staff блокувати/розблоковувати інвесторів та стартапи.
    Суворо забороняє блокувати себе або інших співробітників/адміністраторів платформи.
    """
    permission_classes = [IsStaff]

    def post(self, request, pk):
        target_user = User.objects.filter(pk=pk).first()
        if not target_user:
            return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

        # 1. ЗАХИСТ ВІД САМОБЛОКУВАННЯ
        if target_user.id == request.user.id:
            return Response(
                {"detail": "Ви не можете заблокувати власний обліковий запис."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # 2. ЗАХИСТ КОЛЕГ-СПІВРОБІТНИКІВ ТА СУПЕРКОРИСТУВАЧІВ
        is_target_staff = (
            target_user.is_staff
            or getattr(target_user, "role", None) == UserRole.STAFF
            or target_user.is_superuser
        )
        if is_target_staff:
            return Response(
                {"detail": "Заборонено блокувати співробітників платформи або адміністраторів."},
                status=status.HTTP_403_FORBIDDEN,
            )

        # 3. ПЕРЕМИКАННЯ АКТИВНОСТІ (Тільки для інвесторів та стартапів)
        target_user.is_active = not target_user.is_active
        target_user.save(update_fields=["is_active"])

        return Response({
            "id": target_user.id,
            "email": target_user.email,
            "is_active": target_user.is_active,
            "status": "active" if target_user.is_active else "blocked",
        })


# ЖУРНАЛ АУДИТУ ЗГОД (Art. 7 DSGVO)
class StaffConsentsListView(APIView):
    """GET /api/staff/consents/ — журнал прийняття AGB, DSE та декларацій A і C."""
    permission_classes = [IsStaff]

    def get(self, request):
        consents = UserConsent.objects.select_related("user", "legal_document").order_by("-accepted_at")[:100]
        data = [
            {
                "id": c.id,
                "user_email": c.user.email,
                "document_code": c.legal_document.code,
                "document_version": c.legal_document.version,
                "context": c.context,
                "accepted_at": c.accepted_at.isoformat(),
            }
            for c in consents
        ]
        return Response(data)


#  ЖУРНАЛ ПОДІЙ (Append-Only Event Stream)
class StaffEventsListView(APIView):
    """GET /api/staff/events/ — стрічка подій аналітики (хто завантажив дек, затвердив тизер тощо)."""
    permission_classes = [IsStaff]

    def get(self, request):
        events = Event.objects.all().order_by("-created_at")[:100]
        data = [
            {
                "id": e.id,
                "name": e.name,
                "role": getattr(e, "role", "-"),
                "user_id": str(e.user_id) if hasattr(e, "user_id") else "-",
                "properties": e.properties if hasattr(e, "properties") else {},
                "created_at": e.created_at.isoformat() if hasattr(e, "created_at") else None,
            }
            for e in events
        ]
        return Response(data)



class StaffPlatformConfigView(APIView):
    """
    GET /api/staff/config/ — віддає налаштування та каталог провайдерів.
    PATCH /api/staff/config/ — валідує і зберігає через PlatformConfigSerializer.
    """
    permission_classes = [IsStaff]

    def get(self, request):
        cfg = PlatformConfig.get_solo()
        serializer = PlatformConfigSerializer(cfg)
        return Response(serializer.data)

    def patch(self, request):
        cfg = PlatformConfig.get_solo()
        serializer = PlatformConfigSerializer(cfg, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)



class StaffPublishLegalDocView(APIView):
    """
    POST /api/staff/legal-documents/publish/
    Публікація нової версії тексту (A-G, AGB, DSE) без перезапуску сайту.
    """
    permission_classes = [IsStaff]

    def post(self, request):
        code = request.data.get("code")
        language = request.data.get("language", "de")
        title = request.data.get("title", "")
        body = request.data.get("body", "").strip()

        if not code or not body:
            return Response({"detail": "Код документа та текст є обов'язковими."}, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()

        # 1. Знаходимо останню версію і архівуємо її
        current = LegalDocument.objects.filter(code=code, language=language, valid_to__isnull=True).order_by("-version").first()
        new_version = 1
        if current:
            current.valid_to = now
            current.save(update_fields=["valid_to"])
            new_version = current.version + 1

        # 2. Створюємо нову чинну версію (v+1)
        new_doc = LegalDocument.objects.create(
            code=code,
            language=language,
            version=new_version,
            title=title or current.title if current else f"Doc {code}",
            body=body,
            legal_approved_at=now,
            valid_from=now,
        )

        return Response({
            "status": "published",
            "code": new_doc.code,
            "version": new_doc.version,
            "valid_from": new_doc.valid_from.isoformat()
        }, status=status.HTTP_201_CREATED)
    

    
class StaffLegalDocumentsListView(APIView):
    """
    GET /api/auth/staff/legal-documents/ — список усіх версій текстів.
    POST /api/auth/staff/legal-documents/ — публікація нової версії (v+1).
    """
    permission_classes = [IsStaff]

    def get(self, request):
        docs = LegalDocument.objects.all().order_by("code", "language", "-version")
        data = [
            {
                "id": d.id,
                "code": d.code,
                "code_display": d.get_code_display() if hasattr(d, "get_code_display") else d.code,
                "language": d.language,
                "version": d.version,
                "title": d.title,
                "body": d.body,
                "is_current": d.valid_to is None and d.valid_from is not None,
                "valid_from": d.valid_from.isoformat() if d.valid_from else None,
                "valid_to": d.valid_to.isoformat() if d.valid_to else None,
                "created_at": d.created_at.isoformat() if hasattr(d, "created_at") else None,
            }
            for d in docs
        ]
        return Response(data)

    def post(self, request):
        code = request.data.get("code")
        language = request.data.get("language", "de")
        title = (request.data.get("title") or "").strip()
        body = (request.data.get("body") or "").strip()

        if not code or not body:
            return Response(
                {"detail": "Код документа та текст є обов'язковими."},
                status=status.HTTP_400_BAD_REQUEST
            )

        now = timezone.now()

        # 1. Знаходимо поточну версію і архівуємо її (закриваємо valid_to)
        current = (
            LegalDocument.objects.filter(code=code, language=language, valid_to__isnull=True)
            .order_by("-version")
            .first()
        )
        new_version = 1
        if current:
            current.valid_to = now
            current.save(update_fields=["valid_to"])
            new_version = current.version + 1

        # 2. Створюємо нову чинну версію
        new_doc = LegalDocument.objects.create(
            code=code,
            language=language,
            version=new_version,
            title=title or (current.title if current else f"Dokument {code}"),
            body=body,
            legal_approved_at=now,
            valid_from=now,
        )

        return Response({
            "status": "published",
            "id": new_doc.id,
            "code": new_doc.code,
            "version": new_doc.version,
            "language": new_doc.language,
        }, status=status.HTTP_201_CREATED)
    
    
    
class StaffAccessLogPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 100


def _parse_date(value):
    try:
        return parse_date(value or "")
    except ValueError:
        return None
    

# ЖУРНАЛ ДОСТУПУ ДО ДАНИХ
class StaffAccessLogView(APIView):
    """GET /api/auth/staff/access-log/ — журнал доступу до персональних даних (DSGVO)."""
    permission_classes = [IsStaff]

    def get(self, request):
        qp = request.query_params
        qs = DataAccessLog.objects.select_related("actor_user").order_by("-accessed_at", "-id")

        if d := _parse_date(qp.get("date_from")):
            qs = qs.filter(accessed_at__date__gte=d)
        if d := _parse_date(qp.get("date_to")):
            qs = qs.filter(accessed_at__date__lte=d)
        if (v := qp.get("action")) in Action.values:
            qs = qs.filter(action=v)
        if v := qp.get("actor"):
            qs = qs.filter(actor_user__email__icontains=v)
        if (v := qp.get("subject_user_id", "")).isdigit():
            qs = qs.filter(subject_user_id=int(v))

        paginator = StaffAccessLogPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        data = [
            {
                "id": r.id,
                "accessed_at": r.accessed_at.isoformat(),
                "actor_email": r.actor_user.email if r.actor_user else None,
                "actor_type": r.actor_type,
                "action": r.action,
                "target_table": r.target_table,
                "target_id": r.target_id,
                "subject_user_id": r.subject_user_id,
                "purpose": r.purpose,
                "subject_count": r.subject_count,
            }
            for r in page
        ]

        # открытие самого журнала тоже логируем, но только первую страницу,
        # иначе каждое листание добавляет по строке
        if qp.get("page", "1") == "1":
            log_access(request.user, table="data_access_log",
                       action=Action.VIEW, purpose=Purpose.AUDIT, ids=[])
        return paginator.get_paginated_response(data)


MIN_DESCRIPTION_LEN = 10


def _find_profile(public_id):
    """Профиль по public_id; либо по public_id слепой карточки (Introduction)."""
    try:
        profile = StartupProfile.objects.filter(public_id=public_id).first()
        if profile:
            return profile
        from apps.investors.models import Introduction
        intro = (
            Introduction.objects.filter(public_id=public_id)
            .select_related("startup_profile")
            .first()
        )
        return intro.startup_profile if intro else None
    except (ValueError, DjangoValidationError):   # public_id не похож на UUID
        return None


class SubmitReportView(APIView):
    """
    POST /api/startups/<public_id>/report/
    Фіксує скаргу на профіль за ст. 16 DSA.
    Ошибки отдаются кодами (списком по полю) — тексты переводит фронт.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, public_id):
        profile = _find_profile(public_id)
        if profile is None:
            return Response({"detail": "startup_not_found"}, status=status.HTTP_404_NOT_FOUND)

        if Report.objects.filter(startup_profile=profile, reporter_user=request.user).exists():
            return Response({"detail": "report_already_submitted"}, status=status.HTTP_409_CONFLICT)

        # Поддерживаем обе пары имён полей (description/explanation, report_type_code/reason_category)
        data = request.data
        description = str(data.get("description") or data.get("explanation") or "").strip()
        type_code = str(data.get("report_type_code") or data.get("reason_category") or "other").strip()

        errors = {}
        if not data.get("declaration_good_faith"):
            errors["declaration_good_faith"] = ["good_faith_required"]
        if len(description) < MIN_DESCRIPTION_LEN:
            errors["explanation"] = ["explanation_too_short"]

        # Справочник типов жалоб меняем только мы: пользовательский код не создаёт записей
        report_type = ReportType.objects.filter(code=type_code, is_active=True).first()
        if report_type is None:
            errors["report_type_code"] = ["unknown_report_type"]

        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            report = Report.objects.create(
                startup_profile=profile,
                reporter_user=request.user,
                report_type=report_type,
                description=description,
                status=ReportStatus.OPEN,
            )
        except IntegrityError:   # два быстрых клика: сработал uq_reports_reporter
            return Response({"detail": "report_already_submitted"}, status=status.HTTP_409_CONFLICT)

        # Обов'язкове підтвердження за ст. 16.5 DSA
        recipient_email = self._recipient_email(request)
        try:
            send_mail(
                subject="Start Share: Bestätigung Ihrer Meldung (Art. 16 DSA)",
                message=(
                    "Guten Tag,\n\n"
                    f"wir haben Ihre Meldung bezüglich des Profils #{profile.public_id} erhalten "
                    "und werden diese unverzüglich im Rahmen unserer gesetzlichen Pflichten "
                    "nach dem Digital Services Act prüfen.\n\n"
                    f"Meldungs-ID: #{report.id}\n\n"
                    "Mit freundlichen Grüßen,\nStart Share Compliance Team"
                ),
                from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "compliance@startshare.de"),
                recipient_list=[recipient_email],
                fail_silently=False,
            )
        except Exception:
            logger.exception("DSA confirmation email failed for report_id=%s", report.id)

        return Response({"status": "received", "report_id": report.id}, status=status.HTTP_201_CREATED)

    @staticmethod
    def _recipient_email(request) -> str:
        """Адрес из формы, если он валиден; иначе e-mail аккаунта."""
        candidate = str(request.data.get("reporter_email") or "").strip()
        if candidate:
            try:
                validate_email(candidate)
                return candidate
            except DjangoValidationError:
                pass
        return request.user.email
    
    