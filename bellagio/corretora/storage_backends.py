# corretora/storage_backends.py

from django.conf import settings
from storages.backends.s3boto3 import S3Boto3Storage

class MediaStorage(S3Boto3Storage):
    def __init__(self, *args, **kwargs):
        if hasattr(settings, 'AWS_STORAGE_BUCKET_NAME'):
            self.bucket_name = settings.AWS_STORAGE_BUCKET_NAME
        if hasattr(settings, 'AWS_S3_CUSTOM_DOMAIN'):
            self.custom_domain = settings.AWS_S3_CUSTOM_DOMAIN
        self.default_acl = None
        self.location = ''
        super().__init__(*args, **kwargs)
