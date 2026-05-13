"""
Testes para os validadores de CNPJ
"""
from django.test import TestCase
from django.core.exceptions import ValidationError
from empresas.validators import validate_cnpj, format_cnpj, validate_cnpj_format


class CNPJValidatorTestCase(TestCase):
    """Testes para validação de CNPJ"""

    def test_cnpj_validos(self):
        """Testa CNPJs válidos conhecidos"""
        cnpjs_validos = [
            "11.222.333/0001-81",  # CNPJ formatado válido
            "11222333000181",      # CNPJ sem formatação válido
            "60.746.948/0001-12",  # CNPJ real da Apple Brasil
        ]
        
        for cnpj in cnpjs_validos:
            with self.subTest(cnpj=cnpj):
                try:
                    validate_cnpj(cnpj)
                except ValidationError:
                    self.fail(f"CNPJ válido {cnpj} foi rejeitado")

    def test_cnpj_invalidos(self):
        """Testa CNPJs inválidos"""
        cnpjs_invalidos = [
            "11.222.333/0001-82",  # Dígito verificador errado
            "00000000000000",      # Sequência de zeros
            "11111111111111",      # Sequência repetida
            "123456789012",        # Menos de 14 dígitos
            "1234567890123456",    # Mais de 14 dígitos
            "",                    # Vazio
            "11.222.333/0001-00",  # Dígitos verificadores errados
        ]
        
        for cnpj in cnpjs_invalidos:
            with self.subTest(cnpj=cnpj):
                with self.assertRaises(ValidationError):
                    validate_cnpj(cnpj)

    def test_format_cnpj(self):
        """Testa formatação de CNPJ"""
        test_cases = [
            ("11222333000181", "11.222.333/0001-81"),
            ("11.222.333/0001-81", "11.222.333/0001-81"),  # Já formatado
            ("1122233300018", "1122233300018"),  # Inválido - retorna original
            ("", ""),  # Vazio
        ]
        
        for input_cnpj, expected in test_cases:
            with self.subTest(input_cnpj=input_cnpj):
                result = format_cnpj(input_cnpj)
                self.assertEqual(result, expected)

    def test_validate_cnpj_format(self):
        """Testa função de verificação de formato"""
        self.assertTrue(validate_cnpj_format("11.222.333/0001-81"))
        self.assertTrue(validate_cnpj_format("11222333000181"))
        self.assertFalse(validate_cnpj_format("11111111111111"))
        self.assertFalse(validate_cnpj_format("123"))
        self.assertFalse(validate_cnpj_format(""))

    def test_cnpj_com_caracteres_especiais(self):
        """Testa CNPJ com caracteres especiais que devem ser removidos"""
        cnpj_com_espacos = " 11.222.333/0001-81 "
        cnpj_com_letras = "11a222b333c0001d81"
        
        # Deve funcionar removendo caracteres não numéricos
        try:
            validate_cnpj(cnpj_com_espacos)
        except ValidationError:
            self.fail("CNPJ com espaços deveria ser aceito")
            
        # Caracteres não numéricos devem ser removidos
        with self.assertRaises(ValidationError):
            validate_cnpj(cnpj_com_letras)  # Vai dar erro pois não terá 14 dígitos