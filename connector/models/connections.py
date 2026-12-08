from django.db import models
from core.models import PrimaryModel
# Create your models here.

class PlatformType(models.TextChoices):
    X = "X", "X"
    INSTAGRAM = "Instagram", "Instagram"



class Connections(PrimaryModel):
    """
    Model representing a connection to an external service.
    """
    platform = models.CharField(max_length=255)
    external_id = models.CharField(max_length=255)
    username = models.URLField(max_length=255)
    profile_image_url = models.URLField(max_length=2048, blank=True, default="")
    active = models.BooleanField(default=True)


    def __str__(self):
        return self.name