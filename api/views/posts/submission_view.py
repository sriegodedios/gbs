from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)
from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import serializers, status
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from posts.models.posts.posts import (
    Posts,
    PostStatus,
    PostType,
)
from posts.models.posts.x import XPosts, XPostType
from posts.services.submission import submit_post

from api.serializers.posts.posts_serializer import (
    PostReadSerializer,
)


class PostSubmissionView(APIView):

    permission_classes = [IsAdminUser]

    def post(self, request, pk):

        with transaction.atomic():

            post = get_object_or_404(
                Posts.objects.select_for_update(),
                pk=pk,
            )

            if post.status != PostStatus.DRAFT:
                return Response(
                    {
                        "detail": "Only drafts can be submitted."
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            if post.type != PostType.X:
                raise serializers.ValidationError(
                    "Publishing is not supported for this platform."
                )

            content = XPosts.objects.filter(
                post=post,
            ).first()

            if content is None:
                raise serializers.ValidationError(
                    "Post content is required."
                )

            if content.type != XPostType.TEXT:
                raise serializers.ValidationError(
                    "Only text publishing is currently supported."
                )

            if not content.body or not content.body.strip():
                raise serializers.ValidationError(
                    "Post content cannot be empty."
                )

            if hasattr(content, "media_container"):
                raise serializers.ValidationError(
                    "Media publishing is not yet supported."
                )

            try:
                submit_post(post_id=post.id)

            except DjangoValidationError as exc:
                raise serializers.ValidationError(
                    getattr(exc, "message_dict", exc.messages)
                ) from exc

        post.refresh_from_db()

        serializer = PostReadSerializer(
            post,
            context={"request": request},
        )

        return Response(
            serializer.data,
            status=status.HTTP_202_ACCEPTED,
        )
