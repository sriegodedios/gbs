from pathlib import Path

from django.conf import settings
from django.db import transaction
from rest_framework import serializers

from media.models import Media


class MediaReadSerializer(serializers.ModelSerializer):
    # UploadCN form components can use the media UUID as their result key.
    key = serializers.UUIDField(source="id", read_only=True)
    url = serializers.FileField(source="file", read_only=True)

    class Meta:
        model = Media
        fields = ["id", "key", "url", "original_filename", "mime_type", "size_bytes"]
        read_only_fields = fields


class MediaWriteSerializer(serializers.Serializer):
    file = serializers.FileField(max_length=200)

    def validate_file(self, file):
        limit = settings.MEDIA_UPLOAD_MAX_BYTES
        if file.size > limit:
            raise serializers.ValidationError(f"File must be no larger than {limit} bytes.")
        extensions = settings.MEDIA_UPLOAD_CONTENT_TYPES.get(file.content_type, ())
        if not extensions or Path(file.name).suffix.lower() not in extensions:
            raise serializers.ValidationError("Use a supported media file with a matching extension and MIME type.")
        return file

    def create(self, validated_data):
        file = validated_data["file"]
        media = Media(
            file=file,
            original_filename=file.name,
            mime_type=file.content_type,
        )
        try:
            with transaction.atomic():
                media.save()
        except Exception:
            # Storage writes are not rolled back by a database transaction.
            if media.file and media.file._committed:
                media.file.delete(save=False)
            raise
        return media
