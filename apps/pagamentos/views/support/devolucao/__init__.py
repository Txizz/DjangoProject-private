"""Views de devolucao: paineis (GET) e acoes (POST)."""

from .actions import *
from .panels import *

__all__ = [
    "painel_devolucoes_view",
    "registrar_devolucao_action",
    "registrar_devolucao_view",
]
