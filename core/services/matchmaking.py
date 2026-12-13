"""Transactional matchmaking state machine, messaging, and notification services."""
from __future__ import annotations

from django.db import transaction
from django.http import Http404
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _

from core.models import (
    Application,
    Message,
    Notification,
    Profile,
    Review,
    TuitionJobPost,
    TutorProfile,
)
from core.services.daily import create_or_get_daily_room


class MatchmakingError(Exception):
    """Domain error raised when a state transition or authorization invariant fails."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class IncompleteProfileError(MatchmakingError):
    """Raised when a tutor attempts to apply before completing mandatory profile fields."""

    def __init__(self):
        super().__init__(_("Please complete your tutor profile before applying to jobs."), status_code=400)


def is_tutor_profile_complete(tutor: TutorProfile) -> bool:
    """Return True when all mandatory tutor onboarding fields are populated."""
    required_fields = (
        tutor.phone_number,
        tutor.city,
        tutor.current_area,
        tutor.institution,
        tutor.academic_year,
        tutor.medium,
        tutor.expertise,
        tutor.education_background,
    )
    if any(not field or field == 'Not specified yet' for field in required_fields):
        return False
    return tutor.expected_salary > 0


def create_notification(recipient, kind: str, title: str, body: str = '', target_url: str = '') -> Notification:
    """Persist an in-app notification for a user."""
    return Notification.objects.create(
        recipient=recipient,
        kind=kind,
        title=title[:160],
        body=body[:255],
        target_url=target_url[:255],
    )


def add_system_message(application: Application, text: str, actor=None) -> Message:
    """Append a timeline audit event inside the application's conversation stream."""
    return Message.objects.create(
        application=application,
        sender=actor,
        body=text[:2000],
        is_system=True,
    )


def _get_locked_application_for_guardian(guardian_profile: Profile, app_id: int) -> Application:
    """Lock and return an Application owned by the given Guardian."""
    application = (
        Application.objects.select_for_update()
        .select_related('job_post__guardian__user', 'tutor__profile__user')
        .filter(id=app_id, job_post__guardian=guardian_profile)
        .first()
    )
    if application is None:
        raise Http404(_("Application not found."))
    return application


def _get_locked_application_for_tutor(tutor_profile: TutorProfile, app_id: int) -> Application:
    """Lock and return an Application owned by the given Tutor."""
    application = (
        Application.objects.select_for_update()
        .select_related('job_post__guardian__user', 'tutor__profile__user')
        .filter(id=app_id, tutor=tutor_profile)
        .first()
    )
    if application is None:
        raise Http404(_("Application not found."))
    return application


def _ensure_guardian_not_banned(guardian_profile: Profile) -> None:
    """Block guardian actions (shortlist, join video, hire, message, post status) while banned."""
    guardian_sub = getattr(guardian_profile, 'guardian_profile', None)
    if guardian_sub is not None and guardian_sub.is_currently_banned:
        raise MatchmakingError(_("Your guardian account has been banned."), status_code=403)


def apply_to_job_tx(tutor_profile: TutorProfile, job_id: int, proposed_time: str = 'Any time') -> tuple[Application, bool]:
    """Validate tutor eligibility and atomically create a PENDING application."""
    if tutor_profile.is_currently_banned:
        raise MatchmakingError(_("Your account has been banned. You cannot apply for jobs."), status_code=403)
    if not is_tutor_profile_complete(tutor_profile):
        raise IncompleteProfileError()

    cleaned_note = (proposed_time or 'Any time').strip()[:255] or 'Any time'

    with transaction.atomic():
        job = (
            TuitionJobPost.objects.select_for_update()
            .select_related('guardian__user')
            .filter(id=job_id, status='OPEN')
            .first()
        )
        if job is None:
            raise Http404(_("Open tuition job not found."))

        application, created = Application.objects.get_or_create(
            tutor=tutor_profile,
            job_post=job,
            defaults={
                'status': 'PENDING',
                'tutor_propose_time': cleaned_note,
            },
        )
        if created:
            add_system_message(
                application,
                _("%(username)s applied with availability note: %(note)s.") % {"username": tutor_profile.profile.user.username, "note": cleaned_note},
                actor=tutor_profile.profile.user,
            )
            create_notification(
                recipient=job.guardian.user,
                kind='APPLICATION',
                title=_("New application for %(subject)s") % {"subject": job.subject},
                body=_("%(username)s applied to your class %(student_class)s post.") % {"username": tutor_profile.profile.user.username, "student_class": job.student_class},
                target_url=reverse('guardian_dashboard'),
            )

    return application, created


def shortlist_application_tx(guardian_profile: Profile, app_id: int) -> Application:
    """Transition an application from PENDING to SCHEDULING."""
    _ensure_guardian_not_banned(guardian_profile)
    with transaction.atomic():
        application = _get_locked_application_for_guardian(guardian_profile, app_id)
        if application.status == 'SCHEDULING':
            return application
        if application.status != 'PENDING':
            raise MatchmakingError(_("Only pending applications can be shortlisted."), status_code=409)

        application.status = 'SCHEDULING'
        application.save(update_fields=['status', 'updated_at'])

        add_system_message(
            application,
            _("%(guardian)s shortlisted %(tutor)s for interview scheduling.") % {"guardian": guardian_profile.user.username, "tutor": application.tutor.profile.user.username},
            actor=guardian_profile.user,
        )
        create_notification(
            recipient=application.tutor.profile.user,
            kind='SHORTLIST',
            title=_("Shortlisted for %(subject)s") % {"subject": application.job_post.subject},
            body=_("The guardian shortlisted your application. Check the scheduling board."),
            target_url=reverse('structured_chat', args=[application.id]),
        )
    return application


def _lock_application_for_role(profile: Profile, app_id: int) -> Application:
    """Lock and return the application for the caller's role, enforcing bans."""
    if profile.role == 'GUARDIAN':
        _ensure_guardian_not_banned(profile)
        return _get_locked_application_for_guardian(profile, app_id)
    if profile.role == 'TUTOR':
        try:
            tutor_profile = profile.tutor_profile
        except TutorProfile.DoesNotExist:
            raise MatchmakingError(_("Access Denied: Please set up your Tutor Profile first."), status_code=403)
        if tutor_profile.is_currently_banned:
            raise MatchmakingError(_("Your account has been banned."), status_code=403)
        return _get_locked_application_for_tutor(tutor_profile, app_id)
    raise MatchmakingError(_("Role not configured."), status_code=403)


def join_video_room_tx(profile: Profile, app_id: int) -> Application:
    """Mark the caller as present in the video room and move to INTERVIEWING.

    The guardian can start the room at any time. The tutor may join only
    once the guardian is in the room (or when already present); the UI
    shows the tutor's Join Now button under exactly the same condition.
    """
    role = profile.role
    with transaction.atomic():
        application = _lock_application_for_role(profile, app_id)
        if application.status not in Application.VIDEO_JOINABLE_STATUSES:
            raise MatchmakingError(_("The video room is not available for this application yet."), status_code=409)
        if role == 'TUTOR' and not (application.guardian_in_video_room or application.tutor_in_video_room):
            raise MatchmakingError(
                _("The guardian hasn't joined the video room yet. The Join Now button will appear here once they join."),
                status_code=409,
            )

        own_field = 'guardian_joined_at' if role == 'GUARDIAN' else 'tutor_joined_at'
        already_in = application.guardian_in_video_room if role == 'GUARDIAN' else application.tutor_in_video_room
        setattr(application, own_field, timezone.now())

        update_fields = [own_field, 'updated_at']
        if application.status == 'SCHEDULING':
            application.status = 'INTERVIEWING'
            update_fields.append('status')
        if not application.interview_room_name:
            application.interview_room_name = f"interview-room-{application.id}"
            update_fields.append('interview_room_name')
        application.save(update_fields=update_fields)

        if not already_in:
            username = profile.user.username
            add_system_message(
                application,
                _("%(username)s joined the video room.") % {"username": username},
                actor=profile.user,
            )
            if role == 'GUARDIAN':
                recipient, target = application.tutor.profile.user, reverse('structured_chat', args=[application.id])
            else:
                recipient, target = application.job_post.guardian.user, reverse('interview_room', args=[application.id])
            create_notification(
                recipient=recipient,
                kind='INTERVIEW',
                title=_("Video room live for %(subject)s") % {"subject": application.job_post.subject},
                body=_("%(username)s is in the video room. Join now.") % {"username": username},
                target_url=target,
            )

    # Provision Daily.co room outside the database lock window
    create_or_get_daily_room(application)
    return application


def leave_video_room_tx(profile: Profile, app_id: int) -> Application:
    """Clear the caller's video-room presence (status is kept, so the
    other side can rejoin the same room later)."""
    with transaction.atomic():
        application = _lock_application_for_role(profile, app_id)
        own_field = 'guardian_joined_at' if profile.role == 'GUARDIAN' else 'tutor_joined_at'
        if getattr(application, own_field) is not None:
            setattr(application, own_field, None)
            application.save(update_fields=[own_field, 'updated_at'])
    return application


def heartbeat_video_room_tx(profile: Profile, app_id: int) -> bool:
    """Refresh the caller's video-room presence while their room page is open.

    Only refreshes an existing presence (never auto-joins). Returns True
    when a presence row was updated.
    """
    now = timezone.now()
    if profile.role == 'GUARDIAN':
        _ensure_guardian_not_banned(profile)
        updated = (
            Application.objects.filter(id=app_id, job_post__guardian=profile)
            .exclude(guardian_joined_at__isnull=True)
            .update(guardian_joined_at=now, updated_at=now)
        )
    elif profile.role == 'TUTOR':
        try:
            tutor_profile = profile.tutor_profile
        except TutorProfile.DoesNotExist:
            return False
        if tutor_profile.is_currently_banned:
            return False
        updated = (
            Application.objects.filter(id=app_id, tutor=tutor_profile)
            .exclude(tutor_joined_at__isnull=True)
            .update(tutor_joined_at=now, updated_at=now)
        )
    else:
        return False
    return bool(updated)


def finalize_hire_tx(guardian_profile: Profile, app_id: int) -> Application:
    """Atomically hire the selected tutor, mark job FILLED, and reject competing candidates."""
    _ensure_guardian_not_banned(guardian_profile)
    with transaction.atomic():
        job_ref = (
            Application.objects.filter(id=app_id, job_post__guardian=guardian_profile)
            .values('job_post_id')
            .first()
        )
        if job_ref is None:
            raise Http404(_("Application not found."))

        # Lock TuitionJobPost before Application rows to guarantee consistent lock order
        job = TuitionJobPost.objects.select_for_update().get(id=job_ref['job_post_id'])
        if job.status not in ('OPEN', 'ON-HOLD'):
            raise MatchmakingError(_("This job post is no longer open for hiring."), status_code=409)

        locked_apps = list(
            Application.objects.select_for_update()
            .select_related('tutor__profile__user')
            .filter(job_post=job)
            .order_by('id')
        )
        target_app = next((a for a in locked_apps if a.id == app_id), None)
        if target_app is None:
            raise Http404(_("Application not found."))

        allowed_hire_sources = ('INTERVIEWING', 'WAITING_CONFIRMATION', 'ACCEPTED')
        if target_app.status not in allowed_hire_sources:
            raise MatchmakingError(_("Candidate must reach the interview stage before hiring."), status_code=409)

        target_app.status = 'HIRED'
        target_app.save(update_fields=['status', 'updated_at'])

        job.status = 'FILLED'
        job.save(update_fields=['status', 'updated_at'])

        add_system_message(
            target_app,
            _("%(guardian)s hired %(tutor)s. Job marked as Filled.") % {"guardian": guardian_profile.user.username, "tutor": target_app.tutor.profile.user.username},
            actor=guardian_profile.user,
        )
        create_notification(
            recipient=target_app.tutor.profile.user,
            kind='HIRE',
            title=_("You were hired for %(subject)s!") % {"subject": job.subject},
            body=_("%(username)s finalized your contract.") % {"username": guardian_profile.user.username},
            target_url=reverse('interview_room', args=[target_app.id]),
        )

        competing_apps = [
            app for app in locked_apps
            if app.id != app_id and app.status not in Application.TERMINAL_STATUSES
        ]
        if competing_apps:
            competing_ids = [app.id for app in competing_apps]
            Application.objects.filter(id__in=competing_ids).update(status='REJECTED')
            for competing in competing_apps:
                add_system_message(
                    competing,
                    _("This tuition position has been filled by another candidate."),
                )
                create_notification(
                    recipient=competing.tutor.profile.user,
                    kind='REJECT',
                    title=_("Position filled: %(subject)s") % {"subject": job.subject},
                    body=_("The guardian hired another tutor for this tuition request."),
                    target_url=reverse('tutor_applications'),
                )

    return target_app


def reject_application_tx(guardian_profile: Profile, app_id: int) -> Application:
    """Allow a Guardian to reject an active application."""
    with transaction.atomic():
        application = _get_locked_application_for_guardian(guardian_profile, app_id)
        if application.status in Application.TERMINAL_STATUSES:
            raise MatchmakingError(_("This application has already concluded."), status_code=409)

        application.status = 'REJECTED'
        application.save(update_fields=['status', 'updated_at'])

        add_system_message(
            application,
            _("%(guardian)s passed on this application.") % {"guardian": guardian_profile.user.username},
            actor=guardian_profile.user,
        )
        create_notification(
            recipient=application.tutor.profile.user,
            kind='REJECT',
            title=_("Application update: %(subject)s") % {"subject": application.job_post.subject},
            body=_("The guardian decided to pass on this application."),
            target_url=reverse('tutor_applications'),
        )
    return application


def withdraw_application_tx(tutor_profile: TutorProfile, app_id: int) -> Application:
    """Allow a Tutor to withdraw an active application."""
    with transaction.atomic():
        application = _get_locked_application_for_tutor(tutor_profile, app_id)
        if application.status in Application.TERMINAL_STATUSES:
            raise MatchmakingError(_("This application can no longer be withdrawn."), status_code=409)

        application.status = 'WITHDRAWN'
        application.save(update_fields=['status', 'updated_at'])

        add_system_message(
            application,
            _("%(username)s withdrew their application.") % {"username": tutor_profile.profile.user.username},
            actor=tutor_profile.profile.user,
        )
        create_notification(
            recipient=application.job_post.guardian.user,
            kind='WITHDRAW',
            title=_("Application withdrawn: %(subject)s") % {"subject": application.job_post.subject},
            body=_("%(username)s withdrew their application.") % {"username": tutor_profile.profile.user.username},
            target_url=reverse('guardian_dashboard'),
        )
    return application


def update_job_status_tx(guardian_profile: Profile, job_id: int, new_status: str) -> TuitionJobPost:
    """Allow a Guardian to pause, reopen, or close a job post (unless FILLED)."""
    if new_status not in ('OPEN', 'ON-HOLD', 'CLOSED'):
        raise MatchmakingError(_("Invalid job status."), status_code=400)
    _ensure_guardian_not_banned(guardian_profile)

    with transaction.atomic():
        job = (
            TuitionJobPost.objects.select_for_update()
            .filter(id=job_id, guardian=guardian_profile)
            .first()
        )
        if job is None:
            raise Http404(_("Job post not found."))
        if job.status == 'FILLED':
            raise MatchmakingError(_("Filled job posts cannot change status."), status_code=409)

        job.status = new_status
        job.save(update_fields=['status', 'updated_at'])

        if new_status == 'CLOSED':
            active_apps = list(
                Application.objects.select_for_update()
                .select_related('tutor__profile__user')
                .filter(job_post=job)
                .exclude(status__in=Application.TERMINAL_STATUSES)
            )
            if active_apps:
                Application.objects.filter(id__in=[a.id for a in active_apps]).update(status='REJECTED')
                for app in active_apps:
                    add_system_message(app, _("This tuition job post was closed by the guardian."))
                    create_notification(
                        recipient=app.tutor.profile.user,
                        kind='REJECT',
                        title=_("Job closed: %(subject)s") % {"subject": job.subject},
                        body=_("The guardian closed this tuition job post."),
                        target_url=reverse('tutor_applications'),
                    )
    return job


def send_chat_message_tx(user, role: str, app_id: int, body: str) -> Message:
    """Persist a 1-on-1 message between Guardian and Tutor inside an active application."""
    cleaned_body = (body or '').strip()
    if not cleaned_body:
        raise MatchmakingError(_("Message cannot be empty."), status_code=400)
    if len(cleaned_body) > 2000:
        raise MatchmakingError(_("Message exceeds 2000 characters."), status_code=400)

    if role == 'GUARDIAN':
        _ensure_guardian_not_banned(user.profile)
        application = (
            Application.objects.select_related('job_post__guardian__user', 'tutor__profile__user')
            .filter(id=app_id, job_post__guardian=user.profile)
            .first()
        )
    elif role == 'TUTOR':
        tutor_profile = user.profile.tutor_profile
        if tutor_profile.is_currently_banned:
            raise MatchmakingError(_("Banned accounts cannot send messages."), status_code=403)
        application = (
            Application.objects.select_related('job_post__guardian__user', 'tutor__profile__user')
            .filter(id=app_id, tutor=tutor_profile)
            .first()
        )
    else:
        raise MatchmakingError(_("Role not configured."), status_code=403)

    if application is None:
        raise Http404(_("Conversation not found."))
    if application.status not in Application.ACTIVE_CONVERSATION_STATUSES:
        raise MatchmakingError(_("Messaging is only available for shortlisted or active conversations."), status_code=409)

    msg = Message.objects.create(
        application=application,
        sender=user,
        body=cleaned_body,
        is_system=False,
    )
    recipient = (
        application.tutor.profile.user
        if role == 'GUARDIAN'
        else application.job_post.guardian.user
    )
    create_notification(
        recipient=recipient,
        kind='MESSAGE',
        title=_("New message on %(subject)s") % {"subject": application.job_post.subject},
        body=_("%(username)s: %(message)s") % {"username": user.username, "message": cleaned_body[:90]},
        target_url=reverse('structured_chat', args=[application.id]),
    )
    return msg


def submit_review_tx(guardian_profile: Profile, app_id: int, rating: int, comment: str = '') -> Review:
    """Allow the Guardian to submit a single post-hire review for a HIRED tutor."""
    with transaction.atomic():
        application = _get_locked_application_for_guardian(guardian_profile, app_id)
        if application.status != 'HIRED':
            raise MatchmakingError(_("You can only review a hired tutor."), status_code=409)
        if hasattr(application, 'review') or Review.objects.filter(application=application).exists():
            raise MatchmakingError(_("You have already submitted a review for this hire."), status_code=409)

        review = Review.objects.create(
            application=application,
            reviewer=guardian_profile.user,
            tutor=application.tutor,
            rating=rating,
            comment=(comment or '').strip()[:1000],
        )
        create_notification(
            recipient=application.tutor.profile.user,
            kind='REVIEW',
            title=_("New %(rating)s-star review received") % {"rating": rating},
            body=_("%(username)s reviewed your tutoring on %(subject)s.") % {"username": guardian_profile.user.username, "subject": application.job_post.subject},
            target_url=reverse('interview_room', args=[application.id]),
        )
    return review
