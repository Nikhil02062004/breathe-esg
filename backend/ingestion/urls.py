from django.urls import path
from .views import UploadView, DataSourceListView, IngestionRunListView

urlpatterns = [
    path('upload/', UploadView.as_view(), name='upload'),
    path('sources/', DataSourceListView.as_view(), name='datasource-list'),
    path('runs/', IngestionRunListView.as_view(), name='run-list'),
]
