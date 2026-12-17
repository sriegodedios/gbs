from rest_framework.views import APIView
from rest_framework.response import Response

from posts.models.posts.posts import Posts

from api.services.post_delivery import (
    get_post_delivery_states,
)

from api.serializers.posts.posts_serializer import (
    PostListReadSerializer,
    PostReadSerializer,
    PostWriteSerializer,
)


class PostsView(APIView):

    def get(self, request):

        posts = list(
            Posts.objects.select_related("x_post")
            .order_by("-created_at")
        )
        
        delivery_states = get_post_delivery_states(posts)

        serializer = PostListReadSerializer(
            posts,
            many=True,
            context={
                "request": request,
                "delivery_states": delivery_states,
            },
        )

        return Response(serializer.data)

    def post(self, request):

        serializer = PostWriteSerializer(
            data=request.data,
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)

        post = serializer.save()

        return Response(
            PostReadSerializer(
                post,
                context={"request": request},
            ).data,
            status=201,
        )


class PostDetailView(APIView):

    def get(self, request, pk):

        try:
            post = Posts.objects.get(pk=pk)

        except Posts.DoesNotExist:
            return Response(status=404)

        serializer = PostReadSerializer(
            post,
            context={"request": request},
        )

        return Response(serializer.data)
