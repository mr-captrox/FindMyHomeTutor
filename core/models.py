from django.db import models
from django.contrib.auth.models import User

class Profile(models.Model):
    ROLE_CHOICES = [
        ('GUARDIAN', 'Guardian'),
        ('TUTOR', 'Tutor'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, blank=True, default='')

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"


class TutorProfile(models.Model):
    GENDER_CHOICES = [
        ('MALE', 'Male'),
        ('FEMALE', 'Female'),
        ('OTHER', 'Other'),
    ]

    profile = models.OneToOneField(Profile, on_delete=models.CASCADE, related_name='tutor_profile')
    
    # Personal Info
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, blank=True, default='')
    phone_number = models.CharField(max_length=20, blank=True, default='', help_text="WhatsApp enabled phone number")
    email_contact = models.EmailField(blank=True, default='')
    city = models.CharField(max_length=100, blank=True, default='')
    current_area = models.CharField(max_length=100, blank=True, default='')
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
        ('OPEN', 'Open'),
        ('ON-HOLD', 'On Hold'),
        ('FILLED', 'Filled'),
        ('CLOSED', 'Closed'),
    ]
    GENDER_REQ_CHOICES = [
        ('MALE', 'Male'),
        ('FEMALE', 'Female'),
        ('ANY', 'Any'),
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

    def __str__(self):
        return f"{self.subject} for class {self.student_class} by {self.guardian.user.username}"


class Application(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('SCHEDULING', 'Shortlisted/Scheduling'),
        ('INTERVIEWING', 'Interviewing'),
        ('WAITING_CONFIRMATION', 'Waiting Confirmation'),
        ('ACCEPTED', 'Accepted'),
        ('HIRED', 'Hired'),
        ('REJECTED', 'Rejected'),
    ]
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

    def __str__(self):
        return f"Application by {self.tutor.profile.user.username} to {self.job_post.subject} (Status: {self.status})"


# Signals to automatically manage Profile and TutorProfile creation
from django.db.models.signals import post_save
from django.dispatch import receiver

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
def create_tutor_profile(sender, instance, created, **kwargs):
    if instance.role == 'TUTOR':
        TutorProfile.objects.get_or_create(
            profile=instance,
            defaults={
                'education_background': 'Not specified yet',
                'institution': 'Not specified yet',
                'expertise': 'Not specified yet',
                'expected_salary': 0.00
            }
        )
