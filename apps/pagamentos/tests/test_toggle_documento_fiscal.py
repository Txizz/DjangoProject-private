"""Marcação de documentos do processo como documento fiscal."""

import pytest
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse

from apps.pagamentos.domain_models import Boleto_Bancario, DocumentoProcesso
from apps.pagamentos.tests.test_editar_processo_documentos_actions import (
    _add_documento,
    _create_backoffice_user,
    _create_processo,
    _create_tipo_documento,
)
from apps.retencoes.models import DocumentoFiscal


def _toggle(client, processo, doc):
    url = reverse(
        "pagamentos:toggle_documento_fiscal_action",
        kwargs={"processo_pk": processo.id, "documento_pk": doc.id},
    )
    return client.post(url, secure=True)


@pytest.mark.django_db
def test_marca_e_desmarca_documento_comum_como_fiscal(client):
    processo = _create_processo()
    tipo = _create_tipo_documento("NOTA FISCAL", processo.tipo_pagamento)
    doc = _add_documento(processo, tipo, 1, "nf.pdf")
    client.force_login(_create_backoffice_user())

    response = _toggle(client, processo, doc)
    assert response.status_code == 200
    assert response.json()["status"] == "created"
    nota = DocumentoFiscal.objects.get(processo=processo)
    assert nota.content_type == ContentType.objects.get_for_model(DocumentoProcesso)
    assert doc.nota_referente.get() == nota

    response = _toggle(client, processo, doc)
    assert response.json()["status"] == "removed"
    assert not DocumentoFiscal.objects.filter(processo=processo).exists()


@pytest.mark.django_db
def test_desmarca_nota_legada_vinculada_a_boleto(client):
    processo = _create_processo()
    tipo = _create_tipo_documento("BOLETO", processo.tipo_pagamento)
    doc = _add_documento(processo, tipo, 1, "boleto.pdf")
    boleto = Boleto_Bancario(
        pk=doc.pk, documentoprocesso_ptr=doc, processo=processo, tipo=tipo, ordem=1, arquivo=doc.arquivo
    )
    boleto.save_base(raw=True)
    DocumentoFiscal.objects.create(
        processo=processo,
        content_type=ContentType.objects.get_for_model(Boleto_Bancario),
        object_id=doc.pk,
        numero_nota_fiscal="1",
        data_emissao="2026-01-01",
        valor_bruto=0,
        valor_liquido=0,
    )
    client.force_login(_create_backoffice_user())

    response = _toggle(client, processo, doc)
    assert response.json()["status"] == "removed"
    assert not DocumentoFiscal.objects.filter(processo=processo).exists()


@pytest.mark.django_db
def test_tela_documentos_fiscais_renderiza_template_de_impostos(client):
    processo = _create_processo()
    tipo = _create_tipo_documento("NOTA FISCAL", processo.tipo_pagamento)
    _add_documento(processo, tipo, 1, "nf.pdf")
    client.force_login(_create_backoffice_user())

    response = client.get(reverse("pagamentos:processo_fiscais_detail", kwargs={"pk": processo.id}), secure=True)
    assert response.status_code == 200
    html = response.content.decode()
    assert 'id="tax-row-template"' in html
    assert 'id="btn-salvar-todos-sair"' in html
    assert "/api/credor/${" not in html


@pytest.mark.django_db
def test_rota_editar_redireciona_para_hub_unico(client):
    processo = _create_processo()
    user = _create_backoffice_user()
    user.user_permissions.add(
        Permission.objects.get(codename="pode_visualizar_processos_pagamento", content_type__app_label="pagamentos")
    )
    client.force_login(user)

    response = client.get(reverse("pagamentos:processo_edit_detail", kwargs={"pk": processo.id}), secure=True)
    assert response.status_code == 302
    assert response.url == reverse("pagamentos:process_detail", kwargs={"pk": processo.id})

    response = client.get(response.url, secure=True)
    assert response.status_code == 200
    html = response.content.decode()
    for trecho in ("Pendências", "Notas Fiscais / Liquidações", "Retenções", "Editar capa"):
        assert trecho in html
