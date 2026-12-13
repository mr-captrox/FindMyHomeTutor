"""Custom admin panel (super admin + admins) and report-ticket views."""
from __future__ import annotations

from functools import wraps
from mimetypes import guess_type

from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm, SetPasswordForm
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from .forms import (
    AddAdminForm,
    AdminGuardianEditForm,
    AdminJobPostForm,
    AdminLoginForm,
    AdminTutorEditForm,
    BanForm,
    ReportForm,
    TicketReplyForm,
    validate_ticket_images,
)
from .models import (
    AdminActivityLog,
    AdminProfile,
    GuardianProfile,
    Profile,
    SupportTicket,
    TicketImage,
    TutorProfile,
    TuitionJobPost,
)
from .services import admin_panel as panel
from .services.matchmaking import create_notification
from .views import _forbidden, _require_profile


def _admin_or_none(request):
    return panel.get_admin_profile(request.user)


def admin_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        admin_profile = _admin_or_none(request)
        if admin_profile is None:
            return _forbidden(request, _("Access Denied: Admin sign-in required."))
        return view_func(request, admin_profile, *args, **kwargs)
    return wrapper


def superadmin_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        admin_profile = _admin_or_none(request)
        if admin_profile is None or not admin_profile.is_super_admin:
            return _forbidden(request, _("Access Denied: Super admin only."))
        return view_func(request, admin_profile, *args, **kwargs)
    return wrapper


# ── Authentication ───────────────────────────────────────────────────────────

def admin_login_view(request):
    if _admin_or_none(request) is not None:
        return redirect('admin_panel_home')
    form = AdminLoginForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        email = form.cleaned_data['email'].strip().lower()
        password = form.cleaned_data['password']
        admin_profile = (
            AdminProfile.objects.select_related('user')
            .filter(email__iexact=email, is_active=True)
            .first()
        )
        user = None
        if admin_profile is not None:
            from django.contrib.auth import authenticate
            user = authenticate(request, username=admin_profile.user.username, password=password)
        if user is not None and user.is_active and admin_profile.is_active:
            login(request, user)
            admin_profile.last_login_at = timezone.now()
            admin_profile.save(update_fields=['last_login_at', 'updated_at'])
            panel.log_activity(admin_profile, 'LOGIN', 'AdminProfile', admin_profile.id,
                                 target_label=admin_profile.email)
            return redirect('admin_panel_home')
        messages.error(request, _("Invalid email or password, or this account is not an active admin."))
    return render(request, 'admin_panel/admin_login.html', {'form': form})


@require_POST
def admin_logout_view(request):
    logout(request)
    return redirect('admin_login')


def admin_invite_accept_view(request, token):
    admin_profile = panel.verify_invite_token(token)
    if admin_profile is None:
        return render(
            request, 'admin_panel/invite_accept.html',
            {'invalid': True}, status=403,
        )
    form = SetPasswordForm(admin_profile.user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        form.save()
        admin_profile.invite_token_hash = ''
        admin_profile.invite_expires_at = None
        admin_profile.last_login_at = timezone.now()
        admin_profile.save(update_fields=['invite_token_hash', 'invite_expires_at', 'last_login_at', 'updated_at'])
        panel.log_activity(admin_profile, 'PASSWORD_CHANGE', 'AdminProfile', admin_profile.id,
                           target_label=admin_profile.email, reason=_("Initial password set from invite"))
        login(request, admin_profile.user, backend='django.contrib.auth.backends.ModelBackend')
        messages.success(request, _("Welcome! Your admin password has been set."))
        return redirect('admin_panel_home')
    return render(request, 'admin_panel/invite_accept.html', {'form': form, 'invalid': False})


@admin_required
def admin_password_change_view(request, admin_profile):
    form = PasswordChangeForm(request.user, request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save()
        update_session_auth_hash(request, user)
        panel.log_activity(admin_profile, 'PASSWORD_CHANGE', 'AdminProfile', admin_profile.id,
                           target_label=admin_profile.email)
        messages.success(request, _("Your password has been changed."))
        return redirect('admin_panel_home')
    return render(request, 'admin_panel/password_change.html',
                  {'form': form, 'admin_profile': admin_profile})


# ── Panel home ───────────────────────────────────────────────────────────────

def _currently_banned_qs(model):
    now = timezone.now()
    return model.objects.filter(is_banned=True).filter(
        Q(ban_until__isnull=True) | Q(ban_until__gt=now)
    )


@admin_required
def panel_home_view(request, admin_profile):
    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    recent_tickets = (
        SupportTicket.objects.select_related('reporter__user', 'target_profile__user', 'target_post', 'assigned_admin__user')
        .order_by('-updated_at')[:8]
    )
    activity_qs = AdminActivityLog.objects.select_related('admin__user')
    if not admin_profile.is_super_admin:
        activity_qs = activity_qs.filter(admin=admin_profile)
    context = {
        'admin_profile': admin_profile,
        'open_tickets_count': SupportTicket.objects.filter(status='OPEN').count(),
        'in_review_count': SupportTicket.objects.filter(status='IN_REVIEW').count(),
        'resolved_today_count': SupportTicket.objects.filter(status='RESOLVED', resolved_at__gte=today_start).count(),
        'banned_tutors_count': _currently_banned_qs(TutorProfile).count(),
        'banned_guardians_count': _currently_banned_qs(GuardianProfile).count(),
        'admins_count': AdminProfile.objects.filter(is_active=True).count() if admin_profile.is_super_admin else None,
        'recent_tickets': recent_tickets,
        'recent_activity': activity_qs[:10],
    }
    return render(request, 'admin_panel/home.html', context)


# ── Super admin: manage admins ───────────────────────────────────────────────

@superadmin_required
def manage_admins_view(request, admin_profile):
    invite_path_value = None
    invite_email = None
    if request.method == 'POST':
        action = request.POST.get('action', 'add')
        if action == 'add':
            form = AddAdminForm(request.POST)
            if form.is_valid():
                try:
                    _created, raw_token, _sent = panel.create_admin_account(
                        admin_profile,
                        email=form.cleaned_data['email'],
                        display_name=form.cleaned_data.get('display_name', ''),
                        role='ADMIN',
                        request=request,
                    )
                except ValueError as exc:
                    messages.error(request, str(exc))
                else:
                    request.session['invite_path'] = panel.invite_path(raw_token)
                    request.session['invite_email'] = form.cleaned_data['email']
                    messages.success(request, _("Admin added. Share the one-time invite link below (also sent by email when mail is configured)."))
                    return redirect('admin_panel_admins')
        else:
            target = get_object_or_404(AdminProfile, id=request.POST.get('admin_id'))
            if target.id == admin_profile.id:
                messages.error(request, _("You cannot deactivate your own super admin account."))
            elif action == 'deactivate':
                panel.set_admin_inactive(admin_profile, target)
                messages.success(request, _("Admin deactivated."))
                return redirect('admin_panel_admins')
            elif action == 'reactivate':
                panel.set_admin_active(admin_profile, target)
                messages.success(request, _("Admin reactivated."))
                return redirect('admin_panel_admins')
            elif action == 'resend':
                raw_token, _sent = panel.resend_invite(admin_profile, target, request=request)
                request.session['invite_path'] = panel.invite_path(raw_token)
                request.session['invite_email'] = target.email
                messages.success(request, _("New invite link generated."))
                return redirect('admin_panel_admins')
    else:
        form = AddAdminForm()

    invite_path_value = request.session.pop('invite_path', None)
    invite_email = request.session.pop('invite_email', None)
    admins = AdminProfile.objects.select_related('user', 'invited_by__user').order_by('role', 'email')
    return render(request, 'admin_panel/admins.html', {
        'admin_profile': admin_profile,
        'form': form if request.method == 'POST' else AddAdminForm(),
        'admins': admins,
        'invite_path': invite_path_value,
        'invite_email': invite_email,
    })


@admin_required
def activity_log_view(request, admin_profile):
    qs = AdminActivityLog.objects.select_related('admin__user').order_by('-id')
    if not admin_profile.is_super_admin:
        qs = qs.filter(admin=admin_profile)
    action_filter = request.GET.get('action', '').strip()
    query = request.GET.get('q', '').strip()
    if action_filter:
        qs = qs.filter(action=action_filter)
    if query:
        qs = qs.filter(
            Q(admin_email_snapshot__icontains=query)
            | Q(target_label__icontains=query)
            | Q(reason__icontains=query)
        )
    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'admin_panel/activity.html', {
        'admin_profile': admin_profile,
        'page_obj': page_obj,
        'logs': page_obj,
        'action_filter': action_filter,
        'query': query,
        'action_choices': AdminActivityLog.ACTION_CHOICES,
    })


# ── Tickets (admin side) ─────────────────────────────────────────────────────

@admin_required
def tickets_queue_view(request, admin_profile):
    qs = SupportTicket.objects.select_related(
        'reporter__user', 'target_profile__user', 'target_post', 'assigned_admin__user',
    ).order_by('-updated_at')
    status_filter = request.GET.get('status', '').strip()
    query = request.GET.get('q', '').strip()
    if status_filter in dict(SupportTicket.STATUS_CHOICES):
        qs = qs.filter(status=status_filter)
    if request.GET.get('mine') == '1':
        qs = qs.filter(assigned_admin=admin_profile)
    if request.GET.get('unassigned') == '1':
        qs = qs.filter(assigned_admin__isnull=True)
    if query:
        if query.isdigit():
            qs = qs.filter(Q(id=int(query)) | Q(description__icontains=query)
                           | Q(reporter__user__username__icontains=query)
                           | Q(target_profile__user__username__icontains=query))
        else:
            qs = qs.filter(Q(description__icontains=query)
                           | Q(reporter__user__username__icontains=query)
                           | Q(target_profile__user__username__icontains=query))
    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'admin_panel/tickets.html', {
        'admin_profile': admin_profile,
        'page_obj': page_obj,
        'tickets': page_obj,
        'status_filter': status_filter,
        'query': query,
        'status_choices': SupportTicket.STATUS_CHOICES,
    })


def _target_subprofile(ticket):
    """Return (kind, subprofile) for a USER-target ticket, else (None, None)."""
    if ticket.target_type != 'USER' or ticket.target_profile_id is None:
        return None, None
    profile = ticket.target_profile
    if profile.role == 'TUTOR':
        sub = getattr(profile, 'tutor_profile', None)
        return ('TUTOR', sub) if sub else (None, None)
    if profile.role == 'GUARDIAN':
        sub = getattr(profile, 'guardian_profile', None)
        return ('GUARDIAN', sub) if sub else (None, None)
    return None, None


@admin_required
def ticket_detail_admin_view(request, admin_profile, ticket_id):
    ticket = get_object_or_404(
        SupportTicket.objects.select_related(
            'reporter__user', 'target_profile__user', 'target_post__guardian__user',
            'assigned_admin__user',
        ),
        id=ticket_id,
    )
    target_kind, target_sub = _target_subprofile(ticket)

    if request.method == 'POST':
        action = request.POST.get('action', '')
        if action == 'reply':
            reply_form = TicketReplyForm(request.POST)
            if reply_form.is_valid():
                is_internal = reply_form.cleaned_data['is_internal']
                panel.add_ticket_update(
                    ticket, request.user, 'ADMIN',
                    reply_form.cleaned_data['body'], is_internal=is_internal,
                )
                panel.log_activity(
                    admin_profile,
                    'TICKET_INTERNAL_NOTE' if is_internal else 'TICKET_REPLY',
                    'SupportTicket', ticket.id, target_label=ticket.code,
                    reason=reply_form.cleaned_data['body'][:255],
                )
                messages.success(request, _("Note saved." if is_internal else _("Reply sent to the reporter.")))
            else:
                messages.error(request, _("Please write a message first."))
        elif action == 'status':
            new_status = request.POST.get('status', '').strip()
            if new_status in dict(SupportTicket.STATUS_CHOICES):
                panel.set_ticket_status(admin_profile, ticket, new_status)
                messages.success(request, _("Ticket status updated."))
        elif action == 'assign_self':
            ticket.assigned_admin = admin_profile
            ticket.save(update_fields=['assigned_admin', 'updated_at'])
            panel.log_activity(admin_profile, 'TICKET_ASSIGN', 'SupportTicket', ticket.id,
                               target_label=ticket.code)
            panel.add_ticket_update(ticket, request.user, 'SYSTEM',
                                    _("Assigned to %(email)s.") % {'email': admin_profile.email})
            messages.success(request, _("Ticket assigned to you."))
        elif action == 'ban_target' and target_sub is not None:
            ban_form = BanForm(request.POST)
            if ban_form.is_valid():
                until = panel.compute_ban_until(
                    ban_form.cleaned_data['duration'], ban_form.cleaned_data.get('custom_days'),
                )
                reason = ban_form.cleaned_data['reason']
                if target_kind == 'TUTOR':
                    panel.ban_tutor(admin_profile, target_sub, reason, until)
                else:
                    panel.ban_guardian(admin_profile, target_sub, reason, until)
                panel.add_ticket_update(ticket, request.user, 'SYSTEM',
                                        _("%(name)s has been banned by an admin.") % {'name': target_sub.profile.user.username})
                messages.success(request, _("User banned."))
            else:
                messages.error(request, _("Ban form is incomplete."))
                return redirect('admin_panel_ticket_detail', ticket_id=ticket.id)
        elif action == 'unban_target' and target_sub is not None:
            if target_kind == 'TUTOR':
                panel.unban_tutor(admin_profile, target_sub)
            else:
                panel.unban_guardian(admin_profile, target_sub)
            panel.add_ticket_update(ticket, request.user, 'SYSTEM',
                                    _("%(name)s has been unbanned by an admin.") % {'name': target_sub.profile.user.username})
            messages.success(request, _("User unbanned."))
        elif action == 'close_post' and ticket.target_post_id:
            post = ticket.target_post
            if post.status != 'FILLED':
                post.status = 'CLOSED'
                post.save(update_fields=['status', 'updated_at'])
                panel.log_activity(admin_profile, 'CLOSE_POST', 'TuitionJobPost', post.id,
                                   target_label=f"{post.subject} (FMHT-{post.id:05d})")
                panel.add_ticket_update(ticket, request.user, 'SYSTEM',
                                        _("The reported tuition post has been closed by an admin."))
                messages.success(request, _("Tuition post closed."))
        elif action == 'verify_target' and target_sub is not None:
            target_sub.is_verified = True
            target_sub.save(update_fields=['is_verified'])
            panel.log_activity(
                admin_profile,
                'VERIFY_TUTOR' if target_kind == 'TUTOR' else 'VERIFY_GUARDIAN',
                type(target_sub).__name__, target_sub.id,
                target_label=target_sub.profile.user.username,
            )
            panel.add_ticket_update(ticket, request.user, 'SYSTEM',
                                    _("%(name)s has been verified by an admin.") % {'name': target_sub.profile.user.username})
            messages.success(request, _("Profile verified."))
        return redirect('admin_panel_ticket_detail', ticket_id=ticket.id)

    return render(request, 'admin_panel/ticket_detail.html', {
        'admin_profile': admin_profile,
        'ticket': ticket,
        'updates': ticket.updates.all(),
        'images': ticket.images.all(),
        'reply_form': TicketReplyForm(),
        'ban_form': BanForm(),
        'target_kind': target_kind,
        'target_sub': target_sub,
        'target_is_banned': bool(target_sub and target_sub.is_currently_banned),
        'status_choices': SupportTicket.STATUS_CHOICES,
    })


# ── Banned users / user search / profile editing / post on behalf ────────────

@admin_required
def banned_users_view(request, admin_profile):
    if request.method == 'POST':
        action = request.POST.get('action', '')
        if action == 'unban_tutor':
            tutor = get_object_or_404(TutorProfile, id=request.POST.get('tutor_id'))
            panel.unban_tutor(admin_profile, tutor)
            messages.success(request, _("Tutor unbanned."))
        elif action == 'unban_guardian':
            guardian = get_object_or_404(GuardianProfile, id=request.POST.get('guardian_id'))
            panel.unban_guardian(admin_profile, guardian)
            messages.success(request, _("Guardian unbanned."))
        return redirect('admin_panel_banned')

    now = timezone.now()
    banned_q = Q(ban_until__isnull=True) | Q(ban_until__gt=now)
    tutors = (
        TutorProfile.objects.filter(is_banned=True).filter(banned_q)
        .select_related('profile__user', 'banned_by__user').order_by('-banned_at')
    )
    guardians = (
        GuardianProfile.objects.filter(is_banned=True).filter(banned_q)
        .select_related('profile__user', 'banned_by__user').order_by('-banned_at')
    )
    return render(request, 'admin_panel/banned.html', {
        'admin_profile': admin_profile,
        'tutors': tutors,
        'guardians': guardians,
    })


@admin_required
def users_search_view(request, admin_profile):
    query = request.GET.get('q', '').strip()
    qs = Profile.objects.select_related('user').order_by('user__username')
    if query:
        qs = qs.filter(
            Q(user__username__icontains=query)
            | Q(user__email__icontains=query)
            | Q(user__first_name__icontains=query)
            | Q(user__last_name__icontains=query)
        )
    paginator = Paginator(qs, 20)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'admin_panel/users.html', {
        'admin_profile': admin_profile,
        'page_obj': page_obj,
        'profiles': page_obj,
        'query': query,
    })


@admin_required
def edit_tutor_profile_admin_view(request, admin_profile, tutor_id):
    tutor = get_object_or_404(TutorProfile.objects.select_related('profile__user'), id=tutor_id)
    form = AdminTutorEditForm(request.POST or None, instance=tutor)
    if request.method == 'POST' and form.is_valid():
        changed = list(form.changed_data)
        form.save()
        panel.log_activity(admin_profile, 'EDIT_TUTOR_PROFILE', 'TutorProfile', tutor.id,
                           target_label=tutor.profile.user.username,
                           metadata={'fields': changed})
        messages.success(request, _("Tutor profile updated."))
        return redirect('admin_panel_edit_tutor', tutor_id=tutor.id)
    return render(request, 'admin_panel/edit_tutor.html', {
        'admin_profile': admin_profile, 'form': form, 'tutor': tutor,
    })


@admin_required
def edit_guardian_profile_admin_view(request, admin_profile, guardian_id):
    guardian = get_object_or_404(GuardianProfile.objects.select_related('profile__user'), id=guardian_id)
    form = AdminGuardianEditForm(request.POST or None, instance=guardian)
    if request.method == 'POST' and form.is_valid():
        changed = list(form.changed_data)
        form.save()
        panel.log_activity(admin_profile, 'EDIT_GUARDIAN_PROFILE', 'GuardianProfile', guardian.id,
                           target_label=guardian.profile.user.username,
                           metadata={'fields': changed})
        messages.success(request, _("Guardian profile updated."))
        return redirect('admin_panel_edit_guardian', guardian_id=guardian.id)
    return render(request, 'admin_panel/edit_guardian.html', {
        'admin_profile': admin_profile, 'form': form, 'guardian': guardian,
    })


@admin_required
def create_post_on_behalf_view(request, admin_profile):
    form = AdminJobPostForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        job = form.save(commit=False)
        job.status = 'OPEN'
        job.save()
        panel.log_activity(
            admin_profile, 'CREATE_POST_ON_BEHALF', 'TuitionJobPost', job.id,
            target_label=f"{job.subject} (FMHT-{job.id:05d})",
            metadata={'guardian': job.guardian.user.username},
        )
        create_notification(
            recipient=job.guardian.user,
            kind='POST',
            title=_("A tuition post was created for you"),
            body=_("An admin created the post “%(subject)s” on your behalf.") % {'subject': job.subject},
            target_url=reverse('guardian_dashboard'),
        )
        messages.success(request, _("Tuition post created for the guardian."))
        return redirect('admin_panel_home')
    return render(request, 'admin_panel/create_post.html', {
        'admin_profile': admin_profile, 'form': form,
    })


# ── Reporting (tutor/guardian side) ──────────────────────────────────────────

def _reporter_profile_or_403(request):
    profile, err = _require_profile(request)
    if err:
        return None, err
    if profile.role not in ('TUTOR', 'GUARDIAN'):
        return None, _forbidden(request, _("Access Denied: Role not configured."))
    return profile, None


def create_report_view(request):
    profile, err = _reporter_profile_or_403(request)
    if err:
        return err

    target_type = request.GET.get('target_type', '').strip().upper()
    target_id_raw = request.GET.get('target_id', '').strip()
    target_profile = None
    target_post = None
    target_label = ''
    if target_type == 'USER' and target_id_raw.isdigit():
        target_profile = get_object_or_404(Profile.objects.select_related('user'), id=int(target_id_raw))
        target_label = f"{target_profile.user.username} ({target_profile.get_role_display()})"
    elif target_type == 'POST' and target_id_raw.isdigit():
        target_post = get_object_or_404(
            TuitionJobPost.objects.select_related('guardian__user'), id=int(target_id_raw),
        )
        target_label = f"{target_post.subject} · FMHT-{target_post.id:05d} · {target_post.guardian.user.username}"
    else:
        raise Http404(_("Report target not found."))

    # Users cannot report themselves or their own post.
    if target_profile is not None and target_profile.id == profile.id:
        return _forbidden(request, _("You cannot report your own profile."))
    if target_post is not None and target_post.guardian_id == profile.id:
        return _forbidden(request, _("You cannot report your own post."))

    form = ReportForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        try:
            files = validate_ticket_images(request.FILES.getlist('images'))
        except Exception as exc:
            form.add_error('images', exc)
        else:
            ticket = panel.create_ticket(
                reporter=profile,
                target_type=target_type,
                category=form.cleaned_data['category'],
                description=form.cleaned_data['description'].strip(),
                target_profile=target_profile,
                target_post=target_post,
                files=files,
            )
            messages.success(request, _("Report submitted. Ticket %(code)s") % {'code': ticket.code})
            return redirect('report_detail', ticket_id=ticket.id)

    return render(request, 'core/report_form.html', {
        'form': form,
        'target_label': target_label,
        'target_type': target_type,
        'target_id': target_id_raw,
    })


def my_reports_view(request):
    profile, err = _reporter_profile_or_403(request)
    if err:
        return err
    qs = (
        SupportTicket.objects.filter(reporter=profile)
        .select_related('target_profile__user', 'target_post', 'assigned_admin__user')
        .order_by('-updated_at')
    )
    paginator = Paginator(qs, 15)
    page_obj = paginator.get_page(request.GET.get('page'))
    return render(request, 'core/my_reports.html', {
        'profile': profile, 'page_obj': page_obj, 'tickets': page_obj,
    })


def report_detail_view(request, ticket_id):
    profile, err = _reporter_profile_or_403(request)
    if err:
        return err
    ticket = get_object_or_404(
        SupportTicket.objects.select_related('target_profile__user', 'target_post', 'assigned_admin__user'),
        id=ticket_id, reporter=profile,
    )
    if request.method == 'POST':
        form = TicketReplyForm(request.POST)
        # Reporters can never post internal notes.
        if form.is_valid():
            try:
                files = validate_ticket_images(request.FILES.getlist('images'))
            except Exception as exc:
                form.add_error('images', exc)
            else:
                panel.add_ticket_update(ticket, request.user, 'REPORTER',
                                        form.cleaned_data['body'].strip(), is_internal=False)
                for uploaded in files:
                    TicketImage.objects.create(
                        ticket=ticket, image=uploaded,
                        original_name=(getattr(uploaded, 'name', '') or '')[:255],
                        uploaded_by=profile,
                    )
                messages.success(request, _("Reply sent."))
                return redirect('report_detail', ticket_id=ticket.id)
    else:
        form = TicketReplyForm()

    return render(request, 'core/report_detail.html', {
        'profile': profile,
        'ticket': ticket,
        'updates': ticket.updates.filter(is_internal=False),
        'images': ticket.images.all(),
        'form': form,
    })


def ticket_image_view(request, ticket_id, image_id):
    ticket = get_object_or_404(SupportTicket, id=ticket_id)
    admin_profile = _admin_or_none(request)
    is_reporter = False
    if request.user.is_authenticated:
        profile = getattr(request.user, 'profile', None)
        is_reporter = profile is not None and ticket.reporter_id == profile.id
    if admin_profile is None and not is_reporter:
        return _forbidden(request, _("Access Denied."))
    image = get_object_or_404(TicketImage, id=image_id, ticket=ticket)
    content_type = guess_type(image.image.name)[0] or 'application/octet-stream'
    return FileResponse(image.image.open('rb'), content_type=content_type)
