"""Testes de autorização e entrega do download seguro de documentos."""

import pytest
from django.contrib.auth.models import Permission
from django.test import Client, override_settings


def _dar_permissao(user, codename):
    user.user_permissions.add(Permission.objects.get(codename=codename, content_type__app_label="pagamentos"))


@pytest.fixture
def documento(processo_factory, add_documento_processo):
    return add_documento_processo(processo_factory(), tipo_nome="NOTA FISCAL")


def _baixar(user, documento):
    client = Client()
    client.force_login(user)
    return client.get(f"/documentos/secure/processo/{documento.id}/", secure=True)


@pytest.mark.django_db
@override_settings(USE_X_ACCEL_REDIRECT=False)
@pytest.mark.parametrize(
    "codename",
    ["operador_contas_a_pagar", "pode_visualizar_processos_pagamento", "pode_auditar_conselho"],
)
def test_perfis_do_fluxo_baixam_documento_do_processo(user_factory, documento, codename):
    user = user_factory("perfil")
    _dar_permissao(user, codename)

    response = _baixar(user, documento)

    assert response.status_code == 200
    assert b"".join(response.streaming_content).startswith(b"%PDF")


@pytest.mark.django_db
def test_usuario_sem_permissao_nao_baixa(user_factory, documento):
    user = user_factory("sem_perm")
    _dar_permissao(user, "pode_atestar_liquidacao")

    assert _baixar(user, documento).status_code == 403


@pytest.mark.django_db
@override_settings(USE_X_ACCEL_REDIRECT=True)
def test_com_nginx_delega_entrega_via_x_accel(user_factory, documento):
    user = user_factory("operador")
    _dar_permissao(user, "operador_contas_a_pagar")

    response = _baixar(user, documento)

    assert response.status_code == 200
    assert response["X-Accel-Redirect"].startswith("/media/")
    assert response.content == b""
