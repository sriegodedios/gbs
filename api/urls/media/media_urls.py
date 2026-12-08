from django.urls import path

from api.views.media.media_view import MediaView, MediaDetailView

urlpatterns = [
    path('', MediaView.as_view(), name='media-list'),
    path('<uuid:pk>/', MediaDetailView.as_view(), name='media-detail'),
]
