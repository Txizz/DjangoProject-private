import pytest
from django.contrib.auth import get_user_model

from apps.pagamentos.domain_models import Pendencia, ProcessoStatus, TiposPendencia


@pytest.mark.django_db
def test_pendencia_criada_pela_tela_de_edicao(client, processo_factory):
    processo = processo_factory(status=ProcessoStatus.A_EMPENHAR)
    tipo = TiposPendencia.objects.create(tipo_pendencia="DOCUMENTAÇÃO")
    client.force_login(get_user_model().objects.create_superuser("adm_pend", "a@t.com", "x"))

    pagina = client.get(f"/processo/{processo.id}/editar/pendencias/")
    assert 'name="pendencia-0-tipo"' in pagina.content.decode()

    dados = {
        "pendencia-TOTAL_FORMS": "1",
        "pendencia-INITIAL_FORMS": "0",
        "pendencia-0-tipo": str(tipo.id),
        "pendencia-0-descricao": "Falta nota fiscal",
    }
    client.post(f"/processo/{processo.id}/editar/pendencias/action/", dados)
    assert Pendencia.objects.filter(processo=processo, descricao="Falta nota fiscal").exists()

    dados["pendencia-0-tipo"] = ""
    dados["pendencia-0-descricao"] = "Sem tipo"
    resposta = client.post(f"/processo/{processo.id}/editar/pendencias/action/", dados)
    assert resposta.status_code == 200
    assert "Sem tipo" in resposta.content.decode()


@pytest.mark.django_db
def test_novo_processo_com_erro_mantem_dados_digitados(client):
    client.force_login(get_user_model().objects.create_superuser("adm_novo", "n@t.com", "x"))

    resposta = client.post(
        "/adicionar/action/",
        {"processo-valor_bruto": "1500.00", "processo-valor_liquido": "1800.00", "processo-observacao": "Texto mantido"},
    )

    assert resposta.status_code == 200
    assert "Texto mantido" in resposta.content.decode()
