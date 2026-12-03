from django.db import migrations

TIPOS_VERBA = ["Diária", "Reembolso de Combustível", "Jeton", "Auxílio Representação"]


def criar_tipos_verba(apps, schema_editor):
    """Sem tipos cadastrados a tabela de valores unitários não podia ser preenchida e as diárias ficavam sem valor."""
    TiposDeVerbasIndenizatorias = apps.get_model("verbas_indenizatorias", "TiposDeVerbasIndenizatorias")
    existentes = {t.lower() for t in TiposDeVerbasIndenizatorias.objects.values_list("tipo_de_verba_indenizatoria", flat=True)}
    for nome in TIPOS_VERBA:
        if nome.lower() not in existentes:
            TiposDeVerbasIndenizatorias.objects.create(tipo_de_verba_indenizatoria=nome, is_active=True)


class Migration(migrations.Migration):
    dependencies = [("verbas_indenizatorias", "0004_jeton_reuniao_maior")]

    operations = [migrations.RunPython(criar_tipos_verba, migrations.RunPython.noop)]
