import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import override_settings
from django.urls import clear_url_caches, reverse

pytest.importorskip("faker")


@pytest.mark.django_db
@override_settings(DEBUG=True)
def test_ferramentas_dev_somente_para_superusuario(client):
    import importlib

    import DjangoProject.urls

    importlib.reload(DjangoProject.urls)
    clear_url_caches()
    try:
        url = reverse("desenvolvedor:gerar_dados_fake")
        operador = get_user_model().objects.create_user("operador_dev", password="x")
        operador.user_permissions.add(Permission.objects.get(codename="operador_contas_a_pagar"))
        client.force_login(operador)
        assert client.get(url).status_code == 403

        client.force_login(get_user_model().objects.create_superuser("super_dev", "s@t.com", "x"))
        assert client.get(url).status_code == 200
    finally:
        with override_settings(DEBUG=False):
            importlib.reload(DjangoProject.urls)
        clear_url_caches()
