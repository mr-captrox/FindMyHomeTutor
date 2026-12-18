import re
from datetime import timedelta
from urllib.parse import urlencode

from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import DatabaseError, connection
from django.db.models import Avg, Case, Count, IntegerField, OuterRef, Prefetch, Q, Subquery, Value, When
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_POST

from .forms import (
    GuardianProfileForm,
    ReviewForm,
    TuitionJobPostForm,
    TutorProfileForm,
)
from . import bd_locations
from .models import Application, Message, Notification, Profile, SavedSearch, TuitionJobPost, TutorProfile
from .services.admin_panel import get_admin_profile
from .services.daily import get_interview_embed_url
from .services.matchmaking import (
    IncompleteProfileError,
    MatchmakingError,
    apply_to_job_tx,
    finalize_hire_tx,
    finalize_stale_video_sessions_tx,
    heartbeat_video_room_tx,
    is_tutor_profile_complete,
    join_video_room_tx,
    leave_video_room_tx,
    notify_saved_searches_for_job,
    reject_application_tx,
    send_chat_message_tx,
    shortlist_application_tx,
    submit_review_tx,
    tutor_profile_completeness,
    update_job_status_tx,
    withdraw_application_tx,
)

HTMX_STOP_POLLING_STATUS = 286


def _geo_context(values=None):
    """Server-rendered cascade options for the currently selected geo path.

    JS enhances this via /api/locations/, but the selects are usable without JS
    for the levels below the selected parent.
    """
    values = values or {}
    division = (values.get('division') or '').strip()
    district = (values.get('district') or '').strip()
    upazila = (values.get('upazila') or '').strip()
    ward_union = (values.get('ward_union') or '').strip()
    area = (values.get('area') or values.get('preferred_area') or '').strip()
    return {
        'geo_divisions': bd_locations.list_divisions(),
        'geo_districts': bd_locations.list_districts(division),
        'geo_upazilas': bd_locations.list_upazilas(division, district),
        'geo_wards': bd_locations.list_wards(division, district, upazila),
        'geo_areas': bd_locations.list_areas(division, district, upazila),
        'geo_selected': {
            'division': division,
            'district': district,
            'upazila': upazila,
            'ward_union': ward_union,
            'area': area,
        },
    }


def _form_geo_values(request, instance=None):
    keys = ('division', 'district', 'upazila', 'ward_union', 'area', 'preferred_area')
    if request.method == 'POST':
        return {k: request.POST.get(k, '') for k in keys}
    if instance is not None:
        return {k: getattr(instance, k, '') or '' for k in keys}
    return {k: '' for k in keys}


@require_GET
def locations_api(request):
    """Public cascade endpoint: ?division=&district=&upazila=&ward_union=

    Returns the options for the next level below the deepest parent supplied
    (divisions when no parent is given). Unknown parents yield empty options.
    """
    division = request.GET.get('division', '').strip()
    district = request.GET.get('district', '').strip()
    upazila = request.GET.get('upazila', '').strip()
    ward_union = request.GET.get('ward_union', '').strip()

    # Also accept thana as an alias for upazila.
    if not upazila:
        upazila = request.GET.get('thana', '').strip()

    if not division:
        options = bd_locations.list_divisions()
        level = 'divisions'
    elif not district:
        options = bd_locations.list_districts(division)
        level = 'districts'
    elif not upazila:
        options = bd_locations.list_upazilas(division, district)
        level = 'upazilas'
    elif not ward_union:
        options = bd_locations.list_wards(division, district, upazila)
        level = 'wards'
    else:
        options = bd_locations.list_areas(division, district, upazila)
        level = 'areas'

    return JsonResponse({'level': level, 'options': options})


def _forbidden(request, message):
    """Render the styled 403 template (status preserved) instead of bare text."""
    return render(request, "403.html", {"exception": message}, status=403)



def _require_profile(request, expected_role=None):
    """Return (profile, None) or (None, HttpResponseForbidden) for role checks."""
    # Active admins are staff-only: they never use tutor/guardian marketplace
    # pages, even when the same account also holds a marketplace role.
    # (dashboard_home_view handles admins before calling this, and the
    # public job board intentionally does not call this helper.)
    if get_admin_profile(request.user) is not None:
        return None, _forbidden(request, _("Access Denied: Admin accounts use the Admin Panel only."))
    try:
        profile = request.user.profile
    except Profile.DoesNotExist:
        return None, _forbidden(request, _("Access Denied: User profile not found."))
    if expected_role and profile.role != expected_role:
        return None, _forbidden(request, _("Access Denied: Only %(role)s can access this page.") % {"role": expected_role.title() + "s"})
    return profile, None


def _require_tutor(request, allow_banned=False):
    """Return (profile, tutor_profile, None) or (None, None, HttpResponseForbidden)."""
    profile, err = _require_profile(request, expected_role='TUTOR')
    if err:
        return None, None, err
    try:
        tutor_profile = profile.tutor_profile
    except TutorProfile.DoesNotExist:
        return None, None, _forbidden(request, _("Access Denied: Please set up your Tutor Profile first."))
    if not allow_banned and tutor_profile.is_currently_banned:
        return None, None, _forbidden(request, _("Your account has been banned. Access is restricted."))
    return profile, tutor_profile, None


def _guardian_ban_error(request, profile):
    """Return a 403 response when the guardian side is currently banned, else None."""
    guardian_profile = getattr(profile, 'guardian_profile', None)
    if guardian_profile is not None and guardian_profile.is_currently_banned:
        return _forbidden(request, _("Your guardian account has been banned. You cannot post or hire right now."))
    return None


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
        _profile, tutor_profile, tutor_err = _require_tutor(request, allow_banned=allow_banned)
        if tutor_err:
            return None, None, tutor_err
        app = get_object_or_404(
            Application.objects.select_related('job_post__guardian__user', 'tutor__profile__user'),
            id=app_id,
            tutor=tutor_profile,
        )
        return profile, app, None
    return None, None, _forbidden(request, _("Access Denied: Role not configured."))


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


def robots_txt_view(request):
    """Serve /robots.txt: public pages crawlable, private app areas excluded."""
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "Disallow: /admin-panel/",
        "Disallow: /admin-login/",
        "Disallow: /admin-invite/",
        "Disallow: /dashboard/",
        "Disallow: /tutor/",
        "Disallow: /guardian/",
        "Disallow: /conversations/",
        "Disallow: /applications/",
        "Disallow: /reports/",
        "Disallow: /notifications/",
        "Disallow: /profile/",
        "Disallow: /select-role/",
        "Disallow: /accounts/",
        "Disallow: /api/",
    ]
    return HttpResponse("\n".join(lines) + "\n", content_type="text/plain; charset=utf-8")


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
    # Admins are staff-only and must never (re)pick a marketplace role.
    if get_admin_profile(request.user) is not None:
        return redirect('dashboard_dispatch')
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
    if get_admin_profile(request.user) is not None:
        # Sidebar/logo "Dashboard" links load this URL via HTMX into
        # #dashboard-content. A plain redirect would make HTMX follow it and
        # swap the full admin page inside the tutor shell (a second sidebar
        # appears nested in the content). HX-Redirect makes HTMX do a full
        # navigation to the admin panel instead.
        if request.headers.get('HX-Request') == 'true':
            response = HttpResponse(status=200)
            response['HX-Redirect'] = reverse('admin_panel_home')
            return response
        return redirect('admin_panel_home')
    profile, err = _require_profile(request)
    if err:
        return err

    if not profile.role:
        return redirect('select_role')

    saved_searches = list(SavedSearch.objects.filter(user=request.user)[:6])
    for saved in saved_searches:
        saved.run_querystring = urlencode(saved.filters)

    unread_message_notifications = Notification.objects.filter(
        recipient=request.user, kind='MESSAGE', is_read=False
    )
    context = {
        'profile': profile,
        'unread_notifications': Notification.objects.filter(recipient=request.user, is_read=False).count(),
        'unread_message_count': unread_message_notifications.count(),
        'unread_message_notifications': unread_message_notifications[:3],
        'recent_notifications': Notification.objects.filter(recipient=request.user)[:3],
        'saved_searches': saved_searches,
    }

    if profile.role == 'GUARDIAN':
        jobs = TuitionJobPost.objects.filter(guardian=profile)
        applications = Application.objects.filter(job_post__guardian=profile)
        context['total_posts'] = jobs.count()
        context['total_applications'] = applications.count()
        context['pending_applications_count'] = applications.filter(status='PENDING').count()
        context['active_chats'] = applications.filter(
            status__in=('SCHEDULING', 'INTERVIEWING', 'WAITING_CONFIRMATION', 'ACCEPTED'),
        ).count()
        context['guardian_attention_applications'] = list(
            applications.filter(status__in=('PENDING', 'INTERVIEWING'))
            .select_related('tutor__profile__user', 'job_post')
            .order_by('-updated_at')[:4]
        )
    else:
        try:
            tutor_profile = profile.tutor_profile
            tutor_applications = Application.objects.filter(tutor=tutor_profile)
            interview_statuses = ('SCHEDULING', 'INTERVIEWING', 'WAITING_CONFIRMATION', 'ACCEPTED')
            context['total_applications'] = tutor_applications.count()
            context['interview_applications_count'] = tutor_applications.filter(status__in=interview_statuses).count()
            context['hired_applications_count'] = tutor_applications.filter(status='HIRED').count()
            context['available_jobs'] = TuitionJobPost.objects.filter(status='OPEN').count()
            context['active_chats'] = tutor_applications.filter(status__in=interview_statuses).count()
            context['tutor_profile'] = tutor_profile
            context['is_profile_incomplete'] = not is_tutor_profile_complete(tutor_profile)
            context['profile_completeness'] = tutor_profile_completeness(tutor_profile)

            latest_sender = Message.objects.filter(
                application_id=OuterRef('pk'), is_system=False
            ).order_by('-id').values('sender_id')[:1]
            attention_apps = list(
                tutor_applications.filter(status__in=('SCHEDULING', 'INTERVIEWING'))
                .select_related('job_post__guardian__user')
                .annotate(latest_message_sender_id=Subquery(latest_sender))
                .order_by('-updated_at')[:8]
            )
            for app in attention_apps:
                app.guardian_waiting_for_tutor = bool(
                    app.status == 'SCHEDULING'
                    and app.latest_message_sender_id is not None
                    and app.latest_message_sender_id != request.user.id
                )
            context['tutor_attention_applications'] = attention_apps
            context['tutor_has_attention'] = bool(
                context['is_profile_incomplete']
                or context['unread_message_count']
                or any(app.guardian_waiting_for_tutor or (app.status == 'INTERVIEWING' and app.guardian_in_video_room)
                       for app in attention_apps)
            )
            context['recent_tutor_applications'] = list(
                tutor_applications.select_related('job_post').order_by('-updated_at')[:5]
            )

            applied_job_ids = set(tutor_applications.values_list('job_post_id', flat=True))
            context['applied_job_ids'] = applied_job_ids
            open_jobs = TuitionJobPost.objects.filter(status='OPEN').exclude(id__in=applied_job_ids)
            area_terms = []
            for term in (tutor_profile.preferred_area, tutor_profile.current_area,
                         tutor_profile.upazila, tutor_profile.district,
                         tutor_profile.city, tutor_profile.division):
                term = (term or '').strip()
                if term and term not in area_terms:
                    area_terms.append(term)
            local_q = Q()
            for term in area_terms:
                local_q |= (
                    Q(location__icontains=term)
                    | Q(location_details__icontains=term)
                    | Q(division__icontains=term)
                    | Q(district__icontains=term)
                    | Q(upazila__icontains=term)
                    | Q(area__icontains=term)
                )
            nearby_jobs = open_jobs.filter(local_q).order_by('-created_at') if area_terms else open_jobs.none()
            if not nearby_jobs.exists():
                nearby_jobs = open_jobs.order_by('-created_at')
            context['recommended_jobs'] = nearby_jobs.select_related('guardian__guardian_profile')[:3]
        except TutorProfile.DoesNotExist:
            context['total_applications'] = 0
            context['interview_applications_count'] = 0
            context['hired_applications_count'] = 0
            context['available_jobs'] = 0
            context['active_chats'] = 0
            context['tutor_attention_applications'] = []
            context['recommended_jobs'] = []
            context['applied_job_ids'] = set()

    return render(request, 'core/dashboard_home.html', context)


def job_board_view(request):
    """Public tuition search board for guests, guardians, and tutors.

    Browsing/searching an OPEN post never requires authentication or a role.
    Applying remains restricted to eligible tutors in ``apply_to_job``; the
    template uses the viewer context below to show the appropriate CTA.
    """
    viewer_profile = None
    tutor_profile = None
    if request.user.is_authenticated:
        viewer_profile = Profile.objects.filter(user=request.user).first()
        if viewer_profile and viewer_profile.role == 'TUTOR':
            tutor_profile = TutorProfile.objects.filter(profile=viewer_profile).first()

    # Active admins never act as tutors on the board, even when the same
    # account also selected the TUTOR role earlier (dual-role accounts).
    is_admin_viewer = bool(
        request.user.is_authenticated and get_admin_profile(request.user) is not None
    )
    is_tutor_viewer = bool(
        viewer_profile and viewer_profile.role == 'TUTOR' and not is_admin_viewer
    )
    is_guardian_viewer = bool(viewer_profile and viewer_profile.role == 'GUARDIAN')

    # Posts by currently banned guardians are hidden from the public board.
    _now = timezone.now()
    open_jobs_qs = TuitionJobPost.objects.filter(status='OPEN').exclude(
        Q(guardian__guardian_profile__is_banned=True, guardian__guardian_profile__ban_until__isnull=True)
        | Q(guardian__guardian_profile__is_banned=True, guardian__guardian_profile__ban_until__gt=_now)
    )
    # Filter-option lists change rarely but cost 8 DISTINCT queries; they run
    # on every search-as-you-type request, so cache them briefly.
    filter_options = cache.get('job_board_filter_options_v1')
    if filter_options is None:
        class_options = list(
            open_jobs_qs.exclude(student_class='')
            .values_list('student_class', flat=True)
            .distinct()
            .order_by('student_class')[:100]
        )
        medium_options = list(
            open_jobs_qs.exclude(medium='')
            .values_list('medium', flat=True)
            .distinct()
            .order_by('medium')[:50]
        )
        location_suggestions = []
        for values in (
            open_jobs_qs.exclude(location='')
            .values_list('location', flat=True)
            .distinct()
            .order_by('location')[:50],
            open_jobs_qs.exclude(guardian__guardian_profile__area='')
            .values_list('guardian__guardian_profile__area', flat=True)
            .distinct()
            .order_by('guardian__guardian_profile__area')[:50],
            open_jobs_qs.exclude(guardian__guardian_profile__city='')
            .values_list('guardian__guardian_profile__city', flat=True)
            .distinct()
            .order_by('guardian__guardian_profile__city')[:50],
            open_jobs_qs.exclude(area='')
            .values_list('area', flat=True)
            .distinct()
            .order_by('area')[:50],
            open_jobs_qs.exclude(upazila='')
            .values_list('upazila', flat=True)
            .distinct()
            .order_by('upazila')[:50],
            open_jobs_qs.exclude(district='')
            .values_list('district', flat=True)
            .distinct()
            .order_by('district')[:50],
        ):
            for value in values:
                value = (value or '').strip()
                if value and value not in location_suggestions:
                    location_suggestions.append(value)
        filter_options = (class_options, medium_options, location_suggestions)
        cache.set('job_board_filter_options_v1', filter_options, 120)
    class_options, medium_options, location_suggestions = filter_options

    jobs_qs = (
        open_jobs_qs.select_related('guardian__user', 'guardian__guardian_profile')
        .order_by('-created_at')
    )

    search_query = request.GET.get('q', '').strip()
    code_filter = request.GET.get('code', '').strip()
    class_filter = request.GET.get('student_class', '').strip()
    location_filter = request.GET.get('location', '').strip()
    medium_filter = request.GET.get('medium', '').strip()
    gender_filter = request.GET.get('gender', '').strip()
    near_me = request.GET.get('near_me', '').strip().lower() in ('1', 'true', 'yes', 'on')
    geo_filters = {
        'division': request.GET.get('division', '').strip(),
        'district': request.GET.get('district', '').strip(),
        'upazila': request.GET.get('upazila', '') or request.GET.get('thana', ''),
        'ward_union': request.GET.get('ward_union', '').strip(),
        'area': request.GET.get('area', '').strip(),
    }
    geo_filters = {k: (v or '').strip() for k, v in geo_filters.items()}

    if search_query:
        jobs_qs = jobs_qs.filter(
            Q(subject__icontains=search_query)
            | Q(student_class__icontains=search_query)
            | Q(medium__icontains=search_query)
            | Q(location__icontains=search_query)
            | Q(location_details__icontains=search_query)
            | Q(institute__icontains=search_query)
            | Q(division__icontains=search_query)
            | Q(district__icontains=search_query)
            | Q(upazila__icontains=search_query)
            | Q(ward_union__icontains=search_query)
            | Q(area__icontains=search_query)
        )

    if code_filter:
        code_match = re.fullmatch(r'(?:FMHT-?)?0*(\d+)', code_filter.replace(' ', '').upper())
        if code_match:
            jobs_qs = jobs_qs.filter(id=int(code_match.group(1)))
        else:
            jobs_qs = jobs_qs.none()

    if class_filter:
        jobs_qs = jobs_qs.filter(student_class__iexact=class_filter)
    if location_filter:
        jobs_qs = jobs_qs.filter(
            Q(location__icontains=location_filter)
            | Q(location_details__icontains=location_filter)
            | Q(guardian__guardian_profile__area__icontains=location_filter)
            | Q(guardian__guardian_profile__city__icontains=location_filter)
            | Q(division__icontains=location_filter)
            | Q(district__icontains=location_filter)
            | Q(upazila__icontains=location_filter)
            | Q(ward_union__icontains=location_filter)
            | Q(area__icontains=location_filter)
        )
    # Structured cascade filters: exact on the geo fields, with a free-text
    # fallback so legacy posts (no structured geo) can still match by location.
    for geo_field in ('division', 'district', 'upazila', 'ward_union', 'area'):
        geo_value = geo_filters.get(geo_field, '')
        if geo_value:
            jobs_qs = jobs_qs.filter(
                Q(**{f'{geo_field}__iexact': geo_value}) | Q(location__icontains=geo_value)
            )
    if medium_filter:
        jobs_qs = jobs_qs.filter(medium__icontains=medium_filter)
    if gender_filter in ('MALE', 'FEMALE', 'ANY'):
        jobs_qs = jobs_qs.filter(wanted_teacher_gender=gender_filter)

    tutor_area_terms = []
    if tutor_profile:
        for term in (tutor_profile.preferred_area, tutor_profile.current_area,
                     tutor_profile.upazila, tutor_profile.district,
                     tutor_profile.city, tutor_profile.division):
            term = (term or '').strip()
            if term and term not in tutor_area_terms:
                tutor_area_terms.append(term)

    local_q = Q()
    for term in tutor_area_terms:
        local_q |= (
            Q(location__icontains=term)
            | Q(location_details__icontains=term)
            | Q(guardian__guardian_profile__area__icontains=term)
            | Q(guardian__guardian_profile__city__icontains=term)
            | Q(division__icontains=term)
            | Q(district__icontains=term)
            | Q(upazila__icontains=term)
            | Q(area__icontains=term)
        )

    near_me_active = bool(near_me and tutor_area_terms)
    if near_me_active:
        jobs_qs = jobs_qs.filter(local_q)
    if tutor_area_terms:
        jobs_qs = jobs_qs.annotate(
            local_match=Case(
                When(local_q, then=Value(1)),
                default=Value(0),
                output_field=IntegerField(),
            )
        ).order_by('-local_match', '-created_at')

    paginator = Paginator(jobs_qs, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    recent_cutoff = timezone.now() - timedelta(hours=48)
    for job in page_obj:
        job.is_recent = job.created_at >= recent_cutoff
        job.display_code = f'FMHT-{job.id:05d}'

    applied_job_ids = set()
    if tutor_profile:
        applied_job_ids = set(
            Application.objects.filter(tutor=tutor_profile).values_list('job_post_id', flat=True)
        )

    own_job_ids = set()
    if is_guardian_viewer:
        own_job_ids = {
            job.id for job in page_obj if job.guardian_id == viewer_profile.id
        }

    query_params = request.GET.copy()
    query_params.pop('page', None)
    querystring_without_page = query_params.urlencode()

    tutor_profile_complete = (
        is_tutor_profile_complete(tutor_profile) if tutor_profile else False
    )
    needs_preferred_area = bool(
        tutor_profile and (not tutor_profile.city or not tutor_profile.current_area)
    )

    # Active filter chips with individual remove links.
    filter_labels = [
        ('q', _("Search")),
        ('code', _("Code")),
        ('student_class', _("Class")),
        ('location', _("Area")),
        ('medium', _("Medium")),
        ('gender', _("Gender")),
        ('near_me', _("Near me")),
        ('division', _("Division")),
        ('district', _("District")),
        ('upazila', _("Upazila")),
        ('ward_union', _("Ward")),
        ('area', _("Area")),
    ]
    base_qp = request.GET.copy()
    base_qp.pop('page', None)
    active_filters = []
    for key, label in filter_labels:
        value = (base_qp.get(key) or '').strip()
        if not value:
            continue
        if key == 'near_me' and not near_me_active:
            continue
        if key == 'gender':
            value = {'MALE': _("Male"), 'FEMALE': _("Female"), 'ANY': _("Any")}.get(value, value)
        elif key == 'near_me':
            value = _("On")
        params = base_qp.copy()
        params.pop(key, None)
        if key == 'upazila':
            params.pop('thana', None)
        remove_url = reverse('job_board') + (('?' + params.urlencode()) if params else '')
        active_filters.append({
            'key': key,
            'label': label,
            'value': value,
            'remove_url': remove_url,
        })

    saved_searches = []
    can_save_search = bool(
        request.user.is_authenticated and viewer_profile and viewer_profile.role in ('TUTOR', 'GUARDIAN') and not is_admin_viewer
    )
    if can_save_search:
        saved_searches = list(SavedSearch.objects.filter(user=request.user)[:8])
        for saved in saved_searches:
            saved.run_querystring = urlencode(saved.filters)
    save_params = base_qp.copy()
    save_params.pop('saved', None)
    save_querystring = save_params.urlencode()

    context = {
        'jobs': page_obj,
        'page_obj': page_obj,
        'total_jobs_count': paginator.count,
        'applied_job_ids': applied_job_ids,
        'own_job_ids': own_job_ids,
        'viewer_profile': viewer_profile,
        'is_tutor_viewer': is_tutor_viewer,
        'is_admin_viewer': is_admin_viewer,
        'is_guardian_viewer': is_guardian_viewer,
        'has_advanced_filters': bool(
            code_filter or gender_filter or near_me_active
            or any((geo_filters.get(k) or '').strip() for k in ('division', 'district', 'upazila', 'ward_union', 'area'))
        ),
        'tutor_profile': tutor_profile,
        'tutor_profile_complete': tutor_profile_complete,
        'needs_preferred_area': needs_preferred_area,
        'tutor_area_terms': tutor_area_terms,
        'search_query': search_query,
        'code_filter': code_filter,
        'class_filter': class_filter,
        'location_filter': location_filter,
        'medium_filter': medium_filter,
        'gender_filter': gender_filter,
        'near_me_active': near_me_active,
        'class_options': class_options,
        'medium_options': medium_options,
        'location_suggestions': location_suggestions,
        'querystring_without_page': querystring_without_page,
        'geo_filters': geo_filters,
        'division_filter': geo_filters['division'],
        'district_filter': geo_filters['district'],
        'upazila_filter': geo_filters['upazila'],
        'ward_union_filter': geo_filters['ward_union'],
        'area_filter': geo_filters['area'],
        'active_filters': active_filters,
        'saved_searches': saved_searches,
        'can_save_search': can_save_search,
        'save_querystring': save_querystring,
        'search_saved_ok': request.GET.get('saved') == '1',
        'search_deleted_ok': request.GET.get('deleted') == '1',
        **_geo_context(geo_filters),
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
                queryset=Application.objects.select_related('tutor__profile__user')
                .annotate(
                    tutor_avg_rating=Avg('tutor__reviews__rating'),
                    tutor_review_count=Count('tutor__reviews', distinct=True),
                )
                .order_by('-created_at'),
            )
        )
        .order_by('-created_at')
    )
    if search_query:
        jobs_qs = jobs_qs.filter(
            Q(subject__icontains=search_query)
            | Q(student_class__icontains=search_query)
            | Q(location__icontains=search_query)
            | Q(location_details__icontains=search_query)
            | Q(division__icontains=search_query)
            | Q(district__icontains=search_query)
            | Q(upazila__icontains=search_query)
            | Q(area__icontains=search_query)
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
    _profile, tutor_profile, err = _require_tutor(request)
    if err:
        return err
    if get_admin_profile(request.user) is not None:
        return _forbidden(request, _("Access Denied: Admin accounts cannot apply for tuition."))

    tutor_propose_time = request.POST.get('tutor_propose_time', 'Any time')
    try:
        application, _created = apply_to_job_tx(tutor_profile, job_id, tutor_propose_time)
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
            guardian_profile, _created = GuardianProfile.objects.get_or_create(profile=profile)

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
            {'guardian_profile': guardian_profile, 'form': form, 'saved_ok': saved_ok,
             **_geo_context(_form_geo_values(request, guardian_profile))},
        )

    if profile.role != 'TUTOR':
        return _forbidden(request, _("Access Denied: Role not configured."))

    try:
        tutor = profile.tutor_profile
    except TutorProfile.DoesNotExist:
        return _forbidden(request, _("Access Denied: Tutor Profile not found."))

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

    current_year = timezone.localdate().year
    open_tab = request.GET.get('tab', '')
    if open_tab not in ('personal', 'academic'):
        open_tab = ''
    return render(
        request,
        'core/profile_edit.html',
        {'tutor': tutor, 'form': form, 'message_warning': warning_msg,
         'education_years': list(range(current_year, 1979, -1)),
         'expected_years': list(range(current_year + 6, 1979, -1)),
         'open_tab': open_tab,
         'focus_field': request.GET.get('focus', ''),
         **_geo_context(_form_geo_values(request, tutor))},
    )


@login_required
def create_job_view(request):
    profile, err = _require_profile(request, expected_role='GUARDIAN')
    if err:
        return err
    ban_err = _guardian_ban_error(request, profile)
    if ban_err:
        return ban_err

    if request.method == 'POST':
        form = TuitionJobPostForm(request.POST)
        if form.is_valid():
            job = form.save(commit=False)
            job.guardian = profile
            job.status = 'OPEN'
            job.save()
            notify_saved_searches_for_job(job)
            return redirect('guardian_dashboard')
    else:
        form = TuitionJobPostForm()

    return render(request, 'core/create_job.html', {'form': form, 'is_edit': False,
                                                    **_geo_context(_form_geo_values(request))})


@login_required
def edit_job_view(request, job_id):
    profile, err = _require_profile(request, expected_role='GUARDIAN')
    if err:
        return err
    ban_err = _guardian_ban_error(request, profile)
    if ban_err:
        return ban_err

    job = get_object_or_404(TuitionJobPost, id=job_id, guardian=profile)
    if job.status == 'FILLED':
        return _forbidden(request, _("Filled job posts cannot be edited."))

    if request.method == 'POST':
        form = TuitionJobPostForm(request.POST, instance=job)
        if form.is_valid():
            form.save()
            return redirect('guardian_dashboard')
    else:
        form = TuitionJobPostForm(instance=job)

    return render(request, 'core/create_job.html', {'form': form, 'job': job, 'is_edit': True,
                                                    **_geo_context(_form_geo_values(request, job))})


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
        return _forbidden(request, _("Access Denied."))

    tutor = get_object_or_404(
        TutorProfile.objects.select_related('profile__user'),
        id=tutor_id,
    )
    if profile.role == 'TUTOR' and tutor.profile_id != profile.id:
        return _forbidden(request, _("Access Denied."))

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


def _finalize_stale_quietly(profile, application):
    """Close stale video sessions (best effort) and refresh the instance."""
    try:
        finalize_stale_video_sessions_tx(profile, application.id)
    except Exception:
        return application
    application.refresh_from_db()
    return application


def _video_presence_context(application, role):
    """Presence + last-session flags shared by the chat panel and room banner."""
    guardian_in = application.guardian_in_video_room
    tutor_in = application.tutor_in_video_room
    guardian_left = bool(application.guardian_session_ended_at and not guardian_in)
    tutor_left = bool(application.tutor_session_ended_at and not tutor_in)
    return {
        'guardian_in_room': guardian_in,
        'tutor_in_room': tutor_in,
        'other_in_room': tutor_in if role == 'GUARDIAN' else guardian_in,
        'own_in_room': guardian_in if role == 'GUARDIAN' else tutor_in,
        'can_join_video': application.can_role_join_video(role),
        'guardian_duration': application.guardian_current_session_duration,
        'tutor_duration': application.tutor_current_session_duration,
        'other_duration': application.tutor_current_session_duration if role == 'GUARDIAN' else application.guardian_current_session_duration,
        'own_duration': application.guardian_current_session_duration if role == 'GUARDIAN' else application.tutor_current_session_duration,
        'guardian_left': guardian_left,
        'tutor_left': tutor_left,
        'other_left': tutor_left if role == 'GUARDIAN' else guardian_left,
        'own_left': guardian_left if role == 'GUARDIAN' else tutor_left,
    }


@login_required
def structured_chat_view(request, app_id):
    """Render the scheduling board and 1-on-1 message thread."""
    profile, application, err = _get_participant_application(request, app_id)
    if err:
        return err
    application = _finalize_stale_quietly(profile, application)

    messages_list = application.messages.select_related('sender').all()
    last_message_id = messages_list.last().id if messages_list else 0

    tutor_review_stats = application.tutor.reviews.aggregate(
        avg_rating=Avg('rating'), review_count=Count('id'),
    )
    context = {
        'application': application,
        'job': application.job_post,
        'tutor': application.tutor,
        'role': profile.role,
        'chat_messages': messages_list,
        'last_message_id': last_message_id,
        'guardian_user_id': application.job_post.guardian.user_id,
        'tutor_avg_rating': tutor_review_stats['avg_rating'],
        'tutor_review_count': tutor_review_stats['review_count'],
        **_video_presence_context(application, profile.role),
    }
    return render(request, 'core/structured_chat.html', context)


@login_required
@require_POST
def join_video_room_view(request, app_id):
    """Join the video room. Guardian can start it; tutor only after guardian joined."""
    profile, err = _require_profile(request)
    if err:
        return err
    try:
        join_video_room_tx(profile, app_id)
    except MatchmakingError as exc:
        return HttpResponse(exc.message, status=exc.status_code)
    return _redirect_response(request, reverse('interview_room', args=[app_id]))


@login_required
@require_POST
def leave_video_room_view(request, app_id):
    """Leave the video room: clears the caller's presence, back to chat."""
    profile, err = _require_profile(request)
    if err:
        return err
    try:
        leave_video_room_tx(profile, app_id)
    except MatchmakingError as exc:
        return HttpResponse(exc.message, status=exc.status_code)
    return _redirect_response(request, reverse('structured_chat', args=[app_id]))


@login_required
@require_POST
def video_heartbeat_view(request, app_id):
    """Refresh the caller's video-room presence while the room page stays open."""
    profile, err = _require_profile(request)
    if err:
        return err
    try:
        heartbeat_video_room_tx(profile, app_id)
    except MatchmakingError as exc:
        return HttpResponse(exc.message, status=exc.status_code)
    return HttpResponse(status=204)


@login_required
def video_room_panel_view(request, app_id):
    """Polled fragments: the chat video panel, or ?fragment=banner for the room."""
    profile, application, err = _get_participant_application(request, app_id)
    if err:
        return err
    application = _finalize_stale_quietly(profile, application)
    context = {
        'application': application,
        'job': application.job_post,
        'tutor': application.tutor,
        'role': profile.role,
        **_video_presence_context(application, profile.role),
    }
    template = (
        'partials/video_presence_banner.html'
        if request.GET.get('fragment') == 'banner'
        else 'partials/video_room_panel.html'
    )
    return render(request, template, context)


@login_required
def interview_room_view(request, app_id):
    """Render the split-screen Daily.co interview room and hire console."""
    profile, application, err = _get_participant_application(request, app_id)
    if err:
        return err

    allowed_states = ('INTERVIEWING', 'WAITING_CONFIRMATION', 'ACCEPTED', 'HIRED', 'REJECTED')
    if application.status not in allowed_states:
        return _forbidden(request, _("Access Denied: The interview has not been scheduled yet."))

    # The tutor enters only through the Join Now button, which appears
    # after the guardian has joined (hired/rejected rooms stay viewable).
    if (
        profile.role == 'TUTOR'
        and application.status not in ('HIRED', 'REJECTED')
        and not (application.guardian_in_video_room or application.tutor_in_video_room)
    ):
        return _redirect_response(request, reverse('structured_chat', args=[app_id]))

    # Pre-join lobby: a participant who has not yet joined sees a camera/mic
    # check and an explicit "Join Interview" button instead of being silently
    # marked present on page load. Joining itself goes through
    # join_video_room_tx (which records presence/session start).
    if application.status in Application.VIDEO_JOINABLE_STATUSES:
        try:
            finalize_stale_video_sessions_tx(profile, application.id)
        except MatchmakingError:
            pass
        application.refresh_from_db()
    presence = _video_presence_context(application, profile.role)
    if application.status in Application.VIDEO_JOINABLE_STATUSES and not presence['own_in_room']:
        lobby_context = {
            'application': application,
            'job': application.job_post,
            'tutor': application.tutor,
            'role': profile.role,
            'guardian_last_duration': application.guardian_last_session_duration,
            'tutor_last_duration': application.tutor_last_session_duration,
            'own_last_duration': (
                application.guardian_last_session_duration
                if profile.role == 'GUARDIAN'
                else application.tutor_last_session_duration
            ),
            **presence,
        }
        return render(request, 'core/interview_lobby.html', lobby_context)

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
        **presence,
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
    if request.POST.get('next') == 'dashboard_home':
        return _redirect_response(request, reverse('dashboard_dispatch'))
    if request.POST.get('next') == 'guardian_compare':
        job_post_id = Application.objects.filter(id=app_id).values_list('job_post_id', flat=True).first()
        if job_post_id:
            return _redirect_response(request, reverse('guardian_compare', args=[job_post_id]))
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
        _profile, tutor_profile, tutor_err = _require_tutor(request)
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
        return _forbidden(request, _("Access Denied: Role not configured."))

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
    application = _finalize_stale_quietly(profile, application)

    expected_status = request.GET.get('expected', '').strip()
    changed = bool(expected_status and application.status != expected_status)
    if changed and request.headers.get('HX-Request') == 'true' and application.status in ('HIRED', 'REJECTED'):
        # Only terminal-ish transitions bounce the page. SCHEDULING ->
        # INTERVIEWING deliberately does not: the tutor stays in chat and
        # clicks the Join Now button the video panel now shows.
        resp = HttpResponse()
        resp['HX-Redirect'] = reverse('interview_room', args=[app_id])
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
        return HttpResponse(_("Please enter a valid rating between 1 and 5."), status=400)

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
@require_POST
def save_saved_search_view(request):
    """Save the current job-board filter combination for quick reuse + alerts."""
    profile, err = _require_profile(request)
    if err:
        return err
    if profile.role not in ('GUARDIAN', 'TUTOR') or get_admin_profile(request.user) is not None:
        return _forbidden(request, _("Access Denied: Role not configured."))

    allowed_keys = (
        'q', 'code', 'student_class', 'location', 'medium', 'gender',
        'division', 'district', 'upazila', 'ward_union', 'area', 'near_me',
    )
    filters = {}
    for key in allowed_keys:
        value = (request.POST.get(key) or '').strip()
        if value:
            if key == 'near_me':
                value = '1'
            filters[key] = value

    if not filters:
        return _redirect_response(request, reverse('job_board'))

    name = (request.POST.get('name') or '').strip()[:120]
    if not name:
        parts = [filters.get('q'), filters.get('student_class'), filters.get('location') or filters.get('area')]
        name = ' · '.join(p for p in parts if p)[:120] or _("Saved search")

    existing = SavedSearch.objects.filter(user=request.user, filters=filters).first()
    if existing is not None:
        existing.name = name
        existing.notify = True
        existing.save(update_fields=['name', 'notify'])
    else:
        SavedSearch.objects.create(user=request.user, name=name, filters=filters, notify=True)
    return _redirect_response(request, reverse('job_board') + '?saved=1')


@login_required
@require_POST
def delete_saved_search_view(request, search_id):
    """Delete one of the caller's saved searches."""
    profile, err = _require_profile(request)
    if err:
        return err
    SavedSearch.objects.filter(id=search_id, user=request.user).delete()
    next_url = request.POST.get('next') or reverse('job_board')
    if not next_url.startswith('/') or next_url.startswith('//'):
        next_url = reverse('job_board')
    separator = '&' if '?' in next_url else '?'
    return _redirect_response(request, f"{next_url}{separator}deleted=1")


@login_required
def guardian_compare_view(request, job_id):
    """Side-by-side comparison of all applicants for one guardian job post."""
    profile, err = _require_profile(request, expected_role='GUARDIAN')
    if err:
        return err
    job = get_object_or_404(TuitionJobPost, id=job_id, guardian=profile)
    applications = list(
        Application.objects.filter(job_post=job)
        .exclude(status='WITHDRAWN')
        .select_related('tutor__profile__user')
        .annotate(
            tutor_avg_rating=Avg('tutor__reviews__rating'),
            tutor_review_count=Count('tutor__reviews', distinct=True),
        )
        .order_by('-created_at')
    )
    return render(
        request,
        'core/compare_applicants.html',
        {'job': job, 'applications': applications, 'profile': profile},
    )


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
