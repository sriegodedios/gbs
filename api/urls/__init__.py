from django.urls import include, path

urlpatterns = [
    path('posts/', include('api.urls.posts')),
    path('media/', include('api.urls.media')),
    path('connectors/x/', include('api.urls.connectors')),
]