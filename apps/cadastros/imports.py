

"""Funções de importação em lote para credores e contas fixas.

Este módulo implementa utilitários para importação de dados via CSV, painel de importação e download de templates.
"""

import csv
import datetime

from django.contrib.auth.decorators import permission_required
from django.db import DatabaseError
from django.db.models import F, Value
from django.db.models.functions import Replace
from django.http import HttpResponse
from django.shortcuts import render

from apps.cadastros.models import CargosFuncoes, ContasBancarias, Credor
from commons.shared.csv_import_utils import build_csv_dict_reader


def _digito_verificador(digitos, pesos):
    resto = sum(int(d) * p for d, p in zip(digitos, pesos, strict=False)) % 11
    return "0" if resto < 2 else str(11 - resto)


def _cpf_valido(cpf):
    if cpf == cpf[0] * 11:
        return False
    dv1 = _digito_verificador(cpf[:9], range(10, 1, -1))
    dv2 = _digito_verificador(cpf[:9] + dv1, range(11, 1, -1))
    return cpf[9:] == dv1 + dv2


def _cnpj_valido(cnpj):
    if cnpj == cnpj[0] * 14:
        return False
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    dv1 = _digito_verificador(cnpj[:12], pesos1)
    dv2 = _digito_verificador(cnpj[:12] + dv1, [6, *pesos1])
    return cnpj[12:] == dv1 + dv2


def normalizar_cpf_cnpj(valor):
    """Devolve (documento só com dígitos, tipo PF/PJ) ou levanta ValueError com mensagem clara.

    Aceita documento com máscara e recupera zeros à esquerda removidos pelo Excel
    (ex.: CPF 01234567890 salvo como 1234567890).
    """
    bruto = (valor or "").strip()
    if not bruto:
        raise ValueError("CPF/CNPJ vazio")
    if "E+" in bruto.upper():
        raise ValueError(
            f"CPF/CNPJ '{bruto}' está em notação científica (formate a coluna como Texto no Excel antes de salvar)"
        )
    digitos = "".join(ch for ch in bruto if ch.isdigit())
    if bruto.endswith((",0", ".0")) and len(digitos) in (11, 12, 14, 15):
        digitos = digitos[:-1]

    candidatos = []
    if len(digitos) <= 11:
        candidatos.append((digitos.zfill(11), "PF"))
    if len(digitos) <= 14:
        candidatos.append((digitos.zfill(14), "PJ"))
    for documento, tipo in candidatos:
        if (tipo == "PF" and _cpf_valido(documento)) or (tipo == "PJ" and _cnpj_valido(documento)):
            return documento, tipo

    if len(digitos) not in (11, 14):
        raise ValueError(f"CPF/CNPJ '{bruto}' com {len(digitos)} dígitos (CPF tem 11, CNPJ tem 14)")
    raise ValueError(f"CPF/CNPJ '{bruto}' inválido (dígito verificador não confere)")


def _coluna(row, *nomes):
    """Primeiro valor preenchido entre as colunas aceitas (cabeçalhos já normalizados)."""
    for nome in nomes:
        valor = row.get(nome)
        if valor not in (None, ""):
            return str(valor).strip()
    return ""


def importar_credores_csv(csv_file):
    """Importa credores via CSV (template do sistema ou relação do SISCAC ajustada).

    Aceita separador ',' ou ';' e as colunas NOME e CPF_CNPJ (ou CPF/CNPJ, CPF, CNPJ).
    """
    resultados = {"sucessos": 0, "erros": []}
    reader, erro = build_csv_dict_reader(
        csv_file,
        encodings=("utf-8-sig", "latin-1"),
        encoding_error_message="Erro de codificação: não foi possível ler o CSV.",
        normalizar_cabecalho=True,
    )
    if erro:
        resultados["erros"].append(erro)
        return resultados

    colunas = set(reader.fieldnames or [])
    if "NOME" not in colunas or not colunas & {"CPF_CNPJ", "CPF/CNPJ", "CPF", "CNPJ"}:
        resultados["erros"].append(
            "Cabeçalho inválido: o arquivo precisa das colunas NOME e CPF_CNPJ. "
            f"Colunas encontradas: {', '.join(reader.fieldnames or []) or 'nenhuma'}."
        )
        return resultados

    for row in reader:
        nome = _coluna(row, "NOME")
        documento_bruto = _coluna(row, "CPF_CNPJ", "CPF/CNPJ", "CPF", "CNPJ")
        if not nome and not documento_bruto:
            continue  # linha em branco no fim da planilha
        try:
            if not nome:
                raise ValueError("NOME vazio")
            cpf_cnpj_limpo, tipo = normalizar_cpf_cnpj(documento_bruto)
            defaults = {"nome": nome, "tipo": tipo}

            grupo_nome = _coluna(row, "GRUPO")
            cargo_nome = _coluna(row, "CARGO_FUNCAO", "CARGO")
            if grupo_nome and cargo_nome:
                cargo_obj, _ = CargosFuncoes.objects.get_or_create(grupo=grupo_nome, cargo_funcao=cargo_nome)
                defaults["cargo_funcao"] = cargo_obj

            credor = _buscar_credor_por_documento(cpf_cnpj_limpo)
            if credor is None:
                credor = Credor.objects.create(cpf_cnpj=cpf_cnpj_limpo, **defaults)
            banco = _coluna(row, "BANCO") or None
            agencia = _coluna(row, "AGENCIA", "AGÊNCIA") or None
            conta_num = _coluna(row, "CONTA") or None
            pix = _coluna(row, "PIX", "CHAVE_PIX") or None

            if banco or agencia or conta_num:
                conta_bancaria, _ = ContasBancarias.objects.get_or_create(
                    titular=credor,
                    banco=banco,
                    agencia=agencia,
                    conta=conta_num,
                )
                if credor.conta_id != conta_bancaria.pk:
                    credor.conta = conta_bancaria
                    credor.save(update_fields=["conta"])

            if pix and credor.chave_pix != pix:
                credor.chave_pix = pix
                credor.save(update_fields=["chave_pix"])

            resultados["sucessos"] += 1
        except (AttributeError, ValueError, TypeError, DatabaseError) as e:
            resultados["erros"].append(f"Linha {reader.line_num} ({nome or 'sem nome'}): {e}")
    return resultados


_VALORES_VERDADEIROS = {"S", "SIM", "TRUE", "1", "ATIVA", "ATIVO"}
_VALORES_FALSOS = {"N", "NAO", "NÃO", "FALSE", "0", "INATIVA", "INATIVO"}


def _parse_data_csv(valor):
    """Converte data em DD/MM/AAAA ou AAAA-MM-DD; retorna None se vazia."""
    valor = (valor or "").strip()
    if not valor:
        return None
    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(valor, formato).date()
        except ValueError:
            continue
    raise ValueError(f"data inválida '{valor}' (use DD/MM/AAAA)")


def _buscar_credor_por_documento(documento_digitos):
    """Localiza credor pelo CPF/CNPJ, aceitando documento salvo com ou sem máscara."""
    if not documento_digitos:
        return None
    sem_mascara = Replace(
        Replace(Replace(Replace(F("cpf_cnpj"), Value("."), Value("")), Value("-"), Value("")), Value("/"), Value("")),
        Value(" "),
        Value(""),
    )
    return Credor.objects.annotate(_doc=sem_mascara).filter(_doc=documento_digitos).first()


def importar_contas_fixas_csv(csv_file):
    """Importa contas fixas via CSV (colunas do template de contas fixas).

    Colunas: CREDOR_CPF_CNPJ (ou CREDOR/NOME), REFERENCIA, DIA_VENCIMENTO (ou VENCIMENTO), DATA_INICIO, ATIVA.
    A conta é identificada pelo par credor + referência: se já existir, é atualizada.
    """
    from apps.pagamentos.domain_models.contas_fixas import ContaFixa

    resultados = {"sucessos": 0, "erros": []}
    reader, erro = build_csv_dict_reader(
        csv_file,
        encodings=("utf-8-sig", "latin-1"),
        encoding_error_message="Erro de codificação: não foi possível ler o CSV.",
        normalizar_cabecalho=True,
    )
    if erro:
        resultados["erros"].append(erro)
        return resultados

    for row in reader:
        try:
            documento = _coluna(row, "CREDOR_CPF_CNPJ", "CPF_CNPJ", "CPF/CNPJ")
            nome_credor = _coluna(row, "NOME_CREDOR", "CREDOR", "NOME", "CREDOR_NOME")
            credor = None
            if documento:
                credor = _buscar_credor_por_documento("".join(ch for ch in documento if ch.isdigit()))
            elif nome_credor:
                encontrados = list(Credor.objects.filter(nome__iexact=nome_credor)[:2])
                if len(encontrados) > 1:
                    raise ValueError(f"mais de um credor chamado '{nome_credor}'; informe o CPF/CNPJ")
                credor = encontrados[0] if encontrados else None
            if credor is None:
                raise ValueError(f"credor '{documento or nome_credor}' não cadastrado (importe os credores antes)")

            referencia = _coluna(row, "REFERENCIA", "REFERÊNCIA", "DETALHAMENTO", "DESCRICAO", "DESCRIÇÃO")
            if not referencia:
                raise ValueError("REFERENCIA é obrigatória")

            dia_txt = _coluna(row, "DIA_VENCIMENTO", "VENCIMENTO")
            dia = _parse_data_csv(dia_txt).day if "/" in dia_txt or "-" in dia_txt else int(dia_txt)
            if not 1 <= dia <= 31:
                raise ValueError("DIA_VENCIMENTO deve estar entre 1 e 31")

            ativa_txt = _coluna(row, "ATIVA", "ATIVO").upper()
            if ativa_txt and ativa_txt not in _VALORES_VERDADEIROS | _VALORES_FALSOS:
                raise ValueError(f"ATIVA inválido '{row.get('ATIVA')}' (use S ou N)")

            defaults = {"dia_vencimento": dia, "ativa": ativa_txt not in _VALORES_FALSOS}
            data_inicio = _parse_data_csv(_coluna(row, "DATA_INICIO"))
            if data_inicio:
                defaults["data_inicio"] = data_inicio

            ContaFixa.objects.update_or_create(credor=credor, referencia=referencia, defaults=defaults)
            resultados["sucessos"] += 1
        except (KeyError, AttributeError, ValueError, TypeError, DatabaseError) as e:
            resultados["erros"].append(f"Linha {reader.line_num}: {e}")
    return resultados




@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def painel_importacao_view(request):
    """Renderiza painel de importação em lote de credores e contas fixas."""
    context = {}
    if request.method == "POST":
        if "importar_credores" in request.POST:
            if "file_credores" not in request.FILES:
                context["resultados"] = {"sucessos": 0, "erros": ["Nenhum arquivo foi enviado."]}
            else:
                resultados = importar_credores_csv(request.FILES["file_credores"])
                context["resultados"] = resultados
            context["tipo_importacao"] = "Credores"
        elif "importar_contas" in request.POST:
            if "file_contas" not in request.FILES:
                context["resultados"] = {"sucessos": 0, "erros": ["Nenhum arquivo foi enviado."]}
            else:
                resultados = importar_contas_fixas_csv(request.FILES["file_contas"])
                context["resultados"] = resultados
            context["tipo_importacao"] = "Contas Fixas"
    return render(request, "pagamentos/painel_importacao.html", context)


@permission_required("pagamentos.operador_contas_a_pagar", raise_exception=True)
def download_template_csv_credores(request):
    """Disponibiliza template CSV para importação de credores."""
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="template_credores.csv"'
    writer = csv.writer(response)
    writer.writerow(["NOME", "CPF_CNPJ", "GRUPO", "CARGO_FUNCAO", "BANCO", "AGENCIA", "CONTA", "PIX"])
    return response

