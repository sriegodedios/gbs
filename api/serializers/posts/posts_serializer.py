from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from posts.models.posts.posts import Posts, PostType

from .x_post_serializer import XPostReadSerializer, XPostWriteSerializer
from .instagram_post_serializer import InstagramPostReadSerializer, InstagramPostWriteSerializer
from api.services.post_delivery import get_post_delivery_states

class PostDeliveryReadSerializer(serializers.ModelSerializer):

    delivery = serializers.SerializerMethodField()

    def get_delivery(self, obj):
        states = self.context.get("delivery_states")

        if states is None:
            states = get_post_delivery_states([obj])

        return states[obj.id]
    
class PostListReadSerializer(PostDeliveryReadSerializer):

    class Meta:
        model = Posts

        fields = [
            "id",
            "type",
            "status",
            "delivery",
            "created_at",
            "updated_at",
        ]

class PostWriteSerializer(serializers.Serializer):
    """Create a draft and its optional platform content in one transaction."""
    type = serializers.ChoiceField(choices=PostType.choices)
    content = serializers.JSONField(required=False, write_only=True)

    def validate(self, data):
        if "content" in data:
            serializer_class = (
                XPostWriteSerializer if data["type"] == PostType.X
                else InstagramPostWriteSerializer
            )
            serializer = serializer_class(data=data["content"], context=self.context)
            if not serializer.is_valid():
                raise serializers.ValidationError({"content": serializer.errors})
            data["content"] = serializer.validated_data
        return data

    @transaction.atomic
    def create(self, validated_data):
        content = validated_data.pop("content", None)
        post = Posts.objects.create(**validated_data)
        if content is not None:
            serializer_class = (
                XPostWriteSerializer if post.type == PostType.X
                else InstagramPostWriteSerializer
            )
            try:
                serializer_class(context=self.context).create({**content, "post": post})
            except (DjangoValidationError, serializers.ValidationError) as error:
                if isinstance(error, serializers.ValidationError):
                    detail = error.detail
                else:
                    detail = getattr(error, "message_dict", error.messages)
                raise serializers.ValidationError({"content": detail}) from error
        return post

class PostReadSerializer(PostDeliveryReadSerializer):

    content = serializers.SerializerMethodField()
    preview = serializers.SerializerMethodField()

    def get_preview(self, obj):
        if obj.type == PostType.X and hasattr(obj, "x_post"):
            return obj.x_post.body[:160]
        return None

    def get_content(self, obj):

        if obj.type == PostType.X and hasattr(obj, "x_post"):
            return XPostReadSerializer(obj.x_post).data

        if (
            obj.type == PostType.INSTAGRAM
            and hasattr(obj, "instagram_post")
        ):
            return InstagramPostReadSerializer(
                obj.instagram_post
            ).data

        return None

    class Meta:
        model = Posts

        fields = [
            "id",
            "type",
            "status",
            "delivery",
            "content",
            "preview",
            "created_at",
            "updated_at",
        ]

        read_only_fields = fields