from unittest.mock import Mock, call, patch
from uuid import uuid4
from django.db.models import Q
from django.utils import timezone

from django.test import SimpleTestCase

from core.contracts.queries.posts import PublicationContent, PublicationContentUnavailableError
from publishing.models import Publication, PublicationAttemptStatus, PublicationStatus
from publishing.ports.errors import PublicationFailureType, PublisherError
from publishing.ports.publisher import PublishRequest, PublishResult
from publishing.services.batch import process_publication_batch
from publishing.services.execution import execute_publication
from unittest.mock import ANY

class BatchTests(SimpleTestCase):

    def setUp(self):
        self.runner = Mock(return_value=False)
        self.ids = [uuid4() for _ in range(3)]

        self.now = timezone.now()

        self.enterContext(
            patch(
                "publishing.services.batch.timezone.now",
                return_value=self.now,
            )
        )

        self.query = self.enterContext(
            patch.object(Publication.objects, "filter")
        )

        self.eligible = (
            self.query.return_value.filter.return_value
        )

        self.eligible.order_by.return_value.values_list.return_value = (
            self.ids
        )

    def test_invalid_limits_do_no_work(self):
        for size, budget in [
            (0, 1),
            (-1, 1),
            (1, 0),
            (1, -1),
        ]:
            with self.assertRaises(ValueError):
                process_publication_batch(
                    runner=self.runner,
                    batch_size=size,
                    time_budget_seconds=budget,
                )

        self.query.assert_not_called()
        self.runner.assert_not_called()

    def test_counts_invocations_up_to_batch_size(self):
        count = process_publication_batch(
            runner=self.runner,
            batch_size=2,
        )

        self.query.assert_called_once_with(
            status=PublicationStatus.PENDING,
        )

        self.query.return_value.filter.assert_called_once_with(
            Q(next_attempt_at__isnull=True)
            | Q(next_attempt_at__lte=self.now)
        )

        self.eligible.order_by.assert_called_once_with(
            "created_at",
            "id",
        )

        self.assertEqual(
            self.runner.call_args_list,
            [
                call(self.ids[0]),
                call(self.ids[1]),
            ],
        )

        self.assertEqual(count, 2)

    @patch(
        "publishing.services.batch.monotonic",
        side_effect=[10, 10.5, 11],
    )
    def test_stops_at_exact_deadline(self, clock):
        count = process_publication_batch(
            runner=self.runner,
            time_budget_seconds=1,
        )

        self.runner.assert_called_once_with(
            self.ids[0]
        )

        self.assertEqual(count, 1)


class ExecutionTests(SimpleTestCase):
    def setUp(self):
        self.publication = Publication(post_id=uuid4())
        self.content = PublicationContent(
            post_id=self.publication.post_id, connection_id=uuid4(), platform="X", text="hello"
        )
        self.reader = Mock(return_value=self.content)
        self.resolver = Mock()
        self.publish = self.resolver.return_value.publish
        self.enterContext(patch.object(Publication.objects, "get", return_value=self.publication))
        module = "publishing.services.execution."
        self.claim = self.enterContext(patch(module + "claim_publication", return_value=uuid4()))
        self.record = self.enterContext(patch(module + "record_attempt_result"))
        self.complete = self.enterContext(patch(module + "complete_publication", return_value=True))

    def execute(self):
        return execute_publication(
            self.publication.pk,
            content_reader=self.reader,
            publisher_resolver=self.resolver,
            media_reader=Mock(
                side_effect=AssertionError(
                    "Text publications should not read media."
                )
            ),
            max_media_bytes=5_000_000,
            max_media_items=4,
        )

    def test_lost_claim_skips_execution(self):
        self.claim.return_value = None
        self.assertFalse(self.execute())
        self.reader.assert_not_called()
        self.publish.assert_not_called()
        self.record.assert_not_called()
        self.complete.assert_not_called()

    def test_success_records_evidence_for_claim(self):
        self.publish.return_value = PublishResult(external_post_id="123")
        self.assertTrue(self.execute())
        self.reader.assert_called_once_with(self.content.post_id)
        self.resolver.assert_called_once_with("X")
        self.publish.assert_called_once_with(
            PublishRequest(
                connection_id=self.content.connection_id,
                text="hello",
            ),
            authorize_send=ANY,
        )

        self.assertTrue(
            callable(self.publish.call_args.kwargs["authorize_send"])
        )

        self.record.assert_called_once_with(
            publication_id=self.publication.pk, attempt_id=self.claim.return_value,
            status=PublicationAttemptStatus.SUCCEEDED, external_post_id="123", error_code=None,
            failure_type=None, retry_after_seconds=None,
        )
        self.complete.assert_called_once_with(
            publication_id=self.publication.pk, claim_token=self.claim.return_value
        )

    def test_unavailable_content_fails_before_publishing(self):
        self.reader.side_effect = PublicationContentUnavailableError()
        self.execute()
        self.publish.assert_not_called()
        self.assertEqual(self.record.call_args.kwargs["status"], PublicationAttemptStatus.FAILED)
        self.assertEqual(self.record.call_args.kwargs["error_code"], "CONTENT_UNAVAILABLE")

    def test_ambiguous_outcome_is_unknown(self):
        self.publish.side_effect = PublisherError(
            PublicationFailureType.AMBIGUOUS, "SERVER_ERROR", "Server error"
        )
        self.execute()
        self.assertEqual(self.record.call_args.kwargs["status"], PublicationAttemptStatus.UNKNOWN)
        self.assertEqual(self.record.call_args.kwargs["error_code"], "SERVER_ERROR")
