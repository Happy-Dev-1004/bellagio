import re
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

CPF_DIGITS_RE = re.compile(r"\d{11}")

# CPFs conhecidos como inválidos (sequências numéricas)
INVALID_CPFS = [
    '00000000000', '11111111111', '22222222222', '33333333333',
    '44444444444', '55555555555', '66666666666', '77777777777',
    '88888888888', '99999999999'
]


def only_digits(s: str) -> str:
    """Remove todos os caracteres não numéricos."""
    return re.sub(r"\D", "", s or "")


def validate_cpf(value: str):
    """
    Valida CPF no padrão brasileiro com dígitos verificadores.
    Aceita formato com ou sem máscara (XXX.XXX.XXX-XX ou XXXXXXXXXXX).
    """
    if not value:
        raise ValidationError(_("CPF é obrigatório."))
    
    # Remove caracteres não numéricos
    cpf = only_digits(value)

    # Verifica se tem exatamente 11 dígitos
    if not CPF_DIGITS_RE.fullmatch(cpf):
        raise ValidationError(_("CPF deve conter exatamente 11 dígitos numéricos."))

    # Rejeita sequências repetidas (CPFs conhecidamente inválidos)
    if cpf in INVALID_CPFS:
        raise ValidationError(_("CPF inválido - sequência numérica não permitida."))

    # Calcula o primeiro dígito verificador
    def calculate_digit(cpf_partial: str, weights: list) -> int:
        """Calcula um dígito verificador do CPF."""
        total = sum(int(digit) * weight for digit, weight in zip(cpf_partial, weights))
        remainder = total % 11
        return 0 if remainder < 2 else 11 - remainder

    # Pesos para cálculo dos dígitos verificadores
    weights_first = [10, 9, 8, 7, 6, 5, 4, 3, 2]
    weights_second = [11, 10, 9, 8, 7, 6, 5, 4, 3, 2]

    # Calcula os dígitos verificadores
    first_digit = calculate_digit(cpf[:9], weights_first)
    second_digit = calculate_digit(cpf[:9] + str(first_digit), weights_second)

    # Verifica se os dígitos calculados conferem com os informados
    if cpf[9:11] != f"{first_digit}{second_digit}":
        raise ValidationError(_("CPF inválido - dígitos verificadores não conferem."))


def format_cpf(value: str) -> str:
    """
    Formata um CPF para o padrão brasileiro XXX.XXX.XXX-XX.
    Retorna o valor original se não for um CPF válido.
    """
    if not value:
        return value
        
    cpf = only_digits(value)
    
    # Só formata se tiver exatamente 11 dígitos
    if len(cpf) != 11:
        return value
    
    return f"{cpf[0:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:11]}"


def validate_cpf_format(value: str) -> bool:
    """
    Verifica se o CPF está em formato válido (com ou sem máscara).
    Retorna True se válido, False caso contrário.
    """
    try:
        validate_cpf(value)
        return True
    except ValidationError:
        return False