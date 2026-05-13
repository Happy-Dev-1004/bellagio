from .base import *  # noqa: F401, F403

DEBUG = True

ALLOWED_HOSTS = ['localhost', '127.0.0.1', 'testserver']

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': env('TEST_DB_NAME', default='test_corretora'),
        'USER': env('TEST_DB_USER', default='bellagio'),
        'PASSWORD': env('TEST_DB_PASSWORD', default='bellagio123'),
        'HOST': env('TEST_DB_HOST', default='127.0.0.1'),
        'PORT': env('TEST_DB_PORT', default='5432'),
    }
}

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media_test'

# Celery executa tasks de forma síncrona nos testes
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.MD5PasswordHasher',
]

EMAIL_BACKEND = 'django.core.mail.backends.dummy.EmailBackend'
