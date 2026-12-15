from django.db import models
from core.models import PrimaryModel

class PostType(models.TextChoices):
    X = "X", "X"
    INSTAGRAM = "INSTAGRAM", "Instagram"

class PostStatus(models.TextChoices):
    DRAFT = "DRAFT", "Draft"
    SUBMITTED = "SUBMITTED", "Submitted"
    PUBLISHED = "PUBLISHED", "Published"

class Posts(PrimaryModel):
    type = models.CharField(
        max_length=20,
        choices=PostType,
    )
    status = models.CharField(
        max_length=10,
        choices=PostStatus,
        default=PostStatus.DRAFT
    )
    
    connection_id = models.UUIDField(
        null=True,
        blank=True,
    )

