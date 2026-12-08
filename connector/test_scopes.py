from unittest.mock import Mock, patch
from django.test import TestCase, TransactionTestCase, SimpleTestCase
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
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

class MigrationTests(TransactionTestCase):
    def test_preserves_original_text_and_encrypted_tokens(self):
        executor = MigrationExecutor(connection)
        executor.migrate([('connector', '0001_initial')])
        apps = executor.loader.project_state([('connector', '0001_initial')]).apps
        Conn = apps.get_model('connector', 'Connections')
        Cred = apps.get_model('connector', 'Credentials')
        ids = []
        for i, text in enumerate([' tweet.read  tweet.write\n', '']):
            conn = Conn.objects.create(platform='x', external_id=str(i), username='u')
            cred = Cred.objects.create(connection=conn, access_token='secret', refresh_token='refresh', scope=text)
            ids.append((cred.pk, text))
        with connection.cursor() as cursor:
            cursor.execute('SELECT id, access_token, refresh_token FROM connector_credentials ORDER BY id')
            before = cursor.fetchall()
        executor = MigrationExecutor(connection)
        executor.migrate([('connector', '0002_alter_credentials_scope')])
        for pk, text in ids:
            cred = Credentials.objects.get(pk=pk)
            self.assertEqual(cred.scopes, text.split())
            self.assertEqual(cred.legacy_scope, text)
        with connection.cursor() as cursor:
            cursor.execute('SELECT id, access_token, refresh_token FROM connector_credentials ORDER BY id')
            self.assertEqual(cursor.fetchall(), before)
