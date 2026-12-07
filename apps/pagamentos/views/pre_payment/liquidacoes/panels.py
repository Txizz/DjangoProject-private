"""Painel GET de liquidações (ateste de notas fiscais)."""

from django.db.models import Q

from apps.pagamentos.domain_models import ProcessoStatus
from apps.pagamentos.views.shared import render_filtered_list
from apps.retencoes.filters import DocumentoFiscalFilter
from apps.retencoes.models import DocumentoFiscal


def painel_liquidacoes_view(request):
    """Notas fiscais para ateste: o fiscal vê as suas; contas a pagar vê todas."""
    queryset_base = DocumentoFiscal.objects.select_related(
        "processo", "processo__credor", "processo__status", "nome_emitente", "liquidacao__fiscal_contrato"
    ).all().order_by("-id")

    mostrar_todas = request.GET.get("todas") == "1"
    if not mostrar_todas:
        # Só notas de processos que ainda estão na fase de liquidação (ou em contingência).
        queryset_base = queryset_base.filter(
            Q(processo__status__opcao_status__in=[ProcessoStatus.A_EMPENHAR, ProcessoStatus.AGUARDANDO_LIQUIDACAO])
            | Q(processo__em_contingencia=True)
        )

    is_backoffice = request.user.has_perm("pagamentos.operador_contas_a_pagar")
    if not is_backoffice:
        queryset_base = queryset_base.filter(liquidacao__fiscal_contrato=request.user)

    return render_filtered_list(
        request,
        queryset=queryset_base,
        filter_class=DocumentoFiscalFilter,
        template_name="pagamentos/painel_liquidacoes.html",
        items_key="notas",
        sort_fields={
            "numero_nota_fiscal": "numero_nota_fiscal",
            "processo": "processo__id",
            "credor": "processo__credor__nome",
            "valor_bruto": "valor_bruto",
            "data_emissao": "data_emissao",
        },
        default_ordem="id",
        default_direcao="desc",
        tie_breaker="-id",
        extra_context={
            "pode_interagir": True,
            "mostrar_todas": mostrar_todas,
        },
    )


__all__ = ["painel_liquidacoes_view"]
