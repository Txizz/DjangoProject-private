"""Acoes POST da etapa de arquivamento."""

import logging

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from apps.pagamentos.domain_models import Processo, ProcessoStatus
from apps.pagamentos.services.arquivamento import executar_arquivamento_definitivo
from apps.pagamentos.validators import verificar_turnpike
from apps.pagamentos.views.helpers import (
    ArquivamentoDefinitivoError,
    ArquivamentoSemDocumentosError,
)

logger = logging.getLogger(__name__)


@require_POST
@permission_required("pagamentos.pode_arquivar", raise_exception=True)
def arquivar_processo_action(request: HttpRequest, pk: int) -> HttpResponse:
    """Executa o arquivamento definitivo de um processo elegivel."""
    try:
        with transaction.atomic():
            processo = get_object_or_404(
                Processo.objects.select_for_update().select_related("status"),
                id=pk,
            )

            status_atual = processo.status.opcao_status if processo.status else ""
            if status_atual.upper() != ProcessoStatus.APROVADO_PENDENTE_ARQUIVAMENTO:
                messages.error(request, f"Processo #{processo.id} não está no status correto para arquivamento.")
                return redirect("pagamentos:arquivamento_list")

            erros = verificar_turnpike(processo, status_atual, ProcessoStatus.ARQUIVADO)
            if erros:
                for erro in erros:
                    messages.error(request, f"Processo #{processo.id}: {erro}")
                return redirect("pagamentos:arquivamento_list")

            executar_arquivamento_definitivo(processo, request.user)
    except ValidationError as exc:
        for erro in exc.messages:
            messages.error(request, f"Processo #{pk}: {erro}")
        return redirect("pagamentos:arquivamento_list")
    except ArquivamentoSemDocumentosError:
        messages.error(request, f"Processo #{processo.id} não possui documentos para arquivar.")
        return redirect("pagamentos:arquivamento_list")
    except ArquivamentoDefinitivoError as exc:
        logger.exception("Falha de arquivamento definitivo do processo %s", processo.id)
        messages.error(
            request,
            f"Falha ao arquivar o processo #{processo.id}. Detalhe técnico: {exc}",
        )
        return redirect("pagamentos:arquivamento_list")

    messages.success(request, f"Processo #{processo.id} arquivado definitivamente com sucesso!")
    return redirect("pagamentos:arquivamento_list")


__all__ = ["arquivar_processo_action"]
