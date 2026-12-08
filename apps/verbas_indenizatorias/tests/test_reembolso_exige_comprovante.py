"""Reembolso só vai para autorização com comprovante anexado."""

from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.verbas_indenizatorias.models import ReembolsoCombustivel, StatusChoicesVerbasIndenizatorias


@pytest.mark.django_db
def test_reembolso_sem_comprovante_nao_e_solicitado(client, credor_pf):
    reembolso = ReembolsoCombustivel.objects.create(
        numero_sequencial="R-1",
        beneficiario=credor_pf,
        data_saida=date(2026, 12, 1),
        data_retorno=date(2026, 12, 2),
        cidade_origem="Florianópolis",
        cidade_destino="Joinville",
        objetivo="Fiscalização",
        distancia_km=Decimal("360.00"),
        preco_combustivel=Decimal("6.00"),
        valor_total=Decimal("216.00"),
        status=StatusChoicesVerbasIndenizatorias.objects.get_or_create(status_choice="RASCUNHO")[0],
    )
    client.force_login(get_user_model().objects.create_superuser("adm_reemb", "r@t.com", "x"))

    client.post(reverse("verbas_indenizatorias:solicitar_autorizacao_reembolso_action", args=[reembolso.id]))

    reembolso.refresh_from_db()
    assert reembolso.status.status_choice == "RASCUNHO"
