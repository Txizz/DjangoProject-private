"""Backend de login com limite de tentativas (protege contra força bruta)."""

from django.conf import settings
from django.contrib.auth.backends import ModelBackend
from django.core.cache import cache
from django.core.exceptions import PermissionDenied


def _limite():
    return getattr(settings, "LOGIN_MAX_TENTATIVAS", 5)


def _janela_segundos():
    return getattr(settings, "LOGIN_BLOQUEIO_MINUTOS", 15) * 60


def _chave(request, username):
    ip = (request.META.get("REMOTE_ADDR") if request is not None else "") or ""
    return f"login_falhas:{(username or '').strip().lower()}:{ip}"


class LimiteTentativasBackend(ModelBackend):
    """Bloqueia usuário+IP por alguns minutos depois de várias senhas erradas."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            username = kwargs.get(self._username_field())
        chave = _chave(request, username)
        if cache.get(chave, 0) >= _limite():
            if request is not None:
                request.login_bloqueado = True
            raise PermissionDenied("Muitas tentativas de login.")

        user = super().authenticate(request, username=username, password=password, **kwargs)
        if user is None:
            try:
                cache.incr(chave)
            except ValueError:
                cache.set(chave, 1, _janela_segundos())
        else:
            cache.delete(chave)
        return user

    @staticmethod
    def _username_field():
        from django.contrib.auth import get_user_model

        return get_user_model().USERNAME_FIELD
