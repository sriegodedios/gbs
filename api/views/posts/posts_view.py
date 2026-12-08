from rest_framework.views import APIView
from rest_framework.response import Response

from posts.models.posts.posts import Posts

from api.serializers.posts.posts_serializer import PostListReadSerializer, PostReadSerializer, PostWriteSerializer

class PostsView(APIView):
    """
    API view for listing posts.
    """
    def get(self, request):
        serializer = PostListReadSerializer(Posts.objects.all(), many=True)

        return Response(serializer.data)

    def post(self, request):
        serializer = PostWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        post = serializer.save()
        return Response(PostReadSerializer(post).data, status=201)

class PostDetailView(APIView):
    """
    API view for retrieving a single post.
    """
    def get(self, request, pk):
        try:
            post = Posts.objects.get(pk=pk)
        except Posts.DoesNotExist:
            return Response(status=404)

        serializer = PostReadSerializer(post)
        return Response(serializer.data)
