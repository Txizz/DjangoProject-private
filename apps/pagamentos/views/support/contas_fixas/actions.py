"""Actions (POST-only) de contas fixas."""

import logging
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.pagamentos.domain_models import ContaFixa, FaturaMensal, Processo, ProcessoStatus
from apps.pagamentos.forms import ContaFixaForm

logger = logging.getLogger(__name__)


def _redirect_painel_com_periodo(request):
    """Constrói redirect para o painel de contas fixas preservando mês e ano do POST."""
    mes_raw = request.POST.get("mes")
    ano_raw = request.POST.get("ano")
    try:
        mes = int(mes_raw)
        ano = int(ano_raw)
    except (TypeError, ValueError):
        mes = None
        ano = None
    if mes is not None and ano is not None:
        query = urlencode({"mes": max(1, min(12, mes)), "ano": max(2000, min(2100, ano))})
        return redirect(f"{reverse('pagamentos:contas_fixas_list')}?{query}")
    return redirect("pagamentos:contas_fixas_list")


@require_POST
@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def add_conta_fixa_action(request):
    form = ContaFixaForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Erro ao cadastrar conta fixa. Verifique os campos destacados.")
        return render(request, "pagamentos/contas_fixas/add_conta_fixa.html", {"form": form})

    conta = form.save()
    logger.info("mutation=add_conta_fixa conta_id=%s user_id=%s", conta.pk, request.user.pk)
    messages.success(request, "Conta fixa cadastrada com sucesso.")
    return redirect("pagamentos:contas_fixas_list")


@require_POST
@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def edit_conta_fixa_action(request, pk):
    conta = get_object_or_404(ContaFixa, pk=pk)
    form = ContaFixaForm(request.POST, instance=conta)
    if not form.is_valid():
        messages.error(request, "Erro ao atualizar conta fixa. Verifique os campos destacados.")
        conta.refresh_from_db()
        return render(request, "pagamentos/contas_fixas/edit_conta_fixa.html", {"conta": conta, "form": form})

    form.save()
    logger.info("mutation=edit_conta_fixa conta_id=%s user_id=%s", conta.pk, request.user.pk)
    messages.success(request, "Conta fixa atualizada com sucesso.")
    return redirect("pagamentos:contas_fixas_list")


@require_POST
@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def excluir_conta_fixa_action(request, pk):
    conta = get_object_or_404(ContaFixa, pk=pk)
    conta.ativa = False
    conta.save(update_fields=["ativa"])
    logger.info("mutation=deactivate_conta_fixa conta_id=%s user_id=%s", pk, request.user.pk)
    messages.success(request, "Conta fixa inativada com sucesso.")
    return _redirect_painel_com_periodo(request)


@require_POST
@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def vincular_processo_fatura_action(request, fatura_id):
    fatura = get_object_or_404(FaturaMensal, pk=fatura_id)
    processo_id = (request.POST.get("processo_id") or "").strip()
    if not processo_id:
        messages.error(request, "Informe o ID do processo para vincular.")
        return _redirect_painel_com_periodo(request)

    processo = Processo.objects.select_related("status", "credor").filter(pk=processo_id).first() if processo_id.isdigit() else None
    if processo is None:
        messages.error(request, f"Processo #{processo_id} não encontrado.")
        return _redirect_painel_com_periodo(request)
    if processo.status and processo.status.opcao_status.upper() == ProcessoStatus.CANCELADO_ANULADO:
        messages.error(request, f"O processo #{processo.pk} está cancelado e não pode ser vinculado.")
        return _redirect_painel_com_periodo(request)
    credor_conta = fatura.conta_fixa.credor_id
    if credor_conta and processo.credor_id != credor_conta:
        messages.error(
            request,
            f"O processo #{processo.pk} é do credor {processo.credor or '-'}, "
            f"mas a conta fixa é de {fatura.conta_fixa.credor}.",
        )
        return _redirect_painel_com_periodo(request)
    fatura.processo_vinculado = processo
    fatura.save(update_fields=["processo_vinculado"])
    logger.info(
        "mutation=vincular_processo_fatura fatura_id=%s processo_id=%s user_id=%s",
        fatura.pk,
        processo.pk,
        request.user.pk,
    )
    messages.success(request, f"Fatura vinculada ao processo #{processo.pk}.")
    return _redirect_painel_com_periodo(request)


__all__ = [
    "add_conta_fixa_action",
    "edit_conta_fixa_action",
    "excluir_conta_fixa_action",
    "vincular_processo_fatura_action",
]
