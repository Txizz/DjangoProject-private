from django.db import migrations


def migrar_vinculos(apps, schema_editor):
    """Notas vinculadas a BoletoBancario passam a apontar para DocumentoProcesso (mesma pk)."""
    ContentType = apps.get_model("contenttypes", "ContentType")
    DocumentoFiscal = apps.get_model("retencoes", "DocumentoFiscal")
    ct_boleto = ContentType.objects.filter(app_label="pagamentos", model="boletobancario").first()
    if ct_boleto is None:
        return
    ct_documento, _ = ContentType.objects.get_or_create(app_label="pagamentos", model="documentoprocesso")
    DocumentoFiscal.objects.filter(content_type=ct_boleto).update(content_type=ct_documento)


class Migration(migrations.Migration):
    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("pagamentos", "0007_alter_processo_options"),
        ("retencoes", "0004_permissao_acesso_backoffice"),
    ]

    operations = [migrations.RunPython(migrar_vinculos, migrations.RunPython.noop)]
