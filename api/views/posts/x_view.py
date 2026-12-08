from django.db import transaction
from rest_framework import serializers
from rest_framework.views import APIView
from rest_framework.response import Response
from django.shortcuts import get_object_or_404

from posts.models.posts.posts import Posts, PostType, PostStatus
from posts.models.posts.x import XPosts

from api.serializers.posts.x_post_serializer import XPostWriteSerializer

class XPostView(APIView):
    """
    API view for creating and retrieving X posts.
    """
    @transaction.atomic
    def post(self, request, pk):
        post = get_object_or_404(Posts.objects.select_for_update(), pk=pk)
        if post.type != PostType.X or post.status != PostStatus.DRAFT:
            raise serializers.ValidationError("X content requires an X draft.")
        if XPosts.objects.filter(post=post).exists():
            raise serializers.ValidationError("This post already has X content.")

        serializer = XPostWriteSerializer(data=request.data)

        if serializer.is_valid():
            serializer.save(post=post)
            return Response(serializer.data, status=201)
        else:
            return Response(serializer.errors, status=400)