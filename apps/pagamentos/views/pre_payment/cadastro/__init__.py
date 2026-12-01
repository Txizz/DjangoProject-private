"""Endpoints da etapa de documentos fiscais do cadastro."""

from .actions import *
from .apis import *
from .forms import *
from .helpers import *
from .panels import *

__all__ = [
    "DocumentoFormSet",
    "DocumentoOrcamentarioFormSet",
    "PendenciaFormSet",
    "ProcessoForm",
    "add_process_action",
    "add_process_view",
    "api_extrair_codigos_barras_upload",
    "api_salvar_nota_fiscal",
    "api_tipos_documento_por_pagamento",
    "api_toggle_documento_fiscal",
    "documentos_fiscais_view",
    "editar_processo",
    "editar_processo_capa_action",
    "editar_processo_capa_view",
    "editar_processo_documentos_action",
    "editar_processo_documentos_view",
    "editar_processo_pendencias_action",
    "editar_processo_pendencias_view",
    "extrair_codigos_barras_lote_action",
    "processar_pdf_boleto",
]

