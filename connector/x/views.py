from urllib.parse import urlencode

from django.conf import settings
from django.shortcuts import redirect

from requests.exceptions import RequestException

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAdminUser
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import AllowAny, IsAdminUser
from connector.services.oauth_state import InvalidOAuthState
from connector.x.services import (
    get_x_authorization_service,
    connect_x_account,
)

from connector.x import X_LOOKUP_PERMISSIONS


class XAuthorizeView(APIView):

    #authentication_classes = [SessionAuthentication]
    permission_classes = X_LOOKUP_PERMISSIONS

    def post(self, request):

        if not request.session.session_key:
            request.session.save()

        service = get_x_authorization_service()

        authorization_url = service.authorize(
            user_id=str(request.user.pk),
            session_key=request.session.session_key,
        )

        response = Response({
            "authorization_url": authorization_url,
        })

        response["Cache-Control"] = "no-store"

        return response


class XCallbackView(APIView):

    #authentication_classes = [SessionAuthentication]
    #permission_classes = [IsAdminUser]
    permission_classes = X_LOOKUP_PERMISSIONS

    def get(self, request):

        state = request.query_params.get("state")
        code = request.query_params.get("code")
        error = request.query_params.get("error")

        service = get_x_authorization_service()

        context = {
            "user_id": str(request.user.pk),
            "session_key": request.session.session_key,
        }

        try:
            if error or not code:
                service.state_service.consume(
                    provider="x",
                    state=state,
                    **context,
                )

                return self._redirect("denied")

            tokens = service.exchange_code(
                code=code,
                state=state,
                **context,
            )

            connect_x_account(
                tokens=tokens,
                connected_by=request.user,
            )

        except InvalidOAuthState:
            return self._redirect("invalid_state")

        except RequestException:
            return self._redirect("failed")

        return self._redirect("success")

    def _redirect(self, status: str):

        query = urlencode({
            "provider": "x",
            "status": status,
        })

        response = redirect(
            f"{settings.GBS_CONNECTIONS_URL}?{query}"
        )

        response["Cache-Control"] = "no-store"
        response["Referrer-Policy"] = "no-referrer"

        return response