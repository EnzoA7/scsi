from django.contrib import admin

from base.admin import TenantModelAdmin

from .models import Branch, InsuranceCompany


@admin.register(InsuranceCompany)
class InsuranceCompanyAdmin(TenantModelAdmin):
    list_display = ('name', 'cnpj', 'email', 'phone', 'is_active')
    list_filter = (*TenantModelAdmin.list_filter, 'is_active')
    search_fields = ('name', 'cnpj', 'contact_name', 'email')
    list_per_page = 50


@admin.register(Branch)
class BranchAdmin(TenantModelAdmin):
    list_display = ('name', 'is_active', 'updated_at')
    list_filter = (*TenantModelAdmin.list_filter, 'is_active')
    search_fields = ('name',)
    list_per_page = 50
