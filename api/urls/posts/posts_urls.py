from django.urls import path

from api.views.posts.posts_view import (
    PostsView,
    PostDetailView,
)

from api.views.posts.x_view import XPostView

from api.views.posts.submission_view import (
    PostSubmissionView,
)


urlpatterns = [
    path(
        "",
        PostsView.as_view(),
        name="posts-list",
    ),
    path(
        "<uuid:pk>/",
        PostDetailView.as_view(),
        name="post-detail",
    ),
    path(
        "<uuid:pk>/x/",
        XPostView.as_view(),
        name="post-detail-x",
    ),
    path(
        "<uuid:pk>/submit/",
        PostSubmissionView.as_view(),
        name="post-submit",
    ),
]
