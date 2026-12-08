from django.urls import path, include

from connector.views import ConnectionListView

urlpatterns = [
    path("", ConnectionListView.as_view(), name="connection-list"),
    path("x/", include("connector.x.urls")),
]