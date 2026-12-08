"""Views de ação para agrupamento de retenções e operações de imposto."""

import logging

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.db import transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.cadastros.models import Credor
from apps.pagamentos.domain_models import (
    Processo,
    ProcessoStatus,
    StatusChoicesProcesso,
    TiposDePagamento,
)
from apps.pagamentos.services.formas_pagamento import BOLETO, obter_forma_pagamento
from apps.retencoes.models import RetencaoImposto
from apps.retencoes.services.impostos import (
    anexar_guia_comprovante_relatorio_em_processos,
    anexar_relatorio_agrupamento_retencoes_no_processo,
)

logger = logging.getLogger(__name__)


def _processo_origem_cancelado(retencao):
    """Retenção cujo processo de origem foi cancelado não deve ser recolhida."""
    processo = retencao.nota_fiscal.processo if retencao.nota_fiscal_id else None
    status = processo.status.opcao_status.upper() if processo and processo.status else ""
    return status == ProcessoStatus.CANCELADO_ANULADO


@require_POST
@permission_required("retencoes.acesso_backoffice", raise_exception=True)
def preparar_revisao_agrupamento_action(request: HttpRequest) -> HttpResponse:
    """Recebe a seleção de retenções e redireciona para a página de revisão do agrupamento."""
    selecionados = request.POST.getlist("retencao_ids") or request.POST.getlist("itens_selecionados")

    if not selecionados:
        messages.warning(request, "Nenhum item selecionado para agrupar.")
        return redirect('retencoes:impostos_list')

    ids_param = ",".join(str(i) for i in selecionados)
    url = reverse("retencoes:revisar_agrupamento_detail") + f"?ids={ids_param}"
    return redirect(url)


@require_POST
@permission_required("retencoes.acesso_backoffice", raise_exception=True)
def agrupar_retencoes_action(request: HttpRequest) -> HttpResponse:
    """Agrupa retenções selecionadas em um novo processo de recolhimento."""
    selecionados = request.POST.getlist("retencao_ids") or request.POST.getlist("itens_selecionados")

    if not selecionados:
        messages.warning(request, "Nenhum item selecionado para agrupar.")
        return redirect('retencoes:impostos_list')

    with transaction.atomic():
        retencoes = list(
            RetencaoImposto.objects.select_for_update()
            .select_related(
                "codigo",
                "status",
                "beneficiario",
                "nota_fiscal__processo__status",
            )
            .filter(id__in=selecionados, processo_pagamento__isnull=True)
        )

        canceladas = [r for r in retencoes if _processo_origem_cancelado(r)]
        if canceladas:
            retencoes = [r for r in retencoes if r not in canceladas]
            messages.warning(
                request,
                f"{len(canceladas)} retenção(ões) ficaram fora do agrupamento porque o processo de origem "
                f"foi cancelado: {', '.join(f'NF {r.nota_fiscal.numero_nota_fiscal}' for r in canceladas)}.",
            )

        if not retencoes:
            messages.warning(request, "Nenhuma retenção elegível para agrupamento foi encontrada.")
            return redirect('retencoes:impostos_list')

        total_impostos = sum((retencao.valor or 0) for retencao in retencoes)
        if total_impostos <= 0:
            messages.warning(request, "Os itens selecionados não possuem valores válidos.")
            return redirect('retencoes:impostos_list')

        status_padrao, _ = StatusChoicesProcesso.objects.get_or_create(
            opcao_status__iexact="A PAGAR - PENDENTE AUTORIZAÇÃO",
            defaults={"opcao_status": "A PAGAR - PENDENTE AUTORIZAÇÃO"},
        )

        credor_orgao, _ = Credor.objects.get_or_create(
            nome="Órgão Arrecadador (A Definir)",
            defaults={"nome": "Órgão Arrecadador (A Definir)"},
        )

        tipo_pagamento_impostos, _ = TiposDePagamento.objects.get_or_create(
            tipo_pagamento="IMPOSTOS"
        )

        # A guia de recolhimento (DARF) é paga por código de barras.
        forma_pagamento = obter_forma_pagamento(BOLETO)

        novo_processo = Processo.objects.create(
            credor=credor_orgao,
            valor_bruto=total_impostos,
            valor_liquido=total_impostos,
            detalhamento="Pagamento Agrupado de Impostos Retidos",
            observacao="Gerado automaticamente.",
            status=status_padrao,
            tipo_pagamento=tipo_pagamento_impostos,
            forma_pagamento=forma_pagamento,
        )
        logger.info("mutation=agrupar_retencoes novo_processo_id=%s user_id=%s", novo_processo.id, request.user.pk)

        for retencao in retencoes:
            retencao.processo_pagamento = novo_processo
            retencao.save(update_fields=["processo_pagamento"])

        anexar_relatorio_agrupamento_retencoes_no_processo(
            processo=novo_processo,
            retencoes=retencoes,
        )

    messages.success(request, f"Processo #{novo_processo.id} para recolhimento gerado com sucesso!")
    return redirect("pagamentos:process_detail", pk=novo_processo.id)


@require_POST
@permission_required("retencoes.acesso_backoffice", raise_exception=True)
def anexar_documentos_retencoes_action(request: HttpRequest) -> HttpResponse:
    """Anexa guia, comprovante e relatório mensal aos processos de recolhimento das retenções selecionadas."""
    selecionados = request.POST.getlist("retencao_ids")
    guia_arquivo = request.FILES.get("guia_arquivo")
    comprovante_arquivo = request.FILES.get("comprovante_arquivo")
    mes_raw = (request.POST.get("mes_referencia") or "").strip()
    ano_raw = (request.POST.get("ano_referencia") or "").strip()

    if not selecionados:
        messages.warning(request, "Selecione ao menos uma retenção para anexar documentos.")
        return redirect('retencoes:impostos_list')

    if not guia_arquivo or not comprovante_arquivo:
        messages.error(request, "É obrigatório anexar a guia e o comprovante para concluir a operação.")
        return redirect('retencoes:impostos_list')

    if not mes_raw.isdigit() or not ano_raw.isdigit():
        messages.error(request, "Informe mês e ano de referência válidos para gerar o relatório.")
        return redirect('retencoes:impostos_list')

    mes_referencia = int(mes_raw)
    ano_referencia = int(ano_raw)
    if mes_referencia < 1 or mes_referencia > 12:
        messages.error(request, "Mês de referência inválido.")
        return redirect('retencoes:impostos_list')

    with transaction.atomic():
        retencoes = list(
            RetencaoImposto.objects.select_for_update()
            .select_related("processo_pagamento", "codigo", "nota_fiscal")
            .filter(id__in=selecionados, competencia__month=mes_referencia, competencia__year=ano_referencia)
            .exclude(processo_pagamento__isnull=True)
        )

        if not retencoes:
            messages.error(
                request,
                "Nenhuma retenção elegível encontrada para a competência informada. Verifique se as retenções já foram agrupadas.",
            )
            return redirect('retencoes:impostos_list')

        total_processos = anexar_guia_comprovante_relatorio_em_processos(
            retencoes=retencoes,
            guia_bytes=guia_arquivo.read(),
            guia_nome=guia_arquivo.name,
            comprovante_bytes=comprovante_arquivo.read(),
            comprovante_nome=comprovante_arquivo.name,
            mes=mes_referencia,
            ano=ano_referencia,
        )

    if not total_processos:
        messages.error(request, "Não foi possível identificar processos de recolhimento para anexação dos documentos.")
        return redirect('retencoes:impostos_list')

    messages.success(
        request,
        f"Guia, comprovante e relatório mensal anexados com sucesso em {total_processos} processo(s) de recolhimento.",
    )
    return redirect('retencoes:impostos_list')


__all__ = [
    "agrupar_retencoes_action",
    "anexar_documentos_retencoes_action",
    "preparar_revisao_agrupamento_action",
]
