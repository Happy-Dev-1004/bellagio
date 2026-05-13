#!/usr/bin/env python3
"""
Comando para configurar cache table no Render
"""

from django.core.management.base import BaseCommand
from django.core.management import call_command


class Command(BaseCommand):
    help = 'Configura cache table para Render'
    
    def handle(self, *args, **options):
        """Configura cache table."""
        try:
            self.stdout.write("🔧 Criando tabela de cache para Render...")
            call_command('createcachetable')
            self.stdout.write("✅ Cache table criada com sucesso!")
            
        except Exception as e:
            self.stdout.write(f"❌ Erro ao criar cache table: {e}")
            raise