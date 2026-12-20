from pathlib import Path
import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent
env = environ.Env(PRESENTIA_DEBUG=(bool, False), PRESENTIA_ALLOWED_HOSTS=(list, []))
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("PRESENTIA_SECRET_KEY", default="django-insecure-dev-key")
DEBUG = env("PRESENTIA_DEBUG")
ALLOWED_HOSTS = env("PRESENTIA_ALLOWED_HOSTS")

INSTALLED_APPS = [
    "jazzmin",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "presentia.common",
    "presentia.accounts",
    "presentia.churches",
    "presentia.courses",
    "presentia.attendance",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True, "OPTIONS": {"context_processors": ["django.template.context_processors.debug", "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",  "django.contrib.messages.context_processors.messages"]}}]
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {"default": env.db("PRESENTIA_DATABASE_URL", default="postgres://PRESENTIA_user:abc%4012345@localhost:5432/Presentia")}

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'dashboard'
LOGOUT_REDIRECT_URL = 'login'


# --- Configuracao do Painel Administrativo (Jazzmin) ---


JAZZMIN_SETTINGS = {
    "site_title": "Presentia - Painel Administrativo",
    "site_header": "Presentia",
    "site_brand": "FVC Presenca",
    "welcome_sign": "Bem-vindo ao Sistema de Frequencia da FVC",
    "copyright": "Faculdade Vitoria em Cristo",
    "show_sidebar": True,
    "navigation_expanded": True,
}

JAZZMIN_UI_TWEAKS = {
    "theme": "flatly",
    "dark_mode_theme": "darkly",
}

SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_CACHE_ALIAS = "default"
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    },
    "token_cache": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "presentia_cache",
    },
}

MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"
# Evolution GO (WhatsApp)
EVOLUTION_GO_URL = env('EVOLUTION_GO_URL', default='http://127.0.0.1:4000')
EVOLUTION_GO_APIKEY = env('EVOLUTION_GO_APIKEY', default='')

# --- Proxy reverso / HTTPS (Nginx) ---
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# --- CSRF: dominios confiaveis ---
CSRF_TRUSTED_ORIGINS = [
    'https://presentia.sistemasipan.app.br',
]

# --- Twilio SMS ---
TWILIO_ACCOUNT_SID = env('TWILIO_ACCOUNT_SID', default='')
TWILIO_AUTH_TOKEN = env('TWILIO_AUTH_TOKEN', default='')
TWILIO_FROM_NUMBER = env('TWILIO_FROM_NUMBER', default='')

# --- CSRF cookie para celulares ---
CSRF_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_HTTPONLY = False
