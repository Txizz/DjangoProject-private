"""Views de geração e visualização de PDFs do fluxo financeiro."""

from django.contrib.auth.decorators import permission_required
from django.shortcuts import get_object_or_404, render

from apps.pagamentos.domain_models import Processo
from apps.pagamentos.pdf_generators import FLUXO_DOCUMENT_REGISTRY
from apps.pagamentos.services.processo_documentos import (
    diagnosticar_documentos_pdf,
    gerar_pdf_consolidado_processo,
)
from commons.shared.pdf_response import gerar_documento_bytes, montar_resposta_pdf


def _render_fluxo_pdf(doc_type, processo, nome_arquivo, **kwargs):
    """Gera PDF do registry de fluxo e devolve resposta inline."""
    pdf_bytes = gerar_documento_bytes(doc_type, processo, FLUXO_DOCUMENT_REGISTRY, **kwargs)
    return montar_resposta_pdf(pdf_bytes, nome_arquivo, inline=True)


@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def visualizar_pdf_processo(request, processo_id):
    """Exibe o PDF consolidado do processo quando houver documentos válidos."""
    processo = get_object_or_404(Processo, id=processo_id)
    try:
        pdf_buffer = gerar_pdf_consolidado_processo(processo)
    except RuntimeError:
        pdf_buffer = None
    if pdf_buffer is None:
        return render(
            request,
            "pagamentos/pdf_indisponivel.html",
            {"processo": processo, "problemas": diagnosticar_documentos_pdf(processo)},
            status=404,
        )
    return montar_resposta_pdf(pdf_buffer, f"processo_{processo.id}.pdf", inline=True)


@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def gerar_autorizacao_pagamento_view(request, pk):
    """Gera e exibe o Termo de Autorização de Pagamento do processo."""
    processo = get_object_or_404(Processo, id=pk)
    return _render_fluxo_pdf("autorizacao", processo, f"autorizacao_pagamento_{processo.id}.pdf")


@permission_required("pagamentos.pode_auditar_conselho", raise_exception=True)
def gerar_parecer_conselho_view(request, pk):
    """Gera e exibe o Parecer do Conselho Fiscal para o processo."""
    processo = get_object_or_404(Processo, id=pk)
    numero_reuniao = processo.reuniao_conselho.numero if processo.reuniao_conselho else None
    return _render_fluxo_pdf(
        "conselho_fiscal",
        processo,
        f"parecer_conselho_processo_{processo.id}.pdf",
        numero_reuniao=numero_reuniao,
    )


__all__ = [
    "gerar_autorizacao_pagamento_view",
    "gerar_parecer_conselho_view",
    "visualizar_pdf_processo",
]
