from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from posts.models.posts.posts import Posts, PostType
from posts.models.posts.x import XPosts, XPostType


class XPostTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.post = Posts.objects.create(type=PostType.X)

    def test_create_and_read_x_content(self):
        response = self.client.post(
            reverse("post-detail-x", kwargs={"pk": self.post.pk}),
            {"body": "Test X content", "type": XPostType.IMAGE},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        content = XPosts.objects.get(post=self.post)
        self.assertEqual(content.body, "Test X content")
        self.assertEqual(content.type, XPostType.IMAGE)

        response = self.client.get(
            reverse("post-detail", kwargs={"pk": self.post.pk})
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["content"]["body"], content.body)
        self.assertEqual(response.data["content"]["type"], content.type)

    def test_x_post_without_content(self):
        response = self.client.get(
            reverse("post-detail", kwargs={"pk": self.post.pk})
        )
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["content"])


class CompletePostTests(TestCase):
    def setUp(self):
        from media.models import Media
        self.client = APIClient()
        # Metadata fixtures only: no uploaded files are written during these tests.
        self.images = Media.objects.bulk_create([
            Media(file=f"fixtures/{i}.jpg", original_filename=f"{i}.jpg",
                  mime_type="image/jpeg", size_bytes=10)
            for i in range(5)
        ])
        self.url = reverse("posts-list")

    def create_x(self, **content):
        return self.client.post(self.url, {
            "type": "X", "content": {"body": "Hello", **content},
        }, format="json")

    def assert_no_posts(self):
        from posts.models.posts.x import XMediaContainer, XMediaAttachment, XMediaTag
        from posts.models.posts.instagram import InstagramPosts, InstagramMediaContainer, InstagramTaggedUsers
        for model in [Posts, XPosts, XMediaContainer, XMediaAttachment, XMediaTag,
                      InstagramPosts, InstagramMediaContainer, InstagramTaggedUsers]:
            self.assertEqual(model.objects.count(), 0, model.__name__)

    def test_text_post_needs_no_media_container(self):
        response = self.create_x()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], "DRAFT")
        self.assertEqual(response.data["content"]["body"], "Hello")
        self.assertIsNone(response.data["content"]["media_container"])

    def test_x_image_and_tags_round_trip(self):
        response = self.create_x(type="IMAGE", media=[str(self.images[0].pk)], tagged_users=["123"])
        self.assertEqual(response.status_code, 201, response.data)
        container = response.data["content"]["media_container"]
        self.assertEqual(str(container["media"][0]["media"]), str(self.images[0].pk))
        self.assertEqual(container["tagged_users"], [{"x_user_id": "123"}])
        detail = self.client.get(reverse("post-detail", kwargs={"pk": response.data["id"]}))
        self.assertEqual(detail.data, response.data)

    def test_invalid_later_attachment_rolls_back_everything(self):
        response = self.create_x(type="IMAGE", media=[str(m.pk) for m in self.images])
        self.assertEqual(response.status_code, 400, response.data)
        self.assert_no_posts()
        from media.models import Media
        self.assertEqual(Media.objects.count(), 5)

    def test_text_with_media_is_rejected_and_rolled_back(self):
        response = self.create_x(media=[str(self.images[0].pk)])
        self.assertEqual(response.status_code, 400)
        self.assert_no_posts()

    def test_duplicate_tags_are_rejected(self):
        response = self.create_x(type="IMAGE", media=[str(self.images[0].pk)], tagged_users=["123", "123"])
        self.assertEqual(response.status_code, 400)
        self.assert_no_posts()

    def test_bad_content_and_missing_media_are_rejected(self):
        import uuid
        for content in [None, [], "invalid", {"body": "Hi", "media": [str(uuid.uuid4())]}, {"body": ""}]:
            with self.subTest(content=content):
                response = self.client.post(self.url, {"type": "X", "content": content}, format="json")
                self.assertEqual(response.status_code, 400, response.data)
                self.assert_no_posts()

    def test_status_cannot_be_supplied_by_client(self):
        response = self.client.post(self.url, {"type": "X", "status": "PUBLISHED"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "DRAFT")
        self.assertIsNone(response.data["content"])

    def test_instagram_media_and_tags_round_trip(self):
        response = self.client.post(self.url, {
            "type": "INSTAGRAM",
            "content": {"caption": "Hello", "media_container": [{
                "media": str(self.images[0].pk), "position": 0, "alt_text": "Photo",
                "tagged_users": [{"instagram_username": "Example", "x_position": 0.2, "y_position": 0.4}],
            }]},
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        container = response.data["content"]["media_container"][0]
        self.assertEqual(container["alt_text"], "Photo")
        self.assertEqual(container["tagged_users"][0]["instagram_username"], "example")
        detail = self.client.get(reverse("post-detail", kwargs={"pk": response.data["id"]}))
        self.assertEqual(detail.data, response.data)

    def test_instagram_tag_failure_rolls_back_parent_and_media(self):
        response = self.client.post(self.url, {
            "type": "INSTAGRAM", "content": {"media_container": [{
                "media": str(self.images[0].pk),
                "tagged_users": [{"instagram_username": "example"}],
            }]},
        }, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assert_no_posts()

    def test_instagram_duplicate_positions_roll_back(self):
        response = self.client.post(self.url, {
            "type": "INSTAGRAM", "content": {"type": "CAROUSEL", "media_container": [
                {"media": str(m.pk), "position": 0} for m in self.images[:2]
            ]},
        }, format="json")
        self.assertEqual(response.status_code, 400, response.data)
        self.assert_no_posts()

    def test_instagram_empty_content_remains_a_draft(self):
        response = self.client.post(self.url, {"type": "INSTAGRAM", "content": {}}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["content"]["media_container"], [])

    def test_existing_x_endpoint_rejects_duplicate_wrong_platform_and_status(self):
        for platform, status in [("INSTAGRAM", "DRAFT"), ("X", "SUBMITTED")]:
            post = Posts.objects.create(type=platform, status=status)
            response = self.client.post(reverse("post-detail-x", kwargs={"pk": post.pk}), {"body": "Hello"})
            self.assertEqual(response.status_code, 400)
        post = Posts.objects.create(type="X")
        url = reverse("post-detail-x", kwargs={"pk": post.pk})
        self.assertEqual(self.client.post(url, {"body": "Hello"}).status_code, 201)
        self.assertEqual(self.client.post(url, {"body": "Again"}).status_code, 400)
        self.assertEqual(XPosts.objects.filter(post=post).count(), 1)

    def test_model_tag_uniqueness(self):
        from django.core.exceptions import ValidationError
        from posts.models.posts.x import XMediaContainer, XMediaTag
        post = Posts.objects.create(type="X")
        content = XPosts.objects.create(post=post, body="Hello", type="IMAGE")
        container = XMediaContainer.objects.create(post=content)
        tag = XMediaTag.objects.create(container=container, x_user_id="123")
        tag.save()
        with self.assertRaises(ValidationError):
            XMediaTag.objects.create(container=container, x_user_id="123")
