"""Etapas do fluxo só aceitam processos no status certo."""

import pytest
from django.core.exceptions import ValidationError

from apps.pagamentos.domain_models import Pendencia, ProcessoStatus, StatusChoicesPendencias, TiposPendencia


@pytest.mark.django_db
def test_contabilizacao_recusa_processo_ainda_lancado(processo_factory):
    processo = processo_factory(status=ProcessoStatus.LANCADO_AGUARDANDO_COMPROVANTE)

    with pytest.raises(ValidationError, match="não pode ir para"):
        processo.avancar_status(ProcessoStatus.CONTABILIZADO_CONSELHO)


@pytest.mark.django_db
def test_conferencia_nao_reabre_processo_cancelado(processo_factory):
    processo = processo_factory(status=ProcessoStatus.CANCELADO_ANULADO)

    with pytest.raises(ValidationError, match="não pode ir para"):
        processo.avancar_status(ProcessoStatus.PAGO_A_CONTABILIZAR)


@pytest.mark.django_db
def test_conferencia_exige_comprovante(processo_factory, add_comprovante):
    processo = processo_factory(status=ProcessoStatus.PAGO_EM_CONFERENCIA)

    with pytest.raises(ValidationError, match="comprovante"):
        processo.avancar_status(ProcessoStatus.PAGO_A_CONTABILIZAR)

    add_comprovante(processo, valor_pago="100.00")
    processo.avancar_status(ProcessoStatus.PAGO_A_CONTABILIZAR)
    processo.refresh_from_db()
    assert processo.status.opcao_status == ProcessoStatus.PAGO_A_CONTABILIZAR


@pytest.mark.django_db
def test_arquivamento_bloqueado_com_pendencia_aberta(processo_factory):
    processo = processo_factory(status=ProcessoStatus.APROVADO_PENDENTE_ARQUIVAMENTO)
    Pendencia.objects.create(
        processo=processo,
        tipo=TiposPendencia.objects.create(tipo_pendencia="DOCUMENTAÇÃO"),
        descricao="Falta assinatura",
        status=StatusChoicesPendencias.objects.get_or_create(opcao_status="A RESOLVER")[0],
    )

    with pytest.raises(ValidationError, match="pendência"):
        processo.avancar_status(ProcessoStatus.ARQUIVADO)


@pytest.mark.django_db
def test_tela_de_conferencia_mostra_mensagem_em_vez_de_erro(client, processo_factory):
    from django.contrib.auth import get_user_model

    processo = processo_factory(status=ProcessoStatus.CANCELADO_ANULADO)
    client.force_login(get_user_model().objects.create_superuser("adm_conf", "c@t.com", "x"))

    resposta = client.post(f"/processos/conferencia/{processo.id}/revisar/", {"action": "confirmar"}, follow=True)

    assert resposta.status_code == 200
    processo.refresh_from_db()
    assert processo.status.opcao_status == ProcessoStatus.CANCELADO_ANULADO
