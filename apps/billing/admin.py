from django.contrib import admin
from .models import Plan, Subscription, Quota


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ['display_name', 'name', 'price', 'billing_unit', 'is_active', 'created_at']
    list_filter = ['is_active', 'billing_unit']
    search_fields = ['name', 'display_name', 'stripe_price_id', 'stripe_product_id']
    readonly_fields = ['uuid', 'created_at', 'updated_at']


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ['user', 'plan', 'status', 'is_trial', 'start_date', 'end_date', 'created_at']
    list_filter = ['status', 'is_trial', 'plan']
    search_fields = ['user__email', 'stripe_subscription_id', 'stripe_customer_id']
    readonly_fields = ['uuid', 'created_at', 'updated_at']
    raw_id_fields = ['user', 'plan']


@admin.register(Quota)
class QuotaAdmin(admin.ModelAdmin):
    list_display = ['subscription', 'storage_allocated', 'storage_used', 'active_projects_allocated', 'active_projects_used']
    search_fields = ['subscription__user__email']
    readonly_fields = ['uuid', 'created_at', 'updated_at']
    raw_id_fields = ['subscription']
