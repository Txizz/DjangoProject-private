"""Devolução manual só em processo pago e até o valor líquido."""

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.pagamentos.domain_models import Devolucao, ProcessoStatus


def _post(client, processo, valor, pdf_bytes):
    return client.post(
        f"/processo/{processo.id}/devolucao/salvar/action/",
        {
            "valor_devolvido": valor,
            "data_devolucao": "2026-12-01",
            "motivo": "Teste",
            "comprovante": SimpleUploadedFile("gru.pdf", pdf_bytes, content_type="application/pdf"),
        },
    )


@pytest.mark.django_db
def test_devolucao_em_processo_nao_pago_e_recusada(client, processo_factory, pdf_bytes):
    client.force_login(get_user_model().objects.create_superuser("adm_dev1", "d1@t.com", "x"))
    processo = processo_factory(status=ProcessoStatus.A_EMPENHAR)

    _post(client, processo, "50.00", pdf_bytes)

    assert not Devolucao.objects.filter(processo=processo).exists()


@pytest.mark.django_db
def test_devolucao_acima_do_valor_liquido_e_recusada(client, processo_factory, pdf_bytes):
    client.force_login(get_user_model().objects.create_superuser("adm_dev2", "d2@t.com", "x"))
    processo = processo_factory(status=ProcessoStatus.PAGO_A_CONTABILIZAR)

    _post(client, processo, "5000.00", pdf_bytes)
    assert not Devolucao.objects.filter(processo=processo).exists()

    _post(client, processo, "40.00", pdf_bytes)
    assert Devolucao.objects.filter(processo=processo).count() == 1
