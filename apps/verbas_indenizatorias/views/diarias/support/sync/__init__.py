"""Views de sincronizacao de diarias: paineis (GET) e acoes (POST)."""

from .actions import *
from .panels import *

__all__ = [
    "sincronizar_diarias_action",
    "sincronizar_diarias_view",
]
