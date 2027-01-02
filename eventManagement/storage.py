from django.conf import settings
from storages.backends.s3 import S3Storage


class SupabaseS3Storage(S3Storage):
    def url(self, name, parameters=None, expire=None, http_method=None):
        base = settings.SUPABASE_URL.rstrip("/")
        bucket = settings.SUPABASE_S3_BUCKET
        return f"{base}/storage/v1/object/public/{bucket}/{name.lstrip('/')}"