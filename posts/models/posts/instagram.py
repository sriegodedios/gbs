from django.db import models
from django.db.models.functions import Lower
from core.models import PrimaryModel
from media.models import Media
from . import Posts

from django.core.validators import (
    RegexValidator,
    MinValueValidator,
    MaxValueValidator,
    MaxLengthValidator
)

from django.core.exceptions import (
    ValidationError,
    ObjectDoesNotExist
)


class InstagramPostType(models.TextChoices):
    IMAGE = "IMAGE", "Image"
    CAROUSEL = "CAROUSEL", "Carousel"
    REELS = "REELS", "Reel"
    STORY = "STORY", "Story"


class InstagramPosts(PrimaryModel):
    post = models.OneToOneField(
        Posts,
        on_delete=models.CASCADE,
        related_name="instagram_post"
    )

    type = models.CharField(
        max_length=10,
        choices=InstagramPostType,
        default=InstagramPostType.IMAGE
    )

    caption = models.TextField(
        blank=True,
        validators=[MaxLengthValidator(2200)]
    )

    def clean(self):
        super().clean()

        if self.type == InstagramPostType.STORY and self.caption:
            raise ValidationError({
                "caption": "Stories do not support captions."
            })

    def validate_for_submission(self):
        self.full_clean()

        containers = self.media_container.all()
        count = containers.count()

        if self.type == InstagramPostType.CAROUSEL:
            if not 2 <= count <= 20:
                raise ValidationError(
                    "Carousels must contain between 2 and 20 media items."
                )

        elif count != 1:
            raise ValidationError(
                "This post type requires exactly one media item."
            )

        for container in containers:
            container.full_clean()

            for user in container.instagramtaggedusers_set.all():
                user.full_clean()

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


class InstagramMediaContainer(PrimaryModel):
    post = models.ForeignKey(
        InstagramPosts,
        on_delete=models.CASCADE,
        related_name="media_container"
    )

    position = models.PositiveIntegerField(default=0)

    media = models.ForeignKey(
        Media,
        on_delete=models.CASCADE
    )

    alt_text = models.TextField(
        blank=True,
        validators=[MaxLengthValidator(1000)]
    )

    thumb_offset = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    def clean(self):
        super().clean()

        try:
            post = self.post
            media = self.media
        except ObjectDoesNotExist:
            return

        is_image = media.mime_type == "image/jpeg"
        is_video = media.mime_type in (
            "video/mp4",
            "video/quicktime"
        )

        errors = {}

        if not is_image and not is_video:
            errors["media"] = "Unsupported media format."

        if post.type == InstagramPostType.IMAGE and not is_image:
            errors["media"] = "Image posts require an image."

        if post.type == InstagramPostType.REELS and not is_video:
            errors["media"] = "Reels require a video."

        if post.type == InstagramPostType.CAROUSEL:
            if self.position >= 20:
                errors["position"] = (
                    "Carousel position must be between 0 and 19."
                )

        elif self.position != 0:
            errors["position"] = (
                "Non-carousel posts must have a position of 0."
            )

        if self.alt_text:
            if not is_image or post.type not in (
                InstagramPostType.IMAGE,
                InstagramPostType.CAROUSEL
            ):
                errors["alt_text"] = (
                    "Alternative text is only supported on feed images."
                )

        if self.thumb_offset is not None:
            if not is_video or post.type not in (
                InstagramPostType.REELS,
                InstagramPostType.CAROUSEL
            ):
                errors["thumb_offset"] = (
                    "Thumbnail offsets are only supported on "
                    "reels and carousel videos."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    class Meta:
        ordering = ["position"]

        constraints = [
            models.UniqueConstraint(
                fields=["post", "position"],
                name="unique_instagram_media_position"
            )
        ]


class InstagramTaggedUsers(PrimaryModel):
    container = models.ForeignKey(
        InstagramMediaContainer,
        on_delete=models.CASCADE
    )

    instagram_username = models.CharField(
        max_length=30,
        validators=[
            RegexValidator(
                regex=r"^[a-zA-Z0-9._]+\Z",
                message=(
                    "Username must contain only letters, numbers, "
                    "underscores, and periods."
                )
            )
        ]
    )

    x_position = models.FloatField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0.0),
            MaxValueValidator(1.0)
        ]
    )

    y_position = models.FloatField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(0.0),
            MaxValueValidator(1.0)
        ]
    )

    def clean(self):
        super().clean()

        if self.instagram_username:
            self.instagram_username = self.instagram_username.lower()

        try:
            post = self.container.post
            media = self.container.media
        except ObjectDoesNotExist:
            return

        has_x = self.x_position is not None
        has_y = self.y_position is not None

        if has_x != has_y:
            raise ValidationError(
                "Both X and Y positions must be supplied together."
            )

        if post.type == InstagramPostType.STORY:
            return

        if media.mime_type == "image/jpeg":
            if not has_x or not has_y:
                raise ValidationError(
                    "Image tags require X and Y positions."
                )

        elif has_x or has_y:
            raise ValidationError(
                "Video tags do not support X and Y positions."
            )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                Lower("instagram_username"),
                "container",
                name="unique_instagram_media_tag"
            )
        ]