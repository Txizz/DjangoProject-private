"""Acoes de devolucao de diarias (POST-only)."""

import logging

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from apps.verbas_indenizatorias.forms import DevolucaoDiariaForm
from apps.verbas_indenizatorias.models import Diaria
from apps.verbas_indenizatorias.services.devolucao_diarias import (
    registrar_devolucao_diaria,
)
from commons.shared.text_tools import format_brl_currency

logger = logging.getLogger(__name__)


@require_POST
@permission_required("verbas_indenizatorias.pode_gerenciar_diarias", raise_exception=True)
def registrar_devolucao_diaria_action(request, pk):
    """Persiste devolucao vinculada a diaria a partir do POST do formulario."""
    form = DevolucaoDiariaForm(request.POST)

    if not form.is_valid():
        for field_errors in form.errors.values():
            for err in field_errors:
                messages.error(request, err)
        return redirect("verbas_indenizatorias:devolucao_diaria_create", pk=pk)

    try:
        with transaction.atomic():
            diaria = get_object_or_404(Diaria.objects.select_for_update(), pk=pk)
            devolucao = registrar_devolucao_diaria(diaria, form, request.user)
    except ValidationError as exc:
        messages.error(request, f"Dados inválidos: {'; '.join(exc.messages)}")
        return redirect("verbas_indenizatorias:devolucao_diaria_create", pk=pk)

    logger.info(
        "mutation=registrar_devolucao_diaria diaria_id=%s devolucao_id=%s user_id=%s valor=%s",
        diaria.pk,
        devolucao.pk,
        request.user.pk,
        devolucao.valor_devolvido,
    )
    messages.success(request, f"Devolução de {format_brl_currency(devolucao.valor_devolvido)} registrada com sucesso.")
    return redirect("verbas_indenizatorias:diaria_detail", pk=pk)


__all__ = ["registrar_devolucao_diaria_action"]
