"""Views e lógica de negócio dedicadas à sincronização SISCAC de pagamentos."""

import logging
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.db.models import Q
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from apps.pagamentos.domain_models import STATUS_PROCESSO_PAGOS_E_POSTERIORES, Processo
from apps.pagamentos.utils import parse_siscac_report
from commons.shared.text_tools import decimals_equal_money, names_bidirectional_match

logger = logging.getLogger(__name__)


def sync_siscac_payments(extracted_payments):
    """Concilia pagamentos extraídos do relatório PDF com processos internos e classifica sucessos/divergências."""
    resultados = {"sucessos": [], "divergencias": [], "nao_encontrados": [], "retroativos_corrigidos": 0}
    matched_processo_ids = []

    for payment in extracted_payments:
        if payment["comprovante"] is None:
            continue

        candidates = Processo.objects.filter(
            comprovantes_pagamento__numero_comprovante=payment["comprovante"],
            documentos_orcamentarios__numero_nota_empenho=payment["nota_empenho"],
        ).select_related("credor").distinct()

        for processo in candidates:
            if processo.credor is None or not processo.credor.nome:
                continue

            credor_match = names_bidirectional_match(processo.credor.nome, payment["credor"])
            valor_decimal = payment["valor_total"].quantize(Decimal("0.01"))
            valor_match = decimals_equal_money(valor_decimal, processo.valor_liquido)

            if credor_match and valor_match:
                if processo.n_pagamento_siscac != payment["siscac_pg"]:
                    if processo.n_pagamento_siscac:
                        resultados["retroativos_corrigidos"] += 1
                    processo.n_pagamento_siscac = payment["siscac_pg"]
                    processo.save(update_fields=["n_pagamento_siscac"])
                resultados["sucessos"].append(
                    {
                        "id": processo.id,
                        "siscac_pg": payment["siscac_pg"],
                        "credor": processo.credor.nome,
                        "valor": processo.valor_liquido,
                    }
                )
                matched_processo_ids.append(processo.id)
            else:
                resultados["divergencias"].append(
                    {
                        "processo_id": processo.id,
                        "siscac_pg": payment["siscac_pg"],
                        "credor_siscac": payment["credor"],
                        "valor_siscac": valor_decimal,
                        "credor_sistema": processo.credor.nome,
                        "valor_sistema": processo.valor_liquido,
                        "credor_diverge": not credor_match,
                        "valor_diverge": not valor_match,
                    }
                )
                matched_processo_ids.append(processo.id)

    orphans = (
        Processo.objects.filter(status__opcao_status__in=STATUS_PROCESSO_PAGOS_E_POSTERIORES)
        .filter(Q(n_pagamento_siscac__isnull=True) | Q(n_pagamento_siscac__exact=""))
        .exclude(id__in=matched_processo_ids)
        .select_related("credor")
    )

    for orphan in orphans:
        resultados["nao_encontrados"].append(
            {
                "id": orphan.id,
                "credor": orphan.credor.nome if orphan.credor else "—",
                "data_pagamento": orphan.data_pagamento,
                "valor_liquido": orphan.valor_liquido,
            }
        )

    return resultados


@require_GET
@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def sincronizar_siscac(request):
    """Renderiza o painel de sincronização SISCAC."""
    return render(request, "pagamentos/sincronizar_siscac.html", {})


@require_POST
@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def sincronizar_siscac_resolver_divergencias_action(request):
    """Processa confirmação de divergências e força sincronização de pares processo|SISCAC selecionados pelo usuário."""
    force_sync_ids = list(dict.fromkeys(request.POST.getlist("force_sync_ids")))
    count = 0
    errors = 0

    for item in force_sync_ids:
        try:
            processo_id, siscac_pg = item.split("|", 1)
            processo = Processo.objects.get(id=int(processo_id))
            processo.n_pagamento_siscac = siscac_pg
            processo.save(update_fields=["n_pagamento_siscac"])
            logger.info(
                "mutation=force_sync_siscac_divergencia processo_id=%s siscac_pg=%s user_id=%s",
                processo_id, siscac_pg, request.user.pk
            )
            count += 1
        except (TypeError, ValueError, Processo.DoesNotExist):
            errors += 1
            logger.warning(
                "erro=force_sync_failed item=%s user_id=%s",
                item, request.user.pk
            )

    if count:
        messages.success(request, f"{count} divergência(s) confirmada(s) e {count} processo(s) sincronizado(s) com sucesso.")
    if errors:
        messages.error(request, f"{errors} divergência(s) não puderam ser sincronizadas. Verifique os dados e tente novamente.")
    return redirect("pagamentos:sincronizar_siscac")


@require_POST
@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def sincronizar_siscac_auto_action(request):
    """Processa upload do relatório PDF SISCAC e executa conciliação automática com os processos internos."""
    pdf_file = request.FILES.get("siscac_pdf")
    if not pdf_file or not pdf_file.name.lower().endswith(".pdf"):
        messages.error(request, "Nenhum arquivo ou PDF inválido enviado.")
        return redirect("pagamentos:sincronizar_siscac")

    try:
        extracted = parse_siscac_report(pdf_file)
        results = sync_siscac_payments(extracted)
        return render(request, "pagamentos/sincronizar_siscac.html", {"resultados": results})
    except (OSError, TypeError, ValueError):
        logger.exception("Falha ao processar relatório SISCAC no modo automático")
        messages.error(request, "Erro ao processar o relatório SISCAC. Verifique o arquivo e tente novamente.")
        return redirect("pagamentos:sincronizar_siscac")

