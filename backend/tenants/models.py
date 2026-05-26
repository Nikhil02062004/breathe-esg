from django.db import models
from django.contrib.auth.models import User
import uuid


class Tenant(models.Model):
    """
    A client company using the platform.
    All data is isolated by tenant — no row from one company
    can be queried by another. This is the top-level isolation unit.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255)
    slug = models.SlugField(unique=True)
    industry = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

    class Meta:
        ordering = ['name']


class TenantUser(models.Model):
    """
    Links a Django User to a Tenant with a role.
    An analyst can only see their own tenant's data.
    """
    ROLE_CHOICES = [
        ('ADMIN', 'Admin'),
        ('ANALYST', 'Analyst'),
        ('AUDITOR', 'Auditor'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='tenant_profile')
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='users')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='ANALYST')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.email} @ {self.tenant.name} ({self.role})"
