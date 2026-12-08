from django.conf import settings

from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from connector.models import Connections


class ConnectionListView(APIView):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAdminUser]

    def get_permissions(self):
        if settings.DEBUG:
            return [AllowAny()]
        return super().get_permissions()

    def get(self, request):
        # Select only public account metadata; never serialize credential relations.
        accounts = Connections.objects.order_by("-created_at", "id").values(
            "id", "platform", "username", "active", "profile_image_url"
        )
        response = Response(list(accounts))
        response["Cache-Control"] = "no-store"
        return response
