from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.test import TestCase, override_settings
from django.utils import timezone

from core.contracts.events import PostSubmitted
from core.outbox.services import record_event
from core.outbox.reconciliation import get_overdue_events, reconcile_next_event


@override_settings(OUTBOX_ACK_TIMEOUT_SECONDS=300)
class ReconciliationTests(TestCase):
    """ Create an event requiring acknowledgment.
        Simulate dispatch occurring 301 seconds ago.
        Invoke get_overdue_events().
        Assert that the recorded event is included."""
    def test_includes_overdue_unacknowledged_event(self):
        # Arrange
        event = record_event(PostSubmitted(post_id=uuid4()))
        event.dispatched_at = timezone.now() - timedelta(seconds=301)
        event.save(update_fields=["dispatched_at"])
        # Act
        overdue_events = get_overdue_events()

        # Assert
        self.assertIn(event, overdue_events)

    def test_excludes_within_timeout(self):
        # Arrange
        event = record_event(PostSubmitted(post_id=uuid4()))
        event.dispatched_at = timezone.now() - timedelta(seconds=299)
        event.save(update_fields=["dispatched_at"])
        # Act
        overdue_events = get_overdue_events()

        # Assert
        self.assertNotIn(event, overdue_events)

    def test_includes_event_at_exact_timeout_boundary(self):

         # Arrange
        fixed_now = timezone.now()

        event = record_event(PostSubmitted(post_id=uuid4()))
        event.dispatched_at = fixed_now - timedelta(seconds=300)
        event.save(update_fields=["dispatched_at"])

        # Act
        with patch(
            "core.outbox.reconciliation.timezone.now",
            return_value=fixed_now,
        ):  
            
            overdue_events = get_overdue_events()

        # Assert
        self.assertIn(event, overdue_events)

        # Arrange
        event = record_event(PostSubmitted(post_id=uuid4()))
        event.dispatched_at = timezone.now() - timedelta(seconds=301)
        event.acknowledged_at = timezone.now()
        event.save(update_fields=["dispatched_at", "acknowledged_at"])

        # Act
        overdue_events = get_overdue_events()

        # Assert
        self.assertNotIn(event, overdue_events)

    def test_excludes_events_not_requiring_acknowledgment(self):
        # Arrange
        fixed_now = timezone.now()
        

        event = record_event(
                    PostSubmitted(post_id=uuid4()), 
                    requires_acknowledgment=False
                )
        
        event.dispatched_at = fixed_now - timedelta(seconds=301)
        event.save(update_fields=["dispatched_at"])


        # Act
        overdue_events = get_overdue_events()

        # Assert
        self.assertNotIn(event, overdue_events)

    def test_excludes_events_never_dispatched(self):
        # Arrange       
        event = record_event(
            PostSubmitted(post_id=uuid4()), 
        )

         # Act
        overdue_events = get_overdue_events()


        # Assert
        self.assertNotIn(event, overdue_events)

    def test_successfully_redispatches_overdue_event(self):
    # Arrange
        fixed_now = timezone.now()

        event = record_event(PostSubmitted(post_id=uuid4()))
        event.dispatched_at = fixed_now - timedelta(seconds=301)
        event.save(update_fields=["dispatched_at"])

        # Act
        with (
            patch(
                "core.outbox.dispatcher.timezone.now",
                return_value=fixed_now,
            ),
            patch(
                "core.outbox.dispatcher.event_bus.publish"
            ) as mock_publish,
        ):
            result = reconcile_next_event()

        # Assert
        self.assertTrue(result)
        mock_publish.assert_called_once()

        event.refresh_from_db()

        self.assertEqual(event.dispatched_at, fixed_now)

        published_event = mock_publish.call_args.args[0]
        self.assertEqual(published_event.event_id, event.id)


def test_returns_false_when_no_eligible_events(self):
    # Arrange
    with patch(
        "core.outbox.dispatcher.event_bus.publish"
    ) as mock_publish:

        # Act
        result = reconcile_next_event()

    # Assert
    self.assertFalse(result)
    mock_publish.assert_not_called()


def test_prioritizes_oldest_dispatched_event(self):
    # Arrange
    fixed_now = timezone.now()

    older = record_event(PostSubmitted(post_id=uuid4()))
    older.dispatched_at = fixed_now - timedelta(seconds=600)
    older.save(update_fields=["dispatched_at"])

    newer = record_event(PostSubmitted(post_id=uuid4()))
    newer.dispatched_at = fixed_now - timedelta(seconds=301)
    newer.save(update_fields=["dispatched_at"])

    # Act
    with (
        patch(
            "core.outbox.dispatcher.event_bus.has_subscribers",
            return_value=True,
        ),
        patch(
            "core.outbox.dispatcher.event_bus.publish"
        ) as mock_publish,
    ):
        result = reconcile_next_event()

    # Assert
    self.assertTrue(result)
    mock_publish.assert_called_once()

    published_event = mock_publish.call_args.args[0]
    self.assertEqual(published_event.event_id, older.id)


def test_prevents_premature_repeated_dispatch(self):
    # Arrange
    fixed_now = timezone.now()

    event = record_event(PostSubmitted(post_id=uuid4()))
    event.dispatched_at = fixed_now - timedelta(seconds=301)
    event.save(update_fields=["dispatched_at"])

    # Act
    with (
        patch(
            "core.outbox.dispatcher.timezone.now",
            return_value=fixed_now,
        ),
        patch(
            "core.outbox.dispatcher.event_bus.has_subscribers",
            return_value=True,
        ),
        patch(
            "core.outbox.dispatcher.event_bus.publish"
        ) as mock_publish,
    ):
        first_result = reconcile_next_event()
        second_result = reconcile_next_event()

    # Assert
    self.assertTrue(first_result)
    self.assertFalse(second_result)
    mock_publish.assert_called_once()


def test_preserves_timestamp_when_publishing_fails(self):
    # Arrange
    event = record_event(PostSubmitted(post_id=uuid4()))
    original_timestamp = timezone.now() - timedelta(seconds=301)

    event.dispatched_at = original_timestamp
    event.save(update_fields=["dispatched_at"])

    # Act
    with (
        patch(
            "core.outbox.dispatcher.event_bus.has_subscribers",
            return_value=True,
        ),
        patch(
            "core.outbox.dispatcher.event_bus.publish",
            side_effect=ConnectionError("Broker unavailable"),
        ),
    ):
        with self.assertRaises(ConnectionError):
            reconcile_next_event()

    # Assert
    event.refresh_from_db()
    self.assertEqual(
        event.dispatched_at,
        original_timestamp,
    )
    self.assertIsNone(event.acknowledged_at)



            


            
            
    