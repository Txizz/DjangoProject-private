"""Configuração de admin fiscal: notas fiscais, retenções de impostos e comprovantes."""

from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from .models import (
    CodigosImposto,
    DadosContribuinte,
    DocumentoFiscal,
    DocumentoPagamentoImposto,
    RetencaoImposto,
    StatusChoicesRetencoes,
)


@admin.register(CodigosImposto)
class CodigosImpostoAdmin(admin.ModelAdmin):
    """Admin de códigos de imposto com busca por código e filtro por ativo."""
    list_display = ('codigo', 'is_active')
    search_fields = ('codigo',)
    list_filter = ('is_active',)


admin.site.register(DocumentoFiscal, SimpleHistoryAdmin)
admin.site.register(DocumentoPagamentoImposto, SimpleHistoryAdmin)
admin.site.register(RetencaoImposto, SimpleHistoryAdmin)
admin.site.register(StatusChoicesRetencoes)


@admin.register(DadosContribuinte)
class DadosContribuinteAdmin(SimpleHistoryAdmin):
    """CNPJ e razão social do órgão, usados no EFD-Reinf e nas contas bancárias próprias."""
    list_display = ('razao_social', 'cnpj', 'tipo_inscricao')
