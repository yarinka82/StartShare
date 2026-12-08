from rest_framework.views import APIView
from rest_framework import permissions, status
from rest_framework.response import Response

from common.models import Sector, Stage, BusinessModel, Country
from apps.investors.models import DeclineReason, InvestorType
from apps.startups.views import _name, GROWTH_PERIODS


class DictionariesView(APIView):
    """Повертає всі довідники для стартапів та інвесторів в одному запиті."""

    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({
            "sectors": [
                {"code": s.code, "name": _name(s, request)}
                for s in Sector.objects.filter(is_active=True)
            ],
            "stages": [
                {"code": s.code, "name": _name(s, request)}
                for s in Stage.objects.filter(is_active=True)
            ],
            "business_models": [
                {"code": b.code, "name": _name(b, request)}
                for b in BusinessModel.objects.filter(is_active=True)
            ],
            "decline_reasons": [
                {"code": r.code, "name": _name(r, request)}
                for r in DeclineReason.objects.filter(is_active=True).order_by("sort_order")
            ],
            "countries": [
                {"code": c.code, "name": _name(c, request)}
                for c in Country.objects.filter(is_active=True)
            ],
            "growth_periods": GROWTH_PERIODS,
            "investor_types": [
                {"code": t.code, "name": _name(t, request)}
                for t in InvestorType.objects.filter(is_active=True)
            ],
        })