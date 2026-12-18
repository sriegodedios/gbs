import base64
import json

from datetime import timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.files.base import ContentFile
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from requests import Response, ReadTimeout

from connector.models import Connections, Credentials
from media.models import Media

from posts.models import Posts, PostStatus, PostType
from posts.models.posts.x import (
    XPosts,
    XPostType,
    XMediaContainer,
    XMediaAttachment,
)

from posts.services.submission import submit_post

from core.outbox.dispatcher import dispatch_next_event
from scheduling.services.scheduling import dispatch_next_schedule

from publishing.models import (
    Publication,
    PublicationStatus,
    PublicationAttemptStatus,
)

from publishing.ports.errors import PublicationFailureType

from config.composition import run_publication


class PhotoPublicationPipelineTests(TransactionTestCase):

    def setUp(self):
        # Isolate file storage.
        directory = self.enterContext(
            TemporaryDirectory()
        )

        self.enterContext(
            override_settings(MEDIA_ROOT=directory)
        )

        # Prevent real external requests.
        self.http = self.enterContext(
            patch(
                "requests.sessions.Session.request",
                side_effect=AssertionError(
                    "Unexpected external request."
                ),
            )
        )

        self.connection = Connections.objects.create(
            platform="X",
            external_id="123456789",
            username="gbs_test",
            active=True,
        )

        Credentials.objects.create(
            connection=self.connection,
            access_token="test-access-token",
            refresh_token="test-refresh-token",
            expires_at=timezone.now() + timedelta(hours=1),
            scopes=[
                "tweet.read",
                "tweet.write",
                "users.read",
                "media.write",
                "offline.access",
            ],
        )

        self.post = Posts.objects.create(
            type=PostType.X,
            status=PostStatus.DRAFT,
        )

        self.x_post = XPosts.objects.create(
            post=self.post,
            body="GBS photo integration test.",
            type=XPostType.IMAGE,
        )

        container = XMediaContainer.objects.create(
            post=self.x_post,
        )

        self.first = Media.objects.create(
            file=ContentFile(
                b"first-photo-contents",
                name="first.png",
            ),
            original_filename="first.png",
            mime_type="image/png",
        )

        self.second = Media.objects.create(
            file=ContentFile(
                b"second-photo-contents",
                name="second.png",
            ),
            original_filename="second.png",
            mime_type="image/png",
        )

        # Insert in reverse order intentionally.
        XMediaAttachment.objects.create(
            container=container,
            media=self.second,
            position=1,
        )

        XMediaAttachment.objects.create(
            container=container,
            media=self.first,
            position=0,
        )

        submit_post(post_id=self.post.id)

        self.assertTrue(dispatch_next_event())
        self.assertTrue(dispatch_next_schedule())
        self.assertTrue(dispatch_next_event())

        self.publication = Publication.objects.get(
            post_id=self.post.id,
        )

        self.assertTrue(dispatch_next_event())

        self.events = []
        self.fail_second_upload = False
        self.timeout_on_create = False

        self.http.side_effect = self.fake_http

    @staticmethod
    def response(status, payload):
        response = Response()
        response.status_code = status
        response._content = json.dumps(payload).encode("utf-8")
        return response

    def fake_http(self, method, url, **kwargs):

        attempt = self.publication.attempts.get()

        authorized = (
            attempt.send_authorized_at is not None
        )

        if url == "https://api.x.com/2/media/upload":

            content = base64.b64decode(
                kwargs["json"]["media"],
                validate=True,
            )

            self.events.append(
                ("upload", content, authorized)
            )

            if (
                self.fail_second_upload
                and content == b"second-photo-contents"
            ):
                return self.response(
                    503,
                    {"title": "Service unavailable"},
                )

            media_id = (
                "111"
                if content == b"first-photo-contents"
                else "222"
            )

            return self.response(
                200,
                {"data": {"id": media_id}},
            )

        if url == "https://api.x.com/2/tweets":

            self.events.append(
                ("create_post", kwargs["json"], authorized)
            )

            if self.timeout_on_create:
                raise ReadTimeout(
                    "Simulated publication timeout."
                )

            return self.response(
                201,
                {"data": {"id": "987654321"}},
            )

        raise AssertionError(
            "Unexpected external endpoint."
        )

    def execute(self):
        result = run_publication(
            publication_id=self.publication.id,
        )

        self.publication.refresh_from_db()

        return result

    def test_successful_photo_publication(self):

        self.assertTrue(self.execute())

        self.assertEqual(
            self.publication.status,
            PublicationStatus.PUBLISHED,
        )

        attempt = self.publication.attempts.get()

        self.assertEqual(
            attempt.status,
            PublicationAttemptStatus.SUCCEEDED,
        )

        self.assertEqual(
            attempt.external_post_id,
            "987654321",
        )

        self.assertEqual(
            self.events,
            [
                (
                    "upload",
                    b"first-photo-contents",
                    False,
                ),
                (
                    "upload",
                    b"second-photo-contents",
                    False,
                ),
                (
                    "create_post",
                    {
                        "text": "GBS photo integration test.",
                        "media": {
                            "media_ids": ["111", "222"],
                        },
                    },
                    True,
                ),
            ],
        )

        self.assertEqual(self.http.call_count, 3)

    def test_partial_upload_failure(self):

        self.fail_second_upload = True

        self.execute()

        attempt = self.publication.attempts.get()

        self.assertEqual(
            attempt.status,
            PublicationAttemptStatus.FAILED,
        )

        self.assertEqual(
            attempt.failure_type,
            PublicationFailureType.TRANSIENT,
        )

        self.assertIsNone(
            attempt.send_authorized_at
        )

        self.assertEqual(
            self.publication.status,
            PublicationStatus.PENDING,
        )

        self.assertIsNotNone(
            self.publication.next_attempt_at
        )

        self.assertEqual(
            self.events,
            [
                (
                    "upload",
                    b"first-photo-contents",
                    False,
                ),
                (
                    "upload",
                    b"second-photo-contents",
                    False,
                ),
            ],
        )

        self.assertEqual(self.http.call_count, 2)

    def test_photo_publication_timeout(self):

        self.timeout_on_create = True

        self.execute()

        attempt = self.publication.attempts.get()

        self.assertEqual(
            attempt.status,
            PublicationAttemptStatus.UNKNOWN,
        )

        self.assertEqual(
            self.publication.status,
            PublicationStatus.UNKNOWN,
        )

        self.assertIsNotNone(
            attempt.send_authorized_at
        )

        self.assertIsNone(
            self.publication.next_attempt_at
        )

        self.assertEqual(
            self.events[-1][0],
            "create_post",
        )

        self.assertTrue(self.events[-1][2])
        self.assertEqual(self.http.call_count, 3)