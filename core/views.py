from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.http import HttpResponse, HttpResponseForbidden
from django.urls import reverse
from django.db.models import Q
from .models import Profile, TutorProfile, TuitionJobPost, Application
from .forms import TutorProfileForm, TuitionJobPostForm, SchedulingProposalForm
from .services.daily import create_or_get_daily_room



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
    """Let the user pick GUARDIAN or TUTOR after their first social login."""
    profile = request.user.profile
    # Already has a role — skip straight to dashboard
    if profile.role:
        return redirect('dashboard_dispatch')

    preferred_role = request.session.get('preferred_role')

    if request.method == 'POST':
        role = request.POST.get('role', '')
        if role in ('GUARDIAN', 'TUTOR'):
            profile.role = role
            profile.save()  # post_save signal creates TutorProfile if TUTOR
            request.session.pop('preferred_role', None)
            return redirect('dashboard_dispatch')

    return render(request, 'core/select_role.html', {'preferred_role': preferred_role})


@login_required
def job_board_view(request):
    # Ensure user has a profile and role is TUTOR
    try:
        profile = request.user.profile
        if profile.role != 'TUTOR':
            return HttpResponseForbidden("Access Denied: Only Tutors can view the Job Board.")
        tutor_profile = profile.tutor_profile
    except (Profile.DoesNotExist, TutorProfile.DoesNotExist):
        return HttpResponseForbidden("Access Denied: Please set up your Tutor Profile first.")

    # Get all open tuition jobs with optional search/filter parameters
    jobs = TuitionJobPost.objects.filter(status='OPEN').select_related('guardian__user').order_by('-created_at')
    search_query = request.GET.get('q', '').strip()
    medium_filter = request.GET.get('medium', '').strip()
    gender_filter = request.GET.get('gender', '').strip()

    if search_query:
        jobs = jobs.filter(
            Q(subject__icontains=search_query)
            | Q(student_class__icontains=search_query)
            | Q(location__icontains=search_query)
            | Q(institute__icontains=search_query)
        )
    if medium_filter:
        jobs = jobs.filter(medium__icontains=medium_filter)
    if gender_filter in ('MALE', 'FEMALE', 'ANY'):
        jobs = jobs.filter(wanted_teacher_gender=gender_filter)
    
    # Get IDs of jobs this tutor has already applied to
    applied_job_ids = Application.objects.filter(tutor=tutor_profile).values_list('job_post_id', flat=True)
    
    context = {
        'jobs': jobs,
        'applied_job_ids': applied_job_ids,
        'tutor_profile': tutor_profile,
        'search_query': search_query,
        'medium_filter': medium_filter,
        'gender_filter': gender_filter,
    }
    return render(request, 'core/job_board.html', context)


@login_required
def guardian_dashboard_view(request):
    # Ensure user has a profile and role is GUARDIAN
    try:
        profile = request.user.profile
        if profile.role != 'GUARDIAN':
            return HttpResponseForbidden("Access Denied: Only Guardians can access this Dashboard.")
    except Profile.DoesNotExist:
        return HttpResponseForbidden("Access Denied: Please set up your Guardian Profile first.")

    # Get all jobs posted by this Guardian with prefetching for applications and tutor profiles
    jobs = TuitionJobPost.objects.filter(guardian=profile).prefetch_related(
        'applications__tutor__profile__user'
    ).order_by('-created_at')
    
    context = {
        'jobs': jobs,
        'profile': profile
    }
    return render(request, 'core/guardian_dashboard.html', context)


def is_tutor_profile_complete(tutor):
    """Checks if tutor has filled out all mandatory onboarding details."""
    required_fields = [
        tutor.phone_number,
        tutor.city,
        tutor.current_area,
        tutor.institution,
        tutor.academic_year,
        tutor.medium,
        tutor.expertise,
        tutor.education_background
    ]
    if any(not field or field == 'Not specified yet' for field in required_fields):
        return False
    if tutor.expected_salary <= 0:
        return False
    return True


@login_required
@require_POST
def apply_to_job(request, job_id):
    # Ensure user is a Tutor
    try:
        profile = request.user.profile
        if profile.role != 'TUTOR':
            return HttpResponseForbidden("Only registered Tutors can apply to jobs.")
        tutor_profile = profile.tutor_profile
    except (Profile.DoesNotExist, TutorProfile.DoesNotExist):
        return HttpResponseForbidden("Tutor Profile not found. Please complete your registration.")
    
    # Block banned tutors from applying
    if tutor_profile.is_banned:
        return HttpResponseForbidden("Your account has been banned. You cannot apply for jobs.")
        
    # Enforce profile completion before applying
    if not is_tutor_profile_complete(tutor_profile):
        if request.headers.get('HX-Request') == 'true':
            response = HttpResponse()
            response['HX-Redirect'] = reverse('profile_edit') + '?warning=complete_profile'
            return response
        return redirect(reverse('profile_edit') + '?warning=complete_profile')

    job = get_object_or_404(TuitionJobPost, id=job_id, status='OPEN')
    tutor_propose_time = request.POST.get('tutor_propose_time', 'Any time')

    # Atomically find or create the application
    application, created = Application.objects.get_or_create(
        tutor=tutor_profile,
        job_post=job,
        defaults={
            'status': 'PENDING',
            'tutor_propose_time': tutor_propose_time
        }
    )
    
    # If HTMX request, return only the partial HTMX button swap
    if request.headers.get('HX-Request') == 'true':
        return render(request, 'partials/applied_button.html', {'application': application})
    
    # Fallback to standard HTTP redirect for non-HTMX requests
    return redirect('job_board')


@login_required
def profile_edit_view(request):
    try:
        profile = request.user.profile
        if profile.role != 'TUTOR':
            return HttpResponseForbidden("Access Denied: Only Tutors can access this page.")
        tutor = profile.tutor_profile
    except (Profile.DoesNotExist, TutorProfile.DoesNotExist):
        return HttpResponseForbidden("Access Denied: Tutor Profile not found.")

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

    context = {
        'tutor': tutor,
        'form': form,
        'message_warning': warning_msg
    }
    return render(request, 'core/profile_edit.html', context)


@login_required
def dashboard_home_view(request):
    try:
        profile = request.user.profile
    except Profile.DoesNotExist:
        return HttpResponseForbidden("Access Denied: User profile role not defined.")
    
    if not profile.role:
        return redirect('select_role')
    
    context = {'profile': profile}

    if profile.role == 'GUARDIAN':
        jobs = TuitionJobPost.objects.filter(guardian=profile)
        context['total_posts'] = jobs.count()
        context['total_applications'] = Application.objects.filter(job_post__guardian=profile).count()
        context['active_chats'] = Application.objects.filter(job_post__guardian=profile, status='SCHEDULING').count()
    else:
        try:
            tutor_profile = profile.tutor_profile
            context['total_applications'] = Application.objects.filter(tutor=tutor_profile).count()
            context['available_jobs'] = TuitionJobPost.objects.filter(status='OPEN').count()
            context['active_chats'] = Application.objects.filter(tutor=tutor_profile, status='SCHEDULING').count()
            context['tutor_profile'] = tutor_profile
            context['is_profile_incomplete'] = not is_tutor_profile_complete(tutor_profile)
        except TutorProfile.DoesNotExist:
            context['total_applications'] = 0
            context['available_jobs'] = 0
            context['active_chats'] = 0

    return render(request, 'core/dashboard_home.html', context)


@login_required
def create_job_view(request):
    try:
        profile = request.user.profile
        if profile.role != 'GUARDIAN':
            return HttpResponseForbidden("Access Denied: Only Guardians can post jobs.")
    except Profile.DoesNotExist:
        return HttpResponseForbidden("Access Denied: Profile not found.")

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

    return render(request, 'core/create_job.html', {'form': form})


@login_required
@require_POST
def shortlist_tutor(request, app_id):
    """Transition an Application to SCHEDULING status (Shortlisted)."""
    try:
        profile = request.user.profile
        if profile.role != 'GUARDIAN':
            return HttpResponseForbidden("Access Denied: Only Guardians can shortlist tutors.")
    except Profile.DoesNotExist:
        return HttpResponseForbidden("Profile not found.")

    application = get_object_or_404(Application, id=app_id, job_post__guardian=profile)
    if application.status == 'PENDING':
        application.status = 'SCHEDULING'
        application.save()

    target_url = reverse('structured_chat', args=[app_id])
    if request.headers.get('HX-Request') == 'true':
        response = HttpResponse()
        response['HX-Redirect'] = target_url
        return response
    return redirect(target_url)


@login_required
def structured_chat_view(request, app_id):
    """Render the scheduling structured chat board."""
    try:
        profile = request.user.profile
    except Profile.DoesNotExist:
        return HttpResponseForbidden("Profile not found.")

    # Application must belong to the tutor or the job post guardian
    if profile.role == 'GUARDIAN':
        application = get_object_or_404(Application, id=app_id, job_post__guardian=profile)
    elif profile.role == 'TUTOR':
        application = get_object_or_404(Application, id=app_id, tutor=profile.tutor_profile)
    else:
        return HttpResponseForbidden("Access Denied: Role not configured.")

    context = {
        'application': application,
        'job': application.job_post,
        'tutor': application.tutor,
        'role': profile.role,
    }
    return render(request, 'core/structured_chat.html', context)


@login_required
@require_POST
def propose_scheduling_view(request, app_id):
    """Handle Guardian submitting 3 time slots or phone contact."""
    try:
        profile = request.user.profile
        if profile.role != 'GUARDIAN':
            return HttpResponseForbidden("Access Denied: Only Guardians can propose scheduling.")
    except Profile.DoesNotExist:
        return HttpResponseForbidden("Profile not found.")

    application = get_object_or_404(Application, id=app_id, job_post__guardian=profile)

    form = SchedulingProposalForm(request.POST, instance=application)
    if not form.is_valid():
        context = {
            'application': application,
            'job': application.job_post,
            'tutor': application.tutor,
            'role': profile.role,
            'form': form,
        }
        return render(request, 'core/structured_chat.html', context)

    form.save()

    target_url = reverse('structured_chat', args=[app_id])
    if request.headers.get('HX-Request') == 'true':
        response = HttpResponse()
        response['HX-Redirect'] = target_url
        return response
    return redirect(target_url)


@login_required
@require_POST
def accept_scheduling_view(request, app_id):
    """Handle Tutor selecting an interview slot or confirming phone contact."""
    try:
        profile = request.user.profile
        if profile.role != 'TUTOR':
            return HttpResponseForbidden("Access Denied: Only Tutors can accept schedules.")
        tutor_profile = profile.tutor_profile
    except (Profile.DoesNotExist, TutorProfile.DoesNotExist):
        return HttpResponseForbidden("Tutor Profile not found.")

    application = get_object_or_404(Application, id=app_id, tutor=tutor_profile)
    
    selected_slot = request.POST.get('selected_slot', '').strip()
    if selected_slot:
        application.selected_time = selected_slot
        application.status = 'INTERVIEWING'
        if not application.interview_room_name:
            application.interview_room_name = f"interview-room-{application.id}"
        application.save()
        create_or_get_daily_room(application)

    target_url = reverse('structured_chat', args=[app_id])
    if request.headers.get('HX-Request') == 'true':
        response = HttpResponse()
        response['HX-Redirect'] = target_url
        return response
    return redirect(target_url)


@login_required
def interview_room_view(request, app_id):
    """Render the split-screen interview room."""
    try:
        profile = request.user.profile
    except Profile.DoesNotExist:
        return HttpResponseForbidden("Profile not found.")

    if profile.role == 'GUARDIAN':
        application = get_object_or_404(Application, id=app_id, job_post__guardian=profile)
    elif profile.role == 'TUTOR':
        application = get_object_or_404(Application, id=app_id, tutor=profile.tutor_profile)
    else:
        return HttpResponseForbidden("Access Denied: Role not configured.")

    # Ensure application is in INTERVIEWING or higher state
    allowed_states = ['INTERVIEWING', 'WAITING_CONFIRMATION', 'ACCEPTED', 'HIRED', 'REJECTED']
    if application.status not in allowed_states:
        return HttpResponseForbidden("Access Denied: The interview has not been scheduled yet.")

    # Lazily provision a Daily.co room if configured and not yet created
    if application.status == 'INTERVIEWING' and not application.interview_room_url:
        create_or_get_daily_room(application)

    context = {
        'application': application,
        'job': application.job_post,
        'tutor': application.tutor,
        'role': profile.role,
    }
    return render(request, 'core/interview_room.html', context)


@login_required
@require_POST
def finalize_hire_view(request, app_id):
    """Guardian decides to hire the tutor, closing the job post and rejecting others."""
    try:
        profile = request.user.profile
        if profile.role != 'GUARDIAN':
            return HttpResponseForbidden("Access Denied: Only Guardians can finalize hires.")
    except Profile.DoesNotExist:
        return HttpResponseForbidden("Profile not found.")

    application = get_object_or_404(Application, id=app_id, job_post__guardian=profile)
    job = application.job_post
    
    # Transition current tutor application to HIRED
    application.status = 'HIRED'
    application.save()
    
    # Transition the job posting to FILLED
    job.status = 'FILLED'
    job.save()
    
    # Auto-reject all other applicant candidates for this job
    other_applications = Application.objects.filter(job_post=job).exclude(id=app_id)
    other_applications.update(status='REJECTED')
    
    target_url = reverse('interview_room', args=[app_id])
    if request.headers.get('HX-Request') == 'true':
        response = HttpResponse()
        response['HX-Redirect'] = target_url
        return response
    return redirect(target_url)


@login_required
@require_POST
def reject_tutor_view(request, app_id):
    """Guardian decides to pass/reject the candidate."""
    try:
        profile = request.user.profile
        if profile.role != 'GUARDIAN':
            return HttpResponseForbidden("Access Denied: Only Guardians can reject applicants.")
    except Profile.DoesNotExist:
        return HttpResponseForbidden("Profile not found.")

    application = get_object_or_404(Application, id=app_id, job_post__guardian=profile)
    application.status = 'REJECTED'
    application.save()

    target_url = reverse('interview_room', args=[app_id])
    if request.headers.get('HX-Request') == 'true':
        response = HttpResponse()
        response['HX-Redirect'] = target_url
        return response
    return redirect(target_url)


@login_required
def tutor_applications_view(request):
    """List all application states and action links for the logged-in Tutor."""
    try:
        profile = request.user.profile
        if profile.role != 'TUTOR':
            return HttpResponseForbidden("Access Denied: Only Tutors can access this list.")
        tutor_profile = profile.tutor_profile
    except (Profile.DoesNotExist, TutorProfile.DoesNotExist):
        return HttpResponseForbidden("Tutor Profile not found. Please complete your registration.")

    applications = Application.objects.filter(tutor=tutor_profile).select_related('job_post__guardian__user').order_by('-created_at')
    
    context = {
        'applications': applications,
        'tutor_profile': tutor_profile
    }
    return render(request, 'core/tutor_applications.html', context)


