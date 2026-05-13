#!/usr/bin/env python3
"""
Instala dependências necessárias para o sistema de agendamentos.
"""

import subprocess
import sys
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Instala dependências necessárias para o sistema de agendamentos'
    
    def handle(self, *args, **options):
        dependencies = [
            'tabulate',  # Para formatação de tabelas no scheduler_status
        ]
        
        self.stdout.write("📦 Instalando dependências do scheduler...")
        
        for dep in dependencies:
            try:
                self.stdout.write(f"   Instalando {dep}...")
                subprocess.check_call([
                    sys.executable, "-m", "pip", "install", dep
                ])
                self.stdout.write(f"   ✅ {dep} instalado com sucesso")
            except subprocess.CalledProcessError as e:
                self.stdout.write(f"   ❌ Erro ao instalar {dep}: {e}")
        
        self.stdout.write("✅ Instalação concluída!")