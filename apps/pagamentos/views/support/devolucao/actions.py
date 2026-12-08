"""Acoes de devolucao (POST views)."""

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.pagamentos.domain_models import Devolucao, Processo
from apps.pagamentos.forms import DevolucaoForm
from apps.pagamentos.services.cancelamentos import _processo_pago_ou_posterior


@require_POST
@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def registrar_devolucao_action(request: HttpRequest, processo_id: int) -> HttpResponse:
    """Persiste devolucao vinculada ao processo a partir do POST do formulario."""
    processo = get_object_or_404(Processo, id=processo_id)
    if not _processo_pago_ou_posterior(processo):
        messages.error(request, "Só é possível registrar devolução em processo que já foi pago.")
        return redirect("pagamentos:process_detail", processo.id)

    # O processo vai na instância antes da validação para o limite de valor ser conferido.
    form = DevolucaoForm(request.POST, request.FILES, instance=Devolucao(processo=processo))

    if form.is_valid():
        form.save()
        messages.success(request, "Devolução registrada com sucesso.")
        return redirect("pagamentos:process_detail", processo.id)

    # Re-renderiza com os erros de cada campo em vez de perder o que foi digitado.
    messages.error(request, "Não foi possível registrar a devolução. Verifique os dados informados.")
    return render(request, "pagamentos/add_devolucao.html", {"form": form, "processo": processo})


__all__ = [
    "registrar_devolucao_action",
]
