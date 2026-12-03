"""Testes das telas do fluxo de pagamento corrigidas no teste ponta a ponta."""

import io
import json
from decimal import Decimal

import pytest
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.urls import reverse

from apps.pagamentos.domain_models import (
    Contingencia,
    ProcessoStatus,
    ReuniaoConselho,
    TiposPendencia,
)
from apps.pagamentos.services.cancelamentos import registrar_cancelamento_processo


def _com_perms(user, *codenames):
    for codename in codenames:
        user.user_permissions.add(Permission.objects.get(codename=codename, content_type__app_label="pagamentos"))
    return user


@pytest.fixture
def operador(user_factory):
    return _com_perms(user_factory("operador"), "operador_contas_a_pagar", "pode_visualizar_processos_pagamento")


@pytest.mark.django_db
def test_lancamento_bancario_lista_autorizados_e_marca_lancado(client, operador, processo_factory):
    processo = processo_factory(status=ProcessoStatus.A_PAGAR_AUTORIZADO)
    nao_autorizado = processo_factory(status=ProcessoStatus.A_PAGAR_PENDENTE_AUTORIZACAO)
    client.force_login(operador)
    session = client.session
    session["processos_lancamento"] = [processo.id, nao_autorizado.id]
    session.save()

    resposta = client.get(reverse("pagamentos:lancamento_bancario_list"))
    assert resposta.status_code == 200
    conteudo = resposta.content.decode()
    assert f"#{processo.id}" in conteudo
    assert "Marcar como lançado" in conteudo
    assert resposta.context["ignorados"] == 1

    client.post(reverse("pagamentos:marcar_como_lancado_action"), {"processo_id": processo.id})
    processo.refresh_from_db()
    assert processo.status.opcao_status == ProcessoStatus.LANCADO_AGUARDANDO_COMPROVANTE


@pytest.mark.django_db
def test_vincular_comprovante_grava_tipo_data_e_avanca(client, operador, processo_factory, pdf_bytes):
    processo = processo_factory(status=ProcessoStatus.LANCADO_AGUARDANDO_COMPROVANTE)
    temp_path = default_storage.save("temp_comprovantes/teste.pdf", ContentFile(pdf_bytes))
    client.force_login(operador)

    resposta = client.post(
        reverse("pagamentos:vincular_comprovantes_action"),
        data=json.dumps(
            {
                "processo_id": processo.id,
                "comprovantes": [{"temp_path": temp_path, "valor_pago": 100, "data_pagamento": "2026-12-10"}],
            }
        ),
        content_type="application/json",
    )

    assert resposta.json()["sucesso"] is True
    processo.refresh_from_db()
    assert processo.status.opcao_status == ProcessoStatus.PAGO_EM_CONFERENCIA
    assert str(processo.data_pagamento) == "2026-12-10"
    assert processo.comprovantes_pagamento.get().tipo is not None


@pytest.mark.django_db
def test_vincular_comprovante_com_soma_errada_responde_erro_sem_avancar(
    client, operador, processo_factory, pdf_bytes
):
    processo = processo_factory(status=ProcessoStatus.LANCADO_AGUARDANDO_COMPROVANTE)
    temp_path = default_storage.save("temp_comprovantes/teste_errado.pdf", ContentFile(pdf_bytes))
    client.force_login(operador)

    resposta = client.post(
        reverse("pagamentos:vincular_comprovantes_action"),
        data=json.dumps({"processo_id": processo.id, "comprovantes": [{"temp_path": temp_path, "valor_pago": 40}]}),
        content_type="application/json",
    )

    assert resposta.status_code == 200
    assert resposta.json()["sucesso"] is False
    processo.refresh_from_db()
    assert processo.status.opcao_status == ProcessoStatus.LANCADO_AGUARDANDO_COMPROVANTE
    assert not processo.comprovantes_pagamento.exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("url_name", "perm", "status", "botao"),
    [
        ("conferencia_processo_detail", "operador_contas_a_pagar", ProcessoStatus.PAGO_EM_CONFERENCIA, "confirmar"),
        ("contabilizacao_processo_detail", "pode_contabilizar", ProcessoStatus.PAGO_A_CONTABILIZAR, "aprovar"),
    ],
)
def test_telas_de_revisao_tem_formulario_da_fila(client, user_factory, processo_factory, url_name, perm, status, botao):
    processo = processo_factory(status=status)
    client.force_login(_com_perms(user_factory("revisor"), perm, "pode_visualizar_processos_pagamento"))

    conteudo = client.get(reverse(f"pagamentos:{url_name}", kwargs={"pk": processo.id})).content.decode()

    assert 'id="fila-form"' in conteudo
    assert f'value="{botao}"' in conteudo


@pytest.mark.django_db
def test_contabilizacao_recusa_com_pendencia_volta_para_conferencia(client, user_factory, processo_factory):
    processo = processo_factory(status=ProcessoStatus.PAGO_A_CONTABILIZAR)
    tipo = TiposPendencia.objects.create(tipo_pendencia="DIVERGÊNCIA CONTÁBIL")
    client.force_login(_com_perms(user_factory("contador"), "pode_contabilizar"))
    url = reverse("pagamentos:contabilizacao_processo_detail", kwargs={"pk": processo.id})

    assert 'id="recusaFilaModal"' in client.get(url).content.decode()
    client.post(url, {"action": "rejeitar", "tipo": tipo.id, "descricao": "Classificação divergente"})

    processo.refresh_from_db()
    assert processo.status.opcao_status == ProcessoStatus.PAGO_EM_CONFERENCIA
    assert processo.pendencias.filter(descricao="Classificação divergente").exists()


@pytest.mark.django_db
def test_reunioes_cria_e_pauta_aceita_apenas_contabilizados(client, user_factory, processo_factory):
    client.force_login(_com_perms(user_factory("conselheiro"), "pode_auditar_conselho"))
    client.post(
        reverse("pagamentos:gerenciar_reunioes_action"),
        {"numero": "16", "trimestre_referencia": "4º Trimestre / 2026", "data_reuniao": "2026-12-20"},
    )
    reuniao = ReuniaoConselho.objects.get(numero=16)
    assert client.get(reverse("pagamentos:reunioes_list")).status_code == 200

    elegivel = processo_factory(status=ProcessoStatus.CONTABILIZADO_CONSELHO)
    inelegivel = processo_factory(status=ProcessoStatus.PAGO_EM_CONFERENCIA)
    client.post(
        reverse("pagamentos:montar_pauta_reuniao_action", kwargs={"reuniao_id": reuniao.id}),
        {"processos_selecionados": [elegivel.id, inelegivel.id]},
    )

    elegivel.refresh_from_db()
    inelegivel.refresh_from_db()
    assert elegivel.reuniao_conselho_id == reuniao.id
    assert inelegivel.reuniao_conselho_id is None


@pytest.mark.django_db
def test_telas_de_arquivamento_enviam_para_a_action(client, operador, processo_factory):
    _com_perms(operador, "pode_arquivar")
    processo = processo_factory(status=ProcessoStatus.APROVADO_PENDENTE_ARQUIVAMENTO)
    client.force_login(operador)
    acao = reverse("pagamentos:arquivar_processo_action", kwargs={"pk": processo.id})

    assert acao in client.get(reverse("pagamentos:arquivamento_list")).content.decode()
    assert acao in client.get(reverse("pagamentos:arquivar_processo_detail", kwargs={"pk": processo.id})).content.decode()


@pytest.mark.django_db
def test_processo_arquivado_nao_pode_ser_cancelado(processo_factory, user_factory):
    processo = processo_factory(status=ProcessoStatus.ARQUIVADO)
    with pytest.raises(ValidationError):
        registrar_cancelamento_processo(processo, "Teste", user_factory("cancel"))


@pytest.mark.django_db
def test_ordenador_ve_e_aprova_sua_etapa_da_contingencia(client, user_factory, processo_factory):
    processo = processo_factory(status=ProcessoStatus.PAGO_A_CONTABILIZAR)
    contingencia = Contingencia.objects.create(
        processo=processo,
        solicitante=user_factory("solicitante"),
        justificativa="Ajuste",
        dados_propostos={"observacao": "ajustado"},
        status="PENDENTE_ORDENADOR",
        exige_aprovacao_ordenador=True,
        exige_revisao_contadora=True,
    )
    client.force_login(_com_perms(user_factory("ordenador"), "pode_aprovar_contingencia_ordenador"))

    painel = client.get(reverse("pagamentos:contingencias_list"))
    assert painel.status_code == 200
    assert reverse("pagamentos:analisar_contingencia_action", kwargs={"pk": contingencia.id}) in painel.content.decode()

    client.post(
        reverse("pagamentos:analisar_contingencia_action", kwargs={"pk": contingencia.id}),
        {"action": "aprovar", "parecer": "ok"},
    )
    contingencia.refresh_from_db()
    assert contingencia.status == "PENDENTE_CONTADOR"


@pytest.mark.django_db
def test_devolucao_avulsa_envia_arquivo(client, operador, processo_factory, pdf_bytes):
    processo = processo_factory(status=ProcessoStatus.PAGO_EM_CONFERENCIA)
    client.force_login(operador)
    url = reverse("pagamentos:devolucao_create", kwargs={"processo_id": processo.id})
    assert 'enctype="multipart/form-data"' in client.get(url).content.decode()

    client.post(
        reverse("pagamentos:registrar_devolucao_action", kwargs={"processo_id": processo.id}),
        {
            "valor_devolvido": "15.00",
            "data_devolucao": "2026-12-15",
            "motivo": "Estorno",
            "comprovante": ContentFile(pdf_bytes, name="dev.pdf"),
        },
    )
    assert processo.devolucoes.get().valor_devolvido == Decimal("15.00")


@pytest.mark.django_db
def test_pdf_do_processo_sem_documento_valido_explica_o_problema(client, operador, processo_factory, add_documento_processo):
    processo = processo_factory()
    add_documento_processo(processo, tipo_nome="BOLETO BANCÁRIO", conteudo=b"%PDF-1.4 quebrado")
    client.force_login(operador)

    resposta = client.get(reverse("pagamentos:processo_pdf_detail", kwargs={"processo_id": processo.id}))

    assert resposta.status_code == 404
    conteudo = resposta.content.decode()
    assert "BOLETO BANCÁRIO" in conteudo
    assert "não é um PDF válido" in conteudo


@pytest.mark.django_db
def test_pdf_do_processo_com_documento_valido_abre(client, operador, processo_factory, add_documento_processo):
    processo = processo_factory()
    add_documento_processo(processo, tipo_nome="BOLETO BANCÁRIO")
    client.force_login(operador)

    resposta = client.get(reverse("pagamentos:processo_pdf_detail", kwargs={"processo_id": processo.id}))

    assert resposta.status_code == 200
    assert resposta["Content-Type"] == "application/pdf"


@pytest.mark.django_db
def test_setup_headstart_cria_tipos_de_documento_para_todos_os_pagamentos():
    from django.core.management import call_command

    from apps.pagamentos.domain_models import TiposDeDocumento, TiposDePagamento
    from apps.pagamentos.services.revisao_fluxo import obter_tipos_documento_para_processo

    call_command("setup_headstart", stdout=io.StringIO())
    call_command("setup_headstart", stdout=io.StringIO())

    impostos = TiposDePagamento.objects.get(tipo_pagamento="IMPOSTOS")
    assert TiposDeDocumento.objects.filter(tipo_pagamento=impostos, tipo_documento="BOLETO BANCÁRIO").count() == 1

    class _Processo:
        tipo_pagamento = impostos

    nomes = {t.tipo_documento for t in obter_tipos_documento_para_processo(_Processo())}
    assert {"BOLETO BANCÁRIO", "NOTA FISCAL (NF)"} <= nomes
