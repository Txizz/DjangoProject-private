"""Endpoints transversais de processos de verbas indenizatorias."""

from .actions import *
from .apis import *
from .forms import *
from .panels import *

__all__ = [
    "agrupar_verbas_view",
    "api_add_documento_verba",
    "editar_processo_verbas_capa_action",
    "editar_processo_verbas_capa_view",
    "editar_processo_verbas_documentos_action",
    "editar_processo_verbas_documentos_view",
    "editar_processo_verbas_itens_view",
    "editar_processo_verbas_pendencias_action",
    "editar_processo_verbas_pendencias_view",
    "editar_processo_verbas_view",
    "verbas_panel_view",
]
