"""Testes da importação de contas fixas via CSV."""

import datetime
import io

import pytest

from apps.cadastros.imports import importar_contas_fixas_csv
from apps.cadastros.models import Credor
from apps.pagamentos.domain_models.contas_fixas import ContaFixa

CABECALHO = "CREDOR_CPF_CNPJ,REFERENCIA,DIA_VENCIMENTO,DATA_INICIO,ATIVA\n"


def _csv(conteudo):
    arquivo = io.BytesIO((CABECALHO + conteudo).encode("utf-8"))
    arquivo.name = "contas.csv"
    return arquivo


@pytest.mark.django_db
def test_importa_e_atualiza_conta_fixa_com_documento_mascarado():
    credor = Credor.objects.create(nome="Celesc", cpf_cnpj="12.345.678/0001-90", tipo="PJ")

    resultado = importar_contas_fixas_csv(_csv("12345678000190,Energia - Sede,10,01/02/2026,S\n"))

    assert resultado == {"sucessos": 1, "erros": []}
    conta = ContaFixa.objects.get(credor=credor, referencia="Energia - Sede")
    assert conta.dia_vencimento == 10
    assert conta.data_inicio == datetime.date(2026, 2, 1)
    assert conta.ativa is True

    resultado = importar_contas_fixas_csv(_csv("12.345.678/0001-90,Energia - Sede,15,,N\n"))

    assert resultado["sucessos"] == 1
    conta.refresh_from_db()
    assert conta.dia_vencimento == 15
    assert conta.ativa is False
    assert ContaFixa.objects.count() == 1


@pytest.mark.django_db
def test_linhas_invalidas_sao_reportadas_sem_interromper_importacao():
    Credor.objects.create(nome="Água", cpf_cnpj="11222333000144", tipo="PJ")

    resultado = importar_contas_fixas_csv(
        _csv(
            "99999999000199,Credor inexistente,10,,S\n"
            "11222333000144,Dia invalido,40,,S\n"
            "11222333000144,Data invalida,5,31-31-2026,S\n"
            "11222333000144,Agua - Sede,5,2026-03-01,S\n"
        )
    )

    assert resultado["sucessos"] == 1
    assert len(resultado["erros"]) == 3
    assert ContaFixa.objects.filter(referencia="Agua - Sede").exists()
