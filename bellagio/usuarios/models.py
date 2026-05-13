import io
import os

from django.core.files.base import ContentFile
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import RegexValidator
from empresas.models import Empresa
from PIL import Image


class PerfilUsuario(models.Model):
    """
    Perfil estendido para usuários com integração multi-tenant
    """
    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE,
        verbose_name='Usuário',
        related_name='perfil'
    )
    empresa = models.ForeignKey(
        Empresa,
        on_delete=models.CASCADE,
        verbose_name='Empresa'
    )
    
    # Campos extras do perfil
    foto = models.ImageField(
        'Foto de perfil',
        upload_to='avatars/',
        blank=True,
        null=True,
        help_text='Tamanho recomendado: 200×200px. Formatos: JPG, PNG.'
    )
    telefone = models.CharField(
        'Telefone',
        max_length=20,
        blank=True,
        validators=[
            RegexValidator(
                regex=r'^\(\d{2}\)\s\d{4,5}-\d{4}$',
                message='Telefone deve estar no formato: (11) 99999-9999'
            )
        ]
    )
    cargo = models.CharField(
        'Cargo',
        max_length=100,
        blank=True
    )
    recebe_notificacoes = models.BooleanField(
        'Recebe Notificações',
        default=True,
        help_text='Define se o usuário receberá notificações por e-mail'
    )
    
    # Auditoria
    created_at = models.DateTimeField('Criado em', auto_now_add=True)
    updated_at = models.DateTimeField('Atualizado em', auto_now=True)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='perfis_criados',
        verbose_name='Criado por'
    )
    updated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='perfis_atualizados',
        verbose_name='Atualizado por'
    )

    class Meta:
        verbose_name = 'Perfil de Usuário'
        verbose_name_plural = 'Perfis de Usuários'
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        # Se for uma atualização de foto, ela virá como um arquivo temporário/upload
        # Se for apenas um save do modelo (como no login), self.foto.file será o arquivo já no storage
        is_new_photo = False
        if self.foto:
            try:
                # No Django, se for um arquivo recém-upado, ele costuma não ter o atributo 'size' 
                # ou o file é de um tipo específico de upload.
                from django.core.files.uploadedfile import UploadedFile
                if isinstance(self.foto.file, UploadedFile):
                    is_new_photo = True
            except Exception:
                pass

        super().save(*args, **kwargs)

        if self.foto and is_new_photo:
            img = Image.open(self.foto)
            img = img.convert('RGB')
            img.thumbnail((600, 800), Image.LANCZOS)
            
            buffer = io.BytesIO()
            img.save(buffer, format='JPEG', quality=90)
            buffer.seek(0)
            
            # Pega apenas o nome do arquivo, sem o caminho (evita avatars/avatars/...)
            filename = os.path.basename(self.foto.name)
            
            self.foto.save(filename, ContentFile(buffer.getvalue()), save=False)
            super().save(update_fields=['foto'])

    def __str__(self):
        return f'{self.user.get_full_name()} - {self.empresa.nome_fantasia}'

    @property
    def grupo_principal(self):
        """Retorna o grupo principal do usuário"""
        grupos = self.user.groups.all()
        if grupos.filter(name='Administradores').exists():
            return 'Administradores'
        elif grupos.filter(name='Clientes / Produtor de Café').exists():
            return 'Clientes / Produtor de Café'
        return 'Sem Grupo'

    @property
    def is_administrador(self):
        """Verifica se o usuário é administrador"""
        return self.user.groups.filter(name='Administradores').exists()

    @property
    def is_cliente(self):
        """Verifica se o usuário é cliente/produtor"""
        return self.user.groups.filter(name='Clientes / Produtor de Café').exists()