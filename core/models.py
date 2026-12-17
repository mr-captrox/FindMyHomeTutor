from datetime import timedelta

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Profile(models.Model):
    ROLE_CHOICES = [
        ('GUARDIAN', _('Guardian')),
        ('TUTOR', _('Tutor')),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, blank=True, default='')

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"


class GuardianProfile(models.Model):
    """Stores contact, location, and trust details for Guardian accounts."""

    profile = models.OneToOneField(Profile, on_delete=models.CASCADE, related_name='guardian_profile')
    phone_number = models.CharField(max_length=20, blank=True, default='')
    city = models.CharField(max_length=100, blank=True, default='')
    area = models.CharField(max_length=100, blank=True, default='')
    # Structured geo hierarchy (Phase 2 cascade; see core.bd_locations)
    division = models.CharField(max_length=100, blank=True, default='')
    district = models.CharField(max_length=100, blank=True, default='')
    upazila = models.CharField(max_length=100, blank=True, default='')
    ward_union = models.CharField(max_length=100, blank=True, default='')
    bio = models.TextField(blank=True, default='')
    is_verified = models.BooleanField(default=False)
    # Moderation: mirror of TutorProfile ban fields (see is_currently_banned).
    is_banned = models.BooleanField(default=False)
    ban_reason = models.CharField(
        max_length=255, blank=True, default='',
        help_text=_("Reason recorded when this guardian was banned"),
    )
    ban_until = models.DateTimeField(
        null=True, blank=True,
        help_text=_("Temporary ban expiry; blank means permanent while is_banned is set"),
    )
    banned_by = models.ForeignKey(
        'AdminProfile', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='banned_guardians',
    )
    banned_at = models.DateTimeField(null=True, blank=True)

    @property
    def is_currently_banned(self):
        if not self.is_banned:
            return False
        return self.ban_until is None or self.ban_until > timezone.now()

    def __str__(self):
        return f"Guardian: {self.profile.user.username}"


class TutorProfile(models.Model):
    GENDER_CHOICES = [
        ('MALE', _('Male')),
        ('FEMALE', _('Female')),
        ('OTHER', _('Other')),
    ]
    SSC_GROUP_CHOICES = [
        ('Science', _('Science')),
        ('Humanities', _('Humanities')),
        ('Business Studies', _('Business Studies')),
        ('General', _('General')),
        ('Other', _('Other')),
    ]
    HSC_GROUP_CHOICES = [
        ('Science', _('Science')),
        ('Humanities', _('Humanities')),
        ('Business Studies', _('Business Studies')),
        ('Islamic Studies', _('Islamic Studies')),
        ('General', _('General')),
        ('Other', _('Other')),
    ]

    profile = models.OneToOneField(Profile, on_delete=models.CASCADE, related_name='tutor_profile')
    
    # Personal Info
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True, default='')
    phone_number = models.CharField(max_length=20, blank=True, default='', help_text="WhatsApp enabled phone number")
    email_contact = models.EmailField(blank=True, default='')
    city = models.CharField(max_length=100, blank=True, default='')
    current_area = models.CharField(max_length=100, blank=True, default='')
    # Structured geo hierarchy (Phase 2 cascade; see core.bd_locations)
    division = models.CharField(max_length=100, blank=True, default='')
    district = models.CharField(max_length=100, blank=True, default='')
    upazila = models.CharField(max_length=100, blank=True, default='')
    ward_union = models.CharField(max_length=100, blank=True, default='')
    preferred_area = models.CharField(max_length=100, blank=True, default='', help_text="Preferred neighbourhood (mirror of current_area)")
    avatar_url = models.TextField(blank=True, default='', help_text="URL of profile avatar image")
    cv_url = models.TextField(blank=True, default='', help_text="URL of uploaded CV/resume")

    # Academic Info
    academic_year = models.CharField(max_length=50, blank=True, default='', help_text="e.g. 3rd Year")
    medium = models.CharField(max_length=50, blank=True, default='', help_text="e.g. English Medium, Bangla Medium")
    masters_dept = models.CharField(max_length=100, blank=True, default='', help_text="Masters Department")
    masters_univ = models.CharField(max_length=255, blank=True, default='', help_text="Masters University")
    masters_cgpa = models.DecimalField(
        max_digits=4, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(4)],
        help_text="Masters CGPA out of 4.00",
    )
    masters_passing_year = models.PositiveIntegerField(
        null=True, blank=True,
        validators=[MinValueValidator(1980), MaxValueValidator(2100)],
        help_text="Masters passing / expected passing year",
    )
    honours_dept = models.CharField(max_length=100, blank=True, default='', help_text="Honours Department")
    honours_univ = models.CharField(max_length=255, blank=True, default='', help_text="Honours University")
    honours_cgpa = models.DecimalField(
        max_digits=4, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(4)],
        help_text="Honours CGPA out of 4.00",
    )
    honours_passing_year = models.PositiveIntegerField(
        null=True, blank=True,
        validators=[MinValueValidator(1980), MaxValueValidator(2100)],
        help_text="Honours passing / expected passing year",
    )
    hsc_group = models.CharField(max_length=50, choices=HSC_GROUP_CHOICES, blank=True, default='', help_text="HSC Group (e.g. Science)")
    hsc_result = models.DecimalField(
        max_digits=4, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(5)],
        help_text="HSC GPA out of 5.00",
    )
    hsc_passing_year = models.PositiveIntegerField(
        null=True, blank=True,
        validators=[MinValueValidator(1980), MaxValueValidator(2100)],
        help_text="HSC passing year",
    )
    hsc_college = models.CharField(max_length=255, blank=True, default='', help_text="HSC College")
    ssc_group = models.CharField(max_length=50, choices=SSC_GROUP_CHOICES, blank=True, default='', help_text="SSC Group")
    ssc_result = models.DecimalField(
        max_digits=4, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(5)],
        help_text="SSC GPA out of 5.00",
    )
    ssc_passing_year = models.PositiveIntegerField(
        null=True, blank=True,
        validators=[MinValueValidator(1980), MaxValueValidator(2100)],
        help_text="SSC passing year",
    )
    ssc_school = models.CharField(max_length=255, blank=True, default='', help_text="SSC School")

    # Basic Info
    education_background = models.TextField(help_text="Highest degree or background details", blank=True, default='')
    institution = models.CharField(max_length=255, help_text="University, college or school", blank=True, default='')
    expertise = models.CharField(max_length=255, help_text="Subjects or areas of expertise (e.g. Mathematics, Physics)", blank=True, default='')
    expected_salary = models.DecimalField(max_digits=10, decimal_places=2, help_text="Expected salary per month", default=0.00)
    is_verified = models.BooleanField(default=False)
    is_banned = models.BooleanField(default=False)
    # Moderation details recorded by the admin panel when a ban is applied.
    ban_reason = models.CharField(
        max_length=255, blank=True, default='',
        help_text=_("Reason recorded when this tutor was banned"),
    )
    ban_until = models.DateTimeField(
        null=True, blank=True,
        help_text=_("Temporary ban expiry; blank means permanent while is_banned is set"),
    )
    banned_by = models.ForeignKey(
        'AdminProfile', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='banned_tutors',
    )
    banned_at = models.DateTimeField(null=True, blank=True)

    @property
    def is_currently_banned(self):
        """True while a ban is in force (permanent, or not yet expired)."""
        if not self.is_banned:
            return False
        return self.ban_until is None or self.ban_until > timezone.now()

    def __str__(self):
        return f"Tutor: {self.profile.user.username} - {self.institution or 'No Institution'}"


class TuitionJobPost(models.Model):
    STATUS_CHOICES = [
        ('OPEN', _('Open')),
        ('ON-HOLD', _('On Hold')),
        ('FILLED', _('Filled')),
        ('CLOSED', _('Closed')),
    ]
    GENDER_REQ_CHOICES = [
        ('MALE', _('Male')),
        ('FEMALE', _('Female')),
        ('ANY', _('Any')),
    ]
    
    guardian = models.ForeignKey(
        Profile, 
        on_delete=models.CASCADE, 
        limit_choices_to={'role': 'GUARDIAN'}, 
        related_name='job_posts'
    )
    subject = models.CharField(max_length=100)
    # Using 'student_class' as variable and mapping to db_column='class' since 'class' is a python reserved keyword
    student_class = models.CharField(max_length=100, db_column='class', help_text="Class/Grade of the student")
    salary_offer = models.DecimalField(max_digits=10, decimal_places=2, help_text="Offered salary per month")
    location = models.CharField(max_length=255)
    days_per_week = models.PositiveIntegerField(help_text="Number of days tutoring per week")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='OPEN')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Expanded Guardian-specific requirements
    wanted_teacher_gender = models.CharField(max_length=10, choices=GENDER_REQ_CHOICES, default='ANY')
    student_count_and_gender = models.CharField(max_length=100, blank=True, default='', help_text="e.g. 2 Female")
    institute = models.CharField(max_length=255, blank=True, default='', help_text="School/College of the student")
    medium = models.CharField(max_length=50, blank=True, default='', help_text="e.g. English Medium")
    time_slot = models.CharField(max_length=100, blank=True, default='', help_text="e.g. 4PM - 5PM")
    joining_date = models.CharField(max_length=100, blank=True, default='', help_text="e.g. June")
    location_details = models.TextField(blank=True, default='', help_text="Specific details about the address")
    # Structured geo hierarchy (Phase 2 cascade; see core.bd_locations).
    # Blank = legacy free-text-only post; `location` stays the human-readable fallback.
    division = models.CharField(max_length=100, blank=True, default='')
    district = models.CharField(max_length=100, blank=True, default='')
    upazila = models.CharField(max_length=100, blank=True, default='')
    ward_union = models.CharField(max_length=100, blank=True, default='')
    area = models.CharField(max_length=100, blank=True, default='')

    class Meta:
        indexes = [
            models.Index(fields=['status', '-created_at'], name='job_status_created_idx'),
            models.Index(fields=['guardian', '-created_at'], name='job_guardian_created_idx'),
            models.Index(fields=['wanted_teacher_gender', 'status'], name='job_gender_status_idx'),
            models.Index(fields=['status', 'division', 'district'], name='job_geo_idx'),
        ]

    @property
    def structured_location(self):
        """Human-readable structured address, or '' when only free text is set."""
        parts = [self.area, self.ward_union, self.upazila, self.district, self.division]
        seen = []
        for part in parts:
            part = (part or '').strip()
            if part and part not in seen:
                seen.append(part)
        return ', '.join(seen)

    def __str__(self):
        return f"{self.subject} for class {self.student_class} by {self.guardian.user.username}"


class Application(models.Model):
    INTERVIEW_DISPLAY = _('Interview (Video Call)')
    STATUS_CHOICES = [
        ('PENDING', _('Pending')),
        # SCHEDULING and INTERVIEWING are the same guardian-facing stage:
        # "Interview (Video Call)". Presence/sub-status distinguishes
        # not-started / guardian joined / live / left in the UI.
        ('SCHEDULING', INTERVIEW_DISPLAY),
        ('INTERVIEWING', INTERVIEW_DISPLAY),
        ('WAITING_CONFIRMATION', INTERVIEW_DISPLAY),
        ('ACCEPTED', INTERVIEW_DISPLAY),
        ('HIRED', _('Hired')),
        ('REJECTED', _('Rejected')),
        ('WITHDRAWN', _('Withdrawn')),
    ]
    TERMINAL_STATUSES = ('HIRED', 'REJECTED', 'WITHDRAWN')
    ACTIVE_CONVERSATION_STATUSES = ('SCHEDULING', 'INTERVIEWING', 'WAITING_CONFIRMATION', 'ACCEPTED', 'HIRED')

    tutor = models.ForeignKey(TutorProfile, on_delete=models.CASCADE, related_name='applications')
    job_post = models.ForeignKey(TuitionJobPost, on_delete=models.CASCADE, related_name='applications')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Initial Application proposed time
    tutor_propose_time = models.CharField(max_length=255, blank=True, default='', help_text="Tutor proposed approximate interview time")

    # Video-room presence: last join/heartbeat time per side. The tutor's
    # "Join Now" button appears only while the guardian's presence is fresh
    # (see VIDEO_PRESENCE_TIMEOUT) or the tutor is already in the room.
    guardian_joined_at = models.DateTimeField(null=True, blank=True, help_text="Last time the guardian joined the video room")
    tutor_joined_at = models.DateTimeField(null=True, blank=True, help_text="Last time the tutor joined the video room")

    # Per-side session tracking for the most recent Interview (Video Call)
    # session. `*_joined_at` doubles as the heartbeat/presence timestamp;
    # `*_session_started_at` stays fixed for the whole session so the last
    # completed session duration can be saved when the participant leaves
    # (explicit Leave, page exit, or stale-presence expiry).
    guardian_session_started_at = models.DateTimeField(null=True, blank=True, help_text="Start of the guardian's current/last video session")
    guardian_session_ended_at = models.DateTimeField(null=True, blank=True, help_text="End of the guardian's last video session")
    guardian_last_session_duration_seconds = models.PositiveIntegerField(null=True, blank=True, help_text="Duration of the guardian's last completed video session")
    tutor_session_started_at = models.DateTimeField(null=True, blank=True, help_text="Start of the tutor's current/last video session")
    tutor_session_ended_at = models.DateTimeField(null=True, blank=True, help_text="End of the tutor's last video session")
    tutor_last_session_duration_seconds = models.PositiveIntegerField(null=True, blank=True, help_text="Duration of the tutor's last completed video session")

    interview_room_name = models.CharField(max_length=100, blank=True, default='', help_text="Daily.co WebRTC room name")
    interview_room_url = models.URLField(max_length=500, blank=True, default='', help_text="Daily.co WebRTC room URL")

    class Meta:
        unique_together = ('tutor', 'job_post')
        indexes = [
            models.Index(fields=['job_post', 'status'], name='app_job_status_idx'),
            models.Index(fields=['tutor', 'status', '-created_at'], name='app_tutor_status_idx'),
        ]

    # A participant counts as "in the video room" while their last
    # join/heartbeat is fresher than this window (room page heartbeats
    # every 20s; closing the tab stops the heartbeat and presence expires).
    VIDEO_PRESENCE_TIMEOUT = timedelta(seconds=90)
    VIDEO_JOINABLE_STATUSES = ('SCHEDULING', 'INTERVIEWING', 'WAITING_CONFIRMATION', 'ACCEPTED')

    @property
    def is_terminal(self):
        return self.status in self.TERMINAL_STATUSES

    def _presence_is_fresh(self, joined_at) -> bool:
        return bool(joined_at and joined_at >= timezone.now() - self.VIDEO_PRESENCE_TIMEOUT)

    @property
    def guardian_in_video_room(self) -> bool:
        return self._presence_is_fresh(self.guardian_joined_at)

    @property
    def tutor_in_video_room(self) -> bool:
        return self._presence_is_fresh(self.tutor_joined_at)

    def _session_duration(self, started_at, ended_at, last_seconds):
        if started_at and ended_at:
            return timedelta(seconds=max(0, int((ended_at - started_at).total_seconds())))
        if last_seconds is not None:
            return timedelta(seconds=last_seconds)
        return None

    @property
    def guardian_last_session_duration(self):
        return self._session_duration(
            self.guardian_session_started_at,
            self.guardian_session_ended_at,
            self.guardian_last_session_duration_seconds,
        )

    @property
    def tutor_last_session_duration(self):
        return self._session_duration(
            self.tutor_session_started_at,
            self.tutor_session_ended_at,
            self.tutor_last_session_duration_seconds,
        )

    @property
    def guardian_current_session_duration(self):
        if self.guardian_session_started_at and self.guardian_in_video_room:
            return timedelta(seconds=max(0, int((timezone.now() - self.guardian_session_started_at).total_seconds())))
        return self.guardian_last_session_duration

    @property
    def tutor_current_session_duration(self):
        if self.tutor_session_started_at and self.tutor_in_video_room:
            return timedelta(seconds=max(0, int((timezone.now() - self.tutor_session_started_at).total_seconds())))
        return self.tutor_last_session_duration

    def can_role_join_video(self, role: str) -> bool:
        """Guardian may start the room anytime; the tutor may join only
        after the guardian is in the room (or if already in it)."""
        if self.status not in self.VIDEO_JOINABLE_STATUSES:
            return False
        if role == 'GUARDIAN':
            return True
        if role == 'TUTOR':
            return self.guardian_in_video_room or self.tutor_in_video_room
        return False

    def __str__(self):
        return f"Application by {self.tutor.profile.user.username} to {self.job_post.subject} (Status: {self.status})"


class Message(models.Model):
    """1-on-1 chat and system timeline events inside a shortlisted Application."""

    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages', null=True, blank=True)
    body = models.TextField(max_length=2000)
    is_system = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']
        indexes = [
            models.Index(fields=['application', 'id'], name='msg_app_id_idx'),
        ]

    def __str__(self):
        sender_name = self.sender.username if self.sender else 'System'
        return f"Message #{self.id} by {sender_name} on App #{self.application_id}"


class Notification(models.Model):
    """In-app notifications displayed in the global topbar bell dropdown."""

    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    kind = models.CharField(max_length=32, default='INFO')
    title = models.CharField(max_length=160)
    body = models.CharField(max_length=255, blank=True, default='')
    target_url = models.CharField(max_length=255, blank=True, default='')
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['recipient', 'is_read', '-created_at'], name='notif_recip_read_idx'),
        ]

    def __str__(self):
        return f"Notification({self.recipient.username}: {self.title})"


class SavedSearch(models.Model):
    """A job-board filter combination saved by a user for quick reuse + alerts."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='saved_searches')
    name = models.CharField(max_length=120, blank=True, default='')
    filters = models.JSONField(default=dict, blank=True)
    notify = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_notified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at', '-id']
        indexes = [
            models.Index(fields=['user', '-created_at'], name='savedsearch_user_idx'),
        ]

    def __str__(self):
        return f"SavedSearch({self.user.username}: {self.name or self.filters})"


class Review(models.Model):
    """Post-hire rating and feedback submitted by a Guardian for a hired Tutor."""

    application = models.OneToOneField(Application, on_delete=models.CASCADE, related_name='review')
    reviewer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews_given')
    tutor = models.ForeignKey(TutorProfile, on_delete=models.CASCADE, related_name='reviews')
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(max_length=1000, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Review {self.rating}/5 for {self.tutor.profile.user.username}"


class AdminProfile(models.Model):
    """Staff identity for the custom admin panel.

    Only accounts with an active AdminProfile row may sign in to the panel.
    Normal tutor/guardian signups (including social login) never create one;
    rows are created solely by a Super Admin (or the bootstrap command).
    """

    ROLE_CHOICES = [
        ('SUPER_ADMIN', _('Super Admin')),
        ('ADMIN', _('Admin')),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='admin_profile')
    email = models.EmailField(unique=True)
    display_name = models.CharField(max_length=150, blank=True, default='')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='ADMIN')
    is_active = models.BooleanField(default=True)
    invited_by = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.SET_NULL, related_name='invited_admins',
    )
    # Invite tokens are stored hashed; the raw token only exists in the invite link.
    invite_token_hash = models.CharField(max_length=64, blank=True, default='')
    invite_expires_at = models.DateTimeField(null=True, blank=True)
    last_login_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['role', 'is_active'], name='admin_role_active_idx'),
        ]

    @property
    def is_super_admin(self):
        return self.role == 'SUPER_ADMIN'

    def __str__(self):
        return f"{self.email} ({self.get_role_display()})"


class AdminActivityLog(models.Model):
    """Immutable audit trail of every admin-panel action."""

    ACTION_CHOICES = [
        ('LOGIN', _('Login')),
        ('ADD_ADMIN', _('Add admin')),
        ('RESEND_INVITE', _('Resend invite')),
        ('DEACTIVATE_ADMIN', _('Deactivate admin')),
        ('REACTIVATE_ADMIN', _('Reactivate admin')),
        ('BAN_TUTOR', _('Ban tutor')),
        ('UNBAN_TUTOR', _('Unban tutor')),
        ('BAN_GUARDIAN', _('Ban guardian')),
        ('UNBAN_GUARDIAN', _('Unban guardian')),
        ('VERIFY_TUTOR', _('Verify tutor')),
        ('VERIFY_GUARDIAN', _('Verify guardian')),
        ('EDIT_TUTOR_PROFILE', _('Edit tutor profile')),
        ('EDIT_GUARDIAN_PROFILE', _('Edit guardian profile')),
        ('CREATE_POST_ON_BEHALF', _('Create post on behalf')),
        ('CLOSE_POST', _('Close post')),
        ('TICKET_REPLY', _('Ticket reply')),
        ('TICKET_INTERNAL_NOTE', _('Ticket internal note')),
        ('TICKET_STATUS_CHANGE', _('Ticket status change')),
        ('TICKET_ASSIGN', _('Ticket assignment')),
        ('PASSWORD_CHANGE', _('Password change')),
    ]

    admin = models.ForeignKey(AdminProfile, on_delete=models.CASCADE, related_name='activity_logs')
    admin_email_snapshot = models.EmailField()
    admin_role_snapshot = models.CharField(max_length=20, blank=True, default='')
    action = models.CharField(max_length=40, choices=ACTION_CHOICES)
    target_type = models.CharField(max_length=50, blank=True, default='')
    target_id = models.BigIntegerField(null=True, blank=True)
    target_label = models.CharField(max_length=255, blank=True, default='')
    reason = models.TextField(blank=True, default='')
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-id']
        indexes = [
            models.Index(fields=['admin', '-created_at'], name='actlog_admin_created_idx'),
            models.Index(fields=['action', '-created_at'], name='actlog_action_created_idx'),
            models.Index(fields=['target_type', 'target_id'], name='actlog_target_idx'),
        ]

    def __str__(self):
        return f"{self.admin_email_snapshot} · {self.action} · {self.target_type}#{self.target_id}"


class SupportTicket(models.Model):
    """A report opened by a tutor or guardian against a user profile or a job post."""

    CATEGORY_CHOICES = [
        ('FAKE_PROFILE', _('Fake profile')),
        ('SCAM_PAYMENT', _('Asking advance payment / scam')),
        ('ABUSIVE_BEHAVIOR', _('Abusive behavior')),
        ('WRONG_INFO', _('Wrong or fake information')),
        ('FAKE_POST', _('Fake or duplicate post')),
        ('OTHER', _('Other')),
    ]
    STATUS_CHOICES = [
        ('OPEN', _('Open')),
        ('IN_REVIEW', _('In review')),
        ('RESOLVED', _('Resolved')),
        ('DISMISSED', _('Dismissed')),
    ]
    TARGET_TYPE_CHOICES = [
        ('USER', _('User profile')),
        ('POST', _('Tuition post')),
    ]

    reporter = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='support_tickets')
    reporter_role = models.CharField(max_length=10, choices=Profile.ROLE_CHOICES, blank=True, default='')
    target_type = models.CharField(max_length=10, choices=TARGET_TYPE_CHOICES)
    target_profile = models.ForeignKey(
        Profile, null=True, blank=True, on_delete=models.CASCADE, related_name='tickets_against_profile',
    )
    target_post = models.ForeignKey(
        TuitionJobPost, null=True, blank=True, on_delete=models.CASCADE, related_name='tickets',
    )
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES)
    description = models.TextField(max_length=2000)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='OPEN', db_index=True)
    assigned_admin = models.ForeignKey(
        AdminProfile, null=True, blank=True, on_delete=models.SET_NULL, related_name='assigned_tickets',
    )
    resolved_by = models.ForeignKey(
        AdminProfile, null=True, blank=True, on_delete=models.SET_NULL, related_name='resolved_tickets',
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', '-created_at'], name='ticket_status_created_idx'),
            models.Index(fields=['reporter', '-created_at'], name='ticket_reporter_created_idx'),
            models.Index(fields=['assigned_admin', 'status'], name='ticket_assigned_status_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(target_type='USER', target_profile__isnull=False, target_post__isnull=True)
                    | models.Q(target_type='POST', target_post__isnull=False, target_profile__isnull=True)
                ),
                name='ticket_target_xor',
            ),
        ]

    @property
    def code(self):
        return f"TKT-{self.id:05d}"

    def __str__(self):
        return f"{self.code} · {self.get_category_display()} · {self.status}"


class TicketImage(models.Model):
    """Evidence image attached to a support ticket (served only to reporter/admins)."""

    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='ticket_images/%Y/%m/')
    original_name = models.CharField(max_length=255, blank=True, default='')
    uploaded_by = models.ForeignKey(Profile, on_delete=models.CASCADE, related_name='ticket_images')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']

    def __str__(self):
        return f"Image #{self.id} on ticket {self.ticket_id}"


class TicketUpdate(models.Model):
    """One timeline entry on a support ticket (reply, internal note, or system event)."""

    AUTHOR_KIND_CHOICES = [
        ('REPORTER', _('Reporter')),
        ('ADMIN', _('Admin')),
        ('SYSTEM', _('System')),
    ]

    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name='updates')
    author = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='ticket_updates')
    author_kind = models.CharField(max_length=20, choices=AUTHOR_KIND_CHOICES)
    body = models.TextField(max_length=2000)
    is_internal = models.BooleanField(default=False, help_text=_("Internal notes are visible only to admins"))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']
        indexes = [
            models.Index(fields=['ticket', 'created_at'], name='ticketupd_ticket_created_idx'),
        ]

    def __str__(self):
        return f"Update #{self.id} on ticket {self.ticket_id} ({self.author_kind})"


# Signals to automatically manage Profile, GuardianProfile, and TutorProfile creation
@receiver(post_save, sender=User)
def create_or_save_user_profile(sender, instance, created, **kwargs):
    if created:
        # Superusers get GUARDIAN role automatically; everyone else selects later
        role = 'GUARDIAN' if instance.is_superuser else ''
        Profile.objects.create(user=instance, role=role)
    else:
        if hasattr(instance, 'profile'):
            instance.profile.save()
        else:
            role = 'GUARDIAN' if instance.is_superuser else ''
            Profile.objects.create(user=instance, role=role)


@receiver(post_save, sender=Profile)
def create_role_subprofiles(sender, instance, created, **kwargs):
    if instance.role == 'TUTOR':
        TutorProfile.objects.get_or_create(
            profile=instance,
            defaults={
                'education_background': 'Not specified yet',
                'institution': 'Not specified yet',
                'expertise': 'Not specified yet',
                'expected_salary': 0.00,
            },
        )
    elif instance.role == 'GUARDIAN':
        GuardianProfile.objects.get_or_create(profile=instance)
