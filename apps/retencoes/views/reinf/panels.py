"""Views de painel para EFD-Reinf."""
from decimal import Decimal

from django.contrib.auth.decorators import permission_required
from django.shortcuts import render
from django.utils import timezone

from apps.retencoes.models import RetencaoImposto
from apps.retencoes.services import get_serie_2000_data, get_serie_4000_data

from .shared import parse_competencia

# Códigos de receita DARF: IRRF (ex.: 1708 serviços PJ, 0588 trabalho sem vínculo) e CSRF (PIS/COFINS/CSLL).
CODIGOS_IRRF = frozenset({"0561", "0588", "1708", "3208", "3280", "5706", "8045", "8047"})
CODIGOS_CSRF = frozenset({"5952", "5960", "5979", "5987"})


def _classificar_tributo(codigo_imposto):
    """Classifica o código de receita da retenção em IRRF, CSRF ou outro tributo."""
    codigo = ((codigo_imposto.codigo if codigo_imposto else "") or "").strip().upper()
    if codigo in CODIGOS_IRRF or codigo.startswith("IR"):
        return "IRRF"
    if codigo in CODIGOS_CSRF or codigo.startswith("CSRF"):
        return "CSRF"
    return "OUTRO"


@permission_required("retencoes.acesso_backoffice", raise_exception=True)
def painel_reinf_view(request):
    """Renderiza command center da EFD-Reinf por competência."""
    now = timezone.localtime()
    mes, ano, _ = parse_competencia(request, allow_all=False)

    competencia_atual = f"{mes:02d}/{ano}"
    competencia_date = timezone.datetime(year=ano, month=mes, day=1).date()

    retencoes_competencia = RetencaoImposto.objects.filter(competencia=competencia_date).select_related("codigo")
    base_total = sum((ret.rendimento_tributavel or Decimal(0)) for ret in retencoes_competencia)
    irrf_total = sum(
        (ret.valor or Decimal(0)) for ret in retencoes_competencia if _classificar_tributo(ret.codigo) == "IRRF"
    )
    csrf_total = sum(
        (ret.valor or Decimal(0)) for ret in retencoes_competencia if _classificar_tributo(ret.codigo) == "CSRF"
    )

    serie_2000 = get_serie_2000_data(mes, ano)
    serie_4000 = get_serie_4000_data(mes, ano)
    eventos_prontos = []

    for grupo in serie_2000:
        eventos_prontos.append({
            "tipo_evento": "R-2010",
            "credor_nome": getattr(grupo.get("credor"), "nome", "Credor não informado"),
            "data_geracao": now,
            "numero_recibo": None,
        })
    for grupo in serie_4000:
        eventos_prontos.append({
            "tipo_evento": grupo.get("evento", "R-4020"),
            "credor_nome": getattr(grupo.get("beneficiario"), "nome", "Beneficiário não informado"),
            "data_geracao": now,
            "numero_recibo": None,
        })

    context = {
        "competencia_atual": competencia_atual,
        "competencia_iso": f"{ano:04d}-{mes:02d}",
        "resumo_valores": {
            "base_total": base_total,
            "irrf_total": irrf_total,
            "csrf_total": csrf_total,
        },
        "eventos_prontos": eventos_prontos,
    }
    return render(request, "fiscal/painel_reinf.html", context)
