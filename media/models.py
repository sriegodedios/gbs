from django.db import models
from core.models import PrimaryModel
# Create your models here.

def media_upload_path(instance, filename):
    return f"file/{instance.pk}/{filename}"


class Media(PrimaryModel):
    file = models.FileField(upload_to=media_upload_path, max_length=255)
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=127)
    size_bytes = models.PositiveBigIntegerField()

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")

        if update_fields is None:
            self.size_bytes = self.file.size
        elif "file" in update_fields:
            self.size_bytes = self.file.size
            kwargs["update_fields"] = {*update_fields, "size_bytes"}

        return super().save(*args, **kwargs)