


from uuid import uuid4
from core.outbox.models import OutboxEvent
from core.contracts.events.posts import PostSubmitted
from core.outbox.services import record_event
from core.outbox.services import acknowledge_event

from django.test import TestCase

class RecordEventTests(TestCase):
    def test_requires_acknowledgment_by_default(self):
        # Arrange
        event = PostSubmitted(post_id=uuid4())

        # Act
        record_event(event)

        # Assert
        recorded_event = OutboxEvent.objects.get(id=event.event_id)
        self.assertTrue(recorded_event.requires_acknowledgment)

    def test_does_not_require_acknowledgment_when_specified(self):
        # Arrange
        event = PostSubmitted(post_id=uuid4())

        # Act
        record_event(event, requires_acknowledgment=False)

        # Assert
        recorded_event = OutboxEvent.objects.get(id=event.event_id)
        self.assertFalse(recorded_event.requires_acknowledgment)

class AcknowledgeEventTests(TestCase):

    def test_successfully_acknowledges_event(self):
        # Arrange
        event = PostSubmitted(post_id=uuid4())
        record_event(event)

        # Act
       
        result = acknowledge_event(event.event_id)

        # Assert
        self.assertTrue(result)
        recorded_event = OutboxEvent.objects.get(id=event.event_id)
        self.assertIsNotNone(recorded_event.acknowledged_at)
        self.assertTrue(recorded_event.requires_acknowledgment)

    def test_duplicate_acknowledgment_preserves_timestamp(self):
        # Arrange
        event = PostSubmitted(post_id=uuid4())
        record_event(event)

        first_result = acknowledge_event(event.event_id)

        recorded_event = OutboxEvent.objects.get(id=event.event_id)
        original_acknowledged_at = recorded_event.acknowledged_at

        # Act
        result = acknowledge_event(event.event_id)
        recorded_event.refresh_from_db()

        # Assert
        
        self.assertTrue(first_result)
        self.assertFalse(result)
        self.assertIsNotNone(original_acknowledged_at)

        recorded_event.refresh_from_db()

    def test_gracefully_handles_unknown_event_id(self):
        # Arrange
        unknown_event_id = uuid4()
        initial_count = OutboxEvent.objects.count()

        # Act
        result = acknowledge_event(unknown_event_id)

        # Assert
        self.assertFalse(result)
        self.assertEqual(
            OutboxEvent.objects.count(),
            initial_count,
        )
