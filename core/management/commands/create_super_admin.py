"""Bootstrap the (single) Super Admin account.

Usage:
    python manage.py create_super_admin --email abhimd14@gmail.com

The password is prompted interactively (never accepted as a CLI argument,
so it does not end up in shell history or process listings). Re-running with
--reset-password rotates the password of an existing super admin.
"""
from getpass import getpass

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as PasswordValidationError
from django.core.management.base import BaseCommand, CommandError

from core.models import AdminProfile
from core.services.admin_panel import _unique_username


class Command(BaseCommand):
    help = "Create the Super Admin account for the admin panel."

    def add_arguments(self, parser):
        parser.add_argument('--email', default='abhimd14@gmail.com',
                            help='Super admin email (default: abhimd14@gmail.com)')
        parser.add_argument('--name', default='', help='Optional display name')
        parser.add_argument('--reset-password', action='store_true',
                            help='Reset the password if the super admin already exists')

    def handle(self, *args, **options):
        email = options['email'].strip().lower()
        existing = AdminProfile.objects.filter(email__iexact=email).first()
        if existing is not None and existing.role != 'SUPER_ADMIN':
            raise CommandError(f"{email} is already an Admin account, not the Super Admin.")
        if existing is not None and not options['reset_password']:
            raise CommandError(
                f"Super admin {email} already exists. Use --reset-password to rotate the password."
            )

        password = getpass('New super admin password: ')
        if getpass('Confirm password: ') != password:
            raise CommandError('Passwords do not match.')
        try:
            validate_password(password)
        except PasswordValidationError as exc:
            raise CommandError(' '.join(exc.messages))

        if existing is not None:
            user = existing.user
            admin_profile = existing
        else:
            user = User.objects.create_user(
                username=_unique_username(email), email=email, password=None,
            )
            admin_profile = AdminProfile.objects.create(
                user=user, email=email, display_name=options['name'].strip(),
                role='SUPER_ADMIN', is_active=True,
            )

        user.email = email
        user.is_staff = True
        user.is_superuser = True
        user.is_active = True
        user.set_password(password)
        user.save()
        admin_profile.is_active = True
        admin_profile.invite_token_hash = ''
        admin_profile.invite_expires_at = None
        if options['name']:
            admin_profile.display_name = options['name'].strip()
        admin_profile.save(update_fields=['is_active', 'invite_token_hash', 'invite_expires_at', 'display_name', 'updated_at'])

        # Admin accounts carry no tutor/guardian role; panel access is by AdminProfile.
        profile = getattr(user, 'profile', None)
        if profile is not None and profile.role:
            profile.role = ''
            profile.save(update_fields=['role'])

        self.stdout.write(self.style.SUCCESS(f"Super admin ready: {email}"))
        self.stdout.write("Sign in at /admin-login/ with this email and password.")
