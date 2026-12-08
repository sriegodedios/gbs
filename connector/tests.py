from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from django.test import SimpleTestCase, override_settings
from django.urls import resolve
from rest_framework.test import APIRequestFactory, force_authenticate

from connector.views import ConnectionListView


class ConnectionListTests(SimpleTestCase):
    def setUp(self):
        self.factory = APIRequestFactory()

    def test_route(self):
        self.assertIs(resolve("/connectors/").func.view_class, ConnectionListView)

    @override_settings(DEBUG=False)
    def test_anonymous_and_non_admin_cannot_list(self):
        for user in (None, SimpleNamespace(is_authenticated=True, is_staff=False)):
            request = self.factory.get("/connectors/")
            if user:
                force_authenticate(request, user=user)
            response = ConnectionListView.as_view()(request)
            self.assertEqual(response.status_code, 403)

    @patch("connector.views.Connections.objects")
    def test_admin_receives_only_display_fields(self, objects):
        row = {"id": uuid4(), "platform": "x", "username": "example", "active": True}
        objects.order_by.return_value.values.return_value = [row]
        request = self.factory.get("/connectors/")
        force_authenticate(request, user=SimpleNamespace(is_authenticated=True, is_staff=True))
        response = ConnectionListView.as_view()(request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [row])
        self.assertEqual(response["Cache-Control"], "no-store")
        objects.order_by.return_value.values.assert_called_once_with(
            "id", "platform", "username", "active", "profile_image_url"
        )

    @override_settings(DEBUG=True)
    @patch("connector.views.Connections.objects")
    def test_development_allows_anonymous_list(self, objects):
        objects.order_by.return_value.values.return_value = []
        request = self.factory.get("/connectors/")
        response = ConnectionListView.as_view()(request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])
        self.assertEqual(response["Cache-Control"], "no-store")
