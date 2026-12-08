from django.urls import path

from connector.x.views import (
    XAuthorizeView,
    XCallbackView,
)

urlpatterns = [
    path(
        "authorize/",
        XAuthorizeView.as_view(),
        name="x-authorize",
    ),
    path(
        "callback/",
        XCallbackView.as_view(),
        name="x-callback",
    ),
]