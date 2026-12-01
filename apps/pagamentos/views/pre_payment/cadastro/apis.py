"""Endpoints API da etapa de cadastro pré-pagamento."""

import logging

from django.contrib.auth.decorators import permission_required
from django.db import DatabaseError
from django.http import JsonResponse
from pypdf.errors import PdfReadError

from .actions import (
    salvar_nota_fiscal_action as api_salvar_nota_fiscal,
)
from .actions import (
    toggle_documento_fiscal_action as api_toggle_documento_fiscal,
)
from .helpers import processar_pdf_boleto

logger = logging.getLogger(__name__)


from apps.pagamentos.domain_models import (
    TiposDeDocumento,
)


@permission_required("pagamentos.pode_editar_processos_pagamento", raise_exception=True)
def api_tipos_documento_por_pagamento(request):
    """Lista tipos de documento ativos vinculados a um tipo de pagamento."""
    tipo_pagamento_id = request.GET.get("tipo_pagamento_id")

    if not tipo_pagamento_id:
        return JsonResponse({"sucesso": False, "erro": "ID não fornecido"})

    try:
        documentos_validos = (
            TiposDeDocumento.objects.filter(tipo_pagamento_id=tipo_pagamento_id, ativo=True)
            .values("id", "tipo_documento")
            .order_by("tipo_documento")
        )

        lista_docs = list(documentos_validos)
        return JsonResponse({"sucesso": True, "tipos": lista_docs})
    except (DatabaseError, TypeError, ValueError) as e:
        return JsonResponse({"sucesso": False, "erro": str(e)})


@permission_required("pagamentos.pode_editar_processos_pagamento", raise_exception=True)
def api_extrair_codigos_barras_upload(request):
    """Extrai dados de boleto a partir de upload único ou em lote de PDFs.

    Endpoint de cadastro: usado durante o upload de documentos de boleto para
    pré-preencher o campo código de barras antes de salvar o documento.
    """
    if request.method != "POST":
        return JsonResponse({"sucesso": False, "erro": "Método não permitido."}, status=405)

    files = request.FILES.getlist("boleto_files")
    if not files:
        single_file = (
            request.FILES.get("boleto_file")
            or request.FILES.get("boleto_pdf")
            or request.FILES.get("file")
        )
        if single_file:
            files = [single_file]

    if not files:
        return JsonResponse({"sucesso": False, "erro": "Nenhum arquivo enviado."}, status=400)

    if len(files) == 1:
        try:
            dados = processar_pdf_boleto(files[0]) or {}
        except (PdfReadError, OSError, TypeError, ValueError):
            logger.exception(
                "Erro ao processar boleto no upload %s", getattr(files[0], "name", "")
            )
            return JsonResponse(
                {
                    "sucesso": False,
                    "erro": "Erro ao processar boleto. Verifique se o arquivo é um PDF válido.",
                },
                status=500,
            )
        return JsonResponse({"sucesso": True, "dados": dados})

    barcodes = []
    n_extraidos = 0
    n_falhas = 0

    for pdf_file in files:
        try:
            dados = processar_pdf_boleto(pdf_file)
            codigo = dados.get("codigo_barras", "") if dados else ""
            if codigo:
                barcodes.append(codigo)
                n_extraidos += 1
            else:
                barcodes.append(None)
                n_falhas += 1
        except (PdfReadError, OSError, TypeError, ValueError):
            logger.exception(
                "Erro ao extrair código de barras de '%s'", getattr(pdf_file, "name", "arquivo")
            )
            barcodes.append(None)
            n_falhas += 1

    return JsonResponse(
        {
            "sucesso": True,
            "n_extraidos": n_extraidos,
            "n_falhas": n_falhas,
            "barcodes": [b for b in barcodes if b],
        }
    )


__all__ = [
    "api_extrair_codigos_barras_upload",
    "api_salvar_nota_fiscal",
    "api_tipos_documento_por_pagamento",
    "api_toggle_documento_fiscal",
]
