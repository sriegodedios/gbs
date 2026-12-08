from django.shortcuts import get_object_or_404
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from api.serializers.media.media_serializer import MediaReadSerializer, MediaWriteSerializer
from media.models import Media


class MediaView(APIView):
    """Upload one file per request, compatible with UploadCN's HTTP adapter."""
    parser_classes = [MultiPartParser]

    def post(self, request):
        if len(request.FILES.getlist("file")) > 1:
            return Response({"file": ["Upload one file per request."]}, status=400)
        serializer = MediaWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        media = serializer.save()
        return Response(
            MediaReadSerializer(media, context={"request": request}).data,
            status=201,
        )


class MediaDetailView(APIView):
    def get(self, request, pk):
        media = get_object_or_404(Media, pk=pk)
        return Response(MediaReadSerializer(media, context={"request": request}).data)
