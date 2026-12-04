"""Forma de pagamento padrão para processos gerados automaticamente pelos outros módulos."""

from apps.pagamentos.domain_models import FormasDePagamento
from commons.shared.text_tools import normalize_text

BOLETO = "GERENCIADOR/BOLETO BANCÁRIO"
TED = "TRANSFERÊNCIA (TED)"
PIX = "PIX"
CARTAO_PRE_PAGO = "CARTÃO PRÉ-PAGO"


def obter_forma_pagamento(*preferencias):
    """Retorna a primeira forma cadastrada entre as preferências (comparação sem acento/caixa).

    Se nenhuma existir, cria a primeira preferência. A forma pode ser trocada depois na capa do processo.
    """
    formas = {normalize_text(forma.forma_pagamento): forma for forma in FormasDePagamento.objects.all()}
    for nome in preferencias:
        forma = formas.get(normalize_text(nome))
        if forma:
            return forma
    return FormasDePagamento.objects.create(forma_pagamento=preferencias[0])


def forma_pagamento_para_credor(credor):
    """PIX quando o credor tem chave cadastrada; senão transferência bancária."""
    if credor is not None and (getattr(credor, "chave_pix", "") or "").strip():
        return obter_forma_pagamento(PIX, TED)
    return obter_forma_pagamento(TED, PIX)
