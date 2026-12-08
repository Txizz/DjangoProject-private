"""Paineis de contingencia (GET views)."""

from django.contrib.auth.decorators import permission_required, user_passes_test
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.pagamentos.domain_models import Contingencia
from apps.pagamentos.filters import ContingenciaFilter
from apps.pagamentos.views.shared import render_filtered_list
from apps.pagamentos.views.support.contingencia.actions import pode_acessar_contingencias


@require_GET
@user_passes_test(pode_acessar_contingencias)
def painel_contingencias_view(request: HttpRequest) -> HttpResponse:
    """Lista todas as contingencias com filtros e ordenacao."""
    queryset = Contingencia.objects.select_related(
        "processo",
        "solicitante",
        "aprovado_por_supervisor",
        "aprovado_por_ordenador",
        "aprovado_por_conselho",
        "revisado_por_contadora",
    ).order_by("-data_solicitacao")
    return render_filtered_list(
        request,
        queryset=queryset,
        filter_class=ContingenciaFilter,
        template_name="pagamentos/painel_contingencias.html",
        items_key="contingencias",
        filter_key="filter",
        sort_fields={
            "id": "id",
            "processo": "processo__id",
            "solicitante": "solicitante__username",
            "data_solicitacao": "data_solicitacao",
            "justificativa": "justificativa",
            "status": "status",
        },
        default_ordem="data_solicitacao",
        default_direcao="desc",
        tie_breaker="-id",
    )


@require_GET
@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def add_contingencia_view(request: HttpRequest) -> HttpResponse:
    """Renderiza o formulario para abertura de contingencia."""
    processo_id = request.GET.get("processo_id", "")
    return render(request, "pagamentos/add_contingencia.html", {"processo_id_prefill": processo_id})


__all__ = [
    "add_contingencia_view",
    "painel_contingencias_view",
]
