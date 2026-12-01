"""Telas de revisao da etapa de conselho fiscal."""

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.shortcuts import get_object_or_404, redirect

from apps.pagamentos.domain_models import Processo, ProcessoStatus, ReuniaoConselhoStatus
from apps.pagamentos.views.helpers import _processo_fila_detalhe_view


@permission_required("pagamentos.pode_auditar_conselho", raise_exception=True)
def conselho_processo_view(request, pk):
    """Revisa processo na etapa de conselho fiscal."""
    processo = get_object_or_404(Processo.objects.select_related("reuniao_conselho"), id=pk)
    reuniao = processo.reuniao_conselho
    if not reuniao:
        messages.error(request, f"Processo #{processo.id} não está vinculado a uma reunião do Conselho.")
        return redirect("pagamentos:conselho_list")
    if reuniao.status not in {ReuniaoConselhoStatus.AGENDADA, ReuniaoConselhoStatus.EM_ANALISE}:
        messages.error(request, f"A reunião {reuniao.numero}ª está concluída e não permite nova análise.")
        return redirect("pagamentos:conselho_list")

    return _processo_fila_detalhe_view(
        request,
        pk,
        permission="pagamentos.pode_auditar_conselho",
        queue_key="conselho_queue",
        fallback_view="pagamentos:analise_reuniao_detail",
        fallback_kwargs={"reuniao_id": reuniao.id},
        session_keys_to_clear=["conselho_reuniao_id"],
        current_view="pagamentos:conselho_processo_detail",
        template_name="pagamentos/conselho_processo.html",
        approve_action="aprovar",
        approve_status=ProcessoStatus.APROVADO_PENDENTE_ARQUIVAMENTO,
        approve_message="Processo #{processo_id} aprovado pelo Conselho e liberado para arquivamento!",
        reject_action="rejeitar",
        reject_status=ProcessoStatus.PAGO_A_CONTABILIZAR,
        reject_message="Processo #{processo_id} recusado pelo Conselho Fiscal e devolvido para a Contabilidade!",
        editable=False,
    )


__all__ = ["conselho_processo_view"]
