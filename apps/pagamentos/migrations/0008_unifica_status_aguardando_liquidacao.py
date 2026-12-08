from django.db import migrations

LEGADO = "AGUARDANDO LIQUIDAÇÃO / ATESTE"
CANONICO = "AGUARDANDO LIQUIDAÇÃO"


def unificar(apps, schema_editor):
    """O gerador de dados de teste criava um status fora do fluxo; os processos passam ao status canônico."""
    Status = apps.get_model("pagamentos", "StatusOpcoesProcesso")
    Processo = apps.get_model("pagamentos", "Processo")
    HistoricalProcesso = apps.get_model("pagamentos", "HistoricalProcesso")

    legado = Status.objects.filter(opcao_status__iexact=LEGADO).first()
    if legado is None:
        return
    canonico = Status.objects.filter(opcao_status__iexact=CANONICO).first()
    if canonico is None:
        legado.opcao_status = CANONICO
        legado.save(update_fields=["opcao_status"])
        return
    Processo.objects.filter(status_id=legado.pk).update(status_id=canonico.pk)
    HistoricalProcesso.objects.filter(status_id=legado.pk).update(status_id=canonico.pk)
    legado.delete()


class Migration(migrations.Migration):
    dependencies = [("pagamentos", "0007_alter_processo_options")]

    operations = [migrations.RunPython(unificar, migrations.RunPython.noop)]
