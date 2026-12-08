"""Acoes de importacao de diarias (POST-only)."""

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from apps.verbas_indenizatorias.services.diarias_importacao import (
    confirmar_diarias_lote_com_modo,
    preview_diarias_lote,
)

_PREVIEW_SESSION_KEY = "importar_diarias_preview"
_PREVIEW_ERRORS_SESSION_KEY = "importar_diarias_preview_erros"
_MODE_SESSION_KEY = "importar_diarias_modo_assinado"
_RESULTS_SESSION_KEY = "importar_diarias_resultados"


@require_POST
@permission_required("verbas_indenizatorias.pode_importar_diarias", raise_exception=True)
def importar_diarias_action(request):
    """Processa preview, confirmacao e cancelamento da importacao de diarias."""
    action = request.POST.get("action")

    if action == "confirmar":
        preview_items = request.session.pop(_PREVIEW_SESSION_KEY, None)
        modo_assinado = bool(request.session.pop(_MODE_SESSION_KEY, False))
        request.session.pop(_PREVIEW_ERRORS_SESSION_KEY, None)

        if not isinstance(preview_items, list) or not preview_items:
            messages.error(request, "Sessão expirada ou prévia não encontrada. Por favor, importe o arquivo novamente.")
            return redirect("verbas_indenizatorias:importar_diarias_detail")

        resultados = confirmar_diarias_lote_com_modo(
            preview_items,
            request.user,
            solicitacao_assinada=modo_assinado,
        )
        request.session[_RESULTS_SESSION_KEY] = resultados
        request.session[_MODE_SESSION_KEY] = modo_assinado
        return redirect("verbas_indenizatorias:importar_diarias_detail")

    if action == "cancelar":
        request.session.pop(_PREVIEW_SESSION_KEY, None)
        request.session.pop(_PREVIEW_ERRORS_SESSION_KEY, None)
        request.session.pop(_RESULTS_SESSION_KEY, None)
        request.session.pop(_MODE_SESSION_KEY, None)
        return redirect("verbas_indenizatorias:importar_diarias_detail")

    if request.FILES.get("planilha_file"):
        resultado_preview = preview_diarias_lote(request.FILES["planilha_file"])
        modo_assinado = request.POST.get("modo_solicitacao_assinada") == "on"
        request.session[_PREVIEW_SESSION_KEY] = resultado_preview["preview"]
        request.session[_PREVIEW_ERRORS_SESSION_KEY] = resultado_preview["erros"]
        request.session[_MODE_SESSION_KEY] = modo_assinado
        request.session.pop(_RESULTS_SESSION_KEY, None)
        return redirect("verbas_indenizatorias:importar_diarias_detail")

    messages.error(request, "Nenhuma planilha foi enviada para importação.")
    return redirect("verbas_indenizatorias:importar_diarias_detail")


__all__ = ["importar_diarias_action"]
