"""Endpoints da etapa de arquivamento do pos-pagamento."""

from .actions import *
from .panels import *
from .reviews import *

__all__ = [
    "arquivar_processo_action",
    "arquivar_processo_view",
    "painel_arquivamento_view",
]
