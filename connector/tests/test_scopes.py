from unittest.mock import Mock, patch
from django.test import TestCase, SimpleTestCase
from django.db import connection
from django.utils import timezone
from datetime import timedelta
from connector.models import Credentials, Connections
from connector.services.connections import ConnectionService
from connector.services.credentials import CredentialService
from connector.x.tokens import normalize_tokens
from connector.x.authorization import XAuthorizationProvider
from connector.x.oauth import XOAuth

class TokenTests(SimpleTestCase):
    def test_normalization(self):
        for value, expected in [(' tweet.read  tweet.write\n', ['tweet.read', 'tweet.write']), ('', []), (None, [])]:
            self.assertEqual(normalize_tokens({'scope': value}), {'scopes': expected})
        self.assertEqual(normalize_tokens({'access_token': 'a'}), {'access_token': 'a'})

    @patch('requests.post')
    def test_both_refresh_adapters(self, post):
        post.return_value.json.return_value = {'scope': 'tweet.read tweet.write'}
        self.assertEqual(XAuthorizationProvider().refresh_token(refresh_token='r')['scopes'], ['tweet.read', 'tweet.write'])
        self.assertEqual(XOAuth().refresh('r')['scopes'], ['tweet.read', 'tweet.write'])
        post.return_value.json.return_value = {'access_token': 'new'}
        self.assertNotIn('scopes', XAuthorizationProvider().refresh_token(refresh_token='r'))

class StorageTests(TestCase):
    def test_connect_and_refresh(self):
        conn = ConnectionService().connect(provider='x', external_id='1', username='u', name='n', connected_by=None, tokens={'access_token': 'old', 'refresh_token': 'r', 'expires_in': 1}, scopes=['tweet.read'])
        provider = Mock()
        service = CredentialService({'x': provider})
        for extra, expected in [({}, ['tweet.read']), ({'scopes': ['tweet.write']}, ['tweet.write']), ({'scopes': []}, [])]:
            Credentials.objects.filter(connection=conn).update(expires_at=timezone.now()-timedelta(seconds=1))
            provider.refresh_token.return_value = {'access_token': 'new', 'expires_in': 3600, **extra}
            self.assertEqual(service.get_access_token(connection_id=conn.pk), 'new')
            cred = Credentials.objects.get(connection=conn)
            self.assertEqual(cred.scopes, expected)
            self.assertEqual(cred.refresh_token, 'r')

    def test_scope_update_preserves_legacy_text_and_encrypted_tokens(self):
        conn = Connections.objects.create(platform="x", external_id="1", username="u")
        original = " tweet.read  tweet.write\n"
        cred = Credentials.objects.create(
            connection=conn, access_token="secret", refresh_token="refresh",
            legacy_scope=original,
        )

        def stored_tokens():
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT access_token, refresh_token FROM connector_credentials WHERE id = %s",
                    [Credentials._meta.pk.get_db_prep_value(cred.pk, connection)],
                )
                return cursor.fetchone()

        before = stored_tokens()
        self.assertNotEqual(before[0], "secret")
        self.assertNotEqual(before[1], "refresh")
        cred.scopes = normalize_tokens({"scope": original})["scopes"]
        cred.save(update_fields=["scopes"])
        cred.refresh_from_db()

        self.assertEqual(cred.scopes, ["tweet.read", "tweet.write"])
        self.assertEqual(cred.legacy_scope, original)
        self.assertEqual(stored_tokens(), before)
