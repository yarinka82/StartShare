
from rest_framework.generics import RetrieveUpdateAPIView

from .models import StartupProfile

from .permissions import IsVerifiedStartup
from .serializers import StartupProfileSerializer


GROWTH_PERIODS = [
    {"code": "mom", "name": "MoM (Month over month)"},
    {"code": "qoq", "name": "QoQ (Quarter over quarter)"},
    {"code": "yoy", "name": "YoY (Year over year)"},
]

def get_profile(user):
    return StartupProfile.objects.get_or_create(user=user)[0]


def serialize_reference(queryset, lang: str = "de"):
    """Допоміжна функція: перетворює QuerySet ReferenceModel у список {code, name, is_other}."""
    name_field = "name_en" if lang.startswith("en") else "name_de"
    result = []
    for item in queryset:
        data = {
            "code": item.code,
            "name": getattr(item, name_field, item.name_de),
        }
        # Якщо в моделі є поле is_other (для Sector та BusinessModel)
        if hasattr(item, "is_other"):
            data["is_other"] = item.is_other
        result.append(data)
    return result


def _name(obj, request):
    """Название справочника на языке из Accept-Language (de по умолчанию)."""
    lang = (request.headers.get("Accept-Language") or "de").lower()
    if lang.startswith("en"):
        return obj.name_en or obj.name_de
    return obj.name_de



class ProfileView(RetrieveUpdateAPIView):
    """GET / PUT / PATCH: PUT is also partial, so the form can autosave a draft."""

    permission_classes = [IsVerifiedStartup]
    serializer_class = StartupProfileSerializer

    def get_object(self):
        return get_profile(self.request.user)

    def put(self, request, *args, **kwargs):
        return self.partial_update(request, *args, **kwargs)
    
    


