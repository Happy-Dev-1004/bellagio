# Portal do Produtor - Sistema Bellagio

## Visão Geral

O Portal do Produtor é uma interface exclusiva e moderna desenvolvida para produtores de café que utilizam os serviços da corretora Bellagio. A interface é otimizada para UX/UI moderna, objetiva e funcional.

## Características Principais

### Design Moderno
- **Interface Clean**: Apenas top bar, sem sidebar lateral
- **Paleta de Cores**: Tons de café premium com gradientes suaves
- **Responsivo**: Funciona perfeitamente em desktop, tablet e mobile
- **Animações Suaves**: Transições elegantes e interações fluidas

### Funcionalidades

#### Dashboard Principal
- **Visão Geral**: Estatísticas em tempo real da produção
- **Ações Rápidas**: Acesso direto às funcionalidades mais usadas
- **Atividade Recente**: Histórico das últimas entregas
- **Informações Importantes**: Prazos, condições e suporte

#### Controle de Acesso
- **Autenticação Obrigatória**: Apenas usuários logados
- **Perfil Específico**: Exclusivo para grupo "Clientes / Produtor de Café"
- **Redirecionamento Automático**: Produtores são direcionados automaticamente
- **Segurança**: Middleware personalizado para controle de acesso

## Estrutura Técnica

### Arquivos Principais

```
clientes/
├── templates/clientes/
│   ├── base_produtor.html          # Template base sem sidebar
│   └── produtor_dashboard.html     # Dashboard principal
├── middleware.py                   # Middleware de redirecionamento
└── views.py                       # Views do portal (ProdutorDashboardView)
```

### URLs
- `/clientes/produtor/` - Dashboard principal do produtor

## Como Funciona

### Fluxo de Acesso
1. **Login**: Usuário faz login no sistema
2. **Verificação**: Middleware verifica se é produtor
3. **Redirecionamento**: Se for produtor, redireciona automaticamente
4. **Dashboard**: Acesso ao portal exclusivo

### Middleware ProdutorRedirectMiddleware
- **Função**: Redireciona automaticamente produtores para sua área
- **Exceções**: URLs de logout, login, perfil e AJAX são ignoradas
- **Superuser**: Administradores não são redirecionados

### Decorator @produtor_required
- **Validação**: Verifica se usuário está no grupo correto
- **Segurança**: Bloqueia acesso não autorizado
- **Mensagens**: Informa sobre negação de acesso

## Configuração

### 1. Middleware (Ativo)
No `corretora/settings.py`:
```python
MIDDLEWARE = [
    # ... outros middlewares
    'clientes.middleware.ProdutorRedirectMiddleware',
    # ... outros middlewares
]
```

### 2. Grupos de Usuário
Certifique-se de que existe o grupo: **"Clientes / Produtor de Café"**

### 3. Vinculação Cliente-Usuário
- Usuários produtores devem ter um `Cliente` vinculado
- O campo `usuario` no model `Cliente` deve estar preenchido

## Funcionalidades do Dashboard

### Estatísticas em Tempo Real
- **Total de Entregas**: Número de entradas registradas
- **Sacas Entregues**: Quantidade total de sacas
- **Peso Total**: Soma do peso de todas as entregas
- **Valor Estimado**: Valor total estimado da produção

### Ações Rápidas
- **Nova Entrada**: Registrar nova entrega de café
- **Minhas Entregas**: Ver histórico completo
- **Simular Preço**: Calcular valor da produção
- **Cotações**: Acompanhar preços da bolsa

### Atividade Recente
- **Últimas 5 Entregas**: Lista das entregas mais recentes
- **Status Visual**: Badges coloridos para status
- **Detalhes Rápidos**: Data, tipo de café, quantidade

## Customização

### Cores e Tema
As cores estão definidas em CSS variables no `base_produtor.html`:
```css
:root {
    --coffee-primary: #6B4E37;
    --coffee-secondary: #8B6F47;
    --coffee-light: #A68B5B;
    --coffee-cream: #F8F5F2;
    /* ... outras cores */
}
```

### Responsividade
- **Mobile First**: Design adaptado para smartphones
- **Breakpoints**: Tablet (768px) e Desktop (992px+)
- **Flexível**: Grid system responsivo

## Integração com Sistema Existente

### Models Utilizados
- **Cliente**: Perfil do produtor
- **EntradaCafe**: Entregas de café
- **ItemEntradaCafe**: Itens das entregas
- **User**: Usuário do Django

### Compatibilidade
- **Multi-tenant**: Suporta múltiplas empresas
- **Auditoria**: Integrado com sistema de auditoria
- **Permissões**: Baseado em grupos do Django

## Melhorias Futuras

### Possíveis Funcionalidades
- **Notificações Push**: Alertas em tempo real
- **Relatórios PDF**: Geração de relatórios personalizados
- **Chat Suporte**: Sistema de mensagens integrado
- **Mobile App**: Aplicativo nativo complementar

### Otimizações
- **Cache**: Implementar cache para estatísticas
- **API REST**: Endpoints para aplicações móveis
- **PWA**: Progressive Web App para experiência mobile

## Suporte e Manutenção

### Logs e Debug
- Use `DEBUG=True` em desenvolvimento
- Middleware logga redirecionamentos
- Views incluem tratamento de erros

### Testes
- Testar com usuários de diferentes grupos
- Verificar responsividade em vários dispositivos
- Validar performance com muitos dados

### Monitoramento
- Acompanhar métricas de uso
- Verificar erros 404/500
- Monitorar tempo de carregamento

---

**Desenvolvido para Bellagio - Corretora de Café Premium**  
*Sistema moderno, seguro e intuitivo para produtores de café*