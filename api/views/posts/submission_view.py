from django.core.exceptions import (
    ValidationError as DjangoValidationError,
)
from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import serializers, status
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from posts.models import Posts, PostStatus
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

            try:
                submit_post(post_id=post.id)

            except DjangoValidationError as exc:
                raise serializers.ValidationError(
                    getattr(
                        exc,
                        "message_dict",
                        exc.messages,
                    )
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