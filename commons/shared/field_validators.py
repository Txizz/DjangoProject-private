"""Validadores compartilhados para campos de domínio."""

import re

from django.core.exceptions import ValidationError


def _digito_verificador(digitos, pesos):
    resto = sum(int(d) * p for d, p in zip(digitos, pesos, strict=False)) % 11
    return "0" if resto < 2 else str(11 - resto)


def cpf_valido(cpf):
    """CPF (só dígitos) com dígitos verificadores corretos."""
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    dv1 = _digito_verificador(cpf[:9], range(10, 1, -1))
    dv2 = _digito_verificador(cpf[:9] + dv1, range(11, 1, -1))
    return cpf[9:] == dv1 + dv2


def cnpj_valido(cnpj):
    """CNPJ (só dígitos) com dígitos verificadores corretos."""
    if len(cnpj) != 14 or cnpj == cnpj[0] * 14:
        return False
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    dv1 = _digito_verificador(cnpj[:12], pesos1)
    dv2 = _digito_verificador(cnpj[:12] + dv1, [6, *pesos1])
    return cnpj[12:] == dv1 + dv2


def validar_cpf_cnpj(value):
    """Valida formato básico de CPF/CNPJ (apenas dígitos e separadores)."""
    if not value:
        return

    clean = re.sub(r"\D", "", value)
    if not re.match(r"^(\d{11}|\d{14})$", clean):
        raise ValidationError(
            "CPF deve ter 11 dígitos e CNPJ deve ter 14 dígitos.",
            code="invalid_cpf_cnpj",
        )

    if len(clean) == 11 and clean == clean[0] * 11:
        raise ValidationError("CPF inválido (dígitos repetidos).", code="invalid_cpf")

    if len(clean) == 14 and clean == clean[0] * 14:
        raise ValidationError("CNPJ inválido (dígitos repetidos).", code="invalid_cnpj")

    if len(clean) == 11 and not cpf_valido(clean):
        raise ValidationError("CPF inválido: os dígitos verificadores não conferem.", code="invalid_cpf")

    if len(clean) == 14 and not cnpj_valido(clean):
        raise ValidationError("CNPJ inválido: os dígitos verificadores não conferem.", code="invalid_cnpj")


__all__ = ["cnpj_valido", "cpf_valido", "validar_cpf_cnpj"]