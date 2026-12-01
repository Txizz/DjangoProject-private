"""Views de pendencias: paineis (GET) e acoes (POST)."""

from .actions import *
from .panels import *

__all__ = [
    "atualizar_pendencias_lote_action",
    "painel_pendencias_view",
]
