"""Cancelar uma verba não cancela o processo; cancelar o processo cancela as verbas."""

from decimal import Decimal

import pytest

from apps.pagamentos.domain_models import CancelamentoProcessual, ProcessoStatus
from apps.pagamentos.services.cancelamentos import cancelar_verba, registrar_cancelamento_processo
from apps.verbas_indenizatorias.constants import STATUS_VERBA_CANCELADA


def _diaria_com_valor(diaria_factory, processo, valor):
    diaria = diaria_factory(processo, status="APROVADA")
    diaria.valor_total = Decimal(valor)
    diaria.save(update_fields=["valor_total"])
    return diaria


@pytest.mark.django_db
def test_cancelar_uma_verba_mantem_processo_e_recalcula_valor(processo_factory, diaria_factory, user_factory):
    processo = processo_factory()
    cancelada = _diaria_com_valor(diaria_factory, processo, "300.00")
    restante = _diaria_com_valor(diaria_factory, processo, "200.00")

    cancelar_verba(cancelada, "Viagem desmarcada", user_factory())

    processo.refresh_from_db()
    cancelada.refresh_from_db()
    restante.refresh_from_db()
    assert processo.status.opcao_status == ProcessoStatus.AGUARDANDO_LIQUIDACAO
    assert processo.valor_liquido == Decimal("200.00")
    assert cancelada.status.status_choice == STATUS_VERBA_CANCELADA
    assert restante.status.status_choice == "APROVADA"
    assert CancelamentoProcessual.objects.filter(processo=processo, diaria=cancelada).exists()


@pytest.mark.django_db
def test_cancelar_processo_inteiro_cancela_todas_as_verbas(processo_factory, diaria_factory, user_factory):
    processo = processo_factory()
    d1 = _diaria_com_valor(diaria_factory, processo, "300.00")
    d2 = _diaria_com_valor(diaria_factory, processo, "200.00")

    registrar_cancelamento_processo(processo, "Evento cancelado", user_factory())

    processo.refresh_from_db()
    assert processo.status.opcao_status == ProcessoStatus.CANCELADO_ANULADO
    for diaria in (d1, d2):
        diaria.refresh_from_db()
        assert diaria.status.status_choice == STATUS_VERBA_CANCELADA
