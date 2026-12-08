import base64
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from media.models import Media


class MediaUploadTests(TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.settings_override = override_settings(MEDIA_ROOT=self.root, MEDIA_URL='/media/')
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.client = APIClient()
        self.url = reverse('media-list')

    def image(self):
        return SimpleUploadedFile('photo.png', base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII='
        ), content_type='image/png')

    def assert_nothing_saved(self):
        self.assertEqual(Media.objects.count(), 0)
        self.assertFalse(any(p.is_file() for p in self.root.rglob('*')))

    def test_multipart_upload_returns_uploadcn_result_and_saves_file(self):
        file = self.image()
        expected = file.read()
        file.seek(0)
        response = self.client.post(self.url, {
            'file': file, 'mime_type': 'video/mp4', 'size_bytes': 999,
            'original_filename': 'fake.mp4',
        }, format='multipart')
        self.assertEqual(response.status_code, 201, response.data)
        data = response.json()
        self.assertEqual(data['id'], data['key'])
        self.assertEqual(data['original_filename'], 'photo.png')
        self.assertEqual(data['mime_type'], 'image/png')
        self.assertEqual(data['size_bytes'], len(expected))
        self.assertTrue(data['url'].startswith('http://testserver/media/file/'))
        media = Media.objects.get(pk=data['id'])
        with media.file.open('rb') as saved:
            self.assertEqual(saved.read(), expected)
        detail = self.client.get(reverse('media-detail', kwargs={'pk': media.pk}))
        self.assertEqual(detail.json(), data)

    def test_uploaded_id_can_be_attached_to_post(self):
        upload = self.client.post(self.url, {'file': self.image()}, format='multipart')
        self.assertEqual(upload.status_code, 201)
        result = upload.json()
        post = self.client.post(reverse('posts-list'), {
            'type': 'X', 'content': {
                'body': 'Photo', 'type': 'IMAGE', 'media': [result['key']],
            },
        }, format='json')
        self.assertEqual(post.status_code, 201, post.data)
        attachments = post.json()['content']['media_container']['media']
        self.assertEqual(attachments, [{'media': result['id']}])

    def test_missing_empty_and_unsupported_files(self):
        payloads = [
            {},
            {'file': SimpleUploadedFile('empty.png', b'', content_type='image/png')},
            {'file': SimpleUploadedFile('page.html', b'<html/>', content_type='text/html')},
            {'file': SimpleUploadedFile('page.html', b'<html/>', content_type='image/png')},
        ]
        for payload in payloads:
            with self.subTest(payload=payload):
                response = self.client.post(self.url, payload, format='multipart')
                self.assertEqual(response.status_code, 400, response.data)
                self.assert_nothing_saved()

    @override_settings(MEDIA_UPLOAD_MAX_BYTES=1)
    def test_oversized_file_is_not_saved(self):
        response = self.client.post(self.url, {'file': self.image()}, format='multipart')
        self.assertEqual(response.status_code, 400)
        self.assert_nothing_saved()

    def test_multiple_files_in_one_request_are_rejected(self):
        response = self.client.post(self.url, {'file': [self.image(), self.image()]}, format='multipart')
        self.assertEqual(response.status_code, 400)
        self.assert_nothing_saved()

    def test_json_is_not_an_upload(self):
        response = self.client.post(self.url, {'file': 'photo.png'}, format='json')
        self.assertEqual(response.status_code, 415)
        self.assert_nothing_saved()

    def test_database_failure_removes_the_uploaded_file(self):
        def fail_after_storage_write(media, *args, **kwargs):
            media.file.save(media.file.name, media.file.file, save=False)
            raise IntegrityError('Simulated database failure')

        with patch.object(Media, 'save', fail_after_storage_write):
            with self.assertRaises(IntegrityError):
                self.client.post(self.url, {'file': self.image()}, format='multipart')
        self.assert_nothing_saved()
