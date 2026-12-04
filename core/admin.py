from django.contrib import admin
from .models import (
    Application,
    GuardianProfile,
    Message,
    Notification,
    Profile,
    Review,
    TuitionJobPost,
    TutorProfile,
)

# Define actions for TutorProfile and Application admins
@admin.action(description="Verify selected tutors")
def verify_tutors(modeladmin, request, queryset):
    if hasattr(queryset.model, 'is_verified'):
        updated = queryset.update(is_verified=True)
    else:
        # If queryset is for Application
        tutors = TutorProfile.objects.filter(applications__in=queryset)
        updated = tutors.update(is_verified=True)
    modeladmin.message_user(request, f"Successfully verified {updated} tutor(s).")

@admin.action(description="Ban selected tutors")
def ban_tutors(modeladmin, request, queryset):
    if hasattr(queryset.model, 'is_banned'):
        updated = queryset.update(is_banned=True)
    else:
        # If queryset is for Application
        tutors = TutorProfile.objects.filter(applications__in=queryset)
        updated = tutors.update(is_banned=True)
    modeladmin.message_user(request, f"Successfully banned {updated} tutor(s).")

@admin.action(description="Unban selected tutors")
def unban_tutors(modeladmin, request, queryset):
    if hasattr(queryset.model, 'is_banned'):
        updated = queryset.update(is_banned=False)
    else:
        # If queryset is for Application
        tutors = TutorProfile.objects.filter(applications__in=queryset)
        updated = tutors.update(is_banned=False)
    modeladmin.message_user(request, f"Successfully unbanned {updated} tutor(s).")


class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role')
    list_filter = ('role',)
    search_fields = ('user__username', 'user__email', 'user__first_name', 'user__last_name')


class TutorProfileAdmin(admin.ModelAdmin):
    list_display = ('get_username', 'institution', 'expertise', 'expected_salary', 'is_verified', 'is_banned')
    list_filter = ('is_verified', 'is_banned', 'institution')
    search_fields = ('profile__user__username', 'institution', 'expertise')
    actions = [verify_tutors, ban_tutors, unban_tutors]

    def get_username(self, obj):
        return obj.profile.user.username
    get_username.short_description = 'Tutor Username'


class TuitionJobPostAdmin(admin.ModelAdmin):
    list_display = ('subject', 'student_class', 'salary_offer', 'location', 'days_per_week', 'status', 'get_guardian_username')
    list_filter = ('status', 'location', 'days_per_week')
    search_fields = ('subject', 'student_class', 'location', 'guardian__user__username')

    def get_guardian_username(self, obj):
        return obj.guardian.user.username
    get_guardian_username.short_description = 'Guardian'


class ApplicationAdmin(admin.ModelAdmin):
    list_display = ('id', 'tutor_username', 'tutor_verified', 'tutor_banned', 'job_post', 'status', 'created_at')
    list_filter = ('status', 'created_at', 'tutor__is_verified', 'tutor__is_banned')
    search_fields = ('tutor__profile__user__username', 'job_post__subject', 'job_post__student_class')
    actions = [verify_tutors, ban_tutors, unban_tutors]

    def tutor_username(self, obj):
        return obj.tutor.profile.user.username
    tutor_username.short_description = 'Tutor Username'

    def tutor_verified(self, obj):
        return obj.tutor.is_verified
    tutor_verified.boolean = True
    tutor_verified.short_description = 'Verified'

    def tutor_banned(self, obj):
        return obj.tutor.is_banned
    tutor_banned.boolean = True
    tutor_banned.short_description = 'Banned'

class GuardianProfileAdmin(admin.ModelAdmin):
    list_display = ('get_username', 'city', 'area', 'phone_number', 'is_verified')
    list_filter = ('is_verified', 'city')
    search_fields = ('profile__user__username', 'city', 'area', 'phone_number')

    def get_username(self, obj):
        return obj.profile.user.username
    get_username.short_description = 'Guardian Username'


class MessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'application', 'sender', 'is_system', 'created_at')
    list_filter = ('is_system', 'created_at')
    search_fields = ('body', 'sender__username')


class NotificationAdmin(admin.ModelAdmin):
    list_display = ('id', 'recipient', 'kind', 'title', 'is_read', 'created_at')
    list_filter = ('kind', 'is_read', 'created_at')
    search_fields = ('recipient__username', 'title', 'body')


class ReviewAdmin(admin.ModelAdmin):
    list_display = ('id', 'tutor', 'reviewer', 'rating', 'created_at')
    list_filter = ('rating', 'created_at')
    search_fields = ('tutor__profile__user__username', 'reviewer__username', 'comment')


admin.site.register(Profile, ProfileAdmin)
admin.site.register(GuardianProfile, GuardianProfileAdmin)
admin.site.register(TutorProfile, TutorProfileAdmin)
admin.site.register(TuitionJobPost, TuitionJobPostAdmin)
admin.site.register(Application, ApplicationAdmin)
admin.site.register(Message, MessageAdmin)
admin.site.register(Notification, NotificationAdmin)
admin.site.register(Review, ReviewAdmin)
