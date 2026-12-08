from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .client import XConnector

from django.conf import settings



class XUserSearchView(APIView):
    #permission_classes = [IsAuthenticated]

    def get(self, request):
        query = request.query_params.get("query", "").strip()

        if not 1 <= len(query) <= 50:
            return Response(
                {"detail": "Invalid search query."},
                status=400
            )

        connector = XConnector(settings.X_BEARER_TOKEN)

        return Response(connector.search_users(query))

class XUserView(APIView):
    #permission_classes = [IsAuthenticated]

    def get(self, request, username):
        connector = XConnector(settings.X_BEARER_TOKEN)

        user = connector.get_user(username)

        if user is None:
            return Response(
                {"detail": "User not found."},
                status=404
            )

        return Response(user)