"""Despesa de suprimento precisa caber no saldo e no período."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.suprimentos.forms import DespesaSuprimentoForm


def _form(suprimento, *, valor, data, pdf):
    return DespesaSuprimentoForm(
        {
            "data": data.isoformat(),
            "estabelecimento": "Papelaria",
            "nota_fiscal": "123",
            "detalhamento": "Material",
            "valor": str(valor),
        },
        {"arquivo": SimpleUploadedFile("nf.pdf", pdf, content_type="application/pdf")},
        suprimento=suprimento,
    )


@pytest.mark.django_db
def test_despesa_acima_do_saldo_e_recusada(suprimento_factory, pdf_bytes):
    suprimento = suprimento_factory(valor_liquido=Decimal("3000.00"))

    form = _form(suprimento, valor="4000.00", data=date.today(), pdf=pdf_bytes)

    assert not form.is_valid()
    assert "saldo" in form.errors["valor"][0]


@pytest.mark.django_db
def test_despesa_fora_do_periodo_e_recusada(suprimento_factory, pdf_bytes):
    suprimento = suprimento_factory(valor_liquido=Decimal("3000.00"))

    form = _form(suprimento, valor="100.00", data=date.today() - timedelta(days=20), pdf=pdf_bytes)

    assert not form.is_valid()
    assert "período" in form.errors["data"][0]


@pytest.mark.django_db
def test_despesa_dentro_do_saldo_e_periodo_e_aceita(suprimento_factory, pdf_bytes):
    suprimento = suprimento_factory(valor_liquido=Decimal("3000.00"))

    form = _form(suprimento, valor="3000.00", data=date.today(), pdf=pdf_bytes)

    assert form.is_valid(), form.errors
