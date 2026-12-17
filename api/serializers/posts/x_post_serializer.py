from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers
from media.models import Media
from posts.models.posts.x import XPosts, XMediaContainer, XMediaAttachment, XMediaTag

class XMediaAttachmentReadSerializer(serializers.ModelSerializer):
    """
    Serializer for reading X media attachments.
    """
    class Meta:
        model = XMediaAttachment
        fields = [
           "media"
        ]
        read_only_fields = [
            "media"
        ]

class XMediaTagReadSerializer(serializers.ModelSerializer):
    """
    Serializer for reading X media tags.
    """
    class Meta:
        model = XMediaTag
        fields = [
            "x_user_id",
        ]
        read_only_fields = [
            "x_user_id",
        ]

class XMediaContainerReadSerializer(serializers.ModelSerializer):
    """
    Serializer for reading X media containers.
    """
    media = XMediaAttachmentReadSerializer(source="attachments", many=True, read_only=True)
    tagged_users = XMediaTagReadSerializer(source="xmediatag_set", many=True, read_only=True)

    class Meta:
        model = XMediaContainer
        fields = [
            "media",
            "tagged_users"
        ]
        read_only_fields = [
            "media",
            "tagged_users"
        ]


class XPostReadSerializer(serializers.ModelSerializer):
    """
    Serializer for reading X posts.
    """
    media_container = serializers.SerializerMethodField()

    class Meta:
        model = XPosts
        fields = [
            "id",
            "body",
            "type",
            "media_container"
        ]

    def get_media_container(self, obj):
        if hasattr(obj, 'media_container'):
            return XMediaContainerReadSerializer(obj.media_container).data
        return None


class XPostWriteSerializer(serializers.ModelSerializer):
    """
    Serializer for writing X posts.
    """
    media = serializers.PrimaryKeyRelatedField(
        queryset=Media.objects.all(), many=True, required=False, write_only=True
    )
    tagged_users = serializers.ListField(
        child=serializers.RegexField(r"^[0-9]{1,19}\Z"),
        required=False, write_only=True
    )

    class Meta:
        model = XPosts
        fields = ["id", "body", "type", "media", "tagged_users"]
        read_only_fields = ["id"]

    def validate(self, data):
        media = data.get("media", [])
        tags = data.get("tagged_users", [])
        if len({item.pk for item in media}) != len(media):
            raise serializers.ValidationError({"media": "Choose each media item once."})
        if len(set(tags)) != len(tags):
            raise serializers.ValidationError({"tagged_users": "Each user may be tagged once."})
        if tags and not media:
            raise serializers.ValidationError({"tagged_users": "Media is required for media tags."})
        return data

    @transaction.atomic
    def create(self, validated_data):
        media = validated_data.pop("media", [])
        tags = validated_data.pop("tagged_users", [])
        try:
            post = XPosts.objects.create(**validated_data)
            if media:
                container = XMediaContainer.objects.create(post=post)
                for position, item in enumerate(media):
                    XMediaAttachment.objects.create(
                        container=container,
                        media=item,
                        position=position,
                    )
                for user_id in tags:
                    XMediaTag.objects.create(container=container, x_user_id=user_id)
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                getattr(error, "message_dict", error.messages)
            ) from error
        return post
