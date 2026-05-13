# Módulo Usuários - Bellagio Corretora

## Visão Geral
Sistema completo de gerenciamento de usuários com integração multi-tenant para a Corretora Bellagio.

## Funcionalidades
- ✅ Autenticação (login/logout/recuperação de senha)
- ✅ Gestão completa de usuários (CRUD)
- ✅ Perfil de usuário estendido
- ✅ Integração multi-tenant (por empresa)
- ✅ Dois grupos: Administradores e Clientes/Produtor de Café
- ✅ Interface Bootstrap 5 com tema escuro
- ✅ Auditoria automática (created_by/updated_by)

## Instalação

### 1. Adicionar ao INSTALLED_APPS
```python
# settings.py
INSTALLED_APPS = [
    # ... outros apps
    'usuarios',
]
```

### 2. Executar Migrações
```bash
python manage.py makemigrations usuarios
python manage.py migrate
```

### 3. Incluir URLs
```python
# urls.py principal
urlpatterns = [
    # ... outras URLs
    path('usuarios/', include('usuarios.urls')),
]
```

### 4. Configurar LOGIN_URL
```python
# settings.py
LOGIN_URL = '/usuarios/login/'
LOGIN_REDIRECT_URL = '/'  # ou sua URL de dashboard
```

## Uso

### Primeiro Acesso
1. Crie um superusuário: `python manage.py createsuperuser`
2. Acesse `/admin/` e crie uma Empresa
3. Crie um PerfilUsuario para o superusuário vinculando à empresa
4. Acesse `/usuarios/` para gerenciar usuários

### Grupos Automáticos
- **Administradores**: Acesso total ao sistema
- **Clientes / Produtor de Café**: Apenas próprio perfil

### URLs Principais
- `/usuarios/login/` - Login
- `/usuarios/` - Lista de usuários (admin)
- `/usuarios/perfil/` - Perfil do usuário logado
- `/usuarios/password/reset/` - Recuperar senha

## Integração Multi-tenant
O módulo usa o middleware existente para:
- Filtrar usuários por empresa corrente
- Definir empresa automaticamente ao criar usuários
- Auditoria automática (created_by/updated_by)