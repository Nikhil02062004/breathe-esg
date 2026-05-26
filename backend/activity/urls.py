from django.urls import path
from .views import (
    ActivityRowListView, ActivityRowDetailView,
    ApproveRowView, FlagRowView, SummaryView
)

urlpatterns = [
    path('rows/', ActivityRowListView.as_view(), name='activity-list'),
    path('rows/<uuid:pk>/', ActivityRowDetailView.as_view(), name='activity-detail'),
    path('rows/<uuid:pk>/approve/', ApproveRowView.as_view(), name='activity-approve'),
    path('rows/<uuid:pk>/flag/', FlagRowView.as_view(), name='activity-flag'),
    path('summary/', SummaryView.as_view(), name='activity-summary'),
]
