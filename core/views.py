from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import DatabaseError, connection
from django.db.models import Avg, Count, Prefetch, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from .forms import (
    GuardianProfileForm,
    ReviewForm,
    SchedulingProposalForm,
    TuitionJobPostForm,
    TutorProfileForm,
)
from .models import Application, Message, Notification, Profile, TuitionJobPost, TutorProfile
from .services.daily import get_interview_embed_url
from .services.matchmaking import (
    IncompleteProfileError,
    MatchmakingError,
    accept_schedule_tx,
    apply_to_job_tx,
    finalize_hire_tx,
    is_tutor_profile_complete,
    propose_schedule_tx,
    reject_application_tx,
    send_chat_message_tx,
    shortlist_application_tx,
    submit_review_tx,
    update_job_status_tx,
    withdraw_application_tx,
)

HTMX_STOP_POLLING_STATUS = 286


def _forbidden(request, message):
    """Render the styled 403 template (status preserved) instead of bare text."""
    return render(request, "403.html", {"exception": message}, status=403)



def _require_profile(request, expected_role=None):
    """Return (profile, None) or (None, HttpResponseForbidden) for role checks."""
    try:
        profile = request.user.profile
    except Profile.DoesNotExist:
        return None, _forbidden(request, "Access Denied: User profile not found.")
    if expected_role and profile.role != expected_role:
        return None, _forbidden(request, f"Access Denied: Only {expected_role.title()}s can access this page.")
    return profile, None


def _require_tutor(request, allow_banned=False):
    """Return (profile, tutor_profile, None) or (None, None, HttpResponseForbidden)."""
    profile, err = _require_profile(request, expected_role='TUTOR')
    if err:
        return None, None, err
    try:
        tutor_profile = profile.tutor_profile
    except TutorProfile.DoesNotExist:
        return None, None, _forbidden(request, "Access Denied: Please set up your Tutor Profile first.")
    if not allow_banned and tutor_profile.is_banned:
        return None, None, _forbidden(request, "Your account has been banned. Access is restricted.")
    return profile, tutor_profile, None


def _get_participant_application(request, app_id, allow_banned=False):
    """Load an Application ensuring the caller is its Guardian or Tutor."""
    profile, err = _require_profile(request)
    if err:
        return None, None, err
    if profile.role == 'GUARDIAN':
        app = get_object_or_404(
            Application.objects.select_related('job_post__guardian__user', 'tutor__profile__user'),
            id=app_id,
            job_post__guardian=profile,
        )
        return profile, app, None
    if profile.role == 'TUTOR':
        _, tutor_profile, tutor_err = _require_tutor(request, allow_banned=allow_banned)
        if tutor_err:
            return None, None, tutor_err
        app = get_object_or_404(
            Application.objects.select_related('job_post__guardian__user', 'tutor__profile__user'),
            id=app_id,
            tutor=tutor_profile,
        )
        return profile, app, None
    return None, None, _forbidden(request, "Access Denied: Role not configured.")


def _redirect_response(request, target_url):
    """Return an HX-Redirect response for HTMX requests or standard redirect otherwise."""
    if request.headers.get('HX-Request') == 'true':
        response = HttpResponse()
        response['HX-Redirect'] = target_url
        return response
    return redirect(target_url)


@require_GET
def healthz_view(request):
    """Lightweight liveness/readiness endpoint verifying database connectivity."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        return JsonResponse({'status': 'error', 'database': 'unavailable'}, status=503)
    return JsonResponse({'status': 'ok', 'database': 'connected'})


def favicon_view(request):
    """Serve the inline SVG brand icon so browsers never 404 on /favicon.ico."""
    svg = (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'>"
        "<rect width='64' height='64' rx='16' fill='#059669'/>"
        "<path d='M32 16L10 26l22 10 18-8.2V42h4V26L32 16zm-12 16.4V42c0 4.4 5.4 8 12 8s12-3.6 12-8v-9.6L32 38l-12-5.6z' fill='white'/>"
        "</svg>"
    )
    return HttpResponse(svg, content_type="image/svg+xml")


def landing_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard_dispatch')
    return render(request, 'core/landing.html')


def signup_role_view(request, role):
    if role in ('GUARDIAN', 'TUTOR'):
        request.session['preferred_role'] = role
    return redirect('account_signup')


@login_required
def select_role_view(request):
    """Let the user pick GUARDIAN or TUTOR after their first login."""
    profile = request.user.profile
    if profile.role:
        return redirect('dashboard_dispatch')

    preferred_role = request.session.get('preferred_role')
    if request.method == 'POST':
        role = request.POST.get('role', '')
        if role in ('GUARDIAN', 'TUTOR'):
            profile.role = role
            profile.save()
            request.session.pop('preferred_role', None)
            return redirect('dashboard_dispatch')

    return render(request, 'core/select_role.html', {'preferred_role': preferred_role})


@login_required
def dashboard_home_view(request):
    profile, err = _require_profile(request)
    if err:
        return err

    if not profile.role:
        return redirect('select_role')

    context = {
        'profile': profile,
        'unread_notifications': Notification.objects.filter(recipient=request.user, is_read=False).count(),
        'recent_notifications': Notification.objects.filter(recipient=request.user)[:6],
    }

    if profile.role == 'GUARDIAN':
        jobs = TuitionJobPost.objects.filter(guardian=profile)
        context['total_posts'] = jobs.count()
        context['total_applications'] = Application.objects.filter(job_post__guardian=profile).count()
        context['active_chats'] = Application.objects.filter(
            job_post__guardian=profile,
            status__in=('SCHEDULING', 'INTERVIEWING'),
        ).count()
    else:
        try:
            tutor_profile = profile.tutor_profile
            context['total_applications'] = Application.objects.filter(tutor=tutor_profile).count()
            context['available_jobs'] = TuitionJobPost.objects.filter(status='OPEN').count()
            context['active_chats'] = Application.objects.filter(
                tutor=tutor_profile,
                status__in=('SCHEDULING', 'INTERVIEWING'),
            ).count()
            context['tutor_profile'] = tutor_profile
            context['is_profile_incomplete'] = not is_tutor_profile_complete(tutor_profile)
        except TutorProfile.DoesNotExist:
            context['total_applications'] = 0
            context['available_jobs'] = 0
            context['active_chats'] = 0

    return render(request, 'core/dashboard_home.html', context)


@login_required
def job_board_view(request):
    _, tutor_profile, err = _require_tutor(request)
    if err:
        return err

    jobs_qs = (
        TuitionJobPost.objects.filter(status='OPEN')
        .select_related('guardian__user')
        .order_by('-created_at')
    )
    search_query = request.GET.get('q', '').strip()
    medium_filter = request.GET.get('medium', '').strip()
    gender_filter = request.GET.get('gender', '').strip()

    if search_query:
        jobs_qs = jobs_qs.filter(
            Q(subject__icontains=search_query)
            | Q(student_class__icontains=search_query)
            | Q(location__icontains=search_query)
            | Q(institute__icontains=search_query)
        )
    if medium_filter:
        jobs_qs = jobs_qs.filter(medium__icontains=medium_filter)
    if gender_filter in ('MALE', 'FEMALE', 'ANY'):
        jobs_qs = jobs_qs.filter(wanted_teacher_gender=gender_filter)

    paginator = Paginator(jobs_qs, 12)
    page_obj = paginator.get_page(request.GET.get('page'))
    applied_job_ids = set(
        Application.objects.filter(tutor=tutor_profile).values_list('job_post_id', flat=True)
    )

    context = {
        'jobs': page_obj,
        'page_obj': page_obj,
        'total_jobs_count': paginator.count,
        'applied_job_ids': applied_job_ids,
        'tutor_profile': tutor_profile,
        'search_query': search_query,
        'medium_filter': medium_filter,
        'gender_filter': gender_filter,
    }
    return render(request, 'core/job_board.html', context)


@login_required
def guardian_dashboard_view(request):
    profile, err = _require_profile(request, expected_role='GUARDIAN')
    if err:
        return err

    search_query = request.GET.get('q', '').strip()
    jobs_qs = (
        TuitionJobPost.objects.filter(guardian=profile)
        .prefetch_related(
            Prefetch(
                'applications',
                queryset=Application.objects.select_related('tutor__profile__user').order_by('-created_at'),
            )
        )
        .order_by('-created_at')
    )
    if search_query:
        jobs_qs = jobs_qs.filter(
            Q(subject__icontains=search_query)
            | Q(student_class__icontains=search_query)
            | Q(location__icontains=search_query)
            | Q(institute__icontains=search_query)
        )

    paginator = Paginator(jobs_qs, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'jobs': page_obj,
        'page_obj': page_obj,
        'search_query': search_query,
        'profile': profile,
    }
    return render(request, 'core/guardian_dashboard.html', context)


@login_required
@require_POST
def apply_to_job(request, job_id):
    _, tutor_profile, err = _require_tutor(request)
    if err:
        return err

    tutor_propose_time = request.POST.get('tutor_propose_time', 'Any time')
    try:
        application, _ = apply_to_job_tx(tutor_profile, job_id, tutor_propose_time)
    except IncompleteProfileError:
        return _redirect_response(request, reverse('profile_edit') + '?warning=complete_profile')
    except MatchmakingError as exc:
        return HttpResponse(exc.message, status=exc.status_code)

    if request.headers.get('HX-Request') == 'true':
        return render(request, 'partials/applied_button.html', {'application': application})
    return redirect('job_board')


@login_required
def profile_edit_view(request):
    profile, err = _require_profile(request)
    if err:
        return err

    if profile.role == 'GUARDIAN':
        guardian_profile = getattr(profile, 'guardian_profile', None)
        if guardian_profile is None:
            from .models import GuardianProfile
            guardian_profile, _ = GuardianProfile.objects.get_or_create(profile=profile)

        saved_ok = False
        if request.method == 'POST':
            form = GuardianProfileForm(request.POST, instance=guardian_profile)
            if form.is_valid():
                form.save()
                saved_ok = True
                return redirect('dashboard_dispatch')
        else:
            form = GuardianProfileForm(instance=guardian_profile)

        return render(
            request,
            'core/guardian_profile_edit.html',
            {'guardian_profile': guardian_profile, 'form': form, 'saved_ok': saved_ok},
        )

    if profile.role != 'TUTOR':
        return _forbidden(request, "Access Denied: Role not configured.")

    try:
        tutor = profile.tutor_profile
    except TutorProfile.DoesNotExist:
        return _forbidden(request, "Access Denied: Tutor Profile not found.")

    warning_msg = None
    if request.GET.get('warning') == 'complete_profile':
        warning_msg = "Please complete your profile details before applying to jobs!"

    if request.method == 'POST':
        form = TutorProfileForm(request.POST, instance=tutor)
        if form.is_valid():
            form.save()
            return redirect('dashboard_dispatch')
    else:
        form = TutorProfileForm(instance=tutor)

    return render(
        request,
        'core/profile_edit.html',
        {'tutor': tutor, 'form': form, 'message_warning': warning_msg},
    )


@login_required
def create_job_view(request):
    profile, err = _require_profile(request, expected_role='GUARDIAN')
    if err:
        return err

    if request.method == 'POST':
        form = TuitionJobPostForm(request.POST)
        if form.is_valid():
            job = form.save(commit=False)
            job.guardian = profile
            job.status = 'OPEN'
            job.save()
            return redirect('guardian_dashboard')
    else:
        form = TuitionJobPostForm()

    return render(request, 'core/create_job.html', {'form': form, 'is_edit': False})


@login_required
def edit_job_view(request, job_id):
    profile, err = _require_profile(request, expected_role='GUARDIAN')
    if err:
        return err

    job = get_object_or_404(TuitionJobPost, id=job_id, guardian=profile)
    if job.status == 'FILLED':
        return _forbidden(request, "Filled job posts cannot be edited.")

    if request.method == 'POST':
        form = TuitionJobPostForm(request.POST, instance=job)
        if form.is_valid():
            form.save()
            return redirect('guardian_dashboard')
    else:
        form = TuitionJobPostForm(instance=job)

    return render(request, 'core/create_job.html', {'form': form, 'job': job, 'is_edit': True})


@login_required
@require_POST
def update_job_status_view(request, job_id):
    profile, err = _require_profile(request, expected_role='GUARDIAN')
    if err:
        return err

    new_status = request.POST.get('status', '').strip()
    try:
        update_job_status_tx(profile, job_id, new_status)
    except MatchmakingError as exc:
        return HttpResponse(exc.message, status=exc.status_code)

    return _redirect_response(request, reverse('guardian_dashboard'))


@login_required
def tutor_detail_view(request, tutor_id):
    """Display full verified profile and reviews for a Tutor."""
    profile, err = _require_profile(request)
    if err:
        return err
    if profile.role not in ('GUARDIAN', 'TUTOR'):
        return _forbidden(request, "Access Denied.")

    tutor = get_object_or_404(
        TutorProfile.objects.select_related('profile__user'),
        id=tutor_id,
    )
    if profile.role == 'TUTOR' and tutor.profile_id != profile.id:
        return _forbidden(request, "Access Denied.")

    reviews = tutor.reviews.select_related('reviewer', 'application__job_post').all()
    stats = reviews.aggregate(avg_rating=Avg('rating'), review_count=Count('id'))
    return render(
        request,
        'core/tutor_detail.html',
        {
            'tutor': tutor,
            'reviews': reviews,
            'avg_rating': stats['avg_rating'],
            'review_count': stats['review_count'],
        },
    )


@login_required
@require_POST
def shortlist_tutor(request, app_id):
    profile, err = _require_profile(request, expected_role='GUARDIAN')
    if err:
        return err

    try:
        shortlist_application_tx(profile, app_id)
    except MatchmakingError as exc:
        return HttpResponse(exc.message, status=exc.status_code)

    return _redirect_response(request, reverse('structured_chat', args=[app_id]))


@login_required
def structured_chat_view(request, app_id):
    """Render the scheduling board and 1-on-1 message thread."""
    profile, application, err = _get_participant_application(request, app_id)
    if err:
        return err

    messages_list = application.messages.select_related('sender').all()
    last_message_id = messages_list.last().id if messages_list else 0

    context = {
        'application': application,
        'job': application.job_post,
        'tutor': application.tutor,
        'role': profile.role,
        'chat_messages': messages_list,
        'last_message_id': last_message_id,
        'guardian_user_id': application.job_post.guardian.user_id,
    }
    return render(request, 'core/structured_chat.html', context)


@login_required
@require_POST
def propose_scheduling_view(request, app_id):
    profile, err = _require_profile(request, expected_role='GUARDIAN')
    if err:
        return err

    application = get_object_or_404(Application, id=app_id, job_post__guardian=profile)
    form = SchedulingProposalForm(request.POST, instance=application)
    if not form.is_valid():
        messages_list = application.messages.select_related('sender').all()
        return render(
            request,
            'core/structured_chat.html',
            {
                'application': application,
                'job': application.job_post,
                'tutor': application.tutor,
                'role': profile.role,
                'form': form,
                'chat_messages': messages_list,
                'last_message_id': messages_list.last().id if messages_list else 0,
                'guardian_user_id': application.job_post.guardian.user_id,
            },
        )

    try:
        propose_schedule_tx(profile, app_id, form.cleaned_data)
    except MatchmakingError as exc:
        return HttpResponse(exc.message, status=exc.status_code)

    return _redirect_response(request, reverse('structured_chat', args=[app_id]))


@login_required
@require_POST
def accept_scheduling_view(request, app_id):
    _, tutor_profile, err = _require_tutor(request)
    if err:
        return err

    selected_slot = request.POST.get('selected_slot', '').strip()
    try:
        accept_schedule_tx(tutor_profile, app_id, selected_slot)
    except MatchmakingError as exc:
        return HttpResponse(exc.message, status=exc.status_code)

    return _redirect_response(request, reverse('structured_chat', args=[app_id]))


@login_required
def interview_room_view(request, app_id):
    """Render the split-screen Daily.co interview room and hire console."""
    profile, application, err = _get_participant_application(request, app_id)
    if err:
        return err

    allowed_states = ('INTERVIEWING', 'WAITING_CONFIRMATION', 'ACCEPTED', 'HIRED', 'REJECTED')
    if application.status not in allowed_states:
        return _forbidden(request, "Access Denied: The interview has not been scheduled yet.")

    embed_url = get_interview_embed_url(
        application,
        request.user,
        is_owner=(profile.role == 'GUARDIAN'),
    )

    existing_review = getattr(application, 'review', None)
    context = {
        'application': application,
        'job': application.job_post,
        'tutor': application.tutor,
        'role': profile.role,
        'embed_url': embed_url,
        'existing_review': existing_review,
        'review_form': ReviewForm() if (profile.role == 'GUARDIAN' and application.status == 'HIRED' and not existing_review) else None,
    }
    return render(request, 'core/interview_room.html', context)


@login_required
@require_POST
def finalize_hire_view(request, app_id):
    profile, err = _require_profile(request, expected_role='GUARDIAN')
    if err:
        return err

    try:
        finalize_hire_tx(profile, app_id)
    except MatchmakingError as exc:
        return HttpResponse(exc.message, status=exc.status_code)

    return _redirect_response(request, reverse('interview_room', args=[app_id]))


@login_required
@require_POST
def reject_tutor_view(request, app_id):
    profile, err = _require_profile(request, expected_role='GUARDIAN')
    if err:
        return err

    try:
        reject_application_tx(profile, app_id)
    except MatchmakingError as exc:
        return HttpResponse(exc.message, status=exc.status_code)

    if request.POST.get('next') == 'guardian_dashboard':
        return _redirect_response(request, reverse('guardian_dashboard'))
    return _redirect_response(request, reverse('interview_room', args=[app_id]))


@login_required
@require_POST
def withdraw_application_view(request, app_id):
    _, tutor_profile, err = _require_tutor(request)
    if err:
        return err

    try:
        withdraw_application_tx(tutor_profile, app_id)
    except MatchmakingError as exc:
        return HttpResponse(exc.message, status=exc.status_code)

    return _redirect_response(request, reverse('tutor_applications'))


@login_required
def tutor_applications_view(request):
    _, tutor_profile, err = _require_tutor(request)
    if err:
        return err

    applications = (
        Application.objects.filter(tutor=tutor_profile)
        .select_related('job_post__guardian__user')
        .order_by('-created_at')
    )
    return render(
        request,
        'core/tutor_applications.html',
        {'applications': applications, 'tutor_profile': tutor_profile},
    )


@login_required
def conversations_view(request):
    """Unified inbox listing active scheduling, interviewing, and hired threads."""
    profile, err = _require_profile(request)
    if err:
        return err

    latest_msg_prefetch = Prefetch(
        'messages',
        queryset=Message.objects.select_related('sender').order_by('-id'),
        to_attr='ordered_messages',
    )

    if profile.role == 'GUARDIAN':
        threads = (
            Application.objects.filter(
                job_post__guardian=profile,
                status__in=Application.ACTIVE_CONVERSATION_STATUSES,
            )
            .select_related('job_post', 'tutor__profile__user')
            .prefetch_related(latest_msg_prefetch)
            .order_by('-updated_at')
        )
    elif profile.role == 'TUTOR':
        _, tutor_profile, tutor_err = _require_tutor(request)
        if tutor_err:
            return tutor_err
        threads = (
            Application.objects.filter(
                tutor=tutor_profile,
                status__in=Application.ACTIVE_CONVERSATION_STATUSES,
            )
            .select_related('job_post__guardian__user', 'tutor__profile__user')
            .prefetch_related(latest_msg_prefetch)
            .order_by('-updated_at')
        )
    else:
        return _forbidden(request, "Access Denied: Role not configured.")

    for thread in threads:
        thread.last_message = thread.ordered_messages[0] if thread.ordered_messages else None

    return render(request, 'core/conversations.html', {'threads': threads, 'role': profile.role})


@login_required
def application_messages_view(request, app_id):
    """GET incremental chat messages (HTMX cursor poll) or POST a new chat message."""
    profile, application, err = _get_participant_application(request, app_id)
    if err:
        return err

    if request.method == 'POST':
        try:
            msg = send_chat_message_tx(request.user, profile.role, app_id, request.POST.get('body', ''))
        except MatchmakingError as exc:
            return HttpResponse(exc.message, status=exc.status_code)

        if request.headers.get('HX-Request') == 'true':
            return render(
                request,
                'partials/chat_messages.html',
                {
                    'chat_messages': [msg],
                    'current_user': request.user,
                    'guardian_user_id': application.job_post.guardian.user_id,
                },
            )
        return redirect('structured_chat', app_id=app_id)

    try:
        after_id = int(request.GET.get('after', '0'))
    except ValueError:
        after_id = 0

    new_messages = list(
        application.messages.select_related('sender').filter(id__gt=after_id).order_by('id')
    )
    response = render(
        request,
        'partials/chat_messages.html',
        {
            'chat_messages': new_messages,
            'current_user': request.user,
            'guardian_user_id': application.job_post.guardian.user_id,
        },
    )
    if application.status in ('REJECTED', 'WITHDRAWN'):
        response.status_code = HTMX_STOP_POLLING_STATUS
    return response


@login_required
def application_status_panel_view(request, app_id):
    """Return status sync fragment for HTMX polling inside interview/scheduling views."""
    profile, application, err = _get_participant_application(request, app_id)
    if err:
        return err

    expected_status = request.GET.get('expected', '').strip()
    changed = bool(expected_status and application.status != expected_status)
    if changed and request.headers.get('HX-Request') == 'true':
        target_name = 'interview_room' if application.status in ('INTERVIEWING', 'HIRED', 'REJECTED') else 'structured_chat'
        resp = HttpResponse()
        resp['HX-Redirect'] = reverse(target_name, args=[app_id])
        return resp

    resp = render(
        request,
        'partials/application_status_pill.html',
        {'application': application},
    )
    if application.is_terminal:
        resp.status_code = HTMX_STOP_POLLING_STATUS
    return resp


@login_required
@require_POST
def submit_review_view(request, app_id):
    profile, err = _require_profile(request, expected_role='GUARDIAN')
    if err:
        return err

    form = ReviewForm(request.POST)
    if not form.is_valid():
        return HttpResponse("Please enter a valid rating between 1 and 5.", status=400)

    try:
        submit_review_tx(
            profile,
            app_id,
            rating=form.cleaned_data['rating'],
            comment=form.cleaned_data.get('comment', ''),
        )
    except MatchmakingError as exc:
        return HttpResponse(exc.message, status=exc.status_code)

    return _redirect_response(request, reverse('interview_room', args=[app_id]))


@login_required
def notifications_partial_view(request):
    """Render topbar notification badge and list."""
    notifications = Notification.objects.filter(recipient=request.user)[:12]
    unread_count = Notification.objects.filter(recipient=request.user, is_read=False).count()
    return render(
        request,
        'partials/notifications_dropdown.html',
        {'notifications': notifications, 'unread_count': unread_count},
    )


@login_required
@require_POST
def notifications_mark_read_view(request):
    """Mark all unread notifications as read and re-render the dropdown."""
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    return notifications_partial_view(request)
