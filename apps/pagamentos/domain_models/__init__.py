"""Inicialização do pacote de modelos de domínio do fluxo financeiro.

Este módulo expõe os principais modelos de domínio relacionados a processos, documentos, status e catálogos do fluxo financeiro.
"""


from .catalogos import (
    FormasPagamento,
    OpcoesEtiqueta,
    StatusOpcoesPendencia,
    StatusOpcoesProcesso,
    TiposDocumento,
    TiposPagamento,
    TiposPendencia,
)
from .contas_fixas import ContaFixa, FaturaMensal, gerar_faturas_do_mes
from .documentos import BoletoBancario, ComprovantePagamento, DocumentoOrcamentarioProcessual, DocumentoProcesso
from .processos import (
    STATUS_PROCESSO_BLOQUEADOS_FORM,
    STATUS_PROCESSO_BLOQUEADOS_TOTAL,
    STATUS_PROCESSO_CONTAS_A_PAGAR,
    STATUS_PROCESSO_PAGOS,
    STATUS_PROCESSO_PAGOS_E_POSTERIORES,
    STATUS_PROCESSO_PRE_AUTORIZACAO,
    STATUS_PROCESSO_SOMENTE_DOCUMENTOS,
    GerenciadorProcesso,
    Processo,
    ReuniaoConselhoFiscal,
    StatusProcesso,
    StatusReuniaoConselho,
)
from .suporte import (
    STATUS_CONTINGENCIA,
    AssinaturaEletronica,
    CancelamentoProcessual,
    ContingenciaProcessual,
    DevolucaoProcessual,
    PendenciaProcessual,
    RegistroAcessoArquivoProcessual,
)

# Aliases legados para transição incremental dos módulos de views/serviços.
ProcessoStatus = StatusProcesso
PROCESSO_STATUS_BLOQUEADOS_FORM = STATUS_PROCESSO_BLOQUEADOS_FORM
PROCESSO_STATUS_BLOQUEADOS_TOTAL = STATUS_PROCESSO_BLOQUEADOS_TOTAL
PROCESSO_STATUS_CONTAS_A_PAGAR = STATUS_PROCESSO_CONTAS_A_PAGAR
PROCESSO_STATUS_PAGOS = STATUS_PROCESSO_PAGOS
PROCESSO_STATUS_PAGOS_E_POSTERIORES = STATUS_PROCESSO_PAGOS_E_POSTERIORES
PROCESSO_STATUS_PRE_AUTORIZACAO = STATUS_PROCESSO_PRE_AUTORIZACAO
PROCESSO_STATUS_SOMENTE_DOCUMENTOS = STATUS_PROCESSO_SOMENTE_DOCUMENTOS
AssinaturaAutentique = AssinaturaEletronica
Contingencia = ContingenciaProcessual
Cancelamento = CancelamentoProcessual
Devolucao = DevolucaoProcessual
Pendencia = PendenciaProcessual
RegistroAcessoArquivo = RegistroAcessoArquivoProcessual
ReuniaoConselho = ReuniaoConselhoFiscal
ReuniaoConselhoStatus = StatusReuniaoConselho
StatusChoicesProcesso = StatusOpcoesProcesso
StatusChoicesPendencias = StatusOpcoesPendencia
TagChoices = OpcoesEtiqueta
FormasDePagamento = FormasPagamento
TiposDePagamento = TiposPagamento
TiposDeDocumento = TiposDocumento
TiposDePendencias = TiposPendencia
Boleto_Bancario = BoletoBancario
DocumentoOrcamentario = DocumentoOrcamentarioProcessual
ComprovanteDePagamento = ComprovantePagamento


__all__ = [
    "PROCESSO_STATUS_BLOQUEADOS_FORM",
    "PROCESSO_STATUS_BLOQUEADOS_TOTAL",
    "PROCESSO_STATUS_CONTAS_A_PAGAR",
    "PROCESSO_STATUS_PAGOS",
    "PROCESSO_STATUS_PAGOS_E_POSTERIORES",
    "PROCESSO_STATUS_PRE_AUTORIZACAO",
    "PROCESSO_STATUS_SOMENTE_DOCUMENTOS",
    "STATUS_CONTINGENCIA",
    "STATUS_PROCESSO_BLOQUEADOS_FORM",
    "STATUS_PROCESSO_BLOQUEADOS_TOTAL",
    "STATUS_PROCESSO_CONTAS_A_PAGAR",
    "STATUS_PROCESSO_PAGOS",
    "STATUS_PROCESSO_PAGOS_E_POSTERIORES",
    "STATUS_PROCESSO_PRE_AUTORIZACAO",
    "STATUS_PROCESSO_SOMENTE_DOCUMENTOS",
    "AssinaturaAutentique",
    "AssinaturaEletronica",
    "BoletoBancario",
    "Boleto_Bancario",
    "Cancelamento",
    "CancelamentoProcessual",
    "ComprovanteDePagamento",
    "ComprovantePagamento",
    "ContaFixa",
    "Contingencia",
    "ContingenciaProcessual",
    "Devolucao",
    "DevolucaoProcessual",
    "DocumentoOrcamentario",
    "DocumentoOrcamentarioProcessual",
    "DocumentoProcesso",
    "FaturaMensal",
    "FormasDePagamento",
    "FormasPagamento",
    "GerenciadorProcesso",
    "OpcoesEtiqueta",
    "Pendencia",
    "PendenciaProcessual",
    "Processo",
    "ProcessoStatus",
    "RegistroAcessoArquivo",
    "RegistroAcessoArquivoProcessual",
    "ReuniaoConselho",
    "ReuniaoConselhoFiscal",
    "ReuniaoConselhoStatus",
    "StatusChoicesPendencias",
    "StatusChoicesProcesso",
    "StatusOpcoesPendencia",
    "StatusOpcoesProcesso",
    "StatusProcesso",
    "StatusReuniaoConselho",
    "TagChoices",
    "TiposDeDocumento",
    "TiposDePagamento",
    "TiposDePendencias",
    "TiposDocumento",
    "TiposPagamento",
    "TiposPendencia",
    "gerar_faturas_do_mes",
]
