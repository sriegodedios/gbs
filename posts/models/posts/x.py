from django.db import models
from core.models import PrimaryModel
from media.models import Media
from . import Posts

from django.core.validators import RegexValidator
from django.core.exceptions import ValidationError, ObjectDoesNotExist

class XPostType(models.TextChoices):
    TEXT = "TEXT", "Text",
    IMAGE = "IMAGE", "Image",
    VIDEO = "VIDEO", "Video"

class XPosts(PrimaryModel):
    post = models.OneToOneField(
        Posts,
        on_delete=models.CASCADE,
        related_name="x_post"
    )
    body = models.TextField()
    type = models.CharField(
        max_length=5,
        choices=XPostType,
        default=XPostType.TEXT
    )

class XMediaContainer(PrimaryModel):
    post = models.OneToOneField(
        XPosts, 
        on_delete=models.CASCADE,
        related_name="media_container"
    )

class XMediaAttachment(PrimaryModel):
    container = models.ForeignKey(
        XMediaContainer, 
        on_delete=models.CASCADE,
        related_name="attachments"
    )
    media = models.ForeignKey(Media, on_delete=models.CASCADE)

    position = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
    )


    def clean(self):
        super().clean()

        try:
            post_type = self.container.post.type
            mime_type = self.media.mime_type or ""
        except ObjectDoesNotExist:
            return

        count = XMediaAttachment.objects.filter(
            container=self.container
        ).exclude(pk=self.pk).count()

        match post_type:
            case XPostType.TEXT:
                raise ValidationError(
                    "Text posts cannot contain media."
                )

            case XPostType.IMAGE:
                if mime_type not in [
                    "image/jpeg",
                    "image/png",
                    "image/webp"
                ]:
                    raise ValidationError(
                        "Image posts may only contain static images."
                    )

                if count >= 4:
                    raise ValidationError(
                        "Image posts cannot contain more than 4 images."
                    )

            case XPostType.VIDEO:
                if mime_type != "video/mp4":
                    raise ValidationError(
                        "Video posts require MP4 media."
                    )

                if count >= 1:
                    raise ValidationError(
                        "Video posts may only contain one video."
                    )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    class Meta:
        ordering = ["position", "created_at", "id"]

        constraints = [
            models.UniqueConstraint(
                fields=["container", "position"],
                name="unique_x_media_position",
            ),
        ]


# 
#
#
class XMediaTag(PrimaryModel):
    container = models.ForeignKey(XMediaContainer, on_delete=models.CASCADE)
    x_user_id = models.CharField(
        max_length=19,
        validators=[
            RegexValidator(r"^[0-9]{1,19}$")
        ]
    )

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["container", "x_user_id"],
                name="unique_x_media_tag"
            )
        ]



