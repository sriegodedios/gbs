from django.urls import include, path

from api.views.session_view import (
    session_view,
    login_view,
    logout_view,
)


urlpatterns = [
    path("posts/", include("api.urls.posts")),
    path("media/", include("api.urls.media")),
    path("connectors/x/", include("api.urls.connectors")),

    path("session/", session_view, name="session"),
    path("session/login/", login_view, name="session-login"),
    path("session/logout/", logout_view, name="session-logout"),
]