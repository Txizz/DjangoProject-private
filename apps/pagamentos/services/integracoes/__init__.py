"""Integracoes externas do dominio fluxo."""

from commons.shared.integracoes.autentique import (
    enviar_documento_para_assinatura,
    verificar_e_baixar_documento,
)

__all__ = ["enviar_documento_para_assinatura", "verificar_e_baixar_documento"]
