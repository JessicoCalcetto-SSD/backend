from pathlib import Path

from django.conf import settings
from rest_framework.status import HTTP_302_FOUND, HTTP_404_NOT_FOUND
from rest_framework.test import APIClient


def test_cors_uses_explicit_allowlist():
    assert settings.CORS_ALLOW_ALL_ORIGINS is False
    assert isinstance(settings.CORS_ALLOWED_ORIGINS, list)
    assert 'http://localhost:5173' in settings.CORS_ALLOWED_ORIGINS


def test_cors_middleware_is_before_common_middleware():
    cors_idx = settings.MIDDLEWARE.index('corsheaders.middleware.CorsMiddleware')
    common_idx = settings.MIDDLEWARE.index('django.middleware.common.CommonMiddleware')
    assert cors_idx < common_idx


def test_drf_default_policy_is_restrictive_and_token_auth_enabled():
    drf = settings.REST_FRAMEWORK
    assert drf['DEFAULT_PERMISSION_CLASSES'] == [
        'rest_framework.permissions.IsAdminUser',
    ]
    assert 'rest_framework.authentication.TokenAuthentication' in drf['DEFAULT_AUTHENTICATION_CLASSES']
    assert 'rest_framework.authtoken' in settings.INSTALLED_APPS


def test_admin_url_is_obfuscated(db):
    assert settings.ADMIN_URL != 'admin/'
    client = APIClient()
    assert client.get('/admin/').status_code == HTTP_404_NOT_FOUND
    assert client.get(f'/{settings.ADMIN_URL}').status_code == HTTP_302_FOUND


def test_pytest_ini_has_pytest_section():
    pytest_ini = (Path(settings.BASE_DIR) / 'pytest.ini').read_text(encoding='utf-8')
    assert pytest_ini.splitlines()[0].strip() == '[pytest]'
    assert 'DJANGO_SETTINGS_MODULE = config.settings' in pytest_ini


def test_requirements_txt_is_clean_utf8():
    content = (Path(settings.BASE_DIR) / 'requirements.txt').read_text(encoding='utf-8')
    assert 'Django' in content
    assert 'djangorestframework' in content
    assert 'tensorflow' not in content.lower()
