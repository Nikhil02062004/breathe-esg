from rest_framework import serializers
from .models import Tenant, TenantUser


class TenantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = ['id', 'name', 'slug', 'industry', 'created_at']


class TenantUserSerializer(serializers.ModelSerializer):
    tenant = TenantSerializer(read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)
    email = serializers.CharField(source='user.email', read_only=True)

    class Meta:
        model = TenantUser
        fields = ['id', 'username', 'email', 'tenant', 'role']
