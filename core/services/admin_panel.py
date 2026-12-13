"""Admin panel services: admin accounts/invites, bans, tickets, and audit logging."""
from __future__ import annotations

import hashlib
import re
import secrets
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from core.models import (
    AdminActivityLog,
    AdminProfile,
    GuardianProfile,
    Notification,
    Profile,
    SupportTicket,
    TicketImage,
    TicketUpdate,
    TutorProfile,
)

INVITE_TTL_DAYS = 7


def get_admin_profile(user) -> AdminProfile | None:
    """Return the active AdminProfile for a user, or None (panel access gate)."""
    if user is None or not getattr(user, 'is_authenticated', False) or not user.is_active:
        return None
    try:
        profile = user.admin_profile
    except AdminProfile.DoesNotExist:
        return None
    if not profile.is_active:
        return None
    return profile


def _notify(recipient, kind: str, title: str, body: str = '', target_url: str = '') -> Notification:
    return Notification.objects.create(
        recipient=recipient,
        kind=kind,
        title=title[:160],
        body=body[:255],
        target_url=target_url[:255],
    )


def log_activity(admin_profile: AdminProfile, action: str, target_type: str = '',
                 target_id=None, target_label: str = '', reason: str = '',
                 metadata: dict | None = None) -> AdminActivityLog:
    """Append an immutable audit-log row for an admin action."""
    return AdminActivityLog.objects.create(
        admin=admin_profile,
        admin_email_snapshot=admin_profile.email,
        admin_role_snapshot=admin_profile.role,
        action=action,
        target_type=target_type,
        target_id=target_id,
        target_label=(target_label or '')[:255],
        reason=reason or '',
        metadata=metadata or {},
    )


def _unique_username(email: str) -> str:
    base = re.sub(r'[^a-zA-Z0-9_.-]+', '_', email.split('@')[0]).strip('._') or 'admin'
    base = base[:24]
    username = base
    counter = 1
    while User.objects.filter(username__iexact=username).exists():
        counter += 1
        suffix = str(counter)
        username = base[:24 - len(suffix)] + suffix
    return username


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode('utf-8')).hexdigest()


def generate_invite(admin_profile: AdminProfile) -> str:
    """Create a fresh invite token for an admin profile; returns the raw token."""
    raw_token = secrets.token_urlsafe(32)
    admin_profile.invite_token_hash = _hash_token(raw_token)
    admin_profile.invite_expires_at = timezone.now() + timedelta(days=INVITE_TTL_DAYS)
    admin_profile.save(update_fields=['invite_token_hash', 'invite_expires_at', 'updated_at'])
    return raw_token


def invite_path(raw_token: str) -> str:
    return reverse('admin_invite_accept', kwargs={'token': raw_token})


def _send_invite_email(admin_profile: AdminProfile, absolute_url: str) -> bool:
    try:
        send_mail(
            subject=_("You're invited as an admin on FindMyHomeTutor"),
            message=_(
                "Hello %(name)s,\n\n"
                "You have been added as an admin on FindMyHomeTutor.\n"
                "Open the link below within 7 days to set your password and sign in:\n\n%(url)s\n"
            ) % {'name': admin_profile.display_name or admin_profile.email, 'url': absolute_url},
            from_email=None,
            recipient_list=[admin_profile.email],
            fail_silently=True,
        )
        return True
    except Exception:
        return False


@transaction.atomic
def create_admin_account(super_admin: AdminProfile, email: str, display_name: str = '',
                         role: str = 'ADMIN', request=None):
    """Create (or link) an admin account and issue an invite.

    Returns (admin_profile, raw_token, email_sent). Raises ValueError with a
    translatable message when the email already belongs to an admin.
    """
    email = (email or '').strip().lower()
    if AdminProfile.objects.filter(email__iexact=email).exists():
        raise ValueError(_("This email already belongs to an admin account."))

    user = User.objects.filter(email__iexact=email).order_by('id').first()
    if user is None:
        user = User.objects.create_user(
            username=_unique_username(email),
            email=email,
            password=None,
        )
    user.email = email
    user.is_staff = True
    user.is_superuser = (role == 'SUPER_ADMIN')
    user.is_active = True
    if not user.has_usable_password():
        user.set_unusable_password()
    user.save(update_fields=['email', 'is_staff', 'is_superuser', 'is_active', 'password'])

    # Admin accounts are a separate identity type: never give them a tutor/guardian role.
    profile = getattr(user, 'profile', None)
    if profile is not None and not profile.role:
        pass  # role stays blank; panel access comes from AdminProfile only
    elif profile is not None and profile.role:
        # A linked tutor/guardian account keeps its marketplace role; panel
        # access is still governed solely by the AdminProfile row.
        pass

    admin_profile = AdminProfile.objects.create(
        user=user,
        email=email,
        display_name=(display_name or '').strip()[:150],
        role=role,
        is_active=True,
        invited_by=super_admin,
    )
    raw_token = generate_invite(admin_profile)
    log_activity(
        super_admin, 'ADD_ADMIN', 'AdminProfile', admin_profile.id,
        target_label=email, metadata={'role': role},
    )

    email_sent = False
    if request is not None:
        absolute_url = request.build_absolute_uri(invite_path(raw_token))
        email_sent = _send_invite_email(admin_profile, absolute_url)
    return admin_profile, raw_token, email_sent


def verify_invite_token(raw_token: str) -> AdminProfile | None:
    """Resolve an invite token to its admin profile if still valid."""
    if not raw_token:
        return None
    profile = (
        AdminProfile.objects.select_related('user')
        .filter(invite_token_hash=_hash_token(raw_token), is_active=True)
        .first()
    )
    if profile is None or not profile.user.is_active:
        return None
    if profile.invite_expires_at is None or profile.invite_expires_at <= timezone.now():
        return None
    return profile


def resend_invite(super_admin: AdminProfile, admin_profile: AdminProfile, request=None):
    """Issue a fresh invite token (used by the superadmin dashboard)."""
    raw_token = generate_invite(admin_profile)
    log_activity(
        super_admin, 'RESEND_INVITE', 'AdminProfile', admin_profile.id,
        target_label=admin_profile.email,
    )
    email_sent = False
    if request is not None:
        absolute_url = request.build_absolute_uri(invite_path(raw_token))
        email_sent = _send_invite_email(admin_profile, absolute_url)
    return raw_token, email_sent


@transaction.atomic
def set_admin_inactive(super_admin: AdminProfile, target: AdminProfile) -> None:
    target.is_active = False
    target.invite_token_hash = ''
    target.invite_expires_at = None
    target.save(update_fields=['is_active', 'invite_token_hash', 'invite_expires_at', 'updated_at'])
    target.user.is_active = False
    target.user.save(update_fields=['is_active'])
    log_activity(super_admin, 'DEACTIVATE_ADMIN', 'AdminProfile', target.id, target_label=target.email)


@transaction.atomic
def set_admin_active(super_admin: AdminProfile, target: AdminProfile) -> None:
    target.is_active = True
    target.save(update_fields=['is_active', 'updated_at'])
    target.user.is_active = True
    target.user.save(update_fields=['is_active'])
    log_activity(super_admin, 'REACTIVATE_ADMIN', 'AdminProfile', target.id, target_label=target.email)


def compute_ban_until(duration: str, custom_days=None):
    """Translate a ban-form duration choice into an expiry datetime (None = permanent)."""
    if duration == 'CUSTOM' and custom_days:
        return timezone.now() + timedelta(days=int(custom_days))
    days = {'7': 7, '30': 30, '90': 90}.get(duration or '')
    if days:
        return timezone.now() + timedelta(days=days)
    return None


@transaction.atomic
def ban_tutor(admin_profile: AdminProfile, tutor_profile: TutorProfile, reason: str, until) -> None:
    tutor_profile.is_banned = True
    tutor_profile.ban_reason = (reason or '')[:255]
    tutor_profile.ban_until = until
    tutor_profile.banned_by = admin_profile
    tutor_profile.banned_at = timezone.now()
    tutor_profile.save(update_fields=['is_banned', 'ban_reason', 'ban_until', 'banned_by', 'banned_at'])
    log_activity(
        admin_profile, 'BAN_TUTOR', 'TutorProfile', tutor_profile.id,
        target_label=tutor_profile.profile.user.username, reason=reason,
        metadata={'ban_until': until.isoformat() if until else None},
    )
    _notify(
        tutor_profile.profile.user, 'BAN',
        _("Your tutor account has been banned"),
        (reason or _("Contact support for details."))[:255],
        reverse('dashboard_dispatch'),
    )


@transaction.atomic
def unban_tutor(admin_profile: AdminProfile, tutor_profile: TutorProfile) -> None:
    reason = tutor_profile.ban_reason
    tutor_profile.is_banned = False
    tutor_profile.ban_reason = ''
    tutor_profile.ban_until = None
    tutor_profile.banned_by = None
    tutor_profile.banned_at = None
    tutor_profile.save(update_fields=['is_banned', 'ban_reason', 'ban_until', 'banned_by', 'banned_at'])
    log_activity(
        admin_profile, 'UNBAN_TUTOR', 'TutorProfile', tutor_profile.id,
        target_label=tutor_profile.profile.user.username, reason=reason,
    )
    _notify(
        tutor_profile.profile.user, 'UNBAN',
        _("Your tutor account ban has been lifted"),
        _("You can apply for tuition jobs again."),
        reverse('dashboard_dispatch'),
    )


@transaction.atomic
def ban_guardian(admin_profile: AdminProfile, guardian_profile: GuardianProfile, reason: str, until) -> None:
    guardian_profile.is_banned = True
    guardian_profile.ban_reason = (reason or '')[:255]
    guardian_profile.ban_until = until
    guardian_profile.banned_by = admin_profile
    guardian_profile.banned_at = timezone.now()
    guardian_profile.save(update_fields=['is_banned', 'ban_reason', 'ban_until', 'banned_by', 'banned_at'])
    log_activity(
        admin_profile, 'BAN_GUARDIAN', 'GuardianProfile', guardian_profile.id,
        target_label=guardian_profile.profile.user.username, reason=reason,
        metadata={'ban_until': until.isoformat() if until else None},
    )
    _notify(
        guardian_profile.profile.user, 'BAN',
        _("Your guardian account has been banned"),
        (reason or _("Contact support for details."))[:255],
        reverse('dashboard_dispatch'),
    )


@transaction.atomic
def unban_guardian(admin_profile: AdminProfile, guardian_profile: GuardianProfile) -> None:
    reason = guardian_profile.ban_reason
    guardian_profile.is_banned = False
    guardian_profile.ban_reason = ''
    guardian_profile.ban_until = None
    guardian_profile.banned_by = None
    guardian_profile.banned_at = None
    guardian_profile.save(update_fields=['is_banned', 'ban_reason', 'ban_until', 'banned_by', 'banned_at'])
    log_activity(
        admin_profile, 'UNBAN_GUARDIAN', 'GuardianProfile', guardian_profile.id,
        target_label=guardian_profile.profile.user.username, reason=reason,
    )
    _notify(
        guardian_profile.profile.user, 'UNBAN',
        _("Your guardian account ban has been lifted"),
        _("You can post tuition jobs again."),
        reverse('dashboard_dispatch'),
    )


def _super_admin_users():
    return User.objects.filter(admin_profile__role='SUPER_ADMIN', admin_profile__is_active=True, is_active=True)


@transaction.atomic
def create_ticket(reporter: Profile, target_type: str, category: str, description: str,
                  target_profile: Profile | None = None, target_post=None, files=None) -> SupportTicket:
    ticket = SupportTicket.objects.create(
        reporter=reporter,
        reporter_role=reporter.role,
        target_type=target_type,
        target_profile=target_profile if target_type == 'USER' else None,
        target_post=target_post if target_type == 'POST' else None,
        category=category,
        description=description,
    )
    for uploaded in (files or []):
        TicketImage.objects.create(
            ticket=ticket,
            image=uploaded,
            original_name=(getattr(uploaded, 'name', '') or '')[:255],
            uploaded_by=reporter,
        )
    TicketUpdate.objects.create(
        ticket=ticket, author=None, author_kind='SYSTEM',
        body=_("Ticket created. Our admin team will review it and post updates here."),
    )
    for admin_user in _super_admin_users():
        _notify(
            admin_user, 'TICKET',
            _("New report ticket %(code)s") % {'code': ticket.code},
            ticket.description[:255],
            reverse('admin_panel_ticket_detail', kwargs={'ticket_id': ticket.id}),
        )
    return ticket


def add_ticket_update(ticket: SupportTicket, author_user, author_kind: str, body: str,
                      is_internal: bool = False) -> TicketUpdate:
    update = TicketUpdate.objects.create(
        ticket=ticket, author=author_user, author_kind=author_kind,
        body=body[:2000], is_internal=is_internal,
    )
    if not is_internal:
        if author_kind in ('ADMIN', 'SYSTEM'):
            _notify(
                ticket.reporter.user, 'TICKET',
                _("Update on your report %(code)s") % {'code': ticket.code},
                body[:255],
                reverse('report_detail', kwargs={'ticket_id': ticket.id}),
            )
        elif author_kind == 'REPORTER':
            recipients = set()
            if ticket.assigned_admin_id:
                recipients.add(ticket.assigned_admin.user)
            recipients.update(_super_admin_users())
            for recipient in recipients:
                _notify(
                    recipient, 'TICKET',
                    _("New reply on report %(code)s") % {'code': ticket.code},
                    body[:255],
                    reverse('admin_panel_ticket_detail', kwargs={'ticket_id': ticket.id}),
                )
    return update


@transaction.atomic
def set_ticket_status(admin_profile: AdminProfile, ticket: SupportTicket, new_status: str) -> None:
    old_status = ticket.status
    ticket.status = new_status
    if new_status in ('RESOLVED', 'DISMISSED'):
        ticket.resolved_by = admin_profile
        ticket.resolved_at = timezone.now()
    else:
        ticket.resolved_by = None
        ticket.resolved_at = None
    ticket.save(update_fields=['status', 'resolved_by', 'resolved_at', 'updated_at'])
    log_activity(
        admin_profile, 'TICKET_STATUS_CHANGE', 'SupportTicket', ticket.id,
        target_label=ticket.code, metadata={'from': old_status, 'to': new_status},
    )
    add_ticket_update(
        ticket, admin_profile.user, 'SYSTEM',
        _("Status changed to %(status)s.") % {'status': ticket.get_status_display()},
    )
