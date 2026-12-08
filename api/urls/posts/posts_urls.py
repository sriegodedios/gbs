from django.contrib import admin
from django.urls import path

from api.views.posts.posts_view import PostsView, PostDetailView
from api.views.posts.x_view import XPostView

urlpatterns = [
    path('', PostsView.as_view(), name='posts-list'),
    path('<uuid:pk>/', PostDetailView.as_view(), name='post-detail'),
    path('<uuid:pk>/x/', XPostView.as_view(), name='post-detail-x')
]