"""Formulários de entrada e validação para o fluxo principal de processos."""

from django import forms
from django.db.models import Q
from django.forms import inlineformset_factory

from apps.cadastros.models import ContasBancarias, Credor
from apps.pagamentos.domain_models import ContaFixa
from apps.pagamentos.models import (
    ComprovanteDePagamento,
    Devolucao,
    DocumentoOrcamentario,
    DocumentoProcesso,
    Pendencia,
    Processo,
    StatusChoicesPendencias,
    TiposDePagamento,
)
from apps.pagamentos.validators import STATUS_BLOQUEADOS_FORM, validar_regras_processo
from apps.retencoes.models import DadosContribuinte


def _credores_ativos_ou_atual(instance):
    """Credores ativos, mantendo o credor já vinculado ao registro em edição."""
    credor_atual_id = getattr(instance, "credor_id", None) if instance and instance.pk else None
    filtro = Q(ativo=True) | Q(pk=credor_atual_id) if credor_atual_id else Q(ativo=True)
    return Credor.objects.filter(filtro).order_by("nome")

SUPRIMENTO_DE_FUNDOS = 'SUPRIMENTO DE FUNDOS'


class ProcessoForm(forms.ModelForm):
    """Formulário principal de Processo com bloqueios por estágio e filtros de domínio."""

    n_nota_empenho = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    data_empenho = forms.DateField(
        required=False,
        input_formats=['%Y-%m-%d'],
        widget=forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control'}),
    )
    ano_exercicio = forms.ChoiceField(
        required=False,
        choices=[('', '---------')] + [(y, y) for y in range(2020, 2035)],
        widget=forms.Select(attrs={'class': 'form-select'}),
    )

    class Meta:
        model = Processo
        exclude = ['status', 'reuniao_conselho']
        widgets = {
            'extraorcamentario': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'credor': forms.Select(attrs={'class': 'form-select'}),
            'conta': forms.Select(attrs={'class': 'form-select'}),
            'tipo_pagamento': forms.Select(attrs={'class': 'form-select'}),
            'forma_pagamento': forms.Select(attrs={'class': 'form-select'}),
            'data_pagamento': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control'}),
            'data_vencimento': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control'}),
            'valor_bruto': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'valor_liquido': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'detalhamento': forms.TextInput(attrs={'class': 'form-control'}),
            'observacao': forms.TextInput(attrs={'class': 'form-control'}),
            'tag': forms.Select(attrs={'class': 'form-select'})
        }

    def __init__(self, *args, **kwargs):
        """Configura obrigatoriedade, travas por status e querysets contextuais."""
        super().__init__(*args, **kwargs)

        campos_obrigatorios = [
            'credor', 'valor_bruto', 'valor_liquido',
            'data_vencimento', 'data_pagamento',
            'tipo_pagamento', 'forma_pagamento'
        ]

        for field_name in self.fields:
            if field_name in campos_obrigatorios:
                self.fields[field_name].required = True
            else:
                self.fields[field_name].required = False

        self.status_bloqueados = STATUS_BLOQUEADOS_FORM

        if self.instance and self.instance.pk:
            self.fields['n_nota_empenho'].initial = self.instance.n_nota_empenho
            self.fields['data_empenho'].initial = self.instance.data_empenho
            self.fields['ano_exercicio'].initial = self.instance.ano_exercicio

        if self.instance and self.instance.pk and self.instance.status:
            status_atual = self.instance.status.opcao_status.upper()

            if status_atual in self.status_bloqueados:

                for campo in ['valor_liquido', 'valor_bruto']:
                    if campo in self.fields:
                        self.fields[campo].widget.attrs['readonly'] = True
                        self.fields[campo].widget.attrs['class'] = self.fields[campo].widget.attrs.get('class', '') + ' bg-light'

                if 'credor' in self.fields:
                    self.fields['credor'].widget.attrs['disabled'] = 'disabled'
                    self.fields['credor'].widget.attrs['class'] = self.fields['credor'].widget.attrs.get('class', '') + ' bg-light'
                    self.fields['credor'].required = False

        if 'credor' in self.fields:
            self.fields['credor'].queryset = _credores_ativos_ou_atual(self.instance)

        qs = TiposDePagamento.objects.exclude(tipo_pagamento__iexact=SUPRIMENTO_DE_FUNDOS)
        if self.instance and self.instance.pk and self.instance.tipo_pagamento:
            if self.instance.tipo_pagamento.tipo_pagamento.upper() == SUPRIMENTO_DE_FUNDOS:
                qs = TiposDePagamento.objects.all()
        self.fields['tipo_pagamento'].queryset = qs

        contribuinte = DadosContribuinte.objects.first()
        if contribuinte:
            self.fields['conta'].queryset = ContasBancarias.objects.filter(
                titular__cpf_cnpj=contribuinte.cnpj
            )
        else:
            self.fields['conta'].queryset = ContasBancarias.objects.none()

    def clean_credor(self):
        """Preserva o credor original quando o processo está em estágio bloqueado."""
        credor_enviado = self.cleaned_data.get('credor')
        if self.instance and self.instance.pk and self.instance.status:
            if self.instance.status.opcao_status.upper() in getattr(self, 'status_bloqueados', []):
                return self.instance.credor
        return credor_enviado

    def clean_valor_liquido(self):
        """Evita alteração de valor líquido em estágios bloqueados."""
        valor_enviado = self.cleaned_data.get('valor_liquido')
        if self.instance and self.instance.pk and self.instance.status:
            if self.instance.status.opcao_status.upper() in getattr(self, 'status_bloqueados', []):
                return self.instance.valor_liquido
        return valor_enviado

    def clean_valor_bruto(self):
        """Evita alteração de valor bruto em estágios bloqueados."""
        valor_enviado = self.cleaned_data.get('valor_bruto')
        if self.instance and self.instance.pk and self.instance.status:
            if self.instance.status.opcao_status.upper() in getattr(self, 'status_bloqueados', []):
                return self.instance.valor_bruto
        return valor_enviado

    def save(self, commit=True):
        """Repassa os dados de empenho (campos não-modelo) ao processo, que os versiona no documento orçamentário."""
        processo = super().save(commit=False)
        for campo in ('n_nota_empenho', 'data_empenho', 'ano_exercicio'):
            if campo not in self.cleaned_data:
                continue
            novo = self.cleaned_data.get(campo)
            if campo == 'ano_exercicio':
                novo = int(novo) if novo else None
            atual = getattr(processo, campo) if processo.pk else None
            if novo not in (None, '') and novo != atual:
                setattr(processo, campo, novo)
        if commit:
            processo.save()
            self.save_m2m()
        return processo

    def clean(self):
        """Aplica validações de negócio do processo e agrega erros no formulário."""
        cleaned_data = super().clean()
        erros_processo = validar_regras_processo(cleaned_data)
        if erros_processo:
            for field, error in erros_processo.items():
                self.add_error(field, error)
        return cleaned_data


class ProcessoCapaEdicaoForm(ProcessoForm):
    """Formulário de edição da capa sem campos de controle interno."""

    class Meta(ProcessoForm.Meta):
        exclude = ProcessoForm.Meta.exclude + [
            'n_pagamento_siscac',
            'em_contingencia',
            'arquivo_final',
        ]


class DocumentoProcessoInlineForm(forms.ModelForm):
    """Form do inline de documentos com fallback de ordem para evitar falso obrigatório."""

    class Meta:
        model = DocumentoProcesso
        fields = ['tipo', 'ordem', 'arquivo']

    def __init__(self, *args, **kwargs):
        tipo_queryset = kwargs.pop('tipo_queryset', None)
        super().__init__(*args, **kwargs)
        self.fields['ordem'].required = False
        if tipo_queryset is not None:
            self.fields['tipo'].queryset = tipo_queryset

    def has_changed(self):
        """Trata linhas novas sem arquivo como não alteradas.

        O JS (ensureTipoSelection + syncOrderFields) preenche automaticamente os campos
        'tipo' e 'ordem' de linhas adicionadas via "Adicionar Documento" sem arquivo.
        Isso faria o Django tentar salvar uma linha incompleta ("documento fantasma"),
        bloqueando a persistência de alterações legítimas em documentos já existentes.

        Retornando False aqui, linhas novas sem arquivo são silenciosamente descartadas
        sem exibir erros de validação.
        """
        if not self.instance.pk:
            arquivo_key = self.add_prefix('arquivo')
            if not self.files.get(arquivo_key):
                return False
        return super().has_changed()

    def clean(self):
        cleaned_data = super().clean()

        if cleaned_data.get('DELETE'):
            return cleaned_data

        tem_dados_documento = any(
            cleaned_data.get(campo) is not None and cleaned_data.get(campo) != ''
            for campo in ('tipo', 'arquivo')
        )

        if tem_dados_documento and not cleaned_data.get('ordem'):
            cleaned_data['ordem'] = self.instance.ordem or 1

        return cleaned_data


DocumentoFormSet = inlineformset_factory(
    Processo,
    DocumentoProcesso,
    form=DocumentoProcessoInlineForm,
    fields=['tipo', 'ordem', 'arquivo'],
    extra=1,
    can_delete=True,
    widgets={
        'tipo': forms.Select(attrs={'class': 'form-select form-select-sm'}),
        'ordem': forms.NumberInput(attrs={'class': 'form-control form-control-sm', 'style': 'width: 60px'}),
        'arquivo': forms.ClearableFileInput(attrs={'class': 'form-control form-control-sm'}),
    }
)

DocumentoOrcamentarioFormSet = inlineformset_factory(
    Processo,
    DocumentoOrcamentario,
    fields=['numero_nota_empenho', 'data_empenho', 'ano_exercicio'],
    extra=1,
    can_delete=False,
    widgets={
        'numero_nota_empenho': forms.TextInput(attrs={'class': 'form-control form-control-sm'}),
        'data_empenho': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control form-control-sm', 'type': 'date'}),
        'ano_exercicio': forms.Select(attrs={'class': 'form-select form-select-sm'}),
    },
)

ComprovanteDePagamentoFormSet = inlineformset_factory(
    Processo,
    ComprovanteDePagamento,
    fields=['numero_comprovante', 'credor_nome', 'valor_pago', 'data_pagamento', 'arquivo'],
    extra=1,
    can_delete=True,
    widgets={
        'numero_comprovante': forms.TextInput(attrs={'class': 'form-control form-control-sm', 'placeholder': 'Nº do comprovante'}),
        'credor_nome': forms.TextInput(attrs={'class': 'form-control form-control-sm'}),
        'valor_pago': forms.NumberInput(attrs={'class': 'form-control form-control-sm dinheiro'}),
        'data_pagamento': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control form-control-sm', 'type': 'date'}),
        'arquivo': forms.ClearableFileInput(attrs={'class': 'form-control form-control-sm'}),
    },
)


class PendenciaForm(forms.ModelForm):
    """Formulário de pendência que injeta status padrão na criação."""

    class Meta:
        model = Pendencia
        fields = ['tipo', 'descricao']
        widgets = {
            'tipo': forms.Select(attrs={'class': 'form-select form-select-sm'}),
            'descricao': forms.TextInput(attrs={'class': 'form-control form-control-sm', 'placeholder': 'Descreva a pendência detalhadamente...'}),
        }

    def save(self, commit=True):
        """Salva pendência e garante status inicial ``A RESOLVER`` quando ausente."""
        pendencia = super().save(commit=False)

        if not pendencia.status:
            status_obj, _ = StatusChoicesPendencias.objects.get_or_create(
                opcao_status__iexact='A RESOLVER',
                defaults={'opcao_status': 'A RESOLVER'}
            )
            pendencia.status = status_obj

        if commit:
            pendencia.save()
        return pendencia


PendenciaFormSet = inlineformset_factory(
    Processo, Pendencia,
    form=PendenciaForm,
    extra=1,
    can_delete=True
)


class DevolucaoForm(forms.ModelForm):
    """Formulário para registrar devoluções vinculadas a um processo."""

    class Meta:
        model = Devolucao
        fields = ['valor_devolvido', 'data_devolucao', 'motivo', 'comprovante']
        widgets = {
            'valor_devolvido': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'data_devolucao': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control'}),
            'motivo': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'comprovante': forms.ClearableFileInput(attrs={'class': 'form-control'}),
        }


class ContaFixaForm(forms.ModelForm):
    """Formulário de conta fixa."""

    def __init__(self, *args, **kwargs):
        """Credores bloqueados não aparecem para novas contas fixas."""
        super().__init__(*args, **kwargs)
        self.fields["credor"].queryset = _credores_ativos_ou_atual(self.instance)

    class Meta:
        model = ContaFixa
        fields = ["credor", "referencia", "dia_vencimento", "data_inicio", "ativa"]
        widgets = {
            "credor": forms.Select(attrs={"class": "form-select"}),
            "referencia": forms.TextInput(attrs={"class": "form-control"}),
            "dia_vencimento": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 31}),
            "data_inicio": forms.DateInput(format='%Y-%m-%d', attrs={"class": "form-control", "type": "date"}),
            "ativa": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
