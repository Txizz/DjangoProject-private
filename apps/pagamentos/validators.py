"""Validadores e regras de transição de status (turnpike) do fluxo de pagamento."""

import io
import logging
from decimal import Decimal

from django.core.exceptions import ValidationError
from pypdf import PdfReader

from apps.pagamentos.domain_models.processos import (
    STATUS_PROCESSO_BLOQUEADOS_FORM,
    STATUS_PROCESSO_BLOQUEADOS_TOTAL,
    STATUS_PROCESSO_SOMENTE_DOCUMENTOS,
    StatusProcesso,
)
from commons.shared.text_tools import format_brl_currency

STATUS_BLOQUEADOS_TOTAL = set(STATUS_PROCESSO_BLOQUEADOS_TOTAL)

logger = logging.getLogger(__name__)

STATUS_SOMENTE_DOCUMENTOS = set(STATUS_PROCESSO_SOMENTE_DOCUMENTOS)

STATUS_BLOQUEADOS_FORM = list(STATUS_PROCESSO_BLOQUEADOS_FORM)


def validar_completude_recolhimento_impostos(processo):
    """Valida se o processo de recolhimento de impostos possui documentação completa por retenção."""
    tipo_pagamento_nome = ""
    if getattr(processo, "tipo_pagamento_id", None):
        try:
            tipo_pagamento_nome = (processo.tipo_pagamento.tipo_pagamento or "").upper()
        except AttributeError:
            tipo_pagamento_nome = ""

    if "IMPOSTO" not in tipo_pagamento_nome:
        return []

    from apps.retencoes.services.impostos import verificar_completude_documentos_impostos

    pendentes = verificar_completude_documentos_impostos(processo)
    if not pendentes:
        return []

    lista = ", ".join(str(ret_id) for ret_id in pendentes[:10])
    return [
        (
            "Para avançar o processo de recolhimento de impostos, todas as retenções devem possuir "
            "DocumentoPagamentoImposto completo (relatório, guia e comprovante). "
            f"Retenção(ões) pendente(s): {lista}."
        )
    ]


def pode_limpar_pendencias_impostos(processo) -> bool:
    """Retorna True quando a documentação de recolhimento de impostos está completa."""
    return not validar_completude_recolhimento_impostos(processo)


# Para cada status de destino, de quais status o processo pode chegar nele
# (avanço normal, recusa/devolução da etapa seguinte e desfazer lançamento).
TRANSICOES_PERMITIDAS = {
    StatusProcesso.AGUARDANDO_LIQUIDACAO: {StatusProcesso.A_EMPENHAR},
    StatusProcesso.A_PAGAR_PENDENTE_AUTORIZACAO: {
        StatusProcesso.AGUARDANDO_LIQUIDACAO,
        StatusProcesso.A_PAGAR_ENVIADO_PARA_AUTORIZACAO,
    },
    StatusProcesso.A_PAGAR_ENVIADO_PARA_AUTORIZACAO: {StatusProcesso.A_PAGAR_PENDENTE_AUTORIZACAO},
    StatusProcesso.A_PAGAR_AUTORIZADO: {
        StatusProcesso.A_PAGAR_ENVIADO_PARA_AUTORIZACAO,
        StatusProcesso.LANCADO_AGUARDANDO_COMPROVANTE,
    },
    StatusProcesso.LANCADO_AGUARDANDO_COMPROVANTE: {StatusProcesso.A_PAGAR_AUTORIZADO},
    StatusProcesso.PAGO_EM_CONFERENCIA: {
        StatusProcesso.LANCADO_AGUARDANDO_COMPROVANTE,
        StatusProcesso.PAGO_A_CONTABILIZAR,
    },
    StatusProcesso.PAGO_A_CONTABILIZAR: {
        StatusProcesso.PAGO_EM_CONFERENCIA,
        StatusProcesso.CONTABILIZADO_CONSELHO,
    },
    StatusProcesso.CONTABILIZADO_CONSELHO: {StatusProcesso.PAGO_A_CONTABILIZAR},
    StatusProcesso.APROVADO_PENDENTE_ARQUIVAMENTO: {StatusProcesso.CONTABILIZADO_CONSELHO},
    StatusProcesso.ARQUIVADO: {StatusProcesso.APROVADO_PENDENTE_ARQUIVAMENTO},
}

PENDENCIA_STATUS_ENCERRADOS = ("RESOLVIDO", "EXCLUÍDO")


def verificar_turnpike(processo, status_anterior, status_novo):
    """
    Valida as regras de transição de status do processo (turnpike).

    Retorna uma lista de mensagens de erro; lista vazia indica transição válida.
    """
    erros = []

    anterior = (status_anterior or "").upper().strip()
    novo = (status_novo or "").upper().strip()

    origens_permitidas = TRANSICOES_PERMITIDAS.get(novo)
    if origens_permitidas is not None and anterior not in origens_permitidas:
        return [
            (
                f'O processo está em "{anterior or "sem status"}" e não pode ir para "{novo}" por esta etapa. '
                'Atualize a página: o processo pode ter sido movido por outra pessoa.'
            )
        ]

    if novo == StatusProcesso.PAGO_A_CONTABILIZAR and anterior == StatusProcesso.PAGO_EM_CONFERENCIA:
        if not processo.documentos.filter(tipo__tipo_documento__iexact='COMPROVANTE DE PAGAMENTO').exists():
            erros.append('O processo não tem comprovante de pagamento anexado e não pode ser conferido.')

    if novo == StatusProcesso.ARQUIVADO:
        abertas = processo.pendencias.exclude(status__opcao_status__in=PENDENCIA_STATUS_ENCERRADOS)
        if abertas.exists():
            erros.append(
                f'O processo tem {abertas.count()} pendência(s) em aberto. Resolva ou exclua antes de arquivar.'
            )

    if anterior == StatusProcesso.A_EMPENHAR and novo == StatusProcesso.AGUARDANDO_LIQUIDACAO:
        docs_orcamentarios = processo.documentos.filter(
            tipo__tipo_documento__iexact='DOCUMENTOS ORÇAMENTÁRIOS'
        )
        if not docs_orcamentarios.exists():
            erros.append(
                'Para avançar para "Aguardando Liquidação" é necessário anexar ao menos '
                'um documento do tipo "DOCUMENTOS ORÇAMENTÁRIOS".'
            )
        else:
            tem_lastro_material_valido = False
            for doc in docs_orcamentarios:
                try:
                    if not doc.arquivo or not doc.arquivo.name:
                        continue
                    if not doc.arquivo.storage.exists(doc.arquivo.name):
                        continue

                    with doc.arquivo.open("rb") as arquivo:
                        conteudo = arquivo.read()

                    if not conteudo:
                        continue

                    if doc.arquivo.name.lower().endswith(".pdf"):
                        try:
                            reader = PdfReader(io.BytesIO(conteudo))
                            if len(reader.pages) == 0:
                                continue
                        except Exception as exc:
                            logger.warning(
                                "evento=erro_leitura_pdf_turnpike processo_id=%s documento_id=%s erro=%s",
                                getattr(processo, "id", None),
                                getattr(doc, "id", None),
                                exc,
                            )
                            continue

                    tem_lastro_material_valido = True
                    break
                except (OSError, TypeError, ValueError) as exc:
                    logger.warning(
                        "evento=erro_validacao_material_documento_orcamentario processo_id=%s documento_id=%s erro=%s",
                        getattr(processo, "id", None),
                        getattr(doc, "id", None),
                        exc,
                    )
                    continue

            if not tem_lastro_material_valido:
                erros.append(
                    'Para avançar para "Aguardando Liquidação" é necessário documento orçamentário '
                    'materialmente válido (arquivo existente, legível e não vazio).'
                )

    if anterior == StatusProcesso.AGUARDANDO_LIQUIDACAO and novo == StatusProcesso.A_PAGAR_PENDENTE_AUTORIZACAO:
        notas = processo.notas_fiscais.all()
        if not notas.exists():
            erros.append(
                'Para avançar para "A Pagar - Pendente Autorização" é necessário que haja ao '
                'menos um documento fiscal vinculado ao processo.'
            )
        else:
            nao_atestadas = notas.filter(atestada=False)
            if nao_atestadas.exists():
                nomes = ', '.join(
                    nf.numero_nota_fiscal or f'(id {nf.pk})' for nf in nao_atestadas[:5]
                )
                erros.append(
                    f'Todos os documentos fiscais devem estar atestados antes de avançar para '
                    f'"A Pagar - Pendente Autorização". Documento(s) pendente(s): {nomes}.'
                )

            notas_com_valor_invalido = [
                nf for nf in notas
                if nf.valor_bruto is None
                or nf.valor_liquido is None
                or nf.valor_bruto <= 0
                or nf.valor_liquido <= 0
            ]
            if notas_com_valor_invalido:
                nomes_invalidos = ', '.join(
                    nf.numero_nota_fiscal or f'(id {nf.pk})' for nf in notas_com_valor_invalido[:5]
                )
                erros.append(
                    f'Documento(s) fiscal(is) com valor inválido (<= 0) impedem o avanço: {nomes_invalidos}.'
                )

    if anterior == StatusProcesso.LANCADO_AGUARDANDO_COMPROVANTE and novo == StatusProcesso.PAGO_EM_CONFERENCIA:
        erros.extend(validar_completude_recolhimento_impostos(processo))

        tipo_pagamento_nome = ''
        if getattr(processo, 'tipo_pagamento_id', None):
            try:
                tipo_pagamento_nome = (processo.tipo_pagamento.tipo_pagamento or '').upper()
            except AttributeError:
                tipo_pagamento_nome = ''

        is_suprimento = 'SUPRIMENTO' in tipo_pagamento_nome

        tem_comprovante = processo.documentos.filter(
            tipo__tipo_documento__iexact='COMPROVANTE DE PAGAMENTO'
        ).exists()
        if not tem_comprovante:
            erros.append(
                'Para avançar para "Pago - Em Conferência" é necessário anexar ao menos '
                'um documento do tipo "COMPROVANTE DE PAGAMENTO".'
            )

        if not is_suprimento:
            soma_comprovantes = sum(
                (
                    comp.valor_pago for comp in processo.comprovantes_pagamento.all()
                    if comp.valor_pago is not None
                ),
                Decimal(0),
            )
            valor_liquido = processo.valor_liquido or Decimal(0)
            diferenca = abs(soma_comprovantes - valor_liquido)
            if diferenca > Decimal("0.01"):
                erros.append(
                    f'Soma dos comprovantes de pagamento ({format_brl_currency(soma_comprovantes)}) é diferente do '
                    f'valor líquido do processo ({format_brl_currency(valor_liquido)}). '
                    f'Diferença: {format_brl_currency(diferenca)}.'
                )

    return erros


def validar_regras_processo(cleaned_data):
    """
    Valida regras de negócio do formulário de processo.

    Retorna um dicionário no formato ``{campo: ValidationError}``.
    """
    errors = {}

    data_pagamento = cleaned_data.get('data_pagamento')
    data_vencimento = cleaned_data.get('data_vencimento')
    valor_bruto = cleaned_data.get('valor_bruto')
    valor_liquido = cleaned_data.get('valor_liquido')

    if data_pagamento and data_vencimento and data_vencimento < data_pagamento:
        errors['data_vencimento'] = ValidationError(
            "A data de vencimento não pode ser anterior à data de pagamento."
        )

    if valor_bruto is not None and valor_liquido is not None and valor_bruto < valor_liquido:
        errors['valor_bruto'] = ValidationError(
            "O valor bruto não pode ser inferior ao valor líquido."
        )

    return errors


