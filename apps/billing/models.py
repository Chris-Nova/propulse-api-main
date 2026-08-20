from django.db import models
from django.core.serializers.json import DjangoJSONEncoder
from django.utils import timezone
from django.conf import settings
import uuid
import json


class Plan(models.Model):
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    stripe_price_id = models.CharField(max_length=255, unique=True, null=True, blank=True, help_text="Stripe Price ID")
    stripe_product_id = models.CharField(max_length=255, unique=True, null=True, blank=True, help_text="Stripe Product ID")
    name = models.CharField(max_length=50, unique=True, help_text="Plan identifier (basic, pro, enterprise)")
    display_name = models.CharField(max_length=100, help_text="Display name (Basic, Pro, Enterprise)")
    price = models.DecimalField(max_digits=10, decimal_places=2, help_text="Price in USD")
    billing_unit = models.CharField(
        max_length=20,
        choices=[('per_company', 'Per Company'), ('per_seat', 'Per Seat'), ('custom', 'Custom (Contract-based)')],
        help_text="Billing unit: per_company, per_seat, or custom"
    )
    min_users = models.IntegerField(default=1, help_text="Minimum number of users required (e.g., Pro plan requires 2)")
    is_self_checkout_allowed = models.BooleanField(default=True, help_text="Whether this plan can be purchased via self-checkout")
    trial_days = models.IntegerField(default=0, help_text="Number of trial days (0 = no trial, 30 = 30-day trial)")
    storage_allocated = models.BigIntegerField(default=0, help_text="Storage allocated in bytes")
    active_projects_allocated = models.CharField(max_length=20, default='unlimited', help_text="Number of active projects allocated (or 'unlimited')")
    active_projects_is_monthly = models.BooleanField(default=False, help_text="Whether active projects quota is monthly")
    admin_users_allocated = models.CharField(max_length=20, default='unlimited', help_text="Number of admin users allocated (or 'unlimited')")
    features = models.JSONField(default=dict, encoder=DjangoJSONEncoder, help_text="Plan features configuration")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['price']

    def __str__(self):
        return self.display_name


class Subscription(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('cancelled', 'Cancelled'),
        ('inactive', 'Inactive'),
        ('past_due', 'Past Due'),
        ('trialing', 'Trialing'),
    ]

    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='subscription',
        help_text="User this subscription belongs to"
    )
    plan = models.ForeignKey(Plan, on_delete=models.SET_NULL, null=True, related_name='subscriptions')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='inactive')
    stripe_subscription_id = models.CharField(max_length=255, unique=True, null=True, blank=True, help_text="Stripe Subscription ID")
    stripe_customer_id = models.CharField(max_length=255, null=True, blank=True, help_text="Stripe Customer ID")
    stripe_payment_method = models.CharField(max_length=255, null=True, blank=True, help_text="Stripe Payment Method ID")
    is_trial = models.BooleanField(default=False)
    is_trial_expired = models.BooleanField(default=False, help_text="Whether the trial period has expired")
    start_date = models.DateTimeField(null=True, blank=True)
    end_date = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.email} - {self.plan.display_name if self.plan else 'No Plan'}"

    def is_active(self):
        """Check if subscription is currently active"""
        if self.status == 'active':
            if self.end_date and timezone.now() > self.end_date:
                return False
            return True
        return False


class Quota(models.Model):
    uuid = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    subscription = models.OneToOneField(
        Subscription,
        on_delete=models.CASCADE,
        related_name='quota',
        help_text="Subscription this quota belongs to"
    )
    storage_allocated = models.BigIntegerField(help_text="Storage allocated in bytes")
    storage_used = models.BigIntegerField(default=0, help_text="Storage used in bytes")
    active_projects_allocated = models.CharField(
        max_length=20,
        default='unlimited',
        help_text="Number of active projects allocated (or 'unlimited')"
    )
    active_projects_used = models.IntegerField(default=0, help_text="Number of active projects used")
    active_projects_is_monthly = models.BooleanField(default=False, help_text="Whether active projects quota is monthly")
    active_projects_month_usage = models.IntegerField(default=0, help_text="Monthly usage count for active projects")
    active_projects_year_usage = models.IntegerField(default=0, help_text="Yearly usage count for active projects")
    active_projects_month_reset_date = models.DateField(null=True, blank=True, help_text="Date when monthly quota resets")
    active_projects_year_reset_date = models.DateField(null=True, blank=True, help_text="Date when yearly quota resets")
    admin_users_allocated = models.CharField(
        max_length=20,
        default='unlimited',
        help_text="Number of admin users allocated (or 'unlimited')"
    )
    admin_users_used = models.IntegerField(default=0, help_text="Number of admin users used")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Quota for {self.subscription.user.email}"

    def can_create_project(self):
        """Check if user can create a new project based on quota
        For Basic plan: Max 5 projects/month or 60 projects/year, whichever comes first
        """
        if self.active_projects_allocated == 'unlimited':
            return True
        
        allocated = int(self.active_projects_allocated)
        
        # Check monthly quota if applicable
        if self.active_projects_is_monthly:
            from datetime import date, timedelta
            from calendar import monthrange
            
            # Reset monthly usage if reset date has passed
            if self.active_projects_month_reset_date:
                if date.today() > self.active_projects_month_reset_date:
                    self.active_projects_month_usage = 0
                    # Set next month's reset date
                    today = date.today()
                    days_in_month = monthrange(today.year, today.month)[1]
                    self.active_projects_month_reset_date = today + timedelta(days=days_in_month)
                    self.save()
            
            # Reset yearly usage if reset date has passed
            if self.active_projects_year_reset_date:
                if date.today() > self.active_projects_year_reset_date:
                    self.active_projects_year_usage = 0
                    # Set next year's reset date
                    today = date.today()
                    self.active_projects_year_reset_date = date(today.year + 1, today.month, today.day)
                    self.save()
            
            # For Basic plan: Check both monthly (5) and yearly (60) limits
            # Basic plan has allocated=5 (monthly) but also yearly limit of 60
            if allocated == 5:  # Basic plan
                # Check monthly limit (5 projects/month)
                if self.active_projects_month_usage >= 5:
                    return False
                # Check yearly limit (60 projects/year)
                if self.active_projects_year_usage >= 60:
                    return False
            else:
                # Other plans with monthly limits
                if self.active_projects_month_usage >= allocated:
                    return False
        
        # Check overall quota
        if self.active_projects_used >= allocated:
            return False
        
        return True

    def increment_project_usage(self):
        """Increment project usage counters"""
        self.active_projects_used += 1
        if self.active_projects_is_monthly:
            self.active_projects_month_usage += 1
            # Set reset date if not set
            if not self.active_projects_month_reset_date:
                from datetime import date, timedelta
                from calendar import monthrange
                today = date.today()
                days_in_month = monthrange(today.year, today.month)[1]
                self.active_projects_month_reset_date = today + timedelta(days=days_in_month)
            
            # For Basic plan, also track yearly usage
            if int(self.active_projects_allocated) == 5:  # Basic plan
                self.active_projects_year_usage += 1
                # Set yearly reset date if not set
                if not self.active_projects_year_reset_date:
                    today = date.today()
                    self.active_projects_year_reset_date = date(today.year + 1, today.month, today.day)
        self.save()
