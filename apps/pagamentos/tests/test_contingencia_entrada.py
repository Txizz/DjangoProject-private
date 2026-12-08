"""Abertura de contingência: valores decimais, JSON inválido e duplicidade."""


import pytest
from django.contrib.auth import get_user_model

from apps.pagamentos.domain_models import Contingencia, ProcessoStatus
from apps.pagamentos.views.helpers.contingencias import aplicar_aprovacao_contingencia


@pytest.fixture
def operador_client(client):
    client.force_login(get_user_model().objects.create_superuser("adm_cont", "ct@t.com", "x"))
    return client


def _abrir(client, processo, dados):
    return client.post(
        "/contingencias/nova/enviar/action/",
        {"processo_id": str(processo.id), "justificativa": "Correção", "dados_propostos": dados},
    )


@pytest.mark.django_db
def test_contingencia_de_valor_liquido_e_salva_e_aplicada(operador_client, processo_factory):
    processo = processo_factory(status=ProcessoStatus.A_PAGAR_PENDENTE_AUTORIZACAO)

    _abrir(operador_client, processo, '{"observacao": "ok", "data_vencimento": "10/12/2026"}')

    contingencia = Contingencia.objects.get(processo=processo)
    sucesso, erro = aplicar_aprovacao_contingencia(contingencia)
    assert sucesso, erro
    processo.refresh_from_db()
    assert str(processo.data_vencimento) == "2026-12-10"

    outro = processo_factory(status=ProcessoStatus.A_PAGAR_PENDENTE_AUTORIZACAO)
    _abrir(operador_client, outro, '{"valor_liquido": "90,50"}')
    assert Contingencia.objects.get(processo=outro).dados_propostos["valor_liquido"] == "90.50"


@pytest.mark.django_db
def test_contingencia_com_json_invalido_ou_vazio_e_recusada(operador_client, processo_factory):
    processo = processo_factory(status=ProcessoStatus.A_PAGAR_PENDENTE_AUTORIZACAO)

    _abrir(operador_client, processo, "{valor: 10")
    _abrir(operador_client, processo, '{"campo_inexistente": 1}')

    assert not Contingencia.objects.filter(processo=processo).exists()


@pytest.mark.django_db
def test_nao_abre_segunda_contingencia_no_mesmo_processo(operador_client, processo_factory):
    processo = processo_factory(status=ProcessoStatus.A_PAGAR_PENDENTE_AUTORIZACAO)

    _abrir(operador_client, processo, '{"observacao": "a"}')
    _abrir(operador_client, processo, '{"observacao": "b"}')

    assert Contingencia.objects.filter(processo=processo).count() == 1
