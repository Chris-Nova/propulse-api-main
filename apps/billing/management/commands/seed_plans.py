from django.core.management.base import BaseCommand
from apps.billing.models import Plan


class Command(BaseCommand):
    help = 'Seed subscription plans from Pricing Model (2).md'

    def handle(self, *args, **options):
        # Plans data from Pricing Model (2).md
        plans_data = [
            {
                "name": "basic",
                "display_name": "Basic",
                "price": 16.00,
                "billing_unit": "per_company",
                "min_users": 1,
                "is_self_checkout_allowed": True,
                "trial_days": 0,
                "storage_allocated": 2147483648,  # 2GB
                "active_projects_allocated": "5",
                "active_projects_is_monthly": True,
                "admin_users_allocated": "1",
                "features": {
                    "active_projects": {
                        "text": "Max 5 projects/month or 60 projects/year, whichever comes first",
                        "supported": True
                    },
                    "archived_projects": {
                        "text": "Unlimited archived projects",
                        "supported": True
                    },
                    "milestone_tracking": {
                        "text": "Project creation and milestone tracking",
                        "supported": True
                    },
                    "client_project_view": {
                        "text": "Client-facing project view",
                        "supported": True
                    },
                    "client_updates": {
                        "text": "Automated client updates (email + in-app)",
                        "supported": True
                    },
                    "activity_logs": {
                        "text": "Activity logs",
                        "supported": True
                    },
                    "storage": {
                        "text": "File uploads (max 2 GB)",
                        "supported": True
                    },
                    "users": {
                        "text": "Single admin user",
                        "supported": True
                    },
                    "team_chat": {
                        "text": "Internal team chat",
                        "supported": False
                    },
                    "role_based_permissions": {
                        "text": "Role-based permissions",
                        "supported": False
                    }
                }
            },
            {
                "name": "pro",
                "display_name": "Pro",
                "price": 8.00,
                "billing_unit": "per_seat",
                "min_users": 2,  # Minimum 2 users required
                "is_self_checkout_allowed": True,
                "trial_days": 0,
                "storage_allocated": 53687091200,  # 50GB
                "active_projects_allocated": "unlimited",
                "active_projects_is_monthly": False,
                "admin_users_allocated": "1",
                "features": {
                    "active_projects": {
                        "text": "Unlimited active projects",
                        "supported": True
                    },
                    "archived_projects": {
                        "text": "Unlimited archived projects",
                        "supported": True
                    },
                    "milestone_tracking": {
                        "text": "Project creation and milestone tracking",
                        "supported": True
                    },
                    "client_project_view": {
                        "text": "Client-facing project view",
                        "supported": True
                    },
                    "client_updates": {
                        "text": "Automated client updates (email + in-app)",
                        "supported": True
                    },
                    "activity_logs": {
                        "text": "Activity logs",
                        "supported": True
                    },
                    "storage": {
                        "text": "Increased storage (max 50 GB)",
                        "supported": True
                    },
                    "project_rooms": {
                        "text": "Project rooms",
                        "supported": True
                    },
                    "team_chat": {
                        "text": "Internal team chat (per project)",
                        "supported": True
                    },
                    "cross_platform_messaging": {
                        "text": "Cross-project messaging",
                        "supported": True
                    },
                    "mentions_and_notifications": {
                        "text": "Mentions and notifications",
                        "supported": True
                    },
                    "role_based_permissions": {
                        "text": "Role-based permissions",
                        "supported": True
                    },
                    "client_approval_workflow": {
                        "text": "Client update approval workflow",
                        "supported": True
                    },
                    "support": {
                        "text": "Priority support",
                        "supported": True
                    }
                }
            },
            {
                "name": "enterprise",
                "display_name": "Enterprise",
                "price": 399.00,
                "billing_unit": "custom",  # Custom (contract-based)
                "min_users": 1,
                "is_self_checkout_allowed": False,  # Sales-assisted only
                "trial_days": 0,
                "storage_allocated": 53687091200,  # 50GB
                "active_projects_allocated": "unlimited",
                "active_projects_is_monthly": False,
                "admin_users_allocated": "unlimited",
                "features": {
                    "active_projects": {
                        "text": "Unlimited active projects",
                        "supported": True
                    },
                    "archived_projects": {
                        "text": "Unlimited archived projects",
                        "supported": True
                    },
                    "milestone_tracking": {
                        "text": "Project creation and milestone tracking",
                        "supported": True
                    },
                    "client_project_view": {
                        "text": "Client-facing project view",
                        "supported": True
                    },
                    "client_updates": {
                        "text": "Automated client updates (email + in-app)",
                        "supported": True
                    },
                    "activity_logs": {
                        "text": "Activity logs",
                        "supported": True
                    },
                    "storage": {
                        "text": "Increased storage (max 50 GB)",
                        "supported": True
                    },
                    "users": {
                        "text": "Unlimited users (fair-use)",
                        "supported": True
                    },
                    "project_rooms": {
                        "text": "Project rooms",
                        "supported": True
                    },
                    "team_chat": {
                        "text": "Internal team chat (per project)",
                        "supported": True
                    },
                    "cross_platform_messaging": {
                        "text": "Cross-project messaging",
                        "supported": True
                    },
                    "mentions_and_notifications": {
                        "text": "Mentions and notifications",
                        "supported": True
                    },
                    "role_based_permissions": {
                        "text": "Advanced permissions + audit logs",
                        "supported": True
                    },
                    "client_approval_workflow": {
                        "text": "Client update approval workflow",
                        "supported": True
                    },
                    "workspace": {
                        "text": "Multiple workspaces (by department or client)",
                        "supported": True
                    },
                    "white_labeling": {
                        "text": "White-labeling (logo, domain, client portal)",
                        "supported": True
                    },
                    "api_access": {
                        "text": "API access & integrations",
                        "supported": True
                    },
                    "onboarding_and_data_migration": {
                        "text": "Custom onboarding & data migration",
                        "supported": True
                    },
                    "support": {
                        "text": "SLA-backed support",
                        "supported": True
                    },
                    "account_manager": {
                        "text": "Dedicated account manager",
                        "supported": True
                    }
                }
            }
        ]

        for plan_data in plans_data:
            plan, created = Plan.objects.update_or_create(
                name=plan_data['name'],
                defaults={
                    'display_name': plan_data['display_name'],
                    'price': plan_data['price'],
                    'billing_unit': plan_data['billing_unit'],
                    'min_users': plan_data['min_users'],
                    'is_self_checkout_allowed': plan_data['is_self_checkout_allowed'],
                    'trial_days': plan_data['trial_days'],
                    'storage_allocated': plan_data.get('storage_allocated', 0),
                    'active_projects_allocated': plan_data.get('active_projects_allocated', 'unlimited'),
                    'active_projects_is_monthly': plan_data.get('active_projects_is_monthly', False),
                    'admin_users_allocated': plan_data.get('admin_users_allocated', 'unlimited'),
                    'features': plan_data['features'],
                    'is_active': True
                }
            )
            if created:
                self.stdout.write(
                    self.style.SUCCESS(f'Successfully created plan: {plan.display_name}')
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f'Updated plan: {plan.display_name}')
                )

        self.stdout.write(
            self.style.SUCCESS(f'Successfully seeded {len(plans_data)} plans')
        )
        self.stdout.write(
            self.style.SUCCESS('Note: 30-day trial is handled at subscription level, not as a separate plan')
        )
