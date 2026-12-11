"""Views de acoes da etapa de prestacao de contas de suprimentos."""

import logging
from typing import Any

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.suprimentos.forms import DespesaSuprimentoForm, EnviarPrestacaoSuprimentoForm
from apps.suprimentos.models import PrestacaoContasSuprimento, SuprimentoDeFundos
from apps.suprimentos.services.cancelamentos import cancelar_suprimento
from apps.suprimentos.services.prestacao import (
    encerrar_prestacao_suprimento,
    enviar_prestacao_suprimento,
    obter_ou_criar_prestacao_suprimento,
)
from commons.shared.views import extrair_dados_devolucao_do_post

from ..helpers import (
    _atualizar_status_apos_fechamento,
    _pode_acessar_suprimento,
    _suprimento_encerrado,
)

logger = logging.getLogger(__name__)


@require_POST
@permission_required("suprimentos.pode_adicionar_despesas_suprimento", raise_exception=True)
def adicionar_despesa_action(request: HttpRequest, pk: int) -> HttpResponse:
    """Registra manualmente uma despesa de suprimento a partir de dados do POST."""
    suprimento: Any = get_object_or_404(SuprimentoDeFundos.objects.select_related("suprido"), id=pk)
    if not _pode_acessar_suprimento(request.user, suprimento):
        raise PermissionDenied
    if _suprimento_encerrado(suprimento):
        messages.error(request, "Este suprimento já foi encerrado e não pode receber novas despesas.")
        return redirect("suprimentos:suprimento_detail", pk=suprimento.id)

    form = DespesaSuprimentoForm(request.POST, request.FILES, suprimento=suprimento)
    if form.is_valid():
        despesa = form.save(commit=False)
        despesa.suprimento = suprimento
        despesa.save()
        logger.info(
            "mutation=add_despesa_suprimento suprimento_id=%s despesa_id=%s user_id=%s",
            suprimento.id,
            despesa.id,
            request.user.pk,
        )
        messages.success(request, "Despesa e documento anexados com sucesso!")
        return redirect("suprimentos:suprimento_detail", pk=suprimento.id)
    messages.error(request, "Verifique os campos destacados.")
    return render(
        request,
        "suprimentos/add_despesa_suprimento.html",
        {"suprimento": suprimento, "pode_editar": True, "form": form},
    )


@require_POST
@permission_required("suprimentos.pode_encerrar_suprimento", raise_exception=True)
def fechar_suprimento_action(request: HttpRequest, pk: int) -> HttpResponse:
    """Encerra a prestacao de contas e avanca o processo vinculado para conferencia."""
    suprimento: Any = get_object_or_404(SuprimentoDeFundos.objects.select_related("suprido"), id=pk)
    if not _pode_acessar_suprimento(request.user, suprimento):
        raise PermissionDenied

    if _suprimento_encerrado(suprimento):
        messages.warning(request, f"Suprimento #{suprimento.id} já está encerrado.")
        return redirect("suprimentos:suprimentos_list")

    _atualizar_status_apos_fechamento(suprimento)
    logger.info("mutation=fechar_suprimento suprimento_id=%s user_id=%s", suprimento.id, request.user.pk)
    messages.success(
        request,
        f"Prestação de contas do suprimento #{suprimento.id} encerrada e enviada para Conferência!",
    )
    return redirect("suprimentos:suprimentos_list")


@require_POST
@permission_required("suprimentos.pode_adicionar_despesas_suprimento", raise_exception=True)
def enviar_prestacao_suprimento_action(request: HttpRequest, pk: int) -> HttpResponse:
    """Registra o envio da prestação de contas pelo responsável pelo suprimento."""
    suprimento: Any = get_object_or_404(SuprimentoDeFundos.objects.select_related("suprido"), id=pk)
    if not _pode_acessar_suprimento(request.user, suprimento):
        raise PermissionDenied

    if _suprimento_encerrado(suprimento):
        messages.error(request, "Este suprimento já foi encerrado.")
        return redirect("suprimentos:suprimento_detail", pk=suprimento.id)

    form = EnviarPrestacaoSuprimentoForm(request.POST, request.FILES)
    if not form.is_valid():
        for field_errors in form.errors.values():
            for err in field_errors:
                messages.error(request, err)
        return redirect("suprimentos:suprimento_detail", pk=suprimento.id)

    prestacao = obter_ou_criar_prestacao_suprimento(suprimento)

    if prestacao.status == PrestacaoContasSuprimento.STATUS_ENVIADA:
        messages.warning(request, "A prestação de contas já foi enviada e aguarda revisão.")
        return redirect("suprimentos:suprimento_detail", pk=suprimento.id)

    if prestacao.status == PrestacaoContasSuprimento.STATUS_ENCERRADA:
        messages.warning(request, "A prestação de contas já está encerrada.")
        return redirect("suprimentos:suprimento_detail", pk=suprimento.id)

    comprovante = form.cleaned_data.get("comprovante_devolucao")
    data_devolucao = form.cleaned_data.get("data_devolucao")

    try:
        with transaction.atomic():
            enviar_prestacao_suprimento(prestacao, comprovante, data_devolucao, request.user)
    except ValidationError as exc:
        for msg in exc.messages:
            messages.error(request, msg)
        return redirect("suprimentos:suprimento_detail", pk=suprimento.id)

    logger.info(
        "mutation=enviar_prestacao_suprimento suprimento_id=%s user_id=%s",
        suprimento.id,
        request.user.pk,
    )
    messages.success(
        request,
        f"Prestação de contas do suprimento #{suprimento.id} enviada para revisão com sucesso!",
    )
    return redirect("suprimentos:suprimento_detail", pk=suprimento.id)


@require_POST
@permission_required("suprimentos.pode_gerir_prestacao_contas_suprimento", raise_exception=True)
def aprovar_prestacao_suprimento_action(request: HttpRequest, pk: int) -> HttpResponse:
    """Operador aprova a prestação de contas, aciona a devolução automática e encerra o suprimento."""
    prestacao: Any = get_object_or_404(
        PrestacaoContasSuprimento.objects.select_related("suprimento__processo"),
        pk=pk,
    )

    if prestacao.status != PrestacaoContasSuprimento.STATUS_ENVIADA:
        messages.warning(request, "Esta prestação não está aguardando revisão.")
        return redirect("suprimentos:revisar_prestacao_detail", pk=prestacao.id)

    try:
        encerrar_prestacao_suprimento(prestacao, request.user)
    except ValidationError as exc:
        for msg in exc.messages:
            messages.error(request, msg)
        return redirect("suprimentos:revisar_prestacao_detail", pk=prestacao.id)

    logger.info(
        "mutation=aprovar_prestacao_suprimento prestacao_id=%s suprimento_id=%s user_id=%s",
        prestacao.id,
        prestacao.suprimento_id,
        request.user.pk,
    )
    messages.success(
        request,
        f"Prestação do suprimento #{prestacao.suprimento_id} aprovada e encerrada com sucesso!",
    )
    return redirect("suprimentos:revisar_prestacoes_list")


@require_POST
@permission_required("suprimentos.acesso_backoffice", raise_exception=True)
def cancelar_suprimento_action(request: HttpRequest, pk: int) -> HttpResponse:
    """Cancela suprimento com justificativa e registra trilha formal de cancelamento."""
    justificativa = (request.POST.get("justificativa") or "").strip()
    if not justificativa:
        messages.error(request, "A justificativa do cancelamento é obrigatória.")
        return redirect("suprimentos:cancelar_suprimento_spoke", pk=pk)

    suprimento: Any = get_object_or_404(
        SuprimentoDeFundos.objects.select_related("processo__status"),
        id=pk,
    )

    try:
        cancelar_suprimento(suprimento, justificativa, request.user, dados_devolucao=extrair_dados_devolucao_do_post(request))
    except ValidationError as exc:
        for msg in exc.messages:
            messages.error(request, msg)
        return redirect("suprimentos:cancelar_suprimento_spoke", pk=pk)

    logger.info("mutation=cancelar_suprimento suprimento_id=%s user_id=%s", suprimento.id, request.user.pk)
    messages.warning(request, f"Suprimento #{suprimento.id} cancelado.")
    return redirect("suprimentos:suprimento_detail", pk=suprimento.id)


__all__ = [
    "adicionar_despesa_action",
    "aprovar_prestacao_suprimento_action",
    "cancelar_suprimento_action",
    "enviar_prestacao_suprimento_action",
    "fechar_suprimento_action",
]
