from __future__ import annotations

import unicodedata

from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.pagamentos.domain_models import FormasDePagamento, TiposDeDocumento, TiposDePagamento

FORMAS_PAGAMENTO_CANONICAS = [
    "GERENCIADOR/BOLETO BANCÁRIO",
    "TRANSFERÊNCIA (TED)",
    "PIX",
    "REMESSA BANCÁRIA",
    "CARTÃO PRÉ-PAGO",
]

TIPOS_PAGAMENTO_CANONICOS = [
    "CONTAS FIXAS",
    "IMPOSTOS",
    "VERBAS INDENIZATÓRIAS",
    "REMUNERAÇÃO",
    "SUPRIMENTO DE FUNDOS",
]

DOCUMENTOS_CANONICOS = [
    "BOLETO BANCÁRIO",
    "NOTA FISCAL (NF)",
    "DOCUMENTOS ORÇAMENTÁRIOS",
    "FATURA",
    "RELATÓRIO",
    "ORDEM DE COMPRA (OC)",
]

GRUPOS_PERMISSOES = {
    "FUNCIONARIO(A) CONTAS A PAGAR": [
        "pagamentos.pode_visualizar_processos_pagamento",
        "pagamentos.operador_contas_a_pagar",
        "pagamentos.pode_editar_processos_pagamento",
        "pagamentos.pode_arquivar",
        "suprimentos.acesso_backoffice",
        "suprimentos.pode_adicionar_despesas_suprimento",
        "suprimentos.pode_encerrar_suprimento",
        "suprimentos.pode_gerenciar_concessao_suprimento",
        "suprimentos.pode_gerir_prestacao_contas_suprimento",
        "verbas_indenizatorias.analisar_prestacao_contas",
        "verbas_indenizatorias.pode_visualizar_verbas",
        "verbas_indenizatorias.visualizar_prestacao_contas",
        "verbas_indenizatorias.pode_criar_diarias",
        "verbas_indenizatorias.pode_gerenciar_diarias",
        "verbas_indenizatorias.pode_gerenciar_reembolsos",
        "verbas_indenizatorias.pode_gerenciar_jetons",
        "verbas_indenizatorias.pode_gerenciar_auxilios",
        "verbas_indenizatorias.pode_gerenciar_processos_verbas",
        "verbas_indenizatorias.pode_agrupar_verbas",
        "verbas_indenizatorias.pode_importar_diarias",
        "verbas_indenizatorias.pode_sincronizar_diarias_siscac",
        "verbas_indenizatorias.pode_visualizar_tabela_valores_unitarios",
        "retencoes.acesso_backoffice",
    ],
    "SUPERVISOR(A) CONTAS A PAGAR": [
        "pagamentos.pode_visualizar_processos_pagamento",
        "pagamentos.operador_contas_a_pagar",
        "pagamentos.pode_aprovar_contingencia_supervisor",
        "pagamentos.pode_editar_processos_pagamento",
        "pagamentos.pode_arquivar",
        "suprimentos.acesso_backoffice",
        "suprimentos.pode_adicionar_despesas_suprimento",
        "suprimentos.pode_encerrar_suprimento",
        "verbas_indenizatorias.pode_gerenciar_tabela_valores_unitarios",
        "suprimentos.pode_gerenciar_concessao_suprimento",
        "suprimentos.pode_gerir_prestacao_contas_suprimento",
        "verbas_indenizatorias.analisar_prestacao_contas",
        "verbas_indenizatorias.pode_visualizar_verbas",
        "verbas_indenizatorias.visualizar_prestacao_contas",
        "verbas_indenizatorias.pode_criar_diarias",
        "verbas_indenizatorias.pode_gerenciar_diarias",
        "verbas_indenizatorias.pode_gerenciar_reembolsos",
        "verbas_indenizatorias.pode_gerenciar_jetons",
        "verbas_indenizatorias.pode_gerenciar_auxilios",
        "verbas_indenizatorias.pode_gerenciar_processos_verbas",
        "verbas_indenizatorias.pode_agrupar_verbas",
        "verbas_indenizatorias.pode_importar_diarias",
        "verbas_indenizatorias.pode_sincronizar_diarias_siscac",
        "verbas_indenizatorias.pode_visualizar_tabela_valores_unitarios",
        "retencoes.acesso_backoffice",
    ],
    "ORDENADOR(A) DE DESPESA": [
        "pagamentos.pode_visualizar_processos_pagamento",
        "pagamentos.pode_autorizar_pagamento",
        "pagamentos.pode_aprovar_contingencia_ordenador",
    ],
    "CONTADOR(A)": [
        "pagamentos.pode_visualizar_processos_pagamento",
        "pagamentos.pode_contabilizar",
        "pagamentos.pode_revisar_contingencia_contadora",
    ],
    "CONSELHEIRO(A) FISCAL": [
        "pagamentos.pode_visualizar_processos_pagamento",
        "pagamentos.pode_auditar_conselho",
        "pagamentos.pode_aprovar_contingencia_conselho",
    ],
}

GRUPOS_LEGADOS_SUPRIMENTOS = [
    "OPERADOR(A) DE SUPRIMENTOS - DESPESAS",
    "OPERADOR(A) DE SUPRIMENTOS - ENCERRAMENTO",
    "GESTOR(A) DE PRESTACAO DE CONTAS DE SUPRIMENTO",
]



def _normalizar_rotulo(valor: str) -> str:
    """Normaliza texto para comparação sem acentos e case-insensitive."""
    sem_acentos = "".join(
        ch for ch in unicodedata.normalize("NFKD", valor or "") if not unicodedata.combining(ch)
    )
    return " ".join(sem_acentos.upper().split())


class Command(BaseCommand):
    help = "Executa setup headstart de catálogos financeiros e grupos/permissões."

    @transaction.atomic
    def handle(self, *args, **options):
        formas_criadas = 0
        formas_atualizadas = 0
        tipos_criados = 0
        tipos_atualizados = 0
        docs_criados = 0
        docs_atualizados = 0
        docs_reatribuidos = 0
        grupos_criados = 0
        grupos_atualizados = 0
        grupos_legados_removidos = 0
        permissoes_vinculadas = 0
        permissoes_ausentes = 0

        formas_existentes = list(FormasDePagamento.objects.all())
        for nome in FORMAS_PAGAMENTO_CANONICAS:
            forma = next(
                (f for f in formas_existentes if _normalizar_rotulo(f.forma_pagamento) == _normalizar_rotulo(nome)),
                None,
            )
            if forma is None:
                FormasDePagamento.objects.create(forma_pagamento=nome, ativo=True)
                formas_criadas += 1
                self.stdout.write(f"Forma criada: {nome}")
                continue

            mudou = False
            if forma.forma_pagamento != nome:
                forma.forma_pagamento = nome
                mudou = True
            if not forma.ativo:
                forma.ativo = True
                mudou = True
            if mudou:
                forma.save(update_fields=["forma_pagamento", "ativo"])
                formas_atualizadas += 1
                self.stdout.write(f"Forma atualizada: {nome}")

        tipos_existentes = list(TiposDePagamento.objects.all())
        for nome in TIPOS_PAGAMENTO_CANONICOS:
            tipo = next(
                (t for t in tipos_existentes if _normalizar_rotulo(t.tipo_pagamento) == _normalizar_rotulo(nome)),
                None,
            )
            if tipo is None:
                TiposDePagamento.objects.create(tipo_pagamento=nome, ativo=True)
                tipos_criados += 1
                self.stdout.write(f"Tipo de pagamento criado: {nome}")
                continue

            mudou = False
            if tipo.tipo_pagamento != nome:
                tipo.tipo_pagamento = nome
                mudou = True
            if not tipo.ativo:
                tipo.ativo = True
                mudou = True
            if mudou:
                tipo.save(update_fields=["tipo_pagamento", "ativo"])
                tipos_atualizados += 1
                self.stdout.write(f"Tipo de pagamento atualizado: {nome}")

        docs_existentes = list(TiposDeDocumento.objects.select_related("tipo_pagamento"))
        tipos_pagamento = [
            t for t in TiposDePagamento.objects.all()
            if _normalizar_rotulo(t.tipo_pagamento) in {_normalizar_rotulo(n) for n in TIPOS_PAGAMENTO_CANONICOS}
        ]
        for tipo_pagamento in tipos_pagamento:
            eh_contas_fixas = _normalizar_rotulo(tipo_pagamento.tipo_pagamento) == _normalizar_rotulo("CONTAS FIXAS")
            for nome_doc in DOCUMENTOS_CANONICOS:
                doc_vinculado = next(
                    (
                        d
                        for d in docs_existentes
                        if d.tipo_pagamento_id == tipo_pagamento.id
                        and _normalizar_rotulo(d.tipo_documento) == _normalizar_rotulo(nome_doc)
                    ),
                    None,
                )
                if doc_vinculado:
                    mudou = False
                    if doc_vinculado.tipo_documento != nome_doc:
                        doc_vinculado.tipo_documento = nome_doc
                        mudou = True
                    if not doc_vinculado.ativo:
                        doc_vinculado.ativo = True
                        mudou = True
                    if mudou:
                        doc_vinculado.save(update_fields=["tipo_documento", "ativo"])
                        docs_atualizados += 1
                        self.stdout.write(f"Documento atualizado ({tipo_pagamento.tipo_pagamento}): {nome_doc}")
                    continue

                doc_geral = None
                if eh_contas_fixas:
                    doc_geral = next(
                        (
                            d
                            for d in docs_existentes
                            if d.tipo_pagamento_id is None
                            and _normalizar_rotulo(d.tipo_documento) == _normalizar_rotulo(nome_doc)
                        ),
                        None,
                    )
                if doc_geral:
                    doc_geral.tipo_pagamento = tipo_pagamento
                    doc_geral.tipo_documento = nome_doc
                    doc_geral.ativo = True
                    doc_geral.save(update_fields=["tipo_pagamento", "tipo_documento", "ativo"])
                    docs_reatribuidos += 1
                    self.stdout.write(f"Documento reatribuído para {tipo_pagamento.tipo_pagamento}: {nome_doc}")
                    continue

                docs_existentes.append(
                    TiposDeDocumento.objects.create(
                        tipo_pagamento=tipo_pagamento,
                        tipo_documento=nome_doc,
                        ativo=True,
                    )
                )
                docs_criados += 1
                self.stdout.write(f"Documento criado ({tipo_pagamento.tipo_pagamento}): {nome_doc}")

        for nome_grupo, permissoes in GRUPOS_PERMISSOES.items():
            grupo, created = Group.objects.get_or_create(name=nome_grupo)
            if created:
                grupos_criados += 1
                self.stdout.write(f"Grupo criado: {nome_grupo}")
            else:
                grupos_atualizados += 1
                self.stdout.write(f"Grupo atualizado (reset de permissões): {nome_grupo}")

            grupo.permissions.clear()
            for permissao_str in permissoes:
                try:
                    app_label, codename = permissao_str.split(".", 1)
                except ValueError:
                    permissoes_ausentes += 1
                    self.stdout.write(self.style.WARNING(f"Permissão inválida (formato app.codename): {permissao_str}"))
                    continue

                permissao = Permission.objects.filter(
                    codename=codename,
                    content_type__app_label=app_label,
                ).first()
                if permissao is None:
                    permissoes_ausentes += 1
                    self.stdout.write(self.style.WARNING(f"Permissão ausente: {permissao_str}"))
                    continue

                grupo.permissions.add(permissao)
                permissoes_vinculadas += 1

        grupos_legados_qs = Group.objects.filter(name__in=GRUPOS_LEGADOS_SUPRIMENTOS)
        grupos_legados_removidos = grupos_legados_qs.count()
        if grupos_legados_removidos:
            grupos_legados_qs.delete()
            self.stdout.write(
                self.style.WARNING(
                    f"Grupos legados removidos: {grupos_legados_removidos}"
                )
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Headstart concluído. "
                f"Formas (criadas={formas_criadas}, atualizadas={formas_atualizadas}) | "
                f"Tipos (criadas={tipos_criados}, atualizadas={tipos_atualizados}) | "
                f"Tipos de documento (criados={docs_criados}, atualizados={docs_atualizados}, reatribuidos={docs_reatribuidos}) | "
                f"Grupos (criados={grupos_criados}, atualizados={grupos_atualizados}, legados_removidos={grupos_legados_removidos}, "
                f"permissoes_vinculadas={permissoes_vinculadas}, permissoes_ausentes={permissoes_ausentes})"
            )
        )
