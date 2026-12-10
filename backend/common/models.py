from django.db import models
from django.db.models import Q


class ReferenceModel(models.Model):
    name_de = models.CharField(max_length=120)
    name_en = models.CharField(max_length=120)
    sort_order = models.SmallIntegerField(default=0, db_default=0)
    is_active = models.BooleanField(default=True, db_default=True)

    class Meta:
        abstract = True
        ordering = ["sort_order", "name_de"]

    def __str__(self):
        return self.name_de



class Country(ReferenceModel):
    '''27 країн ЄС + CH(ISO 3166 - 1 alpha - 2) '''
    code = models.CharField(max_length=2, primary_key=True)

    class Meta(ReferenceModel.Meta):
        db_table = "countries"

        

class Sector(ReferenceModel):
    """sectors — жорсткий фільтр; 20 значень (BA-02, списки значень)."""

    code = models.CharField(max_length=32, primary_key=True)
    is_other = models.BooleanField(default=False, db_default=False)

    class Meta(ReferenceModel.Meta):
        db_table = "sectors"
        constraints = [
            models.UniqueConstraint(fields=["is_other"], condition=Q(is_other=True), name="uq_sectors_other")
        ]


class Stage(ReferenceModel):
    """stages — жорсткий фільтр; 5 значень."""

    code = models.CharField(max_length=32, primary_key=True)

    class Meta(ReferenceModel.Meta):
        db_table = "stages"



class BusinessModel(ReferenceModel):
    """business_models — м'який критерій; 8 значень."""

    code = models.CharField(max_length=32, primary_key=True)
    is_other = models.BooleanField(default=False, db_default=False)

    class Meta(ReferenceModel.Meta):
        db_table = "business_models"
        constraints = [
            models.UniqueConstraint(fields=["is_other"], condition=Q(is_other=True), name="uq_business_models_other")
        ]



class PlatformConfig(models.Model):
    """Глобальні системні налаштування платформи (Singleton: завжди ID=1)."""
    data_access_log_retention_months = models.PositiveSmallIntegerField(default=24)
    # 1. ШІ та LLM
    ai_provider = models.CharField(max_length=32, default="gemini")
    ai_model = models.CharField(max_length=64, default="gemini-3.8-flash")
    ai_temperature = models.FloatField(default=0.2)
    
    # 2. Ліміти файлів та TTL
    max_deck_size_mb = models.PositiveIntegerField(default=20)
    deck_retention_hours = models.PositiveIntegerField(default=24)
    draft_expiry_days = models.PositiveIntegerField(default=30)
    
    # 3. Правила матчингу та тижневого дайджесту
    min_digest_cards = models.PositiveSmallIntegerField(default=3)
    max_digest_cards = models.PositiveSmallIntegerField(default=5)
    digest_enabled = models.BooleanField(
        default=False,
        help_text="Еженедельный дайджест и метки «У дайджесті» в ленте. "
                  "Первый дайджест уйдёт в ближайший понедельник после включения.",
    )
    # 4. Параметри знайомства
    intro_request_expiry_days = models.PositiveSmallIntegerField(default=7,
                                                                 help_text="Q-01: термін на відповідь Freigabe (дні)")
    intro_reminder_days = models.PositiveSmallIntegerField(default=4,
                                                           help_text="Q-32: нагадування стартапу перед закінченням (дні)")
    card_active_days = models.PositiveSmallIntegerField(default=4,
                                                        help_text="Q-27: картка зникає з активного списку інвестора (дні)")
    
    # 5. Опитування цінності продукту (14 і 30 днів)
    surveys_enabled = models.BooleanField(default=False, help_text="Увімкнути автоматичні опитування")
    survey_day_first = models.PositiveSmallIntegerField(default=14)
    survey_day_second = models.PositiveSmallIntegerField(default=30)
    
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = "platform_config"
        verbose_name = "Platform Configuration"
    
    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
    
    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
    
    def __str__(self):
        return f"Config (Model: {self.ai_model}, Intro TTL: {self.intro_request_expiry_days}d)"