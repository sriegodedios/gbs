from datetime import timedelta
from unittest.mock import Mock
from uuid import uuid4

from django.test import TransactionTestCase
from django.utils import timezone

from core.contracts.queries.posts import PublicationContent

from publishing.models import (
    Publication,
    PublicationStatus,
    PublicationAttemptStatus,
)
from publishing.policies.ownership import CLAIM_TIMEOUT
from publishing.ports.errors import (
    PublisherError,
    PublicationFailureType,
)
from publishing.ports.publisher import PublishResult
from publishing.services.execution import execute_publication
from publishing.services.recovery import recover_publication


class PublicationExecutionIntegrationTests(TransactionTestCase):

    def setUp(self):
        self.publication = Publication.objects.create(
            source_event_id=uuid4(),
            schedule_id=uuid4(),
            post_id=uuid4(),
            status=PublicationStatus.PENDING,
        )

        self.content = PublicationContent(
            post_id=self.publication.post_id,
            connection_id=uuid4(),
            platform="X",
            text="GBS integration test",
        )

        self.publisher = Mock()

    def execute(self):
        return execute_publication(
            publication_id=self.publication.id,
            content_reader=lambda _: self.content,
            publisher_resolver=lambda _: self.publisher,
            media_reader=Mock(
                side_effect=AssertionError(
                    "Text publications should not read media."
                )
            ),
            max_media_bytes=5_000_000,
            max_media_items=4,
        )

    def expire_claim(self):
        Publication.objects.filter(
            id=self.publication.id,
        ).update(
            claimed_at=(
                timezone.now()
                - CLAIM_TIMEOUT
                - timedelta(seconds=1)
            ),
        )

    def test_successful_publication(self):
        # Arrange
        def publish(request, *, authorize_send):
            authorize_send()
            return PublishResult(
                external_post_id="123456789",
            )

        self.publisher.publish.side_effect = publish

        # Act
        result = self.execute()

        # Assert
        self.publication.refresh_from_db()
        attempt = self.publication.attempts.get()

        self.assertTrue(result)
        self.assertEqual(
            self.publication.status,
            PublicationStatus.PUBLISHED,
        )
        self.assertEqual(
            attempt.status,
            PublicationAttemptStatus.SUCCEEDED,
        )
        self.assertEqual(
            attempt.external_post_id,
            "123456789",
        )
        self.assertIsNotNone(attempt.send_authorized_at)
        self.assertIsNone(self.publication.claim_token)

    def test_transient_failure_then_success(self):
        # Arrange
        def rate_limited(request, *, authorize_send):
            authorize_send()

            raise PublisherError(
                failure_type=PublicationFailureType.TRANSIENT,
                error_code="RATE_LIMITED",
                message="Rate limit exceeded.",
                retry_after_seconds=60,
            )

        self.publisher.publish.side_effect = rate_limited

        # Act
        self.execute()
        self.publication.refresh_from_db()

        # Assert
        self.assertEqual(
            self.publication.status,
            PublicationStatus.PENDING,
        )
        self.assertIsNotNone(
            self.publication.next_attempt_at,
        )
        self.assertEqual(
            self.publication.attempts.count(),
            1,
        )

        # Arrange: retry is not yet due.

        # Act
        result = self.execute()

        # Assert
        self.assertFalse(result)
        self.publisher.publish.assert_called_once()

        # Arrange: simulate the retry becoming due.
        Publication.objects.filter(
            id=self.publication.id,
        ).update(
            next_attempt_at=timezone.now(),
        )

        def publish(request, *, authorize_send):
            authorize_send()
            return PublishResult(
                external_post_id="987654321",
            )

        self.publisher.publish.side_effect = publish

        # Act
        self.execute()

        # Assert
        self.publication.refresh_from_db()

        self.assertEqual(
            self.publication.status,
            PublicationStatus.PUBLISHED,
        )
        self.assertEqual(
            self.publication.attempts.count(),
            2,
        )
        self.assertEqual(
            self.publication.attempts.filter(
                status=PublicationAttemptStatus.FAILED,
            ).count(),
            1,
        )

    def test_recovery_before_send(self):
        # Arrange
        def abandoned_worker(request, *, authorize_send):
            self.expire_claim()

            recover_publication(
                publication_id=self.publication.id,
            )

            authorize_send()

            self.fail("Stale worker was authorized.")

        self.publisher.publish.side_effect = abandoned_worker

        # Act
        result = self.execute()

        # Assert
        self.publication.refresh_from_db()
        attempt = self.publication.attempts.get()

        self.assertFalse(result)
        self.assertEqual(
            self.publication.status,
            PublicationStatus.PENDING,
        )
        self.assertEqual(
            attempt.error_code,
            "ABANDONED_BEFORE_SEND",
        )
        self.assertIsNone(attempt.send_authorized_at)
        self.assertIsNotNone(
            self.publication.next_attempt_at,
        )

    def test_late_success_after_recovery(self):
        # Arrange
        def delayed_response(request, *, authorize_send):
            authorize_send()

            self.expire_claim()

            recover_publication(
                publication_id=self.publication.id,
            )

            return PublishResult(
                external_post_id="555555555",
            )

        self.publisher.publish.side_effect = delayed_response

        # Act
        result = self.execute()

        # Assert
        self.publication.refresh_from_db()
        attempt = self.publication.attempts.get()

        self.assertTrue(result)
        self.assertEqual(
            self.publication.status,
            PublicationStatus.PUBLISHED,
        )
        self.assertEqual(
            attempt.external_post_id,
            "555555555",
        )
        self.assertIsNone(self.publication.claim_token)
