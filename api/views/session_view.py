import json

from django.contrib.auth import authenticate, login, logout
from django.http import JsonResponse
from django.middleware.csrf import get_token, rotate_token
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from django.views.decorators.csrf import (
    csrf_protect,
    ensure_csrf_cookie,
)

def session_payload(request):

    user = request.user

    authenticated = user.is_authenticated

    authorized = (
        authenticated
        and user.is_active
        and user.is_staff
    )

    return {
        "authenticated": authenticated,
        "authorized": authorized,
        "username": (
            user.get_username()
            if authorized
            else None
        ),
        "csrf_token": get_token(request),
    }


@never_cache
@require_GET
@ensure_csrf_cookie
@csrf_protect
def session_view(request):
    return JsonResponse(session_payload(request))


@never_cache
@require_POST
@csrf_protect
def login_view(request):

    if request.content_type != "application/json":
        return JsonResponse(
            {"detail": "JSON content required."},
            status=415,
        )

    try:
        data = json.loads(request.body)

    except (ValueError, UnicodeDecodeError):
        return JsonResponse(
            {"detail": "Invalid request."},
            status=400,
        )

    if not isinstance(data, dict):
        return JsonResponse(
            {"detail": "Invalid request."},
            status=400,
        )

    username = data.get("username")
    password = data.get("password")

    if (
        not isinstance(username, str)
        or not isinstance(password, str)
        or not username
        or not password
        or len(username) > 254
        or len(password) > 1024
    ):
        return JsonResponse(
            {"detail": "Invalid credentials."},
            status=400,
        )

    user = authenticate(
        request,
        username=username,
        password=password,
    )

    if (
        user is None
        or not user.is_active
        or not user.is_staff
    ):
        return JsonResponse(
            {"detail": "Invalid username or password."},
            status=401,
        )

    login(request, user)

    return JsonResponse(session_payload(request))


@never_cache
@require_POST
@csrf_protect
def logout_view(request):

    logout(request)
    rotate_token(request)

    return JsonResponse(session_payload(request))
