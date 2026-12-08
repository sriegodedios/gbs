from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from posts.models.posts.instagram import (
    InstagramPosts, InstagramMediaContainer, InstagramTaggedUsers,
)


class InstagramTaggedUsersSerializer(serializers.ModelSerializer):
    class Meta:
        model = InstagramTaggedUsers
        fields = ["instagram_username", "x_position", "y_position"]
        # The container is assigned during creation; model validation checks uniqueness.
        validators = []


class InstagramMediaContainerSerializer(serializers.ModelSerializer):
    tagged_users = InstagramTaggedUsersSerializer(
        source="instagramtaggedusers_set", many=True, required=False
    )

    class Meta:
        model = InstagramMediaContainer
        fields = ["media", "position", "alt_text", "thumb_offset", "tagged_users"]
        # The post is assigned during creation; model validation checks positions.
        validators = []


class InstagramPostReadSerializer(serializers.ModelSerializer):
    media_container = InstagramMediaContainerSerializer(many=True, read_only=True)

    class Meta:
        model = InstagramPosts
        fields = ["id", "type", "caption", "media_container"]


class InstagramPostWriteSerializer(serializers.ModelSerializer):
    media_container = InstagramMediaContainerSerializer(
        many=True, required=False, write_only=True
    )

    class Meta:
        model = InstagramPosts
        fields = ["id", "type", "caption", "media_container"]
        read_only_fields = ["id"]

    @transaction.atomic
    def create(self, validated_data):
        containers = validated_data.pop("media_container", [])
        try:
            post = InstagramPosts.objects.create(**validated_data)
            for item in containers:
                tags = item.pop("instagramtaggedusers_set", [])
                container = InstagramMediaContainer.objects.create(post=post, **item)
                for tag in tags:
                    InstagramTaggedUsers.objects.create(container=container, **tag)
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                getattr(error, "message_dict", error.messages)
            ) from error
        return post
