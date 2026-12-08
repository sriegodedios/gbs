from django.urls import path

from connector.x import XUserSearchView, XUserView

urlpatterns = [
    path('x/users/search/', XUserSearchView.as_view(), name='x-user-search'),
    path("users/<str:username>/", XUserView.as_view(), name="x-user-detail"),
]
