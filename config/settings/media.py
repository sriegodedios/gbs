"""Media storage and upload configuration."""

from .base import BASE_DIR

# Uploaded media is kept separate from the media application source code.
MEDIA_ROOT = BASE_DIR / 'uploads'
MEDIA_URL = '/media/'
MEDIA_UPLOAD_MAX_BYTES = 100 * 1024 * 1024
# Browser-reported MIME types; platform-specific checks also run when attaching media.
MEDIA_UPLOAD_CONTENT_TYPES = {
    'image/jpeg': ('.jpg', '.jpeg'),
    'image/png': ('.png',),
    'image/webp': ('.webp',),
    'video/mp4': ('.mp4',),
    'video/quicktime': ('.mov',),
}
