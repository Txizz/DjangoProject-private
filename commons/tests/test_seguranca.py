"""Testes das proteções de segurança: login, next_url, upload e XSS."""

from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, override_settings

from apps.pagamentos.views.pre_payment.helpers import _next_url_seguro
from commons.shared.file_validators import validar_arquivo_seguro


@pytest.fixture(autouse=True)
def _limpa_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.mark.django_db
@override_settings(LOGIN_MAX_TENTATIVAS=3)
def test_login_bloqueia_apos_tentativas_erradas(client):
    get_user_model().objects.create_user("alvo", "a@t.com", "senha-certa-123")
    for _ in range(3):
        resp = client.post("/accounts/login/", {"username": "alvo", "password": "errada"})
        assert resp.status_code == 200
    resp = client.post("/accounts/login/", {"username": "alvo", "password": "senha-certa-123"})
    assert resp.status_code == 200
    assert "Muitas tentativas" in resp.content.decode()
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
def test_login_certo_zera_contador(client):
    get_user_model().objects.create_user("ok", "o@t.com", "senha-certa-123")
    client.post("/accounts/login/", {"username": "ok", "password": "errada"})
    resp = client.post("/accounts/login/", {"username": "ok", "password": "senha-certa-123"})
    assert resp.status_code == 302
    assert "_auth_user_id" in client.session


@pytest.mark.parametrize(
    "valor,esperado",
    [
        ("/processos/1/", "/processos/1/"),
        ("javascript:alert(1)", ""),
        ("https://evil.example.com/x", ""),
        ("//evil.example.com/x", ""),
        ("processo_edit_detail", ""),
        ("", ""),
        (None, ""),
    ],
)
def test_next_url_seguro(valor, esperado):
    request = RequestFactory().get("/")
    assert _next_url_seguro(request, valor) == esperado


@pytest.mark.django_db
def test_next_javascript_nao_vai_para_o_link_cancelar(client):
    client.force_login(get_user_model().objects.create_superuser("adm_next", "n@t.com", "x"))
    resp = client.get("/adicionar/", {"next": "javascript:alert(1)"})
    assert "javascript:alert" not in resp.content.decode()


@override_settings(MAX_UPLOAD_SIZE_MB=1)
def test_upload_acima_do_limite_recusado():
    arquivo = SimpleUploadedFile("grande.png", b"\x89PNG\r\n\x1a\n" + b"0" * (2 * 1024 * 1024), content_type="image/png")
    with pytest.raises(ValidationError, match="muito grande"):
        validar_arquivo_seguro(arquivo)


@pytest.mark.parametrize(
    "template",
    [
        "apps/pagamentos/templates/pagamentos/partials/preview_modal.html",
        "apps/pagamentos/templates/pagamentos/home.html",
        "apps/pagamentos/templates/pagamentos/contas_a_pagar.html",
    ],
)
def test_templates_escapam_dados_no_innerhtml(template):
    conteudo = Path(template).read_text(encoding="utf-8")
    for trecho in ("' + doc.nome + '", "${p.credor}", "${p.detalhe_valor}"):
        assert trecho not in conteudo
