"""Print a fresh set-password invite link for an admin account.

Usage:
    python manage.py create_admin_invite abhimd14@gmail.com

Useful when the super admin password must be reset without email delivery:
the previous password stops working for panel access only after the invite
is consumed... (the link itself is the credential, so keep it private and
let it expire after use — it is single-use once a password is set).
"""
from django.core.management.base import BaseCommand, CommandError

from core.models import AdminProfile
from core.services.admin_panel import generate_invite, invite_path


class Command(BaseCommand):
    help = "Generate a one-time set-password invite link for an admin email."

    def add_arguments(self, parser):
        parser.add_argument('email', help='Admin account email')

    def handle(self, *args, **options):
        email = options['email'].strip().lower()
        admin_profile = (
            AdminProfile.objects.filter(email__iexact=email, is_active=True).first()
        )
        if admin_profile is None:
            raise CommandError(f"No active admin account for {email}.")
        raw_token = generate_invite(admin_profile)
        self.stdout.write("Invite link (valid 7 days, single use):")
        self.stdout.write(invite_path(raw_token))
