from datetime import timedelta
from unittest.mock import patch

from django.test import TransactionTestCase
from django.utils import timezone

from connector.models import Connections, Credentials

from posts.models.posts.posts import (
    Posts,
    PostType,
    PostStatus,
)
from posts.models.posts.x import XPosts, XPostType
from posts.services.submission import submit_post

from core.outbox.dispatcher import dispatch_next_event
from core.outbox.models import OutboxEvent

from scheduling.models import Schedule, ScheduleStatus
from scheduling.services.scheduling import dispatch_next_schedule

from publishing.models import (
    Publication,
    PublicationStatus,
    PublicationAttemptStatus,
)

from config.composition import run_publication


class PublicationPipelineTests(TransactionTestCase):

    @patch("requests.sessions.Session.request")
    @patch("connector.x.client.XClient.create_post")
    def test_x_publication_pipeline(
        self,
        mock_create_post,
        mock_http,
    ):
        # Arrange
        mock_http.side_effect = AssertionError(
            "Unexpected external HTTP request."
        )

        connection = Connections.objects.create(
            platform="X",
            external_id="123456789",
            username="gbs_test",
            active=True,
        )

        Credentials.objects.create(
            connection=connection,
            access_token="test-access-token",
            refresh_token="test-refresh-token",
            expires_at=timezone.now() + timedelta(hours=1),
            scopes=[
                "tweet.read",
                "tweet.write",
                "users.read",
                "offline.access",
            ],
        )

        post = Posts.objects.create(
            type=PostType.X,
            status=PostStatus.DRAFT,
        )

        XPosts.objects.create(
            post=post,
            body="GBS end-to-end integration test.",
            type=XPostType.TEXT,
        )

        mock_create_post.return_value = {
            "data": {
                "id": "987654321",
                "text": "GBS end-to-end integration test.",
            }
        }

        # Act: submit and dispatch the post.
        submit_post(post_id=post.id)

        self.assertTrue(dispatch_next_event())

        schedule = Schedule.objects.get(post_id=post.id)

        self.assertTrue(dispatch_next_schedule())

        # Deliver PublicationRequested.
        self.assertTrue(dispatch_next_event())

        publication = Publication.objects.get(
            post_id=post.id,
        )

        # Deliver PublicationAccepted.
        self.assertTrue(dispatch_next_event())

        # Execute through the actual composition root.
        result = run_publication(
            publication_id=publication.id,
        )

        # Assert
        post.refresh_from_db()
        schedule.refresh_from_db()
        publication.refresh_from_db()

        attempt = publication.attempts.get()

        self.assertTrue(result)

        self.assertEqual(
            post.connection_id,
            connection.id,
        )

        self.assertEqual(
            schedule.status,
            ScheduleStatus.DISPATCHED,
        )

        self.assertEqual(
            publication.status,
            PublicationStatus.PUBLISHED,
        )

        self.assertEqual(
            attempt.status,
            PublicationAttemptStatus.SUCCEEDED,
        )

        self.assertEqual(
            attempt.external_post_id,
            "987654321",
        )

        self.assertIsNotNone(
            attempt.send_authorized_at,
        )

        self.assertIsNone(
            publication.claim_token,
        )

        self.assertFalse(
            OutboxEvent.objects.filter(
                requires_acknowledgment=True,
                acknowledged_at__isnull=True,
            ).exists()
        )

        mock_create_post.assert_called_once_with(
            access_token="test-access-token",
            text="GBS end-to-end integration test.",
            media_ids=(),
        )

        mock_http.assert_not_called()
