"""Views de geração de PDF para diárias."""

from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404
from django.views.decorators.clickjacking import xframe_options_sameorigin

from apps.verbas_indenizatorias.models import Diaria
from apps.verbas_indenizatorias.pdf_generators import VERBAS_DOCUMENT_REGISTRY
from commons.shared.pdf_response import montar_resposta_pdf
from commons.shared.pdf_tools import gerar_documento_pdf


@login_required
@xframe_options_sameorigin
def gerar_pcd_view(request, pk):
    """Gera e exibe o PDF da Proposta de Concessão de Diárias (PCD); o proponente também pode ver."""
    diaria = get_object_or_404(Diaria, pk=pk)
    if not (
        request.user.has_perm("verbas_indenizatorias.pode_gerenciar_diarias")
        or diaria.proponente_id == request.user.id
    ):
        raise PermissionDenied
    pdf_bytes = gerar_documento_pdf("pcd", diaria, VERBAS_DOCUMENT_REGISTRY)
    nome_arquivo = f"PCD_Diaria_{diaria.pk}.pdf"
    return montar_resposta_pdf(pdf_bytes, nome_arquivo, inline=True)


@permission_required("verbas_indenizatorias.pode_gerenciar_diarias", raise_exception=True)
@xframe_options_sameorigin
def gerar_termo_prestacao_contas_view(request, pk):
    """Gera e exibe o PDF do termo de prestação de contas da diária."""
    diaria = get_object_or_404(Diaria, pk=pk)
    pdf_bytes = gerar_documento_pdf("termo_prestacao_contas", diaria, VERBAS_DOCUMENT_REGISTRY)
    nome_arquivo = f"Termo_Prestacao_Contas_Diaria_{diaria.pk}.pdf"
    return montar_resposta_pdf(pdf_bytes, nome_arquivo, inline=True)


__all__ = ["gerar_pcd_view", "gerar_termo_prestacao_contas_view"]
