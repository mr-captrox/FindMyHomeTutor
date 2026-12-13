from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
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

    def __str__(self):
        return f"Guardian: {self.profile.user.username}"


class TutorProfile(models.Model):
    GENDER_CHOICES = [
        ('MALE', _('Male')),
        ('FEMALE', _('Female')),
        ('OTHER', _('Other')),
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
    honours_dept = models.CharField(max_length=100, blank=True, default='', help_text="Honours Department")
    honours_univ = models.CharField(max_length=255, blank=True, default='', help_text="Honours University")
    hsc_group = models.CharField(max_length=50, blank=True, default='', help_text="HSC Group (e.g. Science)")
    hsc_result = models.CharField(max_length=20, blank=True, default='', help_text="HSC GPA/Result")
    hsc_college = models.CharField(max_length=255, blank=True, default='', help_text="HSC College")
    ssc_group = models.CharField(max_length=50, blank=True, default='', help_text="SSC Group")
    ssc_result = models.CharField(max_length=20, blank=True, default='', help_text="SSC GPA/Result")
    ssc_school = models.CharField(max_length=255, blank=True, default='', help_text="SSC School")

    # Basic Info
    education_background = models.TextField(help_text="Highest degree or background details", blank=True, default='')
    institution = models.CharField(max_length=255, help_text="University, college or school", blank=True, default='')
    expertise = models.CharField(max_length=255, help_text="Subjects or areas of expertise (e.g. Mathematics, Physics)", blank=True, default='')
    expected_salary = models.DecimalField(max_digits=10, decimal_places=2, help_text="Expected salary per month", default=0.00)
    is_verified = models.BooleanField(default=False)
    is_banned = models.BooleanField(default=False)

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
    STATUS_CHOICES = [
        ('PENDING', _('Pending')),
        ('SCHEDULING', _('Shortlisted/Scheduling')),
        ('INTERVIEWING', _('Interviewing')),
        ('WAITING_CONFIRMATION', 'Waiting Confirmation'),
        ('ACCEPTED', _('Accepted')),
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

    # Structured scheduling details
    proposed_time_1 = models.CharField(max_length=255, blank=True, default='', help_text="Guardian proposed time slot 1")
    proposed_time_2 = models.CharField(max_length=255, blank=True, default='', help_text="Guardian proposed time slot 2")
    proposed_time_3 = models.CharField(max_length=255, blank=True, default='', help_text="Guardian proposed time slot 3")
    guardian_phone_provided = models.CharField(max_length=50, blank=True, default='', help_text="Guardian contact phone")
    
    selected_time = models.CharField(max_length=255, blank=True, default='', help_text="Confirmed interview slot")
    interview_room_name = models.CharField(max_length=100, blank=True, default='', help_text="Daily.co WebRTC room name")
    interview_room_url = models.URLField(max_length=500, blank=True, default='', help_text="Daily.co WebRTC room URL")

    class Meta:
        unique_together = ('tutor', 'job_post')
        indexes = [
            models.Index(fields=['job_post', 'status'], name='app_job_status_idx'),
            models.Index(fields=['tutor', 'status', '-created_at'], name='app_tutor_status_idx'),
        ]

    @property
    def is_terminal(self):
        return self.status in self.TERMINAL_STATUSES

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
