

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


def importar_credores_csv(csv_file):
    """Importa credores via CSV."""
    resultados = {"sucessos": 0, "erros": []}
    reader, erro = build_csv_dict_reader(
        csv_file,
        encodings=("utf-8-sig", "latin-1"),
        encoding_error_message="Erro de codificação: não foi possível ler o CSV.",
    )
    if erro:
        resultados["erros"].append(erro)
        return resultados

    for row in reader:
        try:
            cpf_cnpj_limpo = (
                row["CPF_CNPJ"].replace(".", "").replace("-", "").replace("/", "").replace(" ", "").strip()
            )
            tipo = "PF" if len(cpf_cnpj_limpo) == 11 else "PJ"
            defaults = {"nome": row["NOME"].strip(), "tipo": tipo}

            grupo_nome = row.get("GRUPO", "").strip()
            cargo_nome = row.get("CARGO_FUNCAO", "").strip()
            if grupo_nome and cargo_nome:
                cargo_obj, _ = CargosFuncoes.objects.get_or_create(grupo=grupo_nome, cargo_funcao=cargo_nome)
                defaults["cargo_funcao"] = cargo_obj

            credor, _ = Credor.objects.get_or_create(cpf_cnpj=cpf_cnpj_limpo, defaults=defaults)
            banco = row.get("BANCO", "").strip() or None
            agencia = row.get("AGENCIA", "").strip() or None
            conta_num = row.get("CONTA", "").strip() or None
            pix = row.get("PIX", "").strip() or None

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
        except (KeyError, AttributeError, ValueError, TypeError, DatabaseError) as e:
            resultados["erros"].append(f"Linha {reader.line_num}: {e}")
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

    Colunas: CREDOR_CPF_CNPJ, REFERENCIA, DIA_VENCIMENTO, DATA_INICIO, ATIVA.
    A conta é identificada pelo par credor + referência: se já existir, é atualizada.
    """
    from apps.pagamentos.domain_models.contas_fixas import ContaFixa

    resultados = {"sucessos": 0, "erros": []}
    reader, erro = build_csv_dict_reader(
        csv_file,
        encodings=("utf-8-sig", "latin-1"),
        encoding_error_message="Erro de codificação: não foi possível ler o CSV.",
    )
    if erro:
        resultados["erros"].append(erro)
        return resultados

    for row in reader:
        try:
            cpf_cnpj = "".join(ch for ch in (row["CREDOR_CPF_CNPJ"] or "") if ch.isdigit())
            credor = _buscar_credor_por_documento(cpf_cnpj)
            if credor is None:
                raise ValueError(f"credor com CPF/CNPJ '{row['CREDOR_CPF_CNPJ']}' não cadastrado")

            referencia = (row["REFERENCIA"] or "").strip()
            if not referencia:
                raise ValueError("REFERENCIA é obrigatória")

            dia = int((row["DIA_VENCIMENTO"] or "").strip())
            if not 1 <= dia <= 31:
                raise ValueError("DIA_VENCIMENTO deve estar entre 1 e 31")

            ativa_txt = (row.get("ATIVA") or "").strip().upper()
            if ativa_txt and ativa_txt not in _VALORES_VERDADEIROS | _VALORES_FALSOS:
                raise ValueError(f"ATIVA inválido '{row.get('ATIVA')}' (use S ou N)")

            defaults = {"dia_vencimento": dia, "ativa": ativa_txt not in _VALORES_FALSOS}
            data_inicio = _parse_data_csv(row.get("DATA_INICIO"))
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

