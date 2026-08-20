from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User, CompanyProfile, Waitlist, UserCompanyMembership, EmailVerificationOTP, PasswordResetOTP

@admin.register(CompanyProfile)
class CompanyProfileAdmin(admin.ModelAdmin):
    list_display = ('company_name', 'company_username', 'industry')
    list_filter = ('industry',)
    search_fields = ('company_name', 'company_username', 'industry')
    ordering = ('company_name',)

@admin.register(Waitlist)
class WaitlistAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'industry', 'early_access', 'is_active', 'created_at')
    list_filter = ('industry', 'early_access', 'is_active', 'created_at')
    search_fields = ('name', 'email', 'industry')
    ordering = ('-created_at',)

@admin.register(UserCompanyMembership)
class UserCompanyMembershipAdmin(admin.ModelAdmin):
    list_display = ('user', 'company', 'role', 'is_active', 'joined_at')
    list_filter = ('role', 'is_active', 'joined_at')
    search_fields = ('user__email', 'company__company_name')
    ordering = ('-joined_at',)


@admin.register(EmailVerificationOTP)
class EmailVerificationOTPAdmin(admin.ModelAdmin):
    list_display = ('user', 'code', 'used', 'expires_at', 'attempts')
    list_filter = ('used',)
    search_fields = ('user__email', 'code')

@admin.register(PasswordResetOTP)
class PasswordResetOTPAdmin(admin.ModelAdmin):
    list_display = ('user', 'code', 'used', 'expires_at', 'attempts')
    list_filter = ('used',)
    search_fields = ('user__email', 'code')

@admin.register(User)
class UserAdmin(UserAdmin):
    model = User
    list_display = (
        'email', 'first_name', 'last_name', 'is_active', 'is_staff', 'is_email_verified', 'company'
    )
    list_filter = ('is_active', 'is_staff', 'is_email_verified', 'company')
    search_fields = ('email', 'first_name', 'last_name')
    ordering = ('-date_joined',)
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Personal info', {'fields': ('first_name', 'last_name', 'phone', 'company')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Status', {'fields': ('is_email_verified', 'phone_verified')}),
        ('Important dates', {'fields': ('last_login', 'date_joined')}),
        ('Auth', {'fields': ('auth_method', 'google_id')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'first_name', 'last_name', 'password1', 'password2', 'is_active', 'is_staff', 'is_superuser')
        }),
    )
    
    def get_queryset(self, request):
        """Show additional company memberships in admin"""
        return super().get_queryset(request).prefetch_related('company_memberships')
    
    def additional_companies(self, obj):
        """Display additional company memberships"""
        memberships = obj.company_memberships.filter(is_active=True)
        if memberships:
            return ", ".join([f"{m.company.company_name} ({m.role})" for m in memberships])
        return "None"
    additional_companies.short_description = "Additional Companies"
