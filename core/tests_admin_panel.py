"""Tests for the custom admin panel, report tickets, and two-sided bans."""
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta

from core.models import (
    AdminActivityLog,
    AdminProfile,
    Application,
    Notification,
    Profile,
    SupportTicket,
    TuitionJobPost,
    TutorProfile,
)
from core.services import admin_panel as panel


def make_png(name='shot.png'):
    from PIL import Image
    buffer = BytesIO()
    Image.new('RGB', (2, 2), 'red').save(buffer, format='PNG')
    return SimpleUploadedFile(name, buffer.getvalue(), content_type='image/png')


def make_user(username, role='', email=None, password='Test@12345'):
    user = User.objects.create_user(
        username=username,
        email=email or f'{username}@example.com',
        password=password,
    )
    if role:
        user.profile.role = role
        user.profile.save()
    return user


def make_admin(email, role='ADMIN', password='Admin@12345'):
    user = User.objects.create_user(
        username=email.split('@')[0].replace('.', '_') + str(AdminProfile.objects.count() + 1),
        email=email,
        password=password,
    )
    user.is_staff = True
    user.save(update_fields=['is_staff'])
    return AdminProfile.objects.create(user=user, email=email, role=role, is_active=True)


class AdminAccessTests(TestCase):
    def setUp(self):
        self.client.cookies['django_language'] = 'en'
        self.super_admin = make_admin('owner@example.com', role='SUPER_ADMIN')
        self.admin = make_admin('admin@example.com')
        self.tutor_user = make_user('tutor1', role='TUTOR')
        self.guardian_user = make_user('guardian1', role='GUARDIAN')

    def test_normal_tutor_cannot_open_panel(self):
        self.client.force_login(self.tutor_user)
        resp = self.client.get(reverse('admin_panel_home'))
        self.assertEqual(resp.status_code, 403)

    def test_admin_login_with_email_password(self):
        resp = self.client.post(reverse('admin_login'), {
            'email': 'admin@example.com', 'password': 'Admin@12345',
        })
        self.assertRedirects(resp, reverse('admin_panel_home'), fetch_redirect_response=False)
        resp = self.client.get(reverse('admin_panel_home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'admin@example.com')

    def test_wrong_password_rejected(self):
        resp = self.client.post(reverse('admin_login'), {
            'email': 'admin@example.com', 'password': 'wrong-password',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Invalid email or password')

    def test_dashboard_redirects_admin_to_panel(self):
        self.client.force_login(self.admin.user)
        resp = self.client.get(reverse('dashboard_dispatch'))
        self.assertRedirects(resp, reverse('admin_panel_home'), fetch_redirect_response=False)

    def test_deactivated_admin_blocked(self):
        panel.set_admin_inactive(self.super_admin, self.admin)
        resp = self.client.post(reverse('admin_login'), {
            'email': 'admin@example.com', 'password': 'Admin@12345',
        })
        self.assertEqual(resp.status_code, 200)
        self.client.force_login(self.admin.user)
        resp = self.client.get(reverse('admin_panel_home'))
        self.assertEqual(resp.status_code, 403)

    def test_only_superadmin_manages_admins(self):
        self.client.force_login(self.admin.user)
        self.assertEqual(self.client.get(reverse('admin_panel_admins')).status_code, 403)

        self.client.force_login(self.super_admin.user)
        resp = self.client.get(reverse('admin_panel_admins'))
        self.assertEqual(resp.status_code, 200)

        resp = self.client.post(reverse('admin_panel_admins'), {
            'action': 'add', 'email': 'newadmin@example.com', 'display_name': 'New Admin',
        })
        self.assertRedirects(resp, reverse('admin_panel_admins'), fetch_redirect_response=False)
        created = AdminProfile.objects.get(email='newadmin@example.com')
        self.assertEqual(created.role, 'ADMIN')
        self.assertTrue(created.invited_by_id == self.super_admin.id)
        invite_path = self.client.session.get('invite_path')
        self.assertTrue(invite_path.startswith('/admin-invite/'))

        # Duplicate admin email is refused.
        resp = self.client.post(reverse('admin_panel_admins'), {
            'action': 'add', 'email': 'newadmin@example.com', 'display_name': '',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(AdminProfile.objects.filter(email='newadmin@example.com').count(), 1)

    def test_invite_link_sets_password_once(self):
        self.client.force_login(self.super_admin.user)
        self.client.post(reverse('admin_panel_admins'), {
            'action': 'add', 'email': 'invited@example.com', 'display_name': '',
        })
        invite_path = self.client.session['invite_path']
        self.client.logout()

        resp = self.client.get(invite_path)
        self.assertEqual(resp.status_code, 200)
        resp = self.client.post(invite_path, {
            'new_password1': 'NewSecure@987', 'new_password2': 'NewSecure@987',
        })
        self.assertRedirects(resp, reverse('admin_panel_home'), fetch_redirect_response=False)
        # Token is consumed.
        self.assertEqual(self.client.get(invite_path).status_code, 403)
        # And the new password logs in through the panel login.
        self.client.logout()
        resp = self.client.post(reverse('admin_login'), {
            'email': 'invited@example.com', 'password': 'NewSecure@987',
        })
        self.assertRedirects(resp, reverse('admin_panel_home'), fetch_redirect_response=False)

    def test_expired_invite_rejected(self):
        _profile, raw_token, _sent = panel.create_admin_account(
            self.super_admin, 'expired@example.com',
        )
        profile = AdminProfile.objects.get(email='expired@example.com')
        profile.invite_expires_at = timezone.now() - timedelta(days=1)
        profile.save(update_fields=['invite_expires_at', 'updated_at'])
        resp = self.client.get(panel.invite_path(raw_token))
        self.assertEqual(resp.status_code, 403)


class AdminShellAndHtmxNestingTests(TestCase):
    """Regression tests for the doubled-navigation / nested-shell bug.

    An account that is both a tutor and an admin used to see the tutor
    sidebar + topbar AND the admin pill nav on admin pages, and clicking
    the sidebar "Dashboard" link (an HTMX swap) embedded the whole admin
    page inside #dashboard-content.
    """

    def setUp(self):
        self.client.cookies['django_language'] = 'en'
        self.admin = make_admin('shelladmin@example.com')
        self.tutor_user = make_user('shelltutor', role='TUTOR')
        self.guardian_user = make_user('shellguardian', role='GUARDIAN')
        # Dual-role account: tutor profile AND an active AdminProfile.
        self.dual_user = make_user('dualtutor', role='TUTOR')
        AdminProfile.objects.create(
            user=self.dual_user, email='dual@example.com', role='ADMIN', is_active=True,
        )

    def test_admin_panel_full_page_shows_only_admin_nav(self):
        self.client.force_login(self.dual_user)
        resp = self.client.get(reverse('admin_panel_home'))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()
        # Exactly one document, and no tutor sidebar/topbar search at all.
        self.assertEqual(html.count('<html'), 1)
        self.assertNotContains(resp, 'id="sidebar"')
        self.assertNotContains(resp, 'topbar-search')
        # No unrendered template comment text leaks into the page.
        self.assertNotContains(resp, '{#')
        # The (single) admin pill nav and the language toggle are present.
        self.assertContains(resp, 'Report Tickets')
        self.assertContains(resp, 'name="language"')

    def test_admin_panel_hx_load_returns_fragment_only(self):
        self.client.force_login(self.dual_user)
        resp = self.client.get(reverse('admin_panel_home'), HTTP_HX_REQUEST='true')
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, '<!DOCTYPE')
        self.assertNotContains(resp, '<html')
        self.assertContains(resp, 'Report Tickets')

    def test_dashboard_hx_for_admin_uses_hx_redirect(self):
        self.client.force_login(self.dual_user)
        resp = self.client.get(reverse('dashboard_dispatch'), HTTP_HX_REQUEST='true')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.headers.get('HX-Redirect'), reverse('admin_panel_home'))
        self.assertNotContains(resp, '<html')

    def test_dashboard_hx_for_tutor_is_fragment_without_shell(self):
        self.client.force_login(self.tutor_user)
        resp = self.client.get(reverse('dashboard_dispatch'), HTTP_HX_REQUEST='true')
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, '<!DOCTYPE')
        self.assertNotContains(resp, '<html')
        self.assertNotContains(resp, 'id="sidebar"')

    def test_core_pages_hx_never_nest_a_full_shell(self):
        tutor_urls = [
            reverse('job_board'),
            reverse('tutor_applications'),
            reverse('conversations'),
            reverse('my_reports'),
            reverse('profile_edit'),
        ]
        self.client.force_login(self.tutor_user)
        for url in tutor_urls:
            resp = self.client.get(url, HTTP_HX_REQUEST='true')
            self.assertEqual(resp.status_code, 200, url)
            self.assertNotContains(resp, '<!DOCTYPE', msg_prefix=url)
            self.assertNotContains(resp, '<html', msg_prefix=url)

        self.client.force_login(self.guardian_user)
        resp = self.client.get(reverse('guardian_dashboard'), HTTP_HX_REQUEST='true')
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, '<!DOCTYPE')
        self.assertNotContains(resp, '<html')

    def test_tutor_pages_keep_single_sidebar_for_dual_role(self):
        self.client.force_login(self.dual_user)
        resp = self.client.get(reverse('job_board'))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()
        self.assertEqual(html.count('id="sidebar"'), 1)
        # The Admin Panel entry point lives in that same single sidebar.
        self.assertContains(resp, 'Admin Panel')


class AdminCannotApplyTests(TestCase):
    """An active admin must never apply for tuition, even when the same
    account also holds the TUTOR role (dual-role accounts like
    abhimd305@gmail.com)."""

    def setUp(self):
        self.client.cookies['django_language'] = 'en'
        self.guardian_user = make_user('applyguardian', role='GUARDIAN')
        self.job = TuitionJobPost.objects.create(
            guardian=self.guardian_user.profile, subject='Mathematics',
            student_class='Class 10', medium='English Medium', salary_offer=5000,
            days_per_week=3, location='Banani, Dhaka', status='OPEN',
            division='Dhaka', district='Dhaka', upazila='Gulshan',
            ward_union='Ward 19', area='Banani',
        )
        self.dual_user = make_user('dualapply', role='TUTOR')
        AdminProfile.objects.create(
            user=self.dual_user, email='dualapply@example.com',
            role='ADMIN', is_active=True,
        )

    def test_admin_with_tutor_role_cannot_apply(self):
        self.client.force_login(self.dual_user)
        resp = self.client.post(reverse('apply_to_job', args=[self.job.id]))
        self.assertEqual(resp.status_code, 403)
        tutor_profile = self.dual_user.profile.tutor_profile
        self.assertFalse(Application.objects.filter(tutor=tutor_profile).exists())

    def test_job_board_hides_apply_controls_from_admin(self):
        self.client.force_login(self.dual_user)
        resp = self.client.get(reverse('job_board'))
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context['is_admin_viewer'])
        self.assertFalse(resp.context['is_tutor_viewer'])
        self.assertNotContains(resp, 'Complete profile to apply')

    def test_admin_blocked_from_tutor_and_guardian_pages(self):
        """Active admins are staff-only: every marketplace page that goes
        through _require_profile/_require_tutor must 403, even for a
        dual-role account whose Profile.role is still TUTOR."""
        self.client.force_login(self.dual_user)
        for name in ('tutor_applications', 'profile_edit', 'conversations',
                     'guardian_dashboard'):
            resp = self.client.get(reverse(name))
            self.assertEqual(resp.status_code, 403, name)

    def test_admin_job_board_shows_no_tutor_features(self):
        """No tutor sidebar menu, topbar search, or profile links for admins,
        and no unrendered template-comment text ({#) leaks."""
        self.client.force_login(self.dual_user)
        resp = self.client.get(reverse('job_board'))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, '{#')
        self.assertNotContains(resp, 'topbar-search')
        self.assertNotContains(resp, reverse('tutor_applications'))
        self.assertNotContains(resp, reverse('profile_edit'))
        self.assertContains(resp, 'Admin Panel')

    def test_admin_cannot_select_marketplace_role(self):
        """An admin (role '') must not be able to pick TUTOR/GUARDIAN, so a
        cleared admin account can never drift back into tutor features."""
        admin_profile = make_admin('rolepick@example.com')
        self.client.force_login(admin_profile.user)
        self.assertEqual(admin_profile.user.profile.role, '')
        resp = self.client.get(reverse('select_role'))
        self.assertEqual(resp.status_code, 302)
        resp = self.client.post(reverse('select_role'), {'role': 'TUTOR'})
        self.assertEqual(resp.status_code, 302)
        admin_profile.user.profile.refresh_from_db()
        self.assertEqual(admin_profile.user.profile.role, '')


class CreateSuperAdminCommandTests(TestCase):
    def test_command_bootstraps_super_admin(self):
        with patch('core.management.commands.create_super_admin.getpass',
                   side_effect=['OwnerPass@123', 'OwnerPass@123']):
            call_command('create_super_admin', '--email=abhimd14@gmail.com')
        profile = AdminProfile.objects.get(email='abhimd14@gmail.com')
        self.assertEqual(profile.role, 'SUPER_ADMIN')
        self.assertTrue(profile.user.is_staff)
        self.assertTrue(profile.user.check_password('OwnerPass@123'))
        # No tutor/guardian role is attached to the super admin account.
        self.assertEqual(profile.user.profile.role, '')


class TicketFlowTests(TestCase):
    def setUp(self):
        self.client.cookies['django_language'] = 'en'
        self.super_admin = make_admin('owner@example.com', role='SUPER_ADMIN')
        self.admin = make_admin('admin@example.com')
        self.tutor_user = make_user('tutor1', role='TUTOR')
        self.guardian_user = make_user('guardian1', role='GUARDIAN')
        self.tutor_profile = self.tutor_user.profile.tutor_profile
        self.guardian_profile = self.guardian_user.profile.guardian_profile
        self.job = TuitionJobPost.objects.create(
            guardian=self.guardian_user.profile,
            subject='Algebra needed', student_class='10', salary_offer=5000,
            location='Dhaka', days_per_week=3, status='OPEN',
        )

    def _report_tutor_as_guardian(self):
        self.client.force_login(self.guardian_user)
        resp = self.client.post(
            reverse('create_report') + f'?target_type=USER&target_id={self.tutor_user.profile.id}',
            {
                'category': 'SCAM_PAYMENT',
                'description': 'This tutor asked for advance payment before meeting.',
                'images': make_png(),
            },
        )
        return resp

    def test_report_creates_ticket_with_image(self):
        resp = self._report_tutor_as_guardian()
        ticket = SupportTicket.objects.get()
        self.assertEqual(ticket.code, 'TKT-00001')
        self.assertRedirects(resp, reverse('report_detail', kwargs={'ticket_id': ticket.id}),
                             fetch_redirect_response=False)
        self.assertEqual(ticket.images.count(), 1)
        self.assertEqual(ticket.reporter_id, self.guardian_user.profile.id)

        resp = self.client.get(reverse('my_reports'))
        self.assertContains(resp, 'TKT-00001')

    def test_cannot_report_own_profile(self):
        self.client.force_login(self.tutor_user)
        resp = self.client.get(
            reverse('create_report') + f'?target_type=USER&target_id={self.tutor_user.profile.id}'
        )
        self.assertEqual(resp.status_code, 403)

    def test_admin_reply_visible_internal_note_hidden(self):
        self._report_tutor_as_guardian()
        ticket = SupportTicket.objects.get()

        self.client.force_login(self.admin.user)
        self.client.post(reverse('admin_panel_ticket_detail', kwargs={'ticket_id': ticket.id}), {
            'action': 'reply', 'body': 'We are checking this report now.',
        })
        self.client.post(reverse('admin_panel_ticket_detail', kwargs={'ticket_id': ticket.id}), {
            'action': 'reply', 'body': 'SECRET_INTERNAL_MARKER', 'is_internal': 'on',
        })

        self.client.force_login(self.guardian_user)
        resp = self.client.get(reverse('report_detail', kwargs={'ticket_id': ticket.id}))
        self.assertContains(resp, 'We are checking this report now.')
        self.assertNotContains(resp, 'SECRET_INTERNAL_MARKER')

        self.client.force_login(self.admin.user)
        resp = self.client.get(reverse('admin_panel_ticket_detail', kwargs={'ticket_id': ticket.id}))
        self.assertContains(resp, 'SECRET_INTERNAL_MARKER')

    def test_status_change_notifies_reporter(self):
        self._report_tutor_as_guardian()
        ticket = SupportTicket.objects.get()
        self.client.force_login(self.admin.user)
        self.client.post(reverse('admin_panel_ticket_detail', kwargs={'ticket_id': ticket.id}), {
            'action': 'status', 'status': 'RESOLVED',
        })
        ticket.refresh_from_db()
        self.assertEqual(ticket.status, 'RESOLVED')
        self.assertTrue(
            Notification.objects.filter(recipient=self.guardian_user, kind='TICKET').exists()
        )

    def test_ban_tutor_from_ticket(self):
        self._report_tutor_as_guardian()
        ticket = SupportTicket.objects.get()
        self.client.force_login(self.admin.user)
        self.client.post(reverse('admin_panel_ticket_detail', kwargs={'ticket_id': ticket.id}), {
            'action': 'ban_target', 'reason': 'Advance payment scam', 'duration': 'PERMANENT',
        })
        self.tutor_profile.refresh_from_db()
        self.assertTrue(self.tutor_profile.is_currently_banned)
        self.assertEqual(self.tutor_profile.ban_reason, 'Advance payment scam')
        self.assertTrue(AdminActivityLog.objects.filter(action='BAN_TUTOR').exists())

        # Banned tutor can no longer apply.
        self.client.force_login(self.tutor_user)
        resp = self.client.post(reverse('apply_to_job', kwargs={'job_id': self.job.id}))
        self.assertEqual(resp.status_code, 403)

    def test_verify_target_from_ticket(self):
        self._report_tutor_as_guardian()
        ticket = SupportTicket.objects.get()
        self.client.force_login(self.admin.user)
        self.client.post(reverse('admin_panel_ticket_detail', kwargs={'ticket_id': ticket.id}), {
            'action': 'verify_target',
        })
        self.tutor_profile.refresh_from_db()
        self.assertTrue(self.tutor_profile.is_verified)

    def test_close_post_from_ticket(self):
        self.client.force_login(self.tutor_user)
        self.client.post(
            reverse('create_report') + f'?target_type=POST&target_id={self.job.id}',
            {'category': 'FAKE_POST', 'description': 'This post looks completely fake.'},
        )
        ticket = SupportTicket.objects.get()
        self.client.force_login(self.admin.user)
        self.client.post(reverse('admin_panel_ticket_detail', kwargs={'ticket_id': ticket.id}), {
            'action': 'close_post',
        })
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, 'CLOSED')

    def test_ticket_image_access_is_restricted(self):
        self._report_tutor_as_guardian()
        ticket = SupportTicket.objects.get()
        image = ticket.images.get()
        url = reverse('ticket_image', kwargs={'ticket_id': ticket.id, 'image_id': image.id})

        # Reporter can view.
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)

        # An unrelated tutor gets 403.
        stranger = make_user('stranger', role='TUTOR')
        self.client.force_login(stranger)
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 403)


class GuardianBanTests(TestCase):
    def setUp(self):
        self.client.cookies['django_language'] = 'en'
        self.admin = make_admin('admin@example.com')
        self.guardian_user = make_user('guardian1', role='GUARDIAN')
        self.guardian_profile = self.guardian_user.profile.guardian_profile
        self.job = TuitionJobPost.objects.create(
            guardian=self.guardian_user.profile,
            subject='BanHideMathUnique', student_class='9', salary_offer=4000,
            location='Dhaka', days_per_week=2, status='OPEN',
        )

    def test_banned_guardian_post_hidden_and_create_blocked(self):
        resp = self.client.get(reverse('job_board'))
        self.assertContains(resp, 'BanHideMathUnique')

        panel.ban_guardian(self.admin, self.guardian_profile, 'Fake posts', None)
        resp = self.client.get(reverse('job_board'))
        self.assertNotContains(resp, 'BanHideMathUnique')

        self.client.force_login(self.guardian_user)
        resp = self.client.post(reverse('create_job'), {
            'subject': 'New post', 'student_class': '5', 'days_per_week': '2',
            'salary_offer': '3000', 'location': 'Dhaka', 'wanted_teacher_gender': 'ANY',
        })
        self.assertEqual(resp.status_code, 403)

        panel.unban_guardian(self.admin, self.guardian_profile)
        resp = self.client.get(reverse('job_board'))
        self.assertContains(resp, 'BanHideMathUnique')

    def test_expired_temporary_ban_no_longer_blocks(self):
        panel.ban_tutor(
            self.admin,
            make_user('tutorx', role='TUTOR').profile.tutor_profile,
            'temp', timezone.now() - timedelta(days=1),
        )
        tutor_profile = TutorProfile.objects.get(profile__user__username='tutorx')
        self.assertFalse(tutor_profile.is_currently_banned)


class AdminWorkspaceTests(TestCase):
    def setUp(self):
        self.client.cookies['django_language'] = 'en'
        self.super_admin = make_admin('owner@example.com', role='SUPER_ADMIN')
        self.admin = make_admin('admin@example.com')
        self.other_admin = make_admin('second@example.com')
        self.tutor_user = make_user('tutor1', role='TUTOR')
        self.guardian_user = make_user('guardian1', role='GUARDIAN')
        self.tutor_profile = self.tutor_user.profile.tutor_profile

    def test_create_post_on_behalf(self):
        self.client.force_login(self.admin.user)
        resp = self.client.post(reverse('admin_panel_create_post'), {
            'guardian': self.guardian_user.profile.id,
            'subject': 'Physics help', 'student_class': '11', 'medium': 'English Medium',
            'institute': '', 'wanted_teacher_gender': 'ANY', 'student_count_and_gender': '',
            'days_per_week': '3', 'time_slot': '', 'salary_offer': '6000',
            'joining_date': '', 'location': 'Uttara, Dhaka', 'location_details': '',
            'division': '', 'district': '', 'upazila': '', 'ward_union': '', 'area': '',
        })
        self.assertRedirects(resp, reverse('admin_panel_home'), fetch_redirect_response=False)
        job = TuitionJobPost.objects.get(subject='Physics help')
        self.assertEqual(job.guardian_id, self.guardian_user.profile.id)
        self.assertEqual(job.status, 'OPEN')
        self.assertTrue(AdminActivityLog.objects.filter(action='CREATE_POST_ON_BEHALF').exists())

    def test_edit_tutor_profile_logged(self):
        self.client.force_login(self.admin.user)
        resp = self.client.post(reverse('admin_panel_edit_tutor', kwargs={'tutor_id': self.tutor_profile.id}), {
            'phone_number': '01712345678', 'institution': 'Dhaka College',
            'gender': '', 'email_contact': '', 'city': '', 'current_area': '',
            'preferred_area': '', 'division': '', 'district': '', 'upazila': '',
            'ward_union': '', 'expertise': '', 'expected_salary': '5000',
            'education_background': '', 'medium': '', 'academic_year': '',
        })
        self.assertEqual(resp.status_code, 302)
        self.tutor_profile.refresh_from_db()
        self.assertEqual(self.tutor_profile.phone_number, '01712345678')
        self.assertEqual(self.tutor_profile.institution, 'Dhaka College')
        self.assertTrue(AdminActivityLog.objects.filter(action='EDIT_TUTOR_PROFILE').exists())

    def test_activity_log_visibility(self):
        panel.ban_tutor(self.admin, self.tutor_profile, 'test reason', None)
        guardian_profile = self.guardian_user.profile.guardian_profile
        panel.ban_guardian(self.other_admin, guardian_profile, 'test reason', None)

        self.client.force_login(self.admin.user)
        resp = self.client.get(reverse('admin_panel_activity'))
        self.assertContains(resp, 'admin@example.com')
        self.assertNotContains(resp, 'second@example.com')

        self.client.force_login(self.super_admin.user)
        resp = self.client.get(reverse('admin_panel_activity'))
        self.assertContains(resp, 'admin@example.com')
        self.assertContains(resp, 'second@example.com')
