"""Regras de valor, devolução e contingência de diárias."""

from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.cadastros.models import CargosFuncoes
from apps.verbas_indenizatorias.models import (
    DevolucaoDiaria,
    Tabela_Valores_Unitarios_Verbas_Indenizatorias,
    TiposDeVerbasIndenizatorias,
)
from apps.verbas_indenizatorias.services.contingencia import (
    aprovar_contingencia_diaria,
    criar_contingencia_diaria,
)


def _devolucao(diaria, valor, usuario):
    return DevolucaoDiaria(
        diaria=diaria,
        valor_devolvido=Decimal(valor),
        data_devolucao=date(2026, 12, 1),
        motivo="Retorno antecipado",
        registrado_por=usuario,
    )


@pytest.mark.django_db
def test_valor_total_com_meia_diaria_fica_com_duas_casas(diaria_factory):
    cargo = CargosFuncoes.objects.create(grupo="FUNCIONÁRIOS", cargo_funcao="Analista")
    tipo = TiposDeVerbasIndenizatorias.objects.get(tipo_de_verba_indenizatoria="Diária")
    Tabela_Valores_Unitarios_Verbas_Indenizatorias.objects.create(
        tipo=tipo, cargo_funcao=cargo, valor_unitario=Decimal("250.00")
    )
    diaria = diaria_factory(dias=3)
    diaria.beneficiario.cargo_funcao = cargo
    diaria.beneficiario.save()

    diaria.save()

    assert diaria.quantidade_diarias == Decimal("2.5")
    assert diaria.valor_total == Decimal("625.00")


@pytest.mark.django_db
def test_devolucoes_somadas_nao_podem_exceder_valor_da_diaria(diaria_factory, user_factory):
    diaria = diaria_factory()
    diaria.valor_total = Decimal("500.00")
    diaria.save(update_fields=["valor_total"])
    usuario = user_factory()

    primeira = _devolucao(diaria, "400.00", usuario)
    primeira.full_clean()
    primeira.save()

    with pytest.raises(ValidationError, match="disponível: R\\$ 100,00"):
        _devolucao(diaria, "150.00", usuario).full_clean()


@pytest.mark.django_db
def test_devolucao_em_diaria_sem_valor_explica_o_motivo(diaria_factory, user_factory):
    diaria = diaria_factory()
    assert diaria.valor_total is None

    with pytest.raises(ValidationError, match="não tem valor total definido"):
        _devolucao(diaria, "10.00", user_factory()).full_clean()


@pytest.mark.django_db
def test_contingencia_rejeita_valor_invalido_ao_abrir(diaria_factory, user_factory):
    diaria = diaria_factory()

    with pytest.raises(ValidationError):
        criar_contingencia_diaria(diaria, user_factory(), "proponente_id", "abc", "teste")


@pytest.mark.django_db
def test_contingencia_com_siscac_duplicado_nao_quebra_aprovacao(diaria_factory, user_factory):
    diaria_factory(numero_siscac="DIA0001")
    diaria = diaria_factory()
    usuario = user_factory()
    contingencia = criar_contingencia_diaria(diaria, usuario, "numero_siscac", "DIA0002", "Corrige número")
    diaria_factory(numero_siscac="DIA0002")

    sucesso, mensagem = aprovar_contingencia_diaria(contingencia, usuario)

    assert sucesso is False
    assert "SISCAC" in mensagem
    diaria.refresh_from_db()
    assert diaria.numero_siscac is None


@pytest.mark.django_db
def test_importacao_em_lote_confirma_apos_exibir_previa(client, credor_pf, meio_transporte):
    from django.contrib.auth import get_user_model
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.verbas_indenizatorias.models import Diaria

    admin = get_user_model().objects.create_superuser("admin_import", "a@t.com", "x")
    client.force_login(admin)
    csv = (
        "NOME_BENEFICIARIO;DATA_SOLICITACAO;DATA_SAIDA;DATA_RETORNO;CIDADE_ORIGEM;CIDADE_DESTINO;OBJETIVO;TIPO_SOLICITACAO\n"
        f"{credor_pf.nome};01/12/2026;05/05/2027;07/05/2027;Florianópolis;Criciúma;Reunião;INICIAL\n"
    ).encode()

    client.post(
        "/verbas/diarias/importar/action/",
        {"planilha_file": SimpleUploadedFile("diarias.csv", csv, content_type="text/csv")},
    )
    previa = client.get("/verbas/diarias/importar/")
    assert "05/05/2027" in previa.content.decode()

    client.post("/verbas/diarias/importar/action/", {"action": "confirmar"})

    assert Diaria.objects.filter(beneficiario=credor_pf, cidade_destino="Criciúma").count() == 1
