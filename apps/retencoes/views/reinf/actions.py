"""Views de acoes para EFD-Reinf."""

import logging

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.core.exceptions import ValidationError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.retencoes.services import gerar_lotes_reinf

from .shared import build_zip_response

logger = logging.getLogger(__name__)


def _parse_competencia_post(request: HttpRequest) -> tuple[int, int]:
    competencia = request.POST.get("competencia")
    if not competencia or not competencia.strip():
        raise ValidationError("Competência obrigatória. Informe no formato AAAA-MM.")
    competencia = competencia.strip()
    try:
        ano_str, mes_str = competencia.split("-", 1)
        mes = int(mes_str)
        ano = int(ano_str)
    except (ValueError, TypeError):
        raise ValidationError("Formato de competência inválido. Use AAAA-MM (ex: 2024-03).")
    if not 1 <= mes <= 12:
        raise ValidationError("Mês inválido na competência. Use valores de 01 a 12.")
    return mes, ano


@require_POST
@permission_required("retencoes.acesso_backoffice", raise_exception=True)
def gerar_lote_reinf_action(request: HttpRequest) -> HttpResponse:
    """Gera e devolve zip com lotes XML da EFD-Reinf para a competência."""
    try:
        mes, ano = _parse_competencia_post(request)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
        return redirect("retencoes:reinf_list")

    logger.info("mutation=gerar_lote_reinf user_id=%s competencia=%02d/%04d", request.user.pk, mes, ano)

    try:
        xmls = gerar_lotes_reinf(mes, ano)
    except ValueError as exc:
        messages.warning(request, str(exc))
        return redirect(f"{reverse('retencoes:reinf_list')}?mes={mes}&ano={ano}")

    return build_zip_response(xmls, mes, ano)


@require_POST
@permission_required("retencoes.acesso_backoffice", raise_exception=True)
def transmitir_lote_reinf_action(request: HttpRequest) -> HttpResponse:
    """Placeholder de transmissão para ambiente externo da Receita."""
    messages.warning(request, "Transmissão para e-CAC ainda não está habilitada neste ambiente.")
    return redirect("retencoes:reinf_list")


__all__ = ["gerar_lote_reinf_action", "transmitir_lote_reinf_action"]
