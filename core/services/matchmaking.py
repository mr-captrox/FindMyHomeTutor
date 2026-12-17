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
    SavedSearch,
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


def _education_section_complete(values) -> bool:
    """A started education section must be filled completely (all-or-nothing)."""
    present = [
        value is not None and str(value).strip() != ''
        for value in values
    ]
    return all(present)


def _has_complete_university_record(tutor: TutorProfile) -> bool:
    """At least one complete Honours or Masters record is required."""
    honours_complete = _education_section_complete((
        tutor.honours_dept, tutor.honours_univ, tutor.honours_cgpa, tutor.honours_passing_year,
    ))
    masters_complete = _education_section_complete((
        tutor.masters_dept, tutor.masters_univ, tutor.masters_cgpa, tutor.masters_passing_year,
    ))
    if honours_complete or masters_complete:
        return True
    # A partially started university section does not satisfy the requirement
    # on its own; the other (complete) section may still qualify the tutor.
    return False


def is_tutor_profile_complete(tutor: TutorProfile) -> bool:
    """Return True when all mandatory tutor onboarding + education fields are set.

    Education required before applying: complete SSC, complete HSC, the
    tutor's current institution/year, and at least one complete university
    record (Honours or Masters, kept as separate records).
    """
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
    if not _education_section_complete((
        tutor.ssc_group, tutor.ssc_result, tutor.ssc_passing_year, tutor.ssc_school,
    )):
        return False
    if not _education_section_complete((
        tutor.hsc_group, tutor.hsc_result, tutor.hsc_passing_year, tutor.hsc_college,
    )):
        return False
    if not _has_complete_university_record(tutor):
        return False
    return tutor.expected_salary > 0


def _tutor_field_present(value) -> bool:
    return bool(value is not None and str(value).strip() and str(value).strip() != 'Not specified yet')


def tutor_profile_completeness(tutor: TutorProfile) -> dict:
    """Per-section completeness for the dashboard meter.

    Does not change the all-or-nothing ``is_tutor_profile_complete`` gate:
    every section must be complete before applying is allowed, but this
    helper tells the tutor exactly which section is still missing.
    """
    personal_complete = all(_tutor_field_present(v) for v in (tutor.phone_number, tutor.city, tutor.current_area))
    academic_complete = all(_tutor_field_present(v) for v in (
        tutor.institution, tutor.academic_year, tutor.medium, tutor.expertise, tutor.education_background,
    ))
    ssc_complete = _education_section_complete((
        tutor.ssc_group, tutor.ssc_result, tutor.ssc_passing_year, tutor.ssc_school,
    ))
    hsc_complete = _education_section_complete((
        tutor.hsc_group, tutor.hsc_result, tutor.hsc_passing_year, tutor.hsc_college,
    ))
    university_salary_complete = bool(_has_complete_university_record(tutor) and (tutor.expected_salary or 0) > 0)
    sections = [
        {
            'key': 'personal',
            'label': _("Contact & area"),
            'complete': personal_complete,
            'tab': 'personal',
            'anchor': 'phone_number',
        },
        {
            'key': 'academic',
            'label': _("Current studies & subjects"),
            'complete': academic_complete,
            'tab': 'academic',
            'anchor': 'institution',
        },
        {
            'key': 'ssc',
            'label': _("SSC result"),
            'complete': ssc_complete,
            'tab': 'academic',
            'anchor': 'ssc_group',
        },
        {
            'key': 'hsc',
            'label': _("HSC result"),
            'complete': hsc_complete,
            'tab': 'academic',
            'anchor': 'hsc_group',
        },
        {
            'key': 'university',
            'label': _("University record & expected salary"),
            'complete': university_salary_complete,
            'tab': 'academic',
            'anchor': 'honours_dept',
        },
    ]
    completed = sum(1 for section in sections if section['complete'])
    next_missing = next((section for section in sections if not section['complete']), None)
    return {
        'complete': completed == len(sections),
        'completed': completed,
        'total': len(sections),
        'sections': sections,
        'next_missing': next_missing,
    }


def saved_search_matches_job(filters: dict, job: TuitionJobPost) -> bool:
    """Return True when ``job`` matches a SavedSearch filter dictionary."""
    filters = filters or {}
    q = (filters.get('q') or '').strip()
    if q:
        haystacks = [
            job.subject, job.student_class, job.medium, job.location, job.location_details,
            job.institute, job.division, job.district, job.upazila, job.ward_union, job.area,
        ]
        if not any(q.lower() in (value or '').lower() for value in haystacks):
            return False
    student_class = (filters.get('student_class') or '').strip()
    if student_class and (job.student_class or '').strip().lower() != student_class.lower():
        return False
    medium = (filters.get('medium') or '').strip()
    if medium and medium.lower() not in (job.medium or '').lower():
        return False
    location = (filters.get('location') or '').strip()
    if location:
        loc_l = location.lower()
        location_values = [
            job.location, job.location_details, job.division, job.district,
            job.upazila, job.ward_union, job.area,
        ]
        guardian_profile = getattr(job.guardian, 'guardian_profile', None)
        if guardian_profile is not None:
            location_values += [guardian_profile.area, guardian_profile.city]
        if not any(loc_l in (value or '').lower() for value in location_values):
            return False
    gender = (filters.get('gender') or '').strip()
    if gender in ('MALE', 'FEMALE', 'ANY') and job.wanted_teacher_gender != gender:
        return False
    for geo_field in ('division', 'district', 'upazila', 'ward_union', 'area'):
        geo_value = (filters.get(geo_field) or '').strip()
        if not geo_value:
            continue
        field_value = (getattr(job, geo_field, '') or '').strip()
        if field_value.lower() != geo_value.lower() and geo_value.lower() not in (job.location or '').lower():
            return False
    return True


def notify_saved_searches_for_job(job: TuitionJobPost) -> int:
    """Notify tutors whose saved searches match a newly posted job."""
    from urllib.parse import urlencode

    if job.status != 'OPEN':
        return 0
    created_count = 0
    searches = (
        SavedSearch.objects.filter(notify=True, user__profile__role='TUTOR')
        .exclude(user=job.guardian.user)
        .select_related('user')
    )
    for search in searches:
        if not saved_search_matches_job(search.filters, job):
            continue
        query = urlencode({'code': f'FMHT-{job.id:05d}'})
        create_notification(
            recipient=search.user,
            kind='SAVED_SEARCH',
            title=_("New tuition matches your saved search: %(subject)s") % {"subject": job.subject},
            body=_("FMHT-%(id)05d · Class %(student_class)s · %(location)s") % {
                "id": job.id,
                "student_class": job.student_class,
                "location": job.structured_location or job.location,
            },
            target_url=f"{reverse('job_board')}?{query}",
        )
        search.last_notified_at = timezone.now()
        search.save(update_fields=['last_notified_at'])
        created_count += 1
    return created_count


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
    # Staff accounts (active AdminProfile) never apply, even if the same
    # account also holds a tutor profile.
    try:
        _admin_profile = tutor_profile.profile.user.admin_profile
    except Exception:
        _admin_profile = None
    if _admin_profile is not None and _admin_profile.is_active:
        raise MatchmakingError(_("Access Denied: Admin accounts cannot apply for tuition."), status_code=403)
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


def format_session_duration(total_seconds) -> str:
    """Short localized label for a completed video-session duration."""
    seconds = max(0, int(total_seconds or 0))
    if seconds < 30:
        return _("<1 min")
    if seconds < 60:
        return _("1 min")
    minutes = seconds // 60
    if minutes < 60:
        return _("%(minutes)d min") % {"minutes": minutes}
    hours, mins = divmod(minutes, 60)
    if mins:
        return _("%(hours)d h %(minutes)d min") % {"hours": hours, "minutes": mins}
    return _("%(hours)d h") % {"hours": hours}


def _session_field_names(role: str):
    prefix = 'guardian' if role == 'GUARDIAN' else 'tutor'
    return {
        'prefix': prefix,
        'presence': f'{prefix}_joined_at',
        'started': f'{prefix}_session_started_at',
        'ended': f'{prefix}_session_ended_at',
        'duration': f'{prefix}_last_session_duration_seconds',
    }


def _username_for_role(application: Application, role: str) -> str:
    if role == 'GUARDIAN':
        return application.job_post.guardian.user.username
    return application.tutor.profile.user.username


def _finalize_session_locked(application: Application, role: str, end_at=None, expired: bool = False) -> bool:
    """End one side's open video session (caller must hold the row lock).

    Saves the last-session duration, clears presence, and posts a system
    leave message. Returns True when a session was actually finalized.
    Explicit leaves end at ``end_at`` (now by default); stale expiry ends at
    the last heartbeat, which is when the participant actually disappeared.
    """
    fields = _session_field_names(role)
    started_at = getattr(application, fields['started'])
    presence_at = getattr(application, fields['presence'])
    ended_at = getattr(application, fields['ended'])
    if ended_at is not None and presence_at is None:
        return False
    if started_at is None and presence_at is None:
        return False
    start = started_at or presence_at
    if expired:
        end = presence_at or end_at or timezone.now()
        if end < start:
            end = start
    else:
        end = end_at or timezone.now()
        if end < start:
            end = start
    duration_seconds = max(0, int((end - start).total_seconds()))
    setattr(application, fields['ended'], end)
    setattr(application, fields['duration'], duration_seconds)
    setattr(application, fields['presence'], None)
    application.save(update_fields=[fields['presence'], fields['started'], fields['ended'], fields['duration'], 'updated_at'])
    username = _username_for_role(application, role)
    add_system_message(
        application,
        _("%(username)s left the Interview (Video Call). Last session: %(duration)s.") % {
            "username": username,
            "duration": format_session_duration(duration_seconds),
        },
        actor=application.job_post.guardian.user if role == 'GUARDIAN' else application.tutor.profile.user,
    )
    return True


def _finalize_if_stale(application: Application, role: str) -> bool:
    fields = _session_field_names(role)
    presence_at = getattr(application, fields['presence'])
    started_at = getattr(application, fields['started'])
    ended_at = getattr(application, fields['ended'])
    if presence_at is None or ended_at is not None:
        return False
    if started_at is None and presence_at is None:
        return False
    if application._presence_is_fresh(presence_at):
        return False
    return _finalize_session_locked(application, role, expired=True)


def finalize_stale_video_sessions_tx(profile: Profile, app_id: int) -> Application:
    """Finalize any stale video sessions for this application.

    Called on read paths (chat / panel / status polls) so a participant who
    closed the tab without clicking Leave still gets a leave timeline entry
    with their last-session duration instead of staying "joined" forever.
    """
    with transaction.atomic():
        application = _lock_application_for_role(profile, app_id)
        _finalize_if_stale(application, 'GUARDIAN')
        _finalize_if_stale(application, 'TUTOR')
    return application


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

        # Rejoining after a stale (unclean) exit first closes the previous
        # session so its duration/leave message are not lost; a fresh
        # rejoin/heartbeat never resets the running session start.
        _finalize_if_stale(application, role)
        fields = _session_field_names(role)
        already_in = application.guardian_in_video_room if role == 'GUARDIAN' else application.tutor_in_video_room
        now = timezone.now()
        setattr(application, fields['presence'], now)
        update_fields = [fields['presence'], 'updated_at']
        if not already_in:
            setattr(application, fields['started'], now)
            setattr(application, fields['ended'], None)
            update_fields += [fields['started'], fields['ended']]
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
    """End the caller's video session: save last-session duration, clear
    presence, and post a leave timeline message. Status is kept so either
    side can rejoin the same room later. Safe to call repeatedly and from
    a page-exit beacon (no-op when the session already ended)."""
    with transaction.atomic():
        application = _lock_application_for_role(profile, app_id)
        # If the heartbeat already went stale, close it as an expiry first;
        # either way exactly one leave message is produced per session.
        if not _finalize_if_stale(application, profile.role):
            _finalize_session_locked(application, profile.role)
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
            Application.objects.filter(id=app_id, job_post__guardian=profile, guardian_session_ended_at__isnull=True)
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
            Application.objects.filter(id=app_id, tutor=tutor_profile, tutor_session_ended_at__isnull=True)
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
