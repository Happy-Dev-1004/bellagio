from django import template
from django.forms import BoundField
from empresas.validators import format_cnpj as format_cnpj_validator

register = template.Library()

@register.filter(name='add_class')
def add_class(field, css_class):
    """
    Add CSS class to form field widget
    Usage: {{ field|add_class:"form-control" }}
    """
    if isinstance(field, BoundField):
        # Create a copy of the widget attrs to avoid modifying the original
        widget_attrs = field.field.widget.attrs.copy()
        existing_classes = widget_attrs.get('class', '')
        
        if existing_classes:
            widget_attrs['class'] = f"{existing_classes} {css_class}"
        else:
            widget_attrs['class'] = css_class
            
        # Update the widget attrs
        field.field.widget.attrs.update(widget_attrs)
    return field


@register.filter(name='calculate_weight_per_bag')
def calculate_weight_per_bag(total_weight, quantity):
    """
    Calcula peso por saca.
    Usage: {{ item.peso_total_kg|calculate_weight_per_bag:item.quantidade_sacas }}
    """
    try:
        total = float(total_weight or 0)
        qty = float(quantity or 0)
        if qty > 0:
            return round(total / qty, 3)
        return 0
    except (ValueError, TypeError):
        return 0


@register.filter(name='format_cnpj')
def format_cnpj(value):
    """
    Formata um CNPJ para exibição
    Usage: {{ empresa.cnpj|format_cnpj }}
    """
    if not value:
        return ''
    return format_cnpj_validator(value)


@register.filter(name='mask_cnpj') 
def mask_cnpj(value):
    """
    Aplica máscara básica no CNPJ (primeiros dígitos ocultos)
    Usage: {{ empresa.cnpj|mask_cnpj }}
    """
    if not value:
        return ''
    
    formatted = format_cnpj_validator(value)
    if len(formatted) >= 18:  # CNPJ formatado completo
        # Exibe: **.***.***/**01-81
        return f"**.***.***/{formatted[11:]}"
    return formatted


@register.simple_tag
def cnpj_status_badge(cnpj):
    """
    Gera badge HTML indicando se o CNPJ é válido
    Usage: {% cnpj_status_badge empresa.cnpj %}
    """
    from empresas.validators import validate_cnpj_format
    
    if validate_cnpj_format(cnpj):
        return '<span class="badge bg-success"><i class="bi bi-check-circle me-1"></i>Válido</span>'
    else:
        return '<span class="badge bg-danger"><i class="bi bi-x-circle me-1"></i>Inválido</span>'