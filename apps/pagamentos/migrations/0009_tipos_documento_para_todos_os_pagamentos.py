from django.db import migrations

DOCUMENTOS_CANONICOS = [
    "BOLETO BANCÁRIO",
    "NOTA FISCAL (NF)",
    "DOCUMENTOS ORÇAMENTÁRIOS",
    "FATURA",
    "RELATÓRIO",
    "ORDEM DE COMPRA (OC)",
]


def criar_tipos_documento(apps, schema_editor):
    """Os tipos documentais padrão existiam só em CONTAS FIXAS; processos de outros tipos ficavam sem opções."""
    TiposPagamento = apps.get_model("pagamentos", "TiposPagamento")
    TiposDocumento = apps.get_model("pagamentos", "TiposDocumento")

    for tipo_pagamento in TiposPagamento.objects.all():
        for nome in DOCUMENTOS_CANONICOS:
            if not TiposDocumento.objects.filter(tipo_pagamento=tipo_pagamento, tipo_documento__iexact=nome).exists():
                TiposDocumento.objects.create(tipo_pagamento=tipo_pagamento, tipo_documento=nome, ativo=True)


class Migration(migrations.Migration):
    dependencies = [("pagamentos", "0008_unifica_status_aguardando_liquidacao")]

    operations = [migrations.RunPython(criar_tipos_documento, migrations.RunPython.noop)]
