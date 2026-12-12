"""Project settings shared by development and production environments."""

from pathlib import Path
from urllib.parse import quote

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(DEBUG=(bool, False))
environ.Env.read_env(BASE_DIR / '.env')


def read_secret(name):
    """Read a Docker secret from *_FILE or a direct development variable."""
    file_path = env(f'{name}_FILE', default=None)
    if file_path:
        return Path(file_path).read_text(encoding='utf-8').strip()
    return env(name, default='')


SECRET_KEY = read_secret('SECRET_KEY')
DEBUG = env('DEBUG')
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['localhost', '127.0.0.1'])
CSRF_TRUSTED_ORIGINS = env.list(
    'CSRF_TRUSTED_ORIGINS', default=['http://localhost']
)

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'accounts.apps.AccountsConfig',
    'insurers.apps.InsurersConfig',
    'clients.apps.ClientsConfig',
    'coverages.apps.CoveragesConfig',
    'proposals.apps.ProposalsConfig',
    'policies.apps.PoliciesConfig',
    'claims.apps.ClaimsConfig',
    'endorsements.apps.EndorsementsConfig',
    'renewals.apps.RenewalsConfig',
    'partners.apps.PartnersConfig',
    'commissions.apps.CommissionsConfig',
    'crm.apps.CrmConfig',
    'ai.apps.AiConfig',
    'reports.apps.ReportsConfig',
    'dashboard.apps.DashboardConfig',
    'dj_control_room_base',
    'dj_celery_panel',
    'core.apps.CoreConfig',
    'base.apps.BaseConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'base.middleware.TenantMiddleware',
    'django.contrib.auth.middleware.LoginRequiredMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
            'django.contrib.auth.context_processors.auth',
            'django.contrib.messages.context_processors.messages',
            'base.context_processors.notification_context',
        ],
        },
    },
]

WSGI_APPLICATION = 'core.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': env('POSTGRES_DB', default='scsi'),
        'USER': env('POSTGRES_USER', default='scsi'),
        'PASSWORD': read_secret('POSTGRES_PASSWORD'),
        'HOST': env('POSTGRES_HOST', default='db'),
        'PORT': env('POSTGRES_PORT', default='5432'),
    },
}

CACHES = {'default': env.cache('CACHE_URL', default='redis://redis:6379/1')}

CELERY_BROKER_URL = 'amqp://{}:{}@{}:{}/{}'.format(
    quote(env('RABBITMQ_USER', default='scsi'), safe=''),
    quote(read_secret('RABBITMQ_PASSWORD'), safe=''),
    env('RABBITMQ_HOST', default='rabbitmq'),
    env('RABBITMQ_PORT', default='5672'),
    quote(env('RABBITMQ_VHOST', default='scsi'), safe=''),
)
CELERY_RESULT_BACKEND = env(
    'CELERY_RESULT_BACKEND', default='redis://redis:6379/0'
)
CELERY_TASK_TRACK_STARTED = True

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
USE_I18N = True
USE_TZ = True

STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
    },
}
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [
    ('design_system', BASE_DIR / 'design_system'),
]
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

EMAIL_BACKEND = env(
    'EMAIL_BACKEND',
    default=(
        'django.core.mail.backends.console.EmailBackend'
        if DEBUG
        else 'django.core.mail.backends.smtp.EmailBackend'
    ),
)
EMAIL_HOST = env('EMAIL_HOST', default='localhost')
EMAIL_PORT = env.int('EMAIL_PORT', default=587)
EMAIL_HOST_USER = env('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = read_secret('EMAIL_HOST_PASSWORD')
EMAIL_USE_TLS = env.bool('EMAIL_USE_TLS', default=True)
DEFAULT_FROM_EMAIL = env('DEFAULT_FROM_EMAIL', default='webmaster@localhost')

OPENCODE_GO_BASE_URL = env(
    'OPENCODE_GO_BASE_URL',
    default='https://opencode.ai/inference/go/openai/v1',
)
OPENCODE_GO_API_KEY = read_secret('OPENCODE_GO_API_KEY')
AI_MODEL_NAME = env('AI_MODEL_NAME', default='mimo-v2.6-flash')

SECURE_REDIRECT_EXEMPT = [r'^health/$']
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

AUTH_USER_MODEL = 'accounts.User'
LOGIN_URL = '/accounts/login/'
LOGIN_REDIRECT_URL = '/dashboard/'
LOGOUT_REDIRECT_URL = '/'
