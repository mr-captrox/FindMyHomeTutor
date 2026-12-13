"""Transactional matchmaking state machine, messaging, and notification services."""
from __future__ import annotations

from django.db import transaction
from django.http import Http404
from django.urls import reverse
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
    """Block guardian actions (shortlist, propose, hire, message, post status) while banned."""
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


def propose_schedule_tx(guardian_profile: Profile, app_id: int, cleaned_data: dict) -> Application:
    """Save Guardian's proposed interview slots and optional contact phone during SCHEDULING."""
    _ensure_guardian_not_banned(guardian_profile)
    with transaction.atomic():
        application = _get_locked_application_for_guardian(guardian_profile, app_id)
        if application.status != 'SCHEDULING':
            raise MatchmakingError(_("Interview slots can only be proposed while scheduling."), status_code=409)

        application.proposed_time_1 = cleaned_data.get('proposed_time_1', '')
        application.proposed_time_2 = cleaned_data.get('proposed_time_2', '')
        application.proposed_time_3 = cleaned_data.get('proposed_time_3', '')
        application.guardian_phone_provided = cleaned_data.get('guardian_phone_provided', '')
        application.save(
            update_fields=[
                'proposed_time_1',
                'proposed_time_2',
                'proposed_time_3',
                'guardian_phone_provided',
                'updated_at',
            ]
        )

        slots = [s for s in (application.proposed_time_1, application.proposed_time_2, application.proposed_time_3) if s]
        summary = ', '.join(slots) if slots else f"Direct phone contact ({application.guardian_phone_provided})"
        add_system_message(
            application,
            _("%(guardian)s proposed interview options: %(summary)s.") % {"guardian": guardian_profile.user.username, "summary": summary},
            actor=guardian_profile.user,
        )
        create_notification(
            recipient=application.tutor.profile.user,
            kind='SCHEDULE',
            title=_("Interview slots proposed for %(subject)s") % {"subject": application.job_post.subject},
            body=_("Select a time slot to confirm your video interview."),
            target_url=reverse('structured_chat', args=[application.id]),
        )
    return application


def accept_schedule_tx(tutor_profile: TutorProfile, app_id: int, selected_slot: str) -> Application:
    """Validate Tutor's selected slot against Guardian proposals and move to INTERVIEWING."""
    if tutor_profile.is_currently_banned:
        raise MatchmakingError(_("Your account has been banned."), status_code=403)

    slot = (selected_slot or '').strip()
    if not slot:
        raise MatchmakingError(_("Please select an interview time slot."), status_code=400)

    with transaction.atomic():
        application = _get_locked_application_for_tutor(tutor_profile, app_id)
        if application.status != 'SCHEDULING':
            raise MatchmakingError(_("Scheduling is not active for this application."), status_code=409)

        valid_slots = {
            s.strip()
            for s in (application.proposed_time_1, application.proposed_time_2, application.proposed_time_3)
            if s and s.strip()
        }
        if application.guardian_phone_provided:
            valid_slots.add(application.guardian_phone_provided.strip())
            valid_slots.add('Direct Phone Contact')

        if slot not in valid_slots:
            raise MatchmakingError(_("Selected slot does not match the guardian's proposed options."), status_code=400)

        application.selected_time = slot
        application.status = 'INTERVIEWING'
        if not application.interview_room_name:
            application.interview_room_name = f"interview-room-{application.id}"
        application.save(update_fields=['selected_time', 'status', 'interview_room_name', 'updated_at'])

        add_system_message(
            application,
            _("%(username)s confirmed interview slot: %(slot)s.") % {"username": tutor_profile.profile.user.username, "slot": slot},
            actor=tutor_profile.profile.user,
        )
        create_notification(
            recipient=application.job_post.guardian.user,
            kind='INTERVIEW',
            title=_("Interview confirmed for %(subject)s") % {"subject": application.job_post.subject},
            body=_("%(username)s confirmed %(slot)s.") % {"username": tutor_profile.profile.user.username, "slot": slot},
            target_url=reverse('interview_room', args=[application.id]),
        )

    # Provision Daily.co room outside the database lock window
    create_or_get_daily_room(application)
    return application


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
