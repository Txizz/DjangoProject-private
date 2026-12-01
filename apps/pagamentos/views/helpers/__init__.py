"""Helpers do fluxo financeiro — re-exporta API pública dos submódulos.

Organização por responsabilidade:
- audit_builders.py: builders de payloads de auditoria e histórico
- payment_builders.py: builders de dados para painéis de pagamento e ações em lote
- workflows.py: filas de revisão, aprovação/recusa e formulários de fluxo
"""
from .audit_builders import (
    _aplicar_filtros_historico,
    _build_history_record,
    _build_payload_documentos_processo_auditoria,
    _build_payload_processo_detalhes,
    _get_unified_history,
)
from .contingencias import (
    determinar_requisitos_contingencia,
    normalizar_dados_propostos_contingencia,
    processar_aprovacao_contingencia,
    processar_revisao_contadora_contingencia,
    sincronizar_flag_contingencia_processo,
)
from .errors import ArquivamentoDefinitivoError, ArquivamentoSemDocumentosError
from .payment_builders import (
    _aplicar_filtros_contas_a_pagar,
    _atualizar_status_em_lote,
    _build_detalhes_pagamento,
    _consolidar_totais_pagamento,
    _gerar_agrupamentos_contas_a_pagar,
    _obter_estatisticas_boletos,
    _processar_acao_lote,
)
from .workflows import (
    _aprovar_processo_view,
    _handle_queue_navigation,
    _iniciar_fila_sessao,
    _processo_fila_detalhe_view,
    _recusar_processo_view,
)

__all__ = [
    # errors
    "ArquivamentoDefinitivoError",
    "ArquivamentoSemDocumentosError",
    "_aplicar_filtros_contas_a_pagar",
    # audit_builders
    "_aplicar_filtros_historico",
    "_aprovar_processo_view",
    "_atualizar_status_em_lote",
    "_build_detalhes_pagamento",
    "_build_history_record",
    "_build_payload_documentos_processo_auditoria",
    "_build_payload_processo_detalhes",
    "_consolidar_totais_pagamento",
    "_gerar_agrupamentos_contas_a_pagar",
    "_get_unified_history",
    "_handle_queue_navigation",
    # workflows
    "_iniciar_fila_sessao",
    # payment_builders
    "_obter_estatisticas_boletos",
    "_processar_acao_lote",
    "_processo_fila_detalhe_view",
    "_recusar_processo_view",
    # contingencias
    "determinar_requisitos_contingencia",
    "normalizar_dados_propostos_contingencia",
    "processar_aprovacao_contingencia",
    "processar_revisao_contadora_contingencia",
    "sincronizar_flag_contingencia_processo",
]
