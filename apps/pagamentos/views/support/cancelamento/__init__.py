"""Views de cancelamento de processo: spoke (GET) e ação (POST)."""

from .actions import *
from .panels import *

__all__ = [
    "cancelar_processo_action",
    "cancelar_processo_spoke_view",
]
