"""Funções auxiliares privadas para o módulo de pré-pagamento."""

from datetime import datetime
from urllib.parse import urlsplit

from django.contrib import messages
from django.db import transaction
from django.db.models import F
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme

from apps.pagamentos.domain_models import DocumentoProcesso
from apps.pagamentos.validators import (
    STATUS_BLOQUEADOS_TOTAL,
    STATUS_SOMENTE_DOCUMENTOS,
)
from commons.shared.document_services import obter_ou_criar_tipo_documento


def _salvar_processo_completo(processo_form, mutator_func=None, **formsets):
    """Salva a capa do processo e quaisquer formsets em transação atômica.

    Aplica `mutator_func` antes do primeiro `.save()`, permitindo que regras de
    negócio (ex.: definir status) sejam injetadas sem poluir a view.
    Aceita formsets como kwargs nomeados — agnóstico ao número e tipo deles.

    Retorna a instância de `Processo` persistida.
    """
    with transaction.atomic():
        processo = processo_form.save(commit=False)

        if mutator_func:
            mutator_func(processo)

        processo.save()

        for formset in formsets.values():
            if formset:
                formset.instance = processo
                formset.save()

        return processo


def _registrar_empenho_e_anexar_siscac(processo, n_empenho, data_empenho_str, siscac_file, ano_exercicio=None):
    """Grava nota de empenho e data no processo e, opcionalmente, anexa o SISCAC.

    Quando `siscac_file` é fornecido, insere o arquivo como tipo
    "DOCUMENTOS ORÇAMENTÁRIOS" na posição 1, incrementando as ordens dos demais
    via expressão `F()` (1 query no banco). Encerra sempre com `.save()` nos
    campos `n_nota_empenho` e `data_empenho`.
    """
    data_empenho = datetime.strptime(data_empenho_str, "%Y-%m-%d").date()

    # O arquivo SISCAC entra primeiro para servir de lastro ao registro do empenho.
    if siscac_file:
        tipo_doc = obter_ou_criar_tipo_documento(
            "DOCUMENTOS ORÇAMENTÁRIOS",
            tipo_pagamento=processo.tipo_pagamento if processo.tipo_pagamento_id else None,
        )
        processo.documentos.all().update(ordem=F("ordem") + 1)
        DocumentoProcesso.objects.create(
            processo=processo, arquivo=siscac_file, tipo=tipo_doc, ordem=1
        )

    processo.registrar_documento_orcamentario(
        numero_nota_empenho=n_empenho,
        data_empenho=data_empenho,
        ano_exercicio=ano_exercicio or data_empenho.year,
    )
    processo.save()


def _validar_regras_edicao_processo(request, processo, status_inicial):
    """Aplica as regras de guarda da edição e retorna `(redirect | None, somente_documentos)`.

    Possíveis saídas:
    - Status bloqueado → redireciona para home com mensagem de erro.
    - Tipo de pagamento "VERBAS INDENIZATÓRIAS" → redireciona para o editor específico.
    - Status em `STATUS_SOMENTE_DOCUMENTOS` → `somente_documentos=True`, sem redirect.
    - Demais casos → `(None, False)`, edição completa liberada.
    """
    if status_inicial in STATUS_BLOQUEADOS_TOTAL:
        messages.error(
            request,
            f'O processo #{processo.id} está em status "{processo.status}" e não pode ser editado. '
            "Alterações nesses processos devem ser tratadas pela interface de contingência.",
        )
        return redirect("pagamentos:home_detail"), False

    if (
        getattr(processo, "tipo_pagamento_id", None)
        and processo.tipo_pagamento
        and (processo.tipo_pagamento.tipo_pagamento or "").upper() == "VERBAS INDENIZATÓRIAS"
    ):
        return redirect("verbas_indenizatorias:editar_processo_verbas_detail", pk=processo.id), False

    return None, status_inicial in STATUS_SOMENTE_DOCUMENTOS
def _next_url_seguro(request, next_url):
    """Devolve `next_url` só se for um caminho deste site; senão string vazia.

    Bloqueia `javascript:`, outros domínios e nomes de rota soltos, pois o valor
    também é usado no href do botão "Cancelar".
    """
    next_url = (next_url or "").strip()
    if not next_url or not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return ""
    # Evita tratar nome de rota (ex.: "processo_edit_detail") como destino válido.
    if not urlsplit(next_url).path.startswith("/"):
        return ""
    return next_url


def _redirect_seguro_ou_fallback(request, next_url, fallback_name, pk):
    """Redireciona para `next` quando seguro; caso contrário usa rota fallback."""
    next_url = _next_url_seguro(request, next_url)
    if next_url:
        return redirect(next_url)
    return redirect(fallback_name, pk=pk)
