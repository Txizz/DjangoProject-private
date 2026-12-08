"""Acoes de contingencia de diarias (POST-only)."""

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from apps.verbas_indenizatorias.forms import ContingenciaDiariaForm
from apps.verbas_indenizatorias.models import ContingenciaDiaria, Diaria
from apps.verbas_indenizatorias.services.contingencia import (
    aprovar_contingencia_diaria,
    criar_contingencia_diaria,
    rejeitar_contingencia_diaria,
)


def _valor_atual(diaria, campo):
    valor = getattr(diaria, campo, None)
    return "" if valor is None else str(valor)


@require_POST
@permission_required("verbas_indenizatorias.pode_gerenciar_diarias", raise_exception=True)
def add_contingencia_diaria_action(request, pk):
    """Cria contingencia de retificacao para diaria."""
    diaria = get_object_or_404(Diaria, pk=pk)
    form = ContingenciaDiariaForm(request.POST)

    if not form.is_valid():
        for field_errors in form.errors.values():
            for err in field_errors:
                messages.error(request, err)
        return redirect("verbas_indenizatorias:contingencia_diaria_create", pk=pk)

    cd = form.cleaned_data
    try:
        contingencia = criar_contingencia_diaria(
            diaria=diaria,
            solicitante=request.user,
            campo_corrigido=cd["campo_corrigido"],
            valor_proposto=cd["valor_proposto"],
            justificativa=cd["justificativa"],
            valor_anterior=cd.get("valor_anterior") or _valor_atual(diaria, cd["campo_corrigido"]),
        )
    except ValidationError as exc:
        messages.error(request, f"Valor proposto inválido: {'; '.join(exc.messages)}")
        return redirect("verbas_indenizatorias:contingencia_diaria_create", pk=pk)

    messages.success(
        request,
        f"Contingência #{contingencia.pk} aberta para a Diária #{diaria.pk}. Aguardando aprovação do supervisor.",
    )
    return redirect("verbas_indenizatorias:diaria_detail", pk=pk)


@require_POST
@permission_required("verbas_indenizatorias.pode_gerenciar_diarias", raise_exception=True)
def analisar_contingencia_diaria_action(request, pk):
    """Aprova ou rejeita uma contingencia de diaria."""
    contingencia = get_object_or_404(ContingenciaDiaria, pk=pk)
    acao = (request.POST.get("action") or "").strip()
    parecer = (request.POST.get("parecer") or "").strip()

    if contingencia.status in {"APROVADA", "REJEITADA"}:
        messages.error(request, "Esta contingência já foi finalizada.")
        return redirect("verbas_indenizatorias:contingencias_diarias_list")

    if acao == "aprovar":
        sucesso, msg = aprovar_contingencia_diaria(contingencia, request.user, parecer)
        if sucesso:
            messages.success(
                request,
                f"Contingência #{contingencia.pk} aprovada e aplicada à Diária #{contingencia.diaria_id}.",
            )
        else:
            messages.error(request, f"Erro ao aprovar: {msg}")
    elif acao == "rejeitar":
        if not parecer:
            messages.error(request, "O parecer é obrigatório para rejeitar uma contingência.")
            return redirect("verbas_indenizatorias:contingencias_diarias_list")
        sucesso, msg = rejeitar_contingencia_diaria(contingencia, request.user, parecer)
        if sucesso:
            messages.success(request, f"Contingência #{contingencia.pk} rejeitada.")
        else:
            messages.error(request, f"Erro ao rejeitar: {msg}")
    else:
        messages.error(request, "Ação inválida.")

    return redirect("verbas_indenizatorias:contingencias_diarias_list")


__all__ = [
    "add_contingencia_diaria_action",
    "analisar_contingencia_diaria_action",
]
