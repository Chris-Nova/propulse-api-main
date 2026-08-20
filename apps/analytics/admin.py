from django.contrib import admin
from .models import ProjectAnalytics, MilestoneAnalytics, ClientAnalytics


@admin.register(ProjectAnalytics)
class ProjectAnalyticsAdmin(admin.ModelAdmin):
    list_display = ('project', 'user', 'completed_at', 'created_at', 'last_computed_at')
    list_filter = ('completed_at', 'created_at', 'last_computed_at')
    search_fields = ('project__name', 'user__email', 'user__first_name', 'user__last_name')
    ordering = ('-created_at',)
    readonly_fields = ('uuid', 'created_at', 'last_computed_at')
    
    fieldsets = (
        (None, {'fields': ('uuid', 'project', 'user')}),
        ('Analytics Data', {'fields': ('completed_at',)}),
        ('Timestamps', {'fields': ('created_at', 'last_computed_at')}),
    )


@admin.register(MilestoneAnalytics)
class MilestoneAnalyticsAdmin(admin.ModelAdmin):
    list_display = ('user', 'created_at', 'last_computed_at')
    list_filter = ('created_at', 'last_computed_at')
    search_fields = ('user__email', 'user__first_name', 'user__last_name')
    ordering = ('-created_at',)
    readonly_fields = ('uuid', 'created_at', 'last_computed_at')
    
    fieldsets = (
        (None, {'fields': ('uuid', 'user')}),
        ('Analytics Data', {'fields': ('previous_record', 'history')}),
        ('Timestamps', {'fields': ('created_at', 'last_computed_at')}),
    )


@admin.register(ClientAnalytics)
class ClientAnalyticsAdmin(admin.ModelAdmin):
    list_display = ('project', 'client', 'user', 'created_at', 'last_computed_at')
    list_filter = ('created_at', 'last_computed_at')
    search_fields = ('project__name', 'client__user__email', 'user__email')
    ordering = ('-created_at',)
    readonly_fields = ('uuid', 'created_at', 'last_computed_at')
    
    fieldsets = (
        (None, {'fields': ('uuid', 'project', 'client', 'user')}),
        ('Analytics Data', {'fields': ('history',)}),
        ('Timestamps', {'fields': ('created_at', 'last_computed_at')}),
    )
