from unittest.mock import Mock
from uuid import uuid4

from django.test import SimpleTestCase
from requests.exceptions import HTTPError, Timeout

from connector.x.publisher import XPublisher
from publishing.ports.errors import PublicationFailureType as Failure, PublisherError
from publishing.ports.publisher import PublishRequest
from unittest.mock import Mock

class XPublisherTests(SimpleTestCase):
    def setUp(self):
        self.credentials = Mock()
        self.client = Mock()
        self.publisher = XPublisher(self.credentials, self.client)
        self.request = PublishRequest(connection_id=uuid4(), text="hello")

    def assert_failure(self, failure, code):
        with self.assertRaises(PublisherError) as caught:
            self.publisher.publish(
                self.request,
                authorize_send=Mock(),
            )
        self.assertEqual(caught.exception.failure_type, failure)
        self.assertEqual(caught.exception.error_code, code)

    def test_timeout_before_and_after_sending(self):
        self.credentials.get_access_token.side_effect = Timeout()
        self.assert_failure(Failure.TRANSIENT, "CREDENTIAL_REQUEST_FAILED")
        self.client.create_post.assert_not_called()

        self.credentials.get_access_token.side_effect = None
        self.client.create_post.side_effect = Timeout()
        self.assert_failure(Failure.AMBIGUOUS, "PUBLICATION_OUTCOME_UNKNOWN")

    def test_http_failures(self):
        for status, problem, failure, code in [
            (400, "", Failure.PERMANENT, "INVALID_REQUEST"),
            (401, "", Failure.PERMANENT, "UNAUTHORIZED"),
            (403, "", Failure.PERMANENT, "FORBIDDEN"),
            (429, "/rate-limit-exceeded", Failure.TRANSIENT, "RATE_LIMITED"),
            (429, "/usage-capped", Failure.PERMANENT, "USAGE_LIMIT"),
            (503, "", Failure.AMBIGUOUS, "SERVER_ERROR"),
        ]:
            with self.subTest(status=status, problem=problem):
                response = Mock(status_code=status)
                response.json.return_value = {"type": problem}
                self.client.create_post.side_effect = HTTPError(response=response)
                self.assert_failure(failure, code)

    def test_success_requires_a_nonblank_post_id(self):
        for response in [None, {}, {"data": {"id": " "}}, {"data": {"id": 123}}]:
            with self.subTest(response=response):
                self.client.create_post.return_value = response
                self.assert_failure(Failure.AMBIGUOUS, "INVALID_SUCCESS_RESPONSE")

        self.client.create_post.return_value = {"data": {"id": "123"}}
        self.assertEqual(
            self.publisher.publish(
                self.request,
                authorize_send=Mock(),
            ).external_post_id, "123"
        )
