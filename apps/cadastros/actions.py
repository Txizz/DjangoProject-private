"""Actions (POST-only) do domínio de credores."""

import logging

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.cadastros.forms import CredorEditForm, CredorForm
from apps.cadastros.models import Credor
from apps.pagamentos.domain_models import Processo

logger = logging.getLogger(__name__)


@require_POST
@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def add_credor_action(request):
    """Cria credor a partir de payload completo de cadastro."""
    form = CredorForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Erro ao cadastrar. Verifique os campos destacados.")
        return render(request, "cadastros/add_credor.html", {"form": form})

    credor = form.save()
    logger.info("mutation=add_credor credor_id=%s user_id=%s", credor.pk, request.user.pk)
    messages.success(request, "Credor cadastrado com sucesso!")
    return redirect("cadastros:credor_detail", pk=credor.pk)


@require_POST
@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def edit_credor_action(request, pk):
    """Atualiza campos operacionais do credor mantendo CPF/CNPJ imutável."""
    credor = get_object_or_404(Credor, pk=pk)
    form = CredorEditForm(request.POST, instance=credor)

    if not form.is_valid():
        messages.error(request, "Erro ao atualizar. Verifique os campos destacados.")
        credor.refresh_from_db()
        context = {
            "credor": credor,
            "form_edit": form,
            "historico_processos": Processo.objects.filter(credor=credor).select_related("status").order_by("-id")[:10],
        }
        return render(request, "cadastros/edit_credor.html", context)

    form.save()
    logger.info("mutation=edit_credor credor_id=%s user_id=%s", credor.pk, request.user.pk)
    messages.success(request, "Dados cadastrais atualizados com sucesso.")
    return redirect("cadastros:credor_detail", pk=credor.pk)


@require_POST
@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def toggle_status_credor_action(request, pk):
    """Alterna status ativo/bloqueado do credor por ação isolada."""
    credor = get_object_or_404(Credor, pk=pk)
    credor.ativo = not credor.ativo
    credor.save(update_fields=["ativo"])
    logger.info("mutation=toggle_status_credor credor_id=%s user_id=%s ativo=%s", credor.pk, request.user.pk, credor.ativo)

    if credor.ativo:
        messages.success(request, "Credor restaurado para status regular.")
    else:
        messages.warning(request, "Credor bloqueado para novos pagamentos.")

    return redirect("cadastros:credor_detail", pk=credor.pk)
