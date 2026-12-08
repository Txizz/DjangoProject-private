"""Ao entrar em PAGO, o processo de verbas anexa os PDFs gerados pelo próprio sistema."""

import pytest
from django.test import override_settings

from apps.verbas_indenizatorias.services.processo_integration import gerar_documentos_relacionados_por_transicao


@pytest.mark.django_db
@override_settings(ORGAO_NOME_COMPLETO="Órgão de Teste")
def test_pagamento_de_diaria_anexa_pcd(processo_factory, diaria_factory):
    processo = processo_factory()
    diaria_factory(processo, status="APROVADA")

    gerar_documentos_relacionados_por_transicao(
        processo, "LANÇADO - AGUARDANDO COMPROVANTE", "PAGO - EM CONFERÊNCIA"
    )

    assert processo.documentos.filter(tipo__tipo_documento__icontains="PCD").exists()
