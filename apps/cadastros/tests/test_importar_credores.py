"""Testes da importação de credores via CSV (template ou relação do SISCAC salva no Excel)."""

import io

import pytest

from apps.cadastros.imports import importar_contas_fixas_csv, importar_credores_csv, normalizar_cpf_cnpj
from apps.cadastros.models import Credor
from apps.pagamentos.domain_models.contas_fixas import ContaFixa


def _arquivo(texto, encoding="utf-8"):
    arquivo = io.BytesIO(texto.encode(encoding))
    arquivo.name = "credores.csv"
    return arquivo


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("529.982.247-25", ("52998224725", "PF")),
        ("1234567891", None),  # 10 dígitos sem DV válido
        ("191", ("00000000191", "PF")),  # CPF com zeros à esquerda perdidos
        ("11.222.333/0001-81", ("11222333000181", "PJ")),
        ("6990590000123", ("06990590000123", "PJ")),  # CNPJ com zero à esquerda perdido
    ],
)
def test_normalizar_cpf_cnpj(entrada, esperado):
    if esperado is None:
        with pytest.raises(ValueError, match="dígito verificador|dígitos"):
            normalizar_cpf_cnpj(entrada)
    else:
        assert normalizar_cpf_cnpj(entrada) == esperado


def test_normalizar_cpf_cnpj_notacao_cientifica():
    with pytest.raises(ValueError, match="notação científica"):
        normalizar_cpf_cnpj("1,12223E+13")


@pytest.mark.django_db
def test_importa_csv_do_excel_com_ponto_e_virgula_e_latin1():
    texto = (
        "Nome;CPF/CNPJ;Banco;Agência;Conta;PIX\n"
        "Fulano de Tal;529.982.247-25;001;1234;56789-0;fulano@example.com\n"
        "Empresa Ltda;6990590000123;;;;\n"
        "Inválido;123.456.789-00;;;;\n"
        ";;;;;\n"
    )
    resultado = importar_credores_csv(_arquivo(texto, "latin-1"))

    assert resultado["sucessos"] == 2
    assert len(resultado["erros"]) == 1
    assert "Inválido" in resultado["erros"][0]
    assert "dígito verificador" in resultado["erros"][0]
    fulano = Credor.objects.get(cpf_cnpj="52998224725")
    assert fulano.tipo == "PF"
    assert fulano.conta.agencia == "1234"
    assert fulano.chave_pix == "fulano@example.com"
    assert Credor.objects.get(cpf_cnpj="06990590000123").tipo == "PJ"


@pytest.mark.django_db
def test_reimportar_nao_duplica_credor_salvo_com_mascara():
    Credor.objects.create(nome="Fulano", cpf_cnpj="529.982.247-25", tipo="PF")
    resultado = importar_credores_csv(_arquivo("NOME,CPF_CNPJ\nFulano,52998224725\n"))
    assert resultado == {"sucessos": 1, "erros": []}
    assert Credor.objects.count() == 1


@pytest.mark.django_db
def test_cabecalho_errado_gera_mensagem_clara():
    resultado = importar_credores_csv(_arquivo("Razao;Documento\nX;1\n"))
    assert resultado["sucessos"] == 0
    assert "NOME e CPF_CNPJ" in resultado["erros"][0]


@pytest.mark.django_db
def test_contas_fixas_por_nome_do_credor_e_vencimento_em_data():
    credor = Credor.objects.create(nome="Celesc", cpf_cnpj="11222333000181", tipo="PJ")
    texto = "Nome Credor;Detalhamento;Vencimento;Ativa\nCELESC;Energia - Sede;15/01/2026;S\n"
    resultado = importar_contas_fixas_csv(_arquivo(texto))
    assert resultado == {"sucessos": 1, "erros": []}
    conta = ContaFixa.objects.get(credor=credor)
    assert conta.referencia == "Energia - Sede"
    assert conta.dia_vencimento == 15
