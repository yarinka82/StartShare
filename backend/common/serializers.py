from django.db.models import Min, Count
from rest_framework import serializers
from django.conf import settings

from apps.accounts.models import DataAccessLog
from apps.documents.utils import AI_PROVIDER_CATALOG, _CATALOG_BY_ID, _provider_configured
from .models import PlatformConfig


class PlatformConfigSerializer(serializers.ModelSerializer):
    ai_providers = serializers.SerializerMethodField()
    ai_model = serializers.CharField(allow_blank=True, required=False)
    access_log_count = serializers.SerializerMethodField()
    access_log_oldest = serializers.SerializerMethodField()
    
    class Meta:
        model = PlatformConfig
        fields = [
            "ai_provider",
            "ai_model",
            "ai_temperature",
            "max_deck_size_mb",
            "deck_retention_hours",
            "draft_expiry_days",
            "min_digest_cards",
            "max_digest_cards",
            "intro_request_expiry_days",
            "intro_reminder_days",
            "card_active_days",
            "surveys_enabled",
            "survey_day_first",
            "survey_day_second",
            "updated_at",
            "ai_providers",
            "data_access_log_retention_months",
            "updated_at",
            "ai_providers",
            "access_log_count",
            "access_log_oldest",
        ]
        read_only_fields = ["updated_at"]
        extra_kwargs = {
            "ai_temperature": {"min_value": 0, "max_value": 1},
            "max_deck_size_mb": {"min_value": 1, "max_value": 200},
            "data_access_log_retention_months": {"min_value": 1, "max_value": 120},
            "deck_retention_hours": {"min_value": 1},
            "draft_expiry_days": {"min_value": 1},
            "min_digest_cards": {"min_value": 1},
            "max_digest_cards": {"min_value": 1},
            "intro_request_expiry_days": {"min_value": 1, "max_value": 60},
            "intro_reminder_days": {"min_value": 1, "max_value": 30},
            "card_active_days": {"min_value": 1, "max_value": 30},
            "survey_day_first": {"min_value": 1},
            "survey_day_second": {"min_value": 1},
        }
    
    def get_ai_providers(self, obj):
        return AI_PROVIDER_CATALOG
    
    def _log_stats(self):
        # один запрос на сериализатор; сериализатор создаётся на каждый запрос
        if not hasattr(self, "_stats"):
            self._stats = DataAccessLog.objects.aggregate(
                c=Count("id"), o=Min("accessed_at")
            )
        return self._stats
    
    def get_access_log_count(self, obj):
        return self._log_stats()["c"]
    
    def get_access_log_oldest(self, obj):
        o = self._log_stats()["o"]
        return o.isoformat() if o else None
    
    def validate(self, attrs):
        inst = self.instance
        
        provider_changed = (
                ("ai_provider" in attrs and attrs["ai_provider"] != inst.ai_provider)
                or ("ai_model" in attrs and attrs["ai_model"] != inst.ai_model)
        )
        if provider_changed:
            provider_id = attrs.get("ai_provider", inst.ai_provider)
            provider = _CATALOG_BY_ID.get(provider_id)
            if provider is None:
                raise serializers.ValidationError(
                    {"ai_provider": f"Unknown provider: {provider_id!r}."}
                )
            if not getattr(settings, "TEASER_AVV_SIGNED", False):
                raise serializers.ValidationError(
                    {"ai_provider": "Remote provider requires a signed DPA/AVV (REQ-39)."}
                )
            if not _provider_configured(provider_id):
                raise serializers.ValidationError(
                    {"ai_provider": "API keys or configuration missing for this provider on the server."}
                )
            
            if provider["models"]:
                model = attrs.get("ai_model", inst.ai_model)
                if model not in {m["id"] for m in provider["models"]}:
                    raise serializers.ValidationError(
                        {"ai_model": "This model is not available for the selected provider."}
                    )
            else:
                attrs["ai_model"] = ""
        
        lo = attrs.get("min_digest_cards", inst.min_digest_cards)
        hi = attrs.get("max_digest_cards", inst.max_digest_cards)
        if lo > hi:
            raise serializers.ValidationError(
                {"min_digest_cards": "Minimum cannot be greater than maximum."}
            )
        return attrs
