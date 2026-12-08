"""Serviços canônicos para cancelamento de processos, verbas e suprimentos."""

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.pagamentos.domain_models import (
    STATUS_PROCESSO_PAGOS_E_POSTERIORES,
    CancelamentoProcessual,
    DevolucaoProcessual,
    StatusChoicesProcesso,
    StatusProcesso,
)
from commons.shared.text_tools import parse_brl_decimal


def _status_processo(processo) -> str:
    """Retorna o status textual do processo em maiúsculas, ou string vazia."""
    if not processo or not processo.status:
        return ""
    return (processo.status.opcao_status or "").upper()


def _processo_pago_ou_posterior(processo) -> bool:
    """Retorna True quando o processo está em estágio pago ou posterior."""
    return _status_processo(processo) in STATUS_PROCESSO_PAGOS_E_POSTERIORES


def _set_processo_cancelado(processo):
    """Altera o status do processo para CANCELADO_ANULADO."""
    status_cancelado, _ = StatusChoicesProcesso.objects.get_or_create(
        opcao_status__iexact=StatusProcesso.CANCELADO_ANULADO,
        defaults={"opcao_status": StatusProcesso.CANCELADO_ANULADO},
    )
    processo.status = status_cancelado
    processo.save(update_fields=["status"])


def _validar_justificativa(justificativa: str):
    """Lança ValidationError se a justificativa estiver vazia."""
    if not (justificativa or "").strip():
        raise ValidationError("A justificativa do cancelamento é obrigatória.")


def _validar_dados_devolucao(dados_devolucao: dict | None, entidade_paga: bool, entidade_label: str):
    """Quando entidade está paga, exige dados de devolução completos."""
    if not entidade_paga:
        return
    if not dados_devolucao:
        raise ValidationError(
            f"{entidade_label} com status pago requer devolução correspondente ao cancelamento."
        )
    if not dados_devolucao.get("valor_devolvido"):
        raise ValidationError("Informe o valor da devolução.")
    if not dados_devolucao.get("data_devolucao"):
        raise ValidationError("Informe a data da devolução.")
    if not dados_devolucao.get("comprovante"):
        raise ValidationError("O comprovante da devolução é obrigatório.")


def _criar_devolucao(processo, dados_devolucao: dict, motivo_padrao: str):
    """Cria o registro de DevolucaoProcessual dentro de uma transação atômica já aberta."""
    motivo = (dados_devolucao.get("motivo") or "").strip() or motivo_padrao
    DevolucaoProcessual.objects.create(
        processo=processo,
        valor_devolvido=dados_devolucao["valor_devolvido"],
        data_devolucao=dados_devolucao["data_devolucao"],
        motivo=motivo,
        comprovante=dados_devolucao["comprovante"],
    )


def registrar_cancelamento_processo(processo, justificativa: str, usuario, dados_devolucao: dict | None = None):
    """Cancela processo e registra devolução quando o processo já foi pago."""
    _validar_justificativa(justificativa)
    status_atual = _status_processo(processo)
    if status_atual == StatusProcesso.CANCELADO_ANULADO.upper():
        raise ValidationError("Este processo já está cancelado.")
    if status_atual == StatusProcesso.ARQUIVADO.upper():
        raise ValidationError("Processo arquivado não pode ser cancelado. Ajustes devem ser feitos por contingência.")
    processo_pago = _processo_pago_ou_posterior(processo)
    _validar_dados_devolucao(dados_devolucao, processo_pago, "Processo")

    with transaction.atomic():
        if processo_pago and dados_devolucao:
            _criar_devolucao(
                processo,
                dados_devolucao,
                motivo_padrao=f"Devolução referente ao cancelamento do Processo #{processo.pk}.",
            )
        _set_processo_cancelado(processo)
        _cancelar_verbas_do_processo(processo, justificativa)
        CancelamentoProcessual.objects.create(
            processo=processo,
            tipo=CancelamentoProcessual.TIPO_PROCESSO,
            justificativa=justificativa.strip(),
            registrado_por=usuario,
        )


_CAMPO_VERBA_CANCELAMENTO = {
    CancelamentoProcessual.TIPO_DIARIA: "diaria",
    CancelamentoProcessual.TIPO_REEMBOLSO: "reembolso",
    CancelamentoProcessual.TIPO_JETON: "jeton",
    CancelamentoProcessual.TIPO_AUXILIO: "auxilio",
}


def _modelos_verbas():
    from apps.verbas_indenizatorias.models import (
        AuxilioRepresentacao,
        Diaria,
        Jeton,
        ReembolsoCombustivel,
    )

    return {
        Diaria: CancelamentoProcessual.TIPO_DIARIA,
        ReembolsoCombustivel: CancelamentoProcessual.TIPO_REEMBOLSO,
        Jeton: CancelamentoProcessual.TIPO_JETON,
        AuxilioRepresentacao: CancelamentoProcessual.TIPO_AUXILIO,
    }


def _status_verba(verba) -> str:
    return ((getattr(getattr(verba, "status", None), "status_choice", "") or "").upper())


def _cancelar_verbas_do_processo(processo, justificativa: str):
    """Anula todas as verbas ainda ativas vinculadas ao processo cancelado."""
    from apps.verbas_indenizatorias.constants import STATUS_VERBA_CANCELADA, STATUS_VERBA_CANCELADA_VARIANTES

    for modelo in _modelos_verbas():
        for verba in modelo.objects.filter(processo=processo).select_related("status"):
            if _status_verba(verba) in STATUS_VERBA_CANCELADA_VARIANTES:
                continue
            verba._change_reason = f"Cancelamento do Processo #{processo.pk}: {justificativa.strip()}"
            verba.definir_status(STATUS_VERBA_CANCELADA, autorizada=False)


def _recalcular_valores_processo_verbas(processo):
    """Atualiza bruto/líquido do processo para a soma das verbas não canceladas."""
    from apps.verbas_indenizatorias.views.processo.helpers import _forcar_campos_canonicos_processo_verbas

    _forcar_campos_canonicos_processo_verbas(processo)


def cancelar_verba(verba, justificativa: str, usuario, dados_devolucao: dict | None = None):
    """Cancela só a verba; o processo continua ativo com os valores recalculados.

    Para cancelar o processo inteiro (e todas as suas verbas) use
    ``registrar_cancelamento_processo``.
    """
    from apps.verbas_indenizatorias.constants import STATUS_VERBA_CANCELADA, STATUS_VERBA_CANCELADA_VARIANTES

    _validar_justificativa(justificativa)
    tipos = _modelos_verbas()
    tipo_cancelamento = next((t for m, t in tipos.items() if isinstance(verba, m)), None)
    if tipo_cancelamento is None:
        raise ValidationError("Tipo de verba não suportado para cancelamento.")
    if _status_verba(verba) in STATUS_VERBA_CANCELADA_VARIANTES:
        raise ValidationError("Esta verba já está cancelada.")

    processo = getattr(verba, "processo", None)
    verba._change_reason = f"Cancelamento: {justificativa.strip()}"
    if not processo:
        # Ainda sem processo de pagamento: não há o que estornar, basta anular a verba.
        verba.definir_status(STATUS_VERBA_CANCELADA, autorizada=False)
        return

    status_processo = _status_processo(processo)
    if status_processo == StatusProcesso.ARQUIVADO.upper():
        raise ValidationError("O processo desta verba está arquivado. Ajustes devem ser feitos por contingência.")

    houve_pagamento = _status_verba(verba) == "PAGA" or _processo_pago_ou_posterior(processo)
    _validar_dados_devolucao(dados_devolucao, houve_pagamento, "Verba indenizatória")

    with transaction.atomic():
        if houve_pagamento and dados_devolucao:
            _criar_devolucao(
                processo,
                dados_devolucao,
                motivo_padrao=f"Devolução referente ao cancelamento da verba #{verba.pk}.",
            )
        verba.definir_status(STATUS_VERBA_CANCELADA, autorizada=False)

        if not houve_pagamento and status_processo != StatusProcesso.CANCELADO_ANULADO.upper():
            # Antes do pagamento o processo passa a valer só as verbas restantes.
            _recalcular_valores_processo_verbas(processo)

        CancelamentoProcessual.objects.create(
            processo=processo,
            tipo=tipo_cancelamento,
            justificativa=justificativa.strip(),
            registrado_por=usuario,
            **{_CAMPO_VERBA_CANCELAMENTO[tipo_cancelamento]: verba},
        )


def cancelar_suprimento(suprimento, justificativa: str, usuario, dados_devolucao: dict | None = None):
    """Cancela suprimento de fundos e registra devolução se já estava encerrado."""
    from apps.suprimentos.models import StatusChoicesSuprimentoDeFundos

    _validar_justificativa(justificativa)
    processo = getattr(suprimento, "processo", None)
    if not processo:
        raise ValidationError("O suprimento precisa estar vinculado a um processo para ser cancelado.")

    status_suprimento = ((getattr(getattr(suprimento, "status", None), "status_choice", "") or "").upper())
    suprimento_pago = status_suprimento == "ENCERRADO"
    _validar_dados_devolucao(dados_devolucao, suprimento_pago, "Suprimento de fundos")

    status_cancelado, _ = StatusChoicesSuprimentoDeFundos.objects.get_or_create(
        status_choice__iexact=StatusProcesso.CANCELADO_ANULADO,
        defaults={"status_choice": StatusProcesso.CANCELADO_ANULADO},
    )

    with transaction.atomic():
        if suprimento_pago and dados_devolucao:
            _criar_devolucao(
                processo,
                dados_devolucao,
                motivo_padrao=f"Devolução referente ao cancelamento do Suprimento #{suprimento.pk}.",
            )
        _set_processo_cancelado(processo)
        suprimento.status = status_cancelado
        suprimento.save(update_fields=["status"])
        CancelamentoProcessual.objects.create(
            processo=processo,
            tipo=CancelamentoProcessual.TIPO_SUPRIMENTO,
            justificativa=justificativa.strip(),
            registrado_por=usuario,
            suprimento=suprimento,
        )


def extrair_dados_devolucao_do_post(request) -> dict | None:
    """Extrai campos de devolução do POST/FILES do request.

    Retorna um dict com os dados se `valor_devolvido` foi preenchido, ou None.
    Usado pelas actions de cancelamento que precisam criar devolução atomicamente.
    """
    valor_raw = (request.POST.get("valor_devolvido") or "").strip()
    if not valor_raw:
        return None
    return {
        "valor_devolvido": parse_brl_decimal(valor_raw),
        "data_devolucao": (request.POST.get("data_devolucao") or "").strip() or None,
        "motivo": (request.POST.get("motivo_devolucao") or "").strip(),
        "comprovante": request.FILES.get("comprovante_devolucao"),
    }
