from django.db import models
from .middleware import get_current_empresa


class EmpresaQuerySet(models.QuerySet):
    def da_empresa(self, empresa=None):
        empresa = empresa or get_current_empresa()
        if not empresa:
            return self.none()
        return self.filter(empresa=empresa)


class EmpresaManager(models.Manager):
    def get_queryset(self):
        return EmpresaQuerySet(self.model, using=self._db)


    def da_empresa(self, empresa=None):
        return self.get_queryset().da_empresa(empresa)