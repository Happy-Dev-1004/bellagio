import re
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

CNPJ_DIGITS_RE = re.compile(r"\d{14}")

# CNPJs conhecidos como inválidos (sequências numéricas)
INVALID_CNPJS = [
    '00000000000000', '11111111111111', '22222222222222', '33333333333333',
    '44444444444444', '55555555555555', '66666666666666', '77777777777777',
    '88888888888888', '99999999999999'
]


def only_digits(s: str) -> str:
    """Remove todos os caracteres não numéricos."""
    return re.sub(r"\D", "", s or "")


def validate_cnpj(value: str):
    """
    Valida CNPJ no padrão brasileiro com dígitos verificadores.
    Aceita formato com ou sem máscara (XX.XXX.XXX/XXXX-XX ou XXXXXXXXXXXXXX).
    Implementa o algoritmo oficial da Receita Federal.
    """
    if not value:
        raise ValidationError(_("CNPJ é obrigatório."))
    
    # Remove caracteres não numéricos
    cnpj = only_digits(value)

    # Verifica se tem exatamente 14 dígitos
    if not CNPJ_DIGITS_RE.fullmatch(cnpj):
        raise ValidationError(_("CNPJ deve conter exatamente 14 dígitos numéricos."))

    # Rejeita sequências repetidas (CNPJs conhecidamente inválidos)
    if cnpj in INVALID_CNPJS:
        raise ValidationError(_("CNPJ inválido - sequência numérica não permitida."))

    # Calcula o primeiro dígito verificador
    def calculate_digit(cnpj_partial: str, weights: list) -> int:
        """Calcula um dígito verificador do CNPJ."""
        total = sum(int(digit) * weight for digit, weight in zip(cnpj_partial, weights))
        remainder = total % 11
        return 0 if remainder < 2 else 11 - remainder

    # Pesos para cálculo do primeiro dígito verificador
    weights_first = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    
    # Pesos para cálculo do segundo dígito verificador  
    weights_second = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]

    # Calcula os dígitos verificadores
    first_digit = calculate_digit(cnpj[:12], weights_first)
    second_digit = calculate_digit(cnpj[:12] + str(first_digit), weights_second)

    # Verifica se os dígitos calculados conferem com os informados
    if cnpj[12:14] != f"{first_digit}{second_digit}":
        raise ValidationError(_("CNPJ inválido - dígitos verificadores não conferem."))


def format_cnpj(value: str) -> str:
    """
    Formata um CNPJ para o padrão brasileiro XX.XXX.XXX/XXXX-XX.
    Retorna o valor original se não for um CNPJ válido.
    """
    if not value:
        return value
        
    cnpj = only_digits(value)
    
    # Só formata se tiver exatamente 14 dígitos
    if len(cnpj) != 14:
        return value
    
    return f"{cnpj[0:2]}.{cnpj[2:5]}.{cnpj[5:8]}/{cnpj[8:12]}-{cnpj[12:14]}"


def validate_cnpj_format(value: str) -> bool:
    """
    Verifica se o CNPJ está em formato válido (com ou sem máscara).
    Retorna True se válido, False caso contrário.
    """
    try:
        validate_cnpj(value)
        return True
    except ValidationError:
        return False
