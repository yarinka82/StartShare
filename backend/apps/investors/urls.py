from django.urls import path

from . import views
from .views import InvestorProfileView, FeedSummaryView, DigestOpenedView

urlpatterns = [
    path("", views.InvestorStateView.as_view(), name="investor-state"),
    path("confirm-status/", views.ConfirmStatusView.as_view(), name="confirm-status"),
    path("mandate/", views.MandateView.as_view(), name="mandate"),
    path("profile/", InvestorProfileView.as_view(), name="investor-profile"),
    path("mandate/history/", views.MandateHistoryView.as_view(), name="mandate-history"),
    path("feed/", views.InvestorFeedView.as_view(), name="investor-feed"),
    path("feed/summary/", FeedSummaryView.as_view()),
    path("feed/<uuid:startup_public_id>/respond/", views.FeedRespondView.as_view()),
    path("digests/<uuid:public_id>/opened/", DigestOpenedView.as_view()),
    path("cards/action/", views.CardActionView.as_view(), name="card-action"),
]
