"""Views fiscais: retenções de impostos e EFD-REINF."""

from .impostos import agrupar_retencoes_action, painel_impostos_view
from .reinf.actions import gerar_lote_reinf_action, transmitir_lote_reinf_action
from .reinf.panels import painel_reinf_view

__all__ = [
    "agrupar_retencoes_action",
    "gerar_lote_reinf_action",
    "painel_impostos_view",
    "painel_reinf_view",
    "transmitir_lote_reinf_action",
]
