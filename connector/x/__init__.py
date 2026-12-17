from requests.exceptions import HTTPError, RequestException

from rest_framework.exceptions import APIException
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from connector.models import Connections
from connector.services.credentials import (
    ConnectionInactive,
    ReauthorizationRequired,
)
from django.conf import settings
from rest_framework.permissions import AllowAny, IsAdminUser

from .client import XConnector

X_LOOKUP_PERMISSIONS = [
    AllowAny
    if (
        settings.DEBUG
        and settings.DATABASES["default"]["NAME"] == "gbs_sandbox"
    )
    else IsAdminUser
]

class XConnectionUnavailable(APIException):
    status_code = 503
    default_detail = "No usable X connection is available."
    default_code = "x_connection_unavailable"


class XServiceUnavailable(APIException):
    status_code = 503
    default_detail = "X is temporarily unavailable."
    default_code = "x_service_unavailable"


class XUpstreamError(APIException):
    status_code = 502
    default_detail = "X rejected the upstream request."
    default_code = "x_upstream_error"


def get_x_connector() -> XConnector:

    # Local import prevents a circular dependency.
    from connector.providers import get_credential_service

    try:
        connection = Connections.objects.get(
            platform__iexact="x",
            active=True,
        )

    except (
        Connections.DoesNotExist,
        Connections.MultipleObjectsReturned,
    ) as exc:
        raise XConnectionUnavailable() from exc

    try:
        access_token = (
            get_credential_service().get_access_token(
                connection_id=connection.id,
            )
        )

    except (
        ConnectionInactive,
        ReauthorizationRequired,
        Connections.DoesNotExist,
    ) as exc:
        raise XConnectionUnavailable(
            "The X account requires corrective action."
        ) from exc

    except HTTPError as exc:
        raise XConnectionUnavailable(
            "X credential refresh failed."
        ) from exc

    except RequestException as exc:
        raise XServiceUnavailable() from exc

    return XConnector(
        access_token,
        cache_namespace=str(connection.id),
    )


def handle_x_error(exc: HTTPError):

    status_code = (
        exc.response.status_code
        if exc.response is not None
        else None
    )

    if status_code == 401:
        raise XConnectionUnavailable(
            "X rejected the connected account credentials."
        ) from exc

    if status_code == 429:
        raise XServiceUnavailable(
            "X rate or usage limit reached."
        ) from exc

    if status_code is not None and status_code >= 500:
        raise XServiceUnavailable() from exc

    raise XUpstreamError() from exc


class XUserSearchView(APIView):

    permission_classes = X_LOOKUP_PERMISSIONS

    def get(self, request):

        query = request.query_params.get(
            "query", ""
        ).strip()

        if not 1 <= len(query) <= 50:
            return Response(
                {"detail": "Invalid search query."},
                status=400,
            )

        connector = get_x_connector()

        try:
            users = connector.search_users(query)

        except HTTPError as exc:
            handle_x_error(exc)

        except RequestException as exc:
            raise XServiceUnavailable() from exc

        return Response(users)


class XUserView(APIView):

    permission_classes = X_LOOKUP_PERMISSIONS

    def get(self, request, username):

        connector = get_x_connector()

        try:
            user = connector.get_user(username)

        except HTTPError as exc:

            if (
                exc.response is not None
                and exc.response.status_code == 404
            ):
                return Response(
                    {"detail": "User not found."},
                    status=404,
                )

            handle_x_error(exc)

        except RequestException as exc:
            raise XServiceUnavailable() from exc

        if user is None:
            return Response(
                {"detail": "User not found."},
                status=404,
            )

        return Response(user)
