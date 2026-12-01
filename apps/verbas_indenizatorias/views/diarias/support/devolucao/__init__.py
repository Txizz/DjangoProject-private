"""Views de devolucao: paineis (GET) e acoes (POST)."""

from .actions import *
from .panels import *

__all__ = [
    "painel_devolucoes_diarias_view",
    "registrar_devolucao_diaria_action",
    "registrar_devolucao_diaria_view",
]
