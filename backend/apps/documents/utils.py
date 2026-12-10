from typing import TypedDict, Any

from django.conf import settings


class AIModel(TypedDict):
    id: str
    label: str


class AIProvider(TypedDict):
    id: str
    label: str
    models: list[AIModel]


AI_PROVIDER_CATALOG: list[dict[str, Any]] = [
    {
        "id": "gemini",
        "label": "Google Gemini",
        "models": [
            {"id": "gemini-3.8-flash", "label": "Gemini 3.8 Flash (Fast / Recommended)"},
            {"id": "gemini-3.5-flash-lite", "label": "Gemini 3.5 Flash-Lite (High Quota Workhorse)"},
        ],
    },
    {
        "id": "openai",
        "label": "OpenAI",
        "models": [{"id": "gpt-4o-mini", "label": "GPT-4o-mini"}],
    },
    {
        "id": "azure_openai",
        "label": "Azure OpenAI",
        "models": [],  # Model comes from AZURE_OPENAI_DEPLOYMENT setting
    },
]

# Явное str(p["id"]) убирает ошибку линтера
_CATALOG_BY_ID: dict[str, dict[str, Any]] = {str(p["id"]): p for p in AI_PROVIDER_CATALOG}


def _provider_configured(provider_id: str) -> bool:
    if provider_id == "gemini":
        return bool(getattr(settings, "TEASER_GEMINI_API_KEY", ""))
    if provider_id == "openai":
        return bool(getattr(settings, "OPENAI_API_KEY", ""))
    if provider_id == "azure_openai":
        return all(
            getattr(settings, name, "")
            for name in ("AZURE_OPENAI_API_KEY", "AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_DEPLOYMENT")
        )
    return False



def deck_file_exists(pitch_deck) -> bool:
    if not pitch_deck or pitch_deck.deleted_at is not None or not pitch_deck.file:
        return False
    try:
        return pitch_deck.file.storage.exists(pitch_deck.file.name)
    except Exception:
        return False