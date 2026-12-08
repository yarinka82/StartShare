from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.db.models.functions import Now

from common.models import ReferenceModel
from apps.startups.models import StartupProfile
from common.utils import created_at_field, updated_at_field


class InterfaceLanguage(models.TextChoices):
    DE = "de", "Deutsch"
    EN = "en", "English"
    UK = "uk", "Українська"


class Language(models.TextChoices):
    DE = "de", "Deutsch"
    EN = "en", "English"


class UserRole(models.TextChoices):
    STARTUP = "startup", "Startup"
    INVESTOR = "investor", "Investor"
    STAFF = "staff", "Staff"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("E-mail is required")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        extra.setdefault("role", UserRole.STARTUP)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.update(role=UserRole.STAFF, is_staff=True, is_superuser=True)
        return self._create_user(email, password, **extra)



class User(AbstractBaseUser, PermissionsMixin):
    Role = UserRole

    email = models.EmailField(max_length=254, unique=True)
    role = models.CharField(max_length=16, choices=Role.choices)
    preferred_language = models.CharField(
        max_length=2, choices=InterfaceLanguage.choices, default=InterfaceLanguage.DE
    )
    email_verified_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)
    is_test = models.BooleanField(default=False)
    created_at = created_at_field()
    updated_at = updated_at_field()
    deleted_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["role"]

    class Meta:
        db_table = "users"
        indexes = [models.Index(fields=["role", "created_at"], name="idx_users_role_created")]

    def __str__(self):
        return f"{self.email} ({self.role})"

    @property
    def is_email_verified(self):
        return self.email_verified_at is not None



class LegalDocumentCode(models.TextChoices):
    A = "A", "A — Erklärung des Startups"
    B = "B", "B — Hinweis auf dem Teaser"
    C = "C", "C — Bestätigung Investor"
    D = "D", "D — Anfrage an das Startup"
    E = "E", "E — Signatur Intro-E-Mail"
    F = "F", "F — Auswahlkriterien"
    G = "G", "G — Hinweis KI"
    AGB = "AGB", "AGB"
    DSE = "DSE", "Datenschutzerklärung"
    IMPRESSUM = "IMPRESSUM", "Impressum"



class LegalDocument(models.Model):
    Code = LegalDocumentCode

    code = models.CharField(max_length=10, choices=Code.choices)
    language = models.CharField(max_length=2, choices=Language.choices)
    version = models.IntegerField(default=1)
    title = models.CharField(max_length=200)
    body = models.TextField()
    legal_approved_at = models.DateTimeField(null=True, blank=True)
    valid_from = models.DateTimeField(null=True, blank=True)
    valid_to = models.DateTimeField(null=True, blank=True)
    created_at = created_at_field()

    class Meta:
        db_table = "legal_documents"
        unique_together = [("code", "language", "version")]

    def __str__(self):
        return f"{self.code} {self.language} v{self.version}"



class UserConsentContext(models.TextChoices):
    REGISTRATION = "registration", "Registration (AGB, DSE)"
    TEASER_APPROVAL = "teaser_approval", "Teaser approval (A)"
    INVESTOR_STATUS = "investor_status", "Investor status (C)"



class UserConsent(models.Model):
    Context = UserConsentContext

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="consents")
    legal_document = models.ForeignKey(LegalDocument, on_delete=models.PROTECT, related_name="consents")
    context = models.CharField(max_length=24, choices=Context.choices)
    accepted_at = models.DateTimeField(default=timezone.now)

    @property
    def document_type(self):
        if not self.legal_document:
            return ""
        # Повертає "agb", "datenschutz", "investor-status"
        code = self.legal_document.code.lower()
        if code in ("dse", "datenschutz"):
            return "datenschutz"
        if code in ("c", "investor-status", "investor_status"):
            return "investor-status"
        return code

    @property
    def document_version(self):
        # Повертає версію з settings або версію документа
        legal_versions = getattr(settings, "LEGAL_DOCUMENT_VERSIONS", {})
        return legal_versions.get(self.document_type, str(self.legal_document.version if self.legal_document else "1"))

    class Meta:
        db_table = "user_consents"
        indexes = [models.Index(fields=["user", "context"], name="idx_user_consents_user")]

    def __str__(self):
        return f"{self.user_id}:{self.document_type}@{self.document_version}"



class ActorType(models.TextChoices):
    STARTUP = "startup", "Startup"
    INVESTOR = "investor", "Investor"
    STAFF = "staff", "Staff"
    SYSTEM = "system", "System"


class Action(models.TextChoices):
    VIEW = "view", "View"
    DISCLOSE = "disclose", "Disclose"   # система отправила контакты (письмо после интро)
    EXPORT = "export", "Export"
    UPDATE = "update", "Update"
    DELETE = "delete", "Delete"


class Purpose(models.TextChoices):
    INTRO_CONTACT = "intro_contact", "Intro contact disclosure"
    USER_LIST = "user_list", "Staff user list"
    MODERATION = "moderation", "Moderation"
    AUDIT = "audit", "Access log review"
    SUPPORT = "support", "Support"
    EXPORT = "export", "Data export"
    RETENTION = "retention", "Retention cleanup"



class AppendOnlyQuerySet(models.QuerySet):
    def update(self, *a, **kw):
        raise PermissionError("data_access_log is append-only")

    def delete(self):
        raise PermissionError("data_access_log is append-only")


class DataAccessLog(models.Model):
    """GDPR: кто, когда и зачем получил доступ к персональным данным (append-only)."""

    actor_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="+", db_index=False,
    )
    actor_type = models.CharField(max_length=8, choices=ActorType.choices)
    action = models.CharField(max_length=8, choices=Action.choices)
    target_table = models.CharField(max_length=64)
    target_id = models.BigIntegerField(null=True, blank=True)   # null для списков
    subject_user_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    subject_count = models.PositiveIntegerField(default=1)
    purpose = models.CharField(max_length=32, choices=Purpose.choices)
    accessed_at = models.DateTimeField(db_default=Now(), db_index=True)

    objects = AppendOnlyQuerySet.as_manager()

    class Meta:
        db_table = "data_access_log"
        ordering = ["-accessed_at"]
        constraints = [
            models.CheckConstraint(
                name="ck_dal_actor_matches_type",
                condition=(
                    models.Q(actor_type="system", actor_user__isnull=True)
                    | (~models.Q(actor_type="system") & models.Q(actor_user__isnull=False))
                ),
            ),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            raise PermissionError("data_access_log is append-only")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("data_access_log is append-only")



class ReportType(ReferenceModel):
    """report_types — типи скарг «Melden» (список — Q-09)."""

    code = models.CharField(max_length=32, primary_key=True)

    class Meta(ReferenceModel.Meta):
        db_table = "report_types"
        
        

class ReportStatus(models.TextChoices):
    OPEN = "OPEN", "Open"
    IN_REVIEW = "IN_REVIEW", "In review"
    RESOLVED = "RESOLVED", "Resolved"



class ReportDecision(models.TextChoices):
    NO_ACTION = "no_action", "No action"
    PROFILE_HIDDEN = "profile_hidden", "Profile hidden"
    PROFILE_REMOVED = "profile_removed", "Profile removed"


class Report(models.Model):
    """Жалобы на профили («Melden», DSA ст. 16)."""

    startup_profile = models.ForeignKey(
        StartupProfile,
        on_delete=models.PROTECT,
        related_name="reports",
    )
    reporter_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reports_submitted",
    )
    report_type = models.ForeignKey(
        ReportType,
        on_delete=models.PROTECT,
        related_name="+",
    )
    description = models.TextField()

    status = models.CharField(
        max_length=12,
        choices=ReportStatus.choices,
        default=ReportStatus.OPEN,
    )
    decision = models.CharField(
        max_length=16,
        choices=ReportDecision.choices,
        null=True,
        blank=True,
    )
    decision_note = models.TextField(null=True, blank=True)

    decided_by_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reports_decided",
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    reporter_notified_at = models.DateTimeField(null=True, blank=True)
    startup_notified_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "reports"
        ordering = ["-created_at"]
        constraints = [
            # Один пользователь не может спамить жалобами на один и тот же стартап
            models.UniqueConstraint(
                fields=["startup_profile", "reporter_user"],
                name="uq_reports_reporter",
            ),
        ]


    def clean(self):
        super().clean()
        if self.status == ReportStatus.RESOLVED and not self.decision:
            raise ValidationError({"decision": "Для закрытой жалобы должно быть указано решение."})

    def __str__(self):
        return f"Report #{self.id} on {self.startup_profile} ({self.status})"


