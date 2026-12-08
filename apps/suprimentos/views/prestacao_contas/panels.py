"""Views de leitura da etapa de prestacao de contas de suprimentos."""

from typing import Any

from django.contrib.auth.decorators import permission_required
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from apps.pagamentos.views.shared import render_filtered_list
from apps.suprimentos.filters import PrestacaoSuprimentoReviewFilter, SuprimentoPainelFilter
from apps.suprimentos.forms import DespesaSuprimentoForm, EnviarPrestacaoSuprimentoForm
from apps.suprimentos.models import PrestacaoContasSuprimento, SuprimentoDeFundos

from ..helpers import _pode_acessar_suprimento, _suprimento_encerrado


@require_GET
@permission_required("suprimentos.acesso_backoffice", raise_exception=True)
def painel_suprimentos_view(request: HttpRequest) -> HttpResponse:
    """Exibe painel resumido com os suprimentos cadastrados."""
    return render_filtered_list(
        request,
        queryset=SuprimentoDeFundos.objects.select_related("suprido", "status").all(),
        filter_class=SuprimentoPainelFilter,
        template_name="suprimentos/suprimentos_list.html",
        items_key="suprimentos",
        filter_key="filter",
        sort_fields={
            "id": "id",
            "suprido": "suprido__nome",
            "lotacao": "lotacao",
            "periodo": "inicio_periodo",
            "valor_liquido": "valor_liquido",
            "valor_gasto": "valor_gasto",
            "status": "status__status_choice",
        },
        default_ordem="id",
        default_direcao="desc",
        tie_breaker="-id",
    )


@require_GET
@permission_required("suprimentos.pode_adicionar_despesas_suprimento", raise_exception=True)
def gerenciar_suprimento_view(request: HttpRequest, pk: int) -> HttpResponse:
    """Exibe detalhes operacionais read-only de um suprimento e suas despesas."""
    suprimento: Any = get_object_or_404(SuprimentoDeFundos.objects.select_related("suprido"), id=pk)
    is_backoffice = request.user.has_perm("suprimentos.pode_gerenciar_concessao_suprimento")
    if not is_backoffice and not _pode_acessar_suprimento(request.user, suprimento):
        raise PermissionDenied
    despesas = suprimento.despesas.all().order_by("data", "id")
    prestacao = PrestacaoContasSuprimento.objects.filter(suprimento=suprimento).first()
    if prestacao is None:
        prestacao = PrestacaoContasSuprimento(
            suprimento=suprimento,
            status=PrestacaoContasSuprimento.STATUS_ABERTA,
        )

    # Despesas e envio da prestação são feitos pelo próprio suprido; o backoffice só acompanha.
    pode_editar = (
        _pode_acessar_suprimento(request.user, suprimento)
        and not _suprimento_encerrado(suprimento)
        and prestacao.status == PrestacaoContasSuprimento.STATUS_ABERTA
    )

    context: dict[str, Any] = {
        "suprimento": suprimento,
        "despesas": despesas,
        "pode_editar": pode_editar,
        "prestacao": prestacao,
        "form_enviar_prestacao": EnviarPrestacaoSuprimentoForm(),
        "STATUS_ABERTA": PrestacaoContasSuprimento.STATUS_ABERTA,
        "STATUS_ENVIADA": PrestacaoContasSuprimento.STATUS_ENVIADA,
        "STATUS_ENCERRADA": PrestacaoContasSuprimento.STATUS_ENCERRADA,
    }
    return render(request, "suprimentos/gerenciar_suprimento.html", context)


@require_GET
@permission_required("suprimentos.pode_gerenciar_concessao_suprimento", raise_exception=True)
def cancelar_suprimento_spoke_view(request: HttpRequest, pk: int) -> HttpResponse:
    """Exibe spoke dedicada para cancelamento formal do suprimento."""
    suprimento: Any = get_object_or_404(SuprimentoDeFundos.objects.select_related("status", "processo__status"), id=pk)
    status_choice = (getattr(getattr(suprimento, "status", None), "status_choice", "") or "").upper()
    return render(request, "suprimentos/cancelar_suprimento_spoke.html", {
        "suprimento": suprimento,
        "entidade_paga": status_choice == "ENCERRADO",
    })


@require_GET
@permission_required("suprimentos.pode_adicionar_despesas_suprimento", raise_exception=True)
def adicionar_despesa_view(request: HttpRequest, pk: int) -> HttpResponse:
    """Exibe spoke dedicada para registro de nova despesa de suprimento."""
    suprimento: Any = get_object_or_404(SuprimentoDeFundos.objects.select_related("suprido"), id=pk)
    if not _pode_acessar_suprimento(request.user, suprimento):
        raise PermissionDenied
    if _suprimento_encerrado(suprimento):
        return render(
            request,
            "suprimentos/add_despesa_suprimento.html",
            {
                "suprimento": suprimento,
                "pode_editar": False,
                "form": DespesaSuprimentoForm(),
            },
        )

    return render(
        request,
        "suprimentos/add_despesa_suprimento.html",
        {
            "suprimento": suprimento,
            "pode_editar": True,
            "form": DespesaSuprimentoForm(),
        },
    )


@require_GET
@permission_required("suprimentos.pode_gerir_prestacao_contas_suprimento", raise_exception=True)
def revisar_prestacoes_suprimento_view(request: HttpRequest) -> HttpResponse:
    """Painel do operador listando prestações de suprimento aguardando revisão."""
    return render_filtered_list(
        request,
        queryset=(
            PrestacaoContasSuprimento.objects.select_related("suprimento__suprido", "submetido_por")
            .filter(status=PrestacaoContasSuprimento.STATUS_ENVIADA)
        ),
        filter_class=PrestacaoSuprimentoReviewFilter,
        template_name="suprimentos/revisar_prestacoes_suprimento.html",
        items_key="prestacoes",
        filter_key="filter",
        extra_context={"STATUS_ENVIADA": PrestacaoContasSuprimento.STATUS_ENVIADA},
        sort_fields={
            "suprimento": "suprimento__id",
            "suprido": "suprimento__suprido__nome",
            "lotacao": "suprimento__lotacao",
            "valor_liquido": "suprimento__valor_liquido",
            "valor_gasto": "suprimento__valor_gasto",
            "saldo": "suprimento__saldo_remanescente",
            "submetido_em": "submetido_em",
            "submetido_por": "submetido_por__username",
        },
        default_ordem="submetido_em",
        default_direcao="asc",
        tie_breaker="id",
    )


@require_GET
@permission_required("suprimentos.pode_gerir_prestacao_contas_suprimento", raise_exception=True)
def revisar_prestacao_suprimento_view(request: HttpRequest, pk: int) -> HttpResponse:
    """Exibe detalhes de uma prestação de suprimento para revisão do operador."""
    prestacao: Any = get_object_or_404(
        PrestacaoContasSuprimento.objects.select_related(
            "suprimento__suprido",
            "suprimento__processo",
            "submetido_por",
        ),
        pk=pk,
    )
    suprimento = prestacao.suprimento
    despesas = suprimento.despesas.all().order_by("data", "id")

    context: dict[str, Any] = {
        "prestacao": prestacao,
        "suprimento": suprimento,
        "despesas": despesas,
        "pode_aprovar": prestacao.status == PrestacaoContasSuprimento.STATUS_ENVIADA,
        "STATUS_ENVIADA": PrestacaoContasSuprimento.STATUS_ENVIADA,
    }
    return render(request, "suprimentos/revisar_prestacao_suprimento.html", context)


__all__ = [
    "adicionar_despesa_view",
    "cancelar_suprimento_spoke_view",
    "gerenciar_suprimento_view",
    "painel_suprimentos_view",
    "revisar_prestacao_suprimento_view",
    "revisar_prestacoes_suprimento_view",
]
