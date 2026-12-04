"""Views centrais de suporte: página inicial e detalhe de processo."""

from django.contrib.auth.decorators import permission_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render

from apps.pagamentos.domain_models import STATUS_PROCESSO_PAGOS_E_POSTERIORES, Processo
from apps.pagamentos.filters import ProcessoFilter
from apps.pagamentos.validators import STATUS_BLOQUEADOS_TOTAL, STATUS_SOMENTE_DOCUMENTOS
from apps.pagamentos.views.pre_payment.cadastro.actions import _status_bloqueia_gestao_fiscal
from apps.retencoes.models import DocumentoFiscal, RetencaoImposto


def home_page(request):
    """Painel principal com listagem filtrada de processos."""
    if not request.user.has_perm("pagamentos.pode_visualizar_processos_pagamento"):
        # Fiscal do contrato só atesta notas: a página inicial dele é o painel de atestes.
        if request.user.has_perm("pagamentos.pode_atestar_liquidacao") or request.user.groups.filter(
            name="FISCAL DE CONTRATO"
        ).exists():
            return redirect("pagamentos:liquidacoes_list")
        raise PermissionDenied
    meu_filtro = ProcessoFilter(request.GET, queryset=Processo.objects.select_related(
        "status", "credor"
    ).order_by("-id"))
    return render(request, "pagamentos/home.html", {
        "meu_filtro": meu_filtro,
        "lista_processos": meu_filtro.qs,
    })


def _permissoes_edicao(user, processo):
    """Define quais áreas de edição o usuário pode abrir a partir do hub do processo."""
    status = (processo.status.opcao_status if processo.status_id else "").upper()
    pode_editar = user.has_perm("pagamentos.pode_editar_processos_pagamento") and status not in STATUS_BLOQUEADOS_TOTAL
    somente_documentos = status in STATUS_SOMENTE_DOCUMENTOS
    return pode_editar, somente_documentos


@permission_required("pagamentos.pode_visualizar_processos_pagamento", raise_exception=True)
def process_detail_view(request, pk):
    """Hub único do processo: dados, atalhos de edição e listas de documentos, pendências, NFs e retenções."""
    processo = get_object_or_404(Processo.objects.select_related("credor", "status", "tipo_pagamento"), id=pk)
    tipo_pagamento = (processo.tipo_pagamento.tipo_pagamento if processo.tipo_pagamento_id else "") or ""
    if tipo_pagamento.upper() == "VERBAS INDENIZATÓRIAS" and request.user.has_perm(
        "pagamentos.pode_editar_processos_pagamento"
    ):
        return redirect("verbas_indenizatorias:editar_processo_verbas_detail", pk=processo.id)

    documentos_qs = processo.documentos.select_related("tipo").all().order_by("ordem", "id")
    pendencias_qs = processo.pendencias.select_related("tipo", "status").all().order_by("id")
    notas_qs = (
        DocumentoFiscal.objects.select_related("nome_emitente")
        .filter(processo=processo)
        .annotate(total_retido=Sum("retencoes__valor"))
        .order_by("-data_emissao", "-id")
    )
    retencoes_qs = RetencaoImposto.objects.select_related(
        "nota_fiscal",
        "codigo",
        "status",
        "beneficiario",
    ).filter(nota_fiscal__processo=processo).order_by("-competencia", "-id")

    pode_editar, somente_documentos = _permissoes_edicao(request.user, processo)
    pendencias_abertas = processo.pendencias.filter(status__opcao_status__iexact="A RESOLVER").count()

    return render(request, "pagamentos/process_detail.html", {
        "processo": processo,
        "status_pagos": STATUS_PROCESSO_PAGOS_E_POSTERIORES,
        "pode_editar": pode_editar,
        "somente_documentos": somente_documentos,
        "pode_gerenciar_fiscal": pode_editar and not somente_documentos and not _status_bloqueia_gestao_fiscal(processo),
        "total_documentos": documentos_qs.count(),
        "total_notas": notas_qs.count(),
        "notas_nao_atestadas": notas_qs.filter(atestada=False).count(),
        "total_pendencias": pendencias_qs.count(),
        "pendencias_abertas": pendencias_abertas,
        "total_retido": retencoes_qs.aggregate(total=Sum("valor"))["total"] or 0,
        "documentos_page": Paginator(documentos_qs, 10).get_page(request.GET.get("docs_page")),
        "pendencias_page": Paginator(pendencias_qs, 10).get_page(request.GET.get("pend_page")),
        "liquidacoes_page": Paginator(notas_qs, 10).get_page(request.GET.get("liq_page")),
        "retencoes_page": Paginator(retencoes_qs, 10).get_page(request.GET.get("ret_page")),
    })


__all__ = ["home_page", "process_detail_view"]
