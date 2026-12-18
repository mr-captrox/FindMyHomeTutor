from unittest.mock import MagicMock, patch
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from core.models import Application, GuardianProfile, Message, Notification, Profile, Review, SavedSearch, TuitionJobPost, TutorProfile
from core.services.daily import create_or_get_daily_room, get_interview_embed_url
from core.services.matchmaking import saved_search_matches_job, tutor_profile_completeness


def complete_tutor_education(tutor):
    """Fill complete SSC + HSC + Honours education on a TutorProfile."""
    from decimal import Decimal

    tutor.ssc_group = 'Science'
    tutor.ssc_result = Decimal('5.00')
    tutor.ssc_passing_year = 2018
    tutor.ssc_school = 'Ideal School'
    tutor.hsc_group = 'Science'
    tutor.hsc_result = Decimal('4.75')
    tutor.hsc_passing_year = 2020
    tutor.hsc_college = 'Notre Dame College'
    tutor.honours_dept = 'CSE'
    tutor.honours_univ = 'BUET'
    tutor.honours_cgpa = Decimal('3.80')
    tutor.honours_passing_year = 2024
    return tutor

class MatchmakingStateMachineTests(TestCase):
    def setUp(self):
        self.client = Client()
        # Pre-i18n assertions below expect English copy; Bangla is the site default.
        self.client.cookies['django_language'] = 'en'
        
        # 1. Create Guardian and Tutor Users
        self.guardian_user = User.objects.create_user(username='guardian', password='password123', email='g@etuition.com')
        self.tutor_user = User.objects.create_user(username='tutor', password='password123', email='t@etuition.com')
        
        # 2. Get Profiles (auto-created via post_save signals)
        self.guardian_profile = self.guardian_user.profile
        self.guardian_profile.role = 'GUARDIAN'
        self.guardian_profile.save()
        
        self.tutor_profile_obj = self.tutor_user.profile
        self.tutor_profile_obj.role = 'TUTOR'
        self.tutor_profile_obj.save() # triggers TutorProfile creation
        
        # Fetch TutorProfile
        self.tutor_profile = self.tutor_profile_obj.tutor_profile

        # 3. Create an open job post by Guardian
        self.job = TuitionJobPost.objects.create(
            guardian=self.guardian_profile,
            subject='Advanced Mathematics',
            student_class='Class 10',
            medium='English Medium',
            salary_offer=5000.00,
            days_per_week=3,
            location='Dhaka, Bangladesh',
            status='OPEN'
        )

    def test_incomplete_profile_blocks_application(self):
        """A Tutor with incomplete profile details should be blocked from applying."""
        self.client.login(username='tutor', password='password123')
        
        # Profile is currently incomplete (setup has placeholder defaults)
        url = reverse('apply_to_job', args=[self.job.id])
        response = self.client.post(url, {'tutor_propose_time': 'Any evening'})
        
        # Should redirect to profile edit page with complete warning query param
        self.assertRedirects(response, reverse('profile_edit') + '?warning=complete_profile')
        
        # Ensure no application was saved
        self.assertEqual(Application.objects.count(), 0)

    def test_complete_profile_allows_application(self):
        """A Tutor with all mandatory details complete can successfully apply."""
        # Complete the tutor profile fields
        self.tutor_profile.phone_number = '+8801700000000'
        self.tutor_profile.city = 'Dhaka'
        self.tutor_profile.current_area = 'Gulshan'
        self.tutor_profile.institution = 'BUET'
        self.tutor_profile.academic_year = '3rd Year'
        self.tutor_profile.medium = 'English Medium'
        self.tutor_profile.expertise = 'Math, Physics'
        self.tutor_profile.education_background = 'B.Sc. in CSE'
        self.tutor_profile.expected_salary = 6000.00
        complete_tutor_education(self.tutor_profile)
        self.tutor_profile.save()

        self.client.login(username='tutor', password='password123')
        url = reverse('apply_to_job', args=[self.job.id])
        response = self.client.post(url, {'tutor_propose_time': 'Sundays 4PM'})

        # Verify redirect back to job board
        self.assertRedirects(response, reverse('job_board'))
        
        # Check Application is stored in PENDING status
        self.assertEqual(Application.objects.count(), 1)
        app = Application.objects.first()
        self.assertEqual(app.status, 'PENDING')
        self.assertEqual(app.tutor_propose_time, 'Sundays 4PM')

    def test_missing_education_blocks_application(self):
        """Basic fields alone are no longer enough: education is required to apply."""
        self.tutor_profile.phone_number = '+8801700000000'
        self.tutor_profile.city = 'Dhaka'
        self.tutor_profile.current_area = 'Gulshan'
        self.tutor_profile.institution = 'BUET'
        self.tutor_profile.academic_year = '3rd Year'
        self.tutor_profile.medium = 'English Medium'
        self.tutor_profile.expertise = 'Math, Physics'
        self.tutor_profile.education_background = 'B.Sc. in CSE'
        self.tutor_profile.expected_salary = 6000.00
        self.tutor_profile.save()

        self.client.login(username='tutor', password='password123')
        response = self.client.post(reverse('apply_to_job', args=[self.job.id]), {'tutor_propose_time': 'Any'})
        self.assertRedirects(response, reverse('profile_edit') + '?warning=complete_profile')
        self.assertEqual(Application.objects.count(), 0)

    def test_partial_university_section_blocks_application(self):
        """Honours started but missing CGPA/year does not count as complete."""
        self.tutor_profile.phone_number = '+8801700000000'
        self.tutor_profile.city = 'Dhaka'
        self.tutor_profile.current_area = 'Gulshan'
        self.tutor_profile.institution = 'BUET'
        self.tutor_profile.academic_year = '3rd Year'
        self.tutor_profile.medium = 'English Medium'
        self.tutor_profile.expertise = 'Math, Physics'
        self.tutor_profile.education_background = 'B.Sc. in CSE'
        self.tutor_profile.expected_salary = 6000.00
        complete_tutor_education(self.tutor_profile)
        self.tutor_profile.honours_cgpa = None
        self.tutor_profile.save()

        self.client.login(username='tutor', password='password123')
        response = self.client.post(reverse('apply_to_job', args=[self.job.id]), {'tutor_propose_time': 'Any'})
        self.assertRedirects(response, reverse('profile_edit') + '?warning=complete_profile')
        self.assertEqual(Application.objects.count(), 0)

    def test_profile_form_rejects_partial_education_and_out_of_range_gpa(self):
        """Started education sections must be complete; GPA/CGPA ranges enforced."""
        self.client.login(username='tutor', password='password123')
        base = {
            'phone_number': '+8801700000000', 'expected_salary': '8000',
            'city': 'Dhaka', 'current_area': 'Dhanmondi', 'institution': 'DU',
            'academic_year': '4th Year', 'expertise': 'Math',
            'education_background': 'BSc', 'medium': 'Bangla Medium',
        }
        partial = self.client.post(reverse('profile_edit'), {
            **base,
            'ssc_group': 'Science', 'ssc_result': '5.00', 'ssc_school': 'Ideal School',
            # ssc_passing_year deliberately missing
        })
        self.assertEqual(partial.status_code, 200)
        self.assertContains(partial, 'complete every')

        bad_gpa = self.client.post(reverse('profile_edit'), {
            **base,
            'ssc_group': 'Science', 'ssc_result': '5.50', 'ssc_passing_year': '2018', 'ssc_school': 'Ideal School',
            'hsc_group': 'Science', 'hsc_result': '4.75', 'hsc_passing_year': '2020', 'hsc_college': 'NDC',
            'honours_dept': 'CSE', 'honours_univ': 'BUET', 'honours_cgpa': '4.50', 'honours_passing_year': '2024',
        })
        self.assertEqual(bad_gpa.status_code, 200)
        self.tutor_profile.refresh_from_db()
        self.assertEqual(self.tutor_profile.city, '')

    def test_matchmaking_state_transitions(self):
        """Verify the full step-by-step state machine transitions from PENDING -> SCHEDULING -> INTERVIEWING -> HIRED."""
        # 1. Setup complete tutor and create application
        self.tutor_profile.phone_number = '+8801700000000'
        self.tutor_profile.city = 'Dhaka'
        self.tutor_profile.current_area = 'Gulshan'
        self.tutor_profile.institution = 'BUET'
        self.tutor_profile.academic_year = '3rd Year'
        self.tutor_profile.medium = 'English Medium'
        self.tutor_profile.expertise = 'Math, Physics'
        self.tutor_profile.education_background = 'B.Sc. in CSE'
        self.tutor_profile.expected_salary = 6000.00
        complete_tutor_education(self.tutor_profile)
        self.tutor_profile.save()

        app = Application.objects.create(
            tutor=self.tutor_profile,
            job_post=self.job,
            status='PENDING',
            tutor_propose_time='Evenings'
        )

        # 2. Guardian shortlists candidate
        self.client.login(username='guardian', password='password123')
        shortlist_url = reverse('shortlist_tutor', args=[app.id])
        response = self.client.post(shortlist_url)
        
        # Should transition to SCHEDULING and redirect to structured chat view
        self.assertRedirects(response, reverse('structured_chat', args=[app.id]))
        app.refresh_from_db()
        self.assertEqual(app.status, 'SCHEDULING')

        # 3. Tutor cannot join the video room before the guardian does
        self.client.login(username='tutor', password='password123')
        early_join = self.client.post(reverse('join_video_room', args=[app.id]))
        self.assertEqual(early_join.status_code, 409)
        app.refresh_from_db()
        self.assertEqual(app.status, 'SCHEDULING')
        self.assertIsNone(app.tutor_joined_at)

        # 4. Guardian joins first -> INTERVIEWING; tutor now sees Join Now
        self.client.login(username='guardian', password='password123')
        response = self.client.post(reverse('join_video_room', args=[app.id]))
        self.assertRedirects(response, reverse('interview_room', args=[app.id]))

        app.refresh_from_db()
        self.assertEqual(app.status, 'INTERVIEWING')
        self.assertIsNotNone(app.guardian_joined_at)
        self.assertIsNone(app.tutor_joined_at)
        self.assertIsNotNone(app.interview_room_name)

        self.client.login(username='tutor', password='password123')
        panel_resp = self.client.get(reverse('video_room_panel', args=[app.id]))
        self.assertEqual(panel_resp.status_code, 200)
        self.assertContains(panel_resp, '>Join Now<')

        # 4b. Tutor joins the room the guardian started
        response = self.client.post(reverse('join_video_room', args=[app.id]))
        self.assertRedirects(response, reverse('interview_room', args=[app.id]))
        app.refresh_from_db()
        self.assertIsNotNone(app.tutor_joined_at)

        # 5. Guardian hires candidate (Decisive Matchmaking)
        self.client.login(username='guardian', password='password123')
        hire_url = reverse('finalize_hire', args=[app.id])
        response = self.client.post(hire_url)
        
        self.assertRedirects(response, reverse('interview_room', args=[app.id]))
        
        app.refresh_from_db()
        self.job.refresh_from_db()
        
        # Application must be HIRED, job posting must be FILLED
        self.assertEqual(app.status, 'HIRED')
        self.assertEqual(self.job.status, 'FILLED')

    def test_cascade_auto_rejects_other_candidates(self):
        """Hiring one candidate must automatically reject all other candidates applying for the same job post."""
        # 1. Complete primary tutor profile
        self.tutor_profile.phone_number = '+8801700000000'
        self.tutor_profile.city = 'Dhaka'
        self.tutor_profile.current_area = 'Gulshan'
        self.tutor_profile.institution = 'BUET'
        self.tutor_profile.academic_year = '3rd Year'
        self.tutor_profile.medium = 'English Medium'
        self.tutor_profile.expertise = 'Math'
        self.tutor_profile.education_background = 'B.Sc'
        self.tutor_profile.expected_salary = 5000.00
        self.tutor_profile.save()

        app1 = Application.objects.create(tutor=self.tutor_profile, job_post=self.job, status='INTERVIEWING')

        # 2. Create second complete tutor and application
        tutor_user2 = User.objects.create_user(username='tutor2', password='password123')
        tutor2_profile_obj = tutor_user2.profile
        tutor2_profile_obj.role = 'TUTOR'
        tutor2_profile_obj.save()
        tutor2_profile = tutor2_profile_obj.tutor_profile
        tutor2_profile.phone_number = '+8801800000000'
        tutor2_profile.city = 'Dhaka'
        tutor2_profile.current_area = 'Gulshan'
        tutor2_profile.institution = 'BUET'
        tutor2_profile.academic_year = '3rd Year'
        tutor2_profile.medium = 'English Medium'
        tutor2_profile.expertise = 'Math'
        tutor2_profile.education_background = 'B.Sc'
        tutor2_profile.expected_salary = 5000.00
        tutor2_profile.save()

        app2 = Application.objects.create(tutor=tutor2_profile, job_post=self.job, status='PENDING')

        # 3. Guardian hires Tutor 1
        self.client.login(username='guardian', password='password123')
        hire_url = reverse('finalize_hire', args=[app1.id])
        self.client.post(hire_url)

        app1.refresh_from_db()
        app2.refresh_from_db()
        self.job.refresh_from_db()

        # Tutor 1 is HIRED, Tutor 2 is auto REJECTED, Job is FILLED
        self.assertEqual(app1.status, 'HIRED')
        self.assertEqual(app2.status, 'REJECTED')
        self.assertEqual(self.job.status, 'FILLED')

    def test_create_job_form_validation_and_creation(self):
        """Guardian job creation validates input via ModelForm without crashing on invalid data."""
        self.client.login(username='guardian', password='password123')
        create_url = reverse('create_job')

        # Invalid days_per_week (> 7) should return 200 with form errors, not 500
        bad_resp = self.client.post(create_url, {
            'subject': 'Physics',
            'student_class': 'Class 11',
            'days_per_week': '12',
            'salary_offer': '7000',
            'location': 'Banani',
        })
        self.assertEqual(bad_resp.status_code, 200)
        self.assertEqual(TuitionJobPost.objects.count(), 1)

        # Valid submission creates the job post
        ok_resp = self.client.post(create_url, {
            'subject': 'Physics',
            'student_class': 'Class 11',
            'medium': 'English Medium',
            'wanted_teacher_gender': 'ANY',
            'days_per_week': '4',
            'salary_offer': '7500',
            'location': 'Banani',
        })
        self.assertRedirects(ok_resp, reverse('guardian_dashboard'))
        self.assertEqual(TuitionJobPost.objects.count(), 2)

    def test_tutor_profile_edit_validation(self):
        """Tutor profile edit saves valid input and rejects negative salary cleanly."""
        self.client.login(username='tutor', password='password123')
        edit_url = reverse('profile_edit')

        bad_resp = self.client.post(edit_url, {
            'phone_number': '+8801700000000',
            'expected_salary': '-500',
            'city': 'Dhaka',
            'current_area': 'Dhanmondi',
            'institution': 'DU',
            'academic_year': '4th Year',
            'expertise': 'Math',
            'education_background': 'BSc',
            'medium': 'Bangla Medium',
        })
        self.assertEqual(bad_resp.status_code, 200)
        self.tutor_profile.refresh_from_db()
        self.assertEqual(self.tutor_profile.city, '')

        ok_resp = self.client.post(edit_url, {
            'phone_number': '+8801700000000',
            'expected_salary': '8000',
            'city': 'Dhaka',
            'current_area': 'Dhanmondi',
            'institution': 'DU',
            'academic_year': '4th Year',
            'expertise': 'Math',
            'education_background': 'BSc',
            'medium': 'Bangla Medium',
        })
        self.assertRedirects(ok_resp, reverse('dashboard_dispatch'))
        self.tutor_profile.refresh_from_db()
        self.assertEqual(self.tutor_profile.city, 'Dhaka')

    def test_job_board_filters(self):
        """Tutor job board filters open jobs by search query, medium, and gender."""
        TuitionJobPost.objects.create(
            guardian=self.guardian_profile,
            subject='Chemistry',
            student_class='Class 9',
            medium='Bangla Medium',
            wanted_teacher_gender='FEMALE',
            salary_offer=4000.00,
            days_per_week=3,
            location='Chittagong',
            status='OPEN',
        )
        self.client.login(username='tutor', password='password123')
        # This filter-count assertion is written against the Bangla UI.
        self.client.cookies['django_language'] = 'bn'

        resp_q = self.client.get(reverse('job_board'), {'q': 'Chemistry'})
        self.assertEqual(len(resp_q.context['jobs']), 1)
        self.assertEqual(resp_q.context['jobs'][0].subject, 'Chemistry')
        self.assertContains(resp_q, '>১</span>')
        self.assertContains(resp_q, 'টি টিউশন পাওয়া গেছে')

        resp_gender = self.client.get(reverse('job_board'), {'gender': 'FEMALE'})
        self.assertEqual(len(resp_gender.context['jobs']), 1)

    @override_settings(DAILY_API_KEY='')
    def test_daily_room_fallback_without_api_key(self):
        """Without DAILY_API_KEY, Daily provisioning gracefully returns None."""
        app = Application.objects.create(tutor=self.tutor_profile, job_post=self.job, status='INTERVIEWING')
        self.assertIsNone(create_or_get_daily_room(app))

    @override_settings(DAILY_API_KEY='test-daily-key')
    @patch('core.services.daily.requests.post')
    def test_daily_room_provisions_and_persists_url(self, mock_post):
        """With DAILY_API_KEY, Daily room URL is provisioned and saved on Application."""
        mock_resp = MagicMock(ok=True)
        mock_resp.json.return_value = {'name': 'findmyhometutor-room', 'url': 'https://example.daily.co/findmyhometutor-room'}
        mock_post.return_value = mock_resp

        app = Application.objects.create(tutor=self.tutor_profile, job_post=self.job, status='INTERVIEWING')
        room_url = create_or_get_daily_room(app)

        self.assertEqual(room_url, 'https://example.daily.co/findmyhometutor-room')
        app.refresh_from_db()
        self.assertEqual(app.interview_room_url, 'https://example.daily.co/findmyhometutor-room')
        mock_post.assert_called_once()
        sent_payload = mock_post.call_args.kwargs['json']
        self.assertEqual(sent_payload['privacy'], 'private')


class ExtendedSystemAndAuthTests(TestCase):
    """Covers auth UX fixes, authorization guards, job CRUD, chat, notifications, and reviews."""

    def setUp(self):
        self.client = Client()
        # Pre-i18n assertions below expect English copy; Bangla is the site default.
        self.client.cookies['django_language'] = 'en'
        self.guardian_user = User.objects.create_user(username='guardian1', password='password123', email='g1@etuition.com')
        self.other_guardian_user = User.objects.create_user(username='guardian2', password='password123', email='g2@etuition.com')
        self.tutor_user = User.objects.create_user(username='tutor1', password='password123', email='t1@etuition.com')

        self.guardian_profile = self.guardian_user.profile
        self.guardian_profile.role = 'GUARDIAN'
        self.guardian_profile.save()

        self.other_guardian_profile = self.other_guardian_user.profile
        self.other_guardian_profile.role = 'GUARDIAN'
        self.other_guardian_profile.save()

        tutor_p = self.tutor_user.profile
        tutor_p.role = 'TUTOR'
        tutor_p.save()
        self.tutor_profile = tutor_p.tutor_profile
        self.tutor_profile.phone_number = '+8801700000001'
        self.tutor_profile.city = 'Dhaka'
        self.tutor_profile.current_area = 'Banani'
        self.tutor_profile.institution = 'BUET'
        self.tutor_profile.academic_year = '4th Year'
        self.tutor_profile.medium = 'English Medium'
        self.tutor_profile.expertise = 'Physics, Math'
        self.tutor_profile.education_background = 'B.Sc. in EEE'
        self.tutor_profile.expected_salary = 7000
        complete_tutor_education(self.tutor_profile)
        self.tutor_profile.save()

        self.job = TuitionJobPost.objects.create(
            guardian=self.guardian_profile,
            subject='Physics',
            student_class='Class 11',
            medium='English Medium',
            salary_offer=7500,
            days_per_week=3,
            location='Banani, Dhaka',
            status='OPEN',
        )

    def test_guardian_subprofile_auto_created(self):
        self.assertTrue(GuardianProfile.objects.filter(profile=self.guardian_profile).exists())

    def test_healthz_endpoint(self):
        resp = self.client.get(reverse('healthz'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['status'], 'ok')

    def test_health_alias_endpoint(self):
        # External monitors poll /health; it must mirror /healthz, not 404.
        resp = self.client.get('/health')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['status'], 'ok')

    def test_favicon_endpoint(self):
        resp = self.client.get(reverse('favicon'))
        self.assertEqual(resp.status_code, 200)
        self.assertIn('image/svg+xml', resp['Content-Type'])

    def test_unscheduled_interview_uses_styled_403_page(self):
        # 403 page heading assertion is written against the Bangla UI.
        self.client.cookies['django_language'] = 'bn'
        app = Application.objects.create(tutor=self.tutor_profile, job_post=self.job, status='PENDING')
        self.client.login(username='guardian1', password='password123')
        resp = self.client.get(reverse('interview_room', args=[app.id]))
        self.assertEqual(resp.status_code, 403)
        self.assertTemplateUsed(resp, '403.html')
        self.assertContains(resp, 'অনুমতি না দেওয়া', status_code=403)

    def test_signup_template_uses_styled_light_emerald_inputs(self):
        resp = self.client.get(reverse('account_signup'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'bg-white border border-slate-100')
        self.assertNotContains(resp, '</n></style>')

    def test_landing_page_has_bangla_copy_and_generated_images(self):
        # Landing copy assertions are written against the Bangla UI.
        self.client.cookies['django_language'] = 'bn'
        resp = self.client.get(reverse('home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'কেন আমাদের ওয়েবসাইট ব্যবহার করবেন?')
        self.assertContains(resp, 'tutor_lecture.jpg')
        self.assertContains(resp, 'satisfied_guardian.jpg')

    def test_google_login_get_redirects_without_intermediate_confirm(self):
        resp = self.client.get('/accounts/google/login/?process=login')
        self.assertEqual(resp.status_code, 302)
        self.assertIn('accounts.google.com', resp['Location'])

    def test_cross_guardian_authorization_and_job_lifecycle(self):
        # Other guardian cannot edit or change status of guardian1's job
        self.client.login(username='guardian2', password='password123')
        resp_edit = self.client.get(reverse('edit_job', args=[self.job.id]))
        self.assertEqual(resp_edit.status_code, 404)
        resp_status = self.client.post(reverse('update_job_status', args=[self.job.id]), {'status': 'CLOSED'})
        self.assertEqual(resp_status.status_code, 404)

        # Owner guardian can edit and pause/close job
        self.client.login(username='guardian1', password='password123')
        ok_edit = self.client.post(reverse('edit_job', args=[self.job.id]), {
            'subject': 'Physics & Mechanics',
            'student_class': 'Class 12',
            'medium': 'English Medium',
            'wanted_teacher_gender': 'ANY',
            'days_per_week': '4',
            'salary_offer': '8500',
            'location': 'Gulshan',
        })
        self.assertRedirects(ok_edit, reverse('guardian_dashboard'))
        self.job.refresh_from_db()
        self.assertEqual(self.job.subject, 'Physics & Mechanics')

        app = Application.objects.create(tutor=self.tutor_profile, job_post=self.job, status='PENDING')
        self.client.post(reverse('update_job_status', args=[self.job.id]), {'status': 'ON-HOLD'})
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, 'ON-HOLD')

        self.client.post(reverse('update_job_status', args=[self.job.id]), {'status': 'CLOSED'})
        self.job.refresh_from_db()
        app.refresh_from_db()
        self.assertEqual(self.job.status, 'CLOSED')
        self.assertEqual(app.status, 'REJECTED')

    def test_public_job_board_guest_sees_address_and_code_but_not_guardian_username(self):
        self.job.location_details = 'Road 12 near Banani lake'
        self.job.institute = 'Banani Model School'
        self.job.save(update_fields=['location_details', 'institute'])
        resp = self.client.get(reverse('job_board'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, f'FMHT-{self.job.id:05d}')
        self.assertContains(resp, 'Banani, Dhaka')
        self.assertContains(resp, 'Road 12 near Banani lake')
        self.assertContains(resp, 'Login to Apply')
        self.assertNotContains(resp, 'guardian1')

    def test_job_board_code_class_and_location_filters(self):
        other = TuitionJobPost.objects.create(
            guardian=self.guardian_profile, subject='Chemistry', student_class='Class 9',
            medium='Bangla Medium', wanted_teacher_gender='FEMALE', salary_offer=4000,
            days_per_week=3, location='Chittagong', location_details='Agrabad road',
            status='OPEN',
        )
        resp_code = self.client.get(reverse('job_board'), {'code': f'FMHT-{other.id:05d}'})
        self.assertEqual([j.id for j in resp_code.context['jobs']], [other.id])

        resp_code_num = self.client.get(reverse('job_board'), {'code': str(other.id)})
        self.assertEqual(len(resp_code_num.context['jobs']), 1)

        resp_bad_code = self.client.get(reverse('job_board'), {'code': 'FMHT-XYZ'})
        self.assertEqual(len(resp_bad_code.context['jobs']), 0)

        resp_class = self.client.get(reverse('job_board'), {'student_class': 'Class 9'})
        self.assertEqual([j.id for j in resp_class.context['jobs']], [other.id])

        resp_loc = self.client.get(reverse('job_board'), {'location': 'Agrabad'})
        self.assertEqual([j.id for j in resp_loc.context['jobs']], [other.id])

        resp_q = self.client.get(reverse('job_board'), {'q': 'Agrabad'})
        self.assertIn(other.id, [j.id for j in resp_q.context['jobs']])

    def test_guardian_and_no_role_browse_job_board(self):
        other_guardian_job = TuitionJobPost.objects.create(
            guardian=self.other_guardian_profile, subject='Biology', student_class='Class 10',
            medium='Bangla Medium', salary_offer=3000, days_per_week=2,
            location='Uttara, Dhaka', status='OPEN',
        )
        self.client.login(username='guardian1', password='password123')
        resp = self.client.get(reverse('job_board'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Your post')
        self.assertContains(resp, 'Guardian view')

        no_role = User.objects.create_user(username='norole1', password='password123', email='n1@etuition.com')
        self.client.login(username='norole1', password='password123')
        resp_no_role = self.client.get(reverse('job_board'))
        self.assertEqual(resp_no_role.status_code, 200)
        self.assertContains(resp_no_role, 'Select role to apply')

    def test_job_board_htmx_partial_and_pagination_preserves_filters(self):
        for i in range(13):
            TuitionJobPost.objects.create(
                guardian=self.guardian_profile, subject=f'Physics Extra {i}', student_class='Class 11',
                medium='English Medium', salary_offer=5000, days_per_week=2,
                location='Mirpur, Dhaka', status='OPEN',
            )
        self.client.login(username='tutor1', password='password123')
        resp = self.client.get(reverse('job_board'), {'q': 'Physics'}, HTTP_HX_REQUEST='true')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'FMHT-')
        self.assertNotContains(resp, '<aside')
        # Pagination link (page 2) must preserve the active search filter.
        resp2 = self.client.get(reverse('job_board'), {'q': 'Physics'})
        self.assertIn(b'page=2&q=Physics', resp2.content)

    def test_locations_api_cascade_levels(self):
        url = reverse('locations_api')
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['level'], 'divisions')
        self.assertIn('Dhaka', resp.json()['options'])
        self.assertIn('Chattogram', resp.json()['options'])

        resp = self.client.get(url, {'division': 'Dhaka'})
        self.assertEqual(resp.json()['level'], 'districts')
        self.assertIn('Gazipur', resp.json()['options'])

        resp = self.client.get(url, {'division': 'Dhaka', 'district': 'Dhaka'})
        self.assertEqual(resp.json()['level'], 'upazilas')
        self.assertIn('Gulshan', resp.json()['options'])

        resp = self.client.get(url, {'division': 'Dhaka', 'district': 'Dhaka', 'upazila': 'Gulshan'})
        self.assertEqual(resp.json()['level'], 'wards')
        self.assertIn('Ward 19', resp.json()['options'])

        resp = self.client.get(url, {'division': 'Dhaka', 'district': 'Dhaka', 'upazila': 'Gulshan', 'ward_union': 'Ward 19'})
        self.assertEqual(resp.json()['level'], 'areas')
        self.assertIn('Banani', resp.json()['options'])

        resp = self.client.get(url, {'division': 'Nowhereland', 'district': 'X'})
        self.assertEqual(resp.json()['options'], [])

    def test_job_board_structured_geo_filters_and_card_display(self):
        structured = TuitionJobPost.objects.create(
            guardian=self.guardian_profile, subject='Higher Math', student_class='Class 10',
            medium='English Medium', salary_offer=6000, days_per_week=3,
            location='Banani, Dhaka', location_details='Road 11',
            division='Dhaka', district='Dhaka', upazila='Gulshan',
            ward_union='Ward 19', area='Banani', status='OPEN',
        )
        TuitionJobPost.objects.create(
            guardian=self.guardian_profile, subject='English', student_class='Class 9',
            medium='Bangla Medium', salary_offer=3000, days_per_week=2,
            location='Banani Road, somewhere', status='OPEN',
        )

        resp = self.client.get(reverse('job_board'), {
            'division': 'Dhaka', 'district': 'Dhaka', 'upazila': 'Gulshan', 'area': 'Banani',
        })
        ids = [j.id for j in resp.context['jobs']]
        self.assertIn(structured.id, ids)

        # Legacy free-text fallback: area filter also matches location text.
        resp_area = self.client.get(reverse('job_board'), {'area': 'Banani'})
        self.assertEqual(len(resp_area.context['jobs']), 3)  # structured + legacy-location + setUp Banani job

        resp_ward = self.client.get(reverse('job_board'), {'ward_union': 'Ward 19'})
        self.assertEqual([j.id for j in resp_ward.context['jobs']], [structured.id])

        guest = self.client.get(reverse('job_board'), {'area': 'Banani'})
        self.assertContains(guest, 'Banani, Ward 19, Gulshan, Dhaka')

    def test_create_job_geo_cascade_derives_location_and_rejects_bad_path(self):
        self.client.login(username='guardian1', password='password123')
        before = TuitionJobPost.objects.count()

        bad = self.client.post(reverse('create_job'), {
            'subject': 'Physics', 'student_class': 'Class 11', 'days_per_week': '3',
            'salary_offer': '7000', 'location': '', 'wanted_teacher_gender': 'ANY',
            'division': 'Dhaka', 'district': 'Rajshahi',
        })
        self.assertEqual(bad.status_code, 200)
        self.assertEqual(TuitionJobPost.objects.count(), before)

        ok = self.client.post(reverse('create_job'), {
            'subject': 'Chemistry', 'student_class': 'Class 11', 'days_per_week': '3',
            'salary_offer': '7000', 'location': '', 'wanted_teacher_gender': 'ANY',
            'division': 'Dhaka', 'district': 'Dhaka', 'upazila': 'Gulshan',
            'ward_union': 'Ward 19', 'area': 'Banani',
            'location_details': 'Near Banani lake',
        })
        self.assertRedirects(ok, reverse('guardian_dashboard'))
        job = TuitionJobPost.objects.latest('id')
        self.assertEqual((job.division, job.district, job.upazila, job.ward_union, job.area),
                         ('Dhaka', 'Dhaka', 'Gulshan', 'Ward 19', 'Banani'))
        self.assertEqual(job.location, 'Banani, Ward 19, Gulshan, Dhaka')
        self.assertEqual(job.structured_location, 'Banani, Ward 19, Gulshan, Dhaka')

    def test_tutor_profile_geo_cascade_syncs_city_and_area(self):
        self.client.login(username='tutor1', password='password123')
        resp = self.client.post(reverse('profile_edit'), {
            'phone_number': '+8801700000000', 'expected_salary': '8000',
            'city': 'Stale City', 'current_area': 'Stale Area',
            'division': 'Dhaka', 'district': 'Dhaka', 'upazila': 'Gulshan',
            'ward_union': 'Ward 19', 'preferred_area': 'Banani',
            'institution': 'BUET', 'academic_year': '4th Year', 'expertise': 'Math',
            'education_background': 'BSc', 'medium': 'Bangla Medium',
        })
        self.assertRedirects(resp, reverse('dashboard_dispatch'))
        self.tutor_profile.refresh_from_db()
        self.assertEqual(self.tutor_profile.city, 'Dhaka')
        self.assertEqual(self.tutor_profile.current_area, 'Banani')
        self.assertEqual(self.tutor_profile.preferred_area, 'Banani')
        self.assertEqual(self.tutor_profile.upazila, 'Gulshan')

    def test_infer_from_text_for_backfill(self):
        from core.bd_locations import infer_from_text
        geo = infer_from_text('House 5, Banani, Dhaka')
        self.assertEqual(geo['division'], 'Dhaka')
        self.assertEqual(geo['district'], 'Dhaka')
        self.assertEqual(geo['upazila'], 'Gulshan')
        self.assertEqual(geo['area'], 'Banani')

    def test_banned_tutor_blocked_everywhere(self):
        app = Application.objects.create(tutor=self.tutor_profile, job_post=self.job, status='SCHEDULING')
        self.tutor_profile.is_banned = True
        self.tutor_profile.save()

        self.client.login(username='tutor1', password='password123')
        job_board_resp = self.client.get(reverse('job_board'))
        self.assertEqual(job_board_resp.status_code, 200)
        self.assertContains(job_board_resp, 'Account restricted')
        self.assertEqual(self.client.post(reverse('apply_to_job', args=[self.job.id])).status_code, 403)
        self.assertEqual(self.client.get(reverse('structured_chat', args=[app.id])).status_code, 403)
        self.assertEqual(
            self.client.post(reverse('application_messages', args=[app.id]), {'body': 'hello'}).status_code,
            403,
        )
        self.assertEqual(self.client.post(reverse('join_video_room', args=[app.id])).status_code, 403)

    def test_tutor_cannot_join_video_before_guardian_and_invalid_transitions_rejected(self):
        app = Application.objects.create(
            tutor=self.tutor_profile,
            job_post=self.job,
            status='SCHEDULING',
        )
        # Cannot hire directly from SCHEDULING
        self.client.login(username='guardian1', password='password123')
        hire_early = self.client.post(reverse('finalize_hire', args=[app.id]))
        self.assertEqual(hire_early.status_code, 409)
        app.refresh_from_db()
        self.assertEqual(app.status, 'SCHEDULING')

        # Tutor cannot join (POST) before the guardian has joined
        self.client.login(username='tutor1', password='password123')
        early_join = self.client.post(reverse('join_video_room', args=[app.id]))
        self.assertEqual(early_join.status_code, 409)
        app.refresh_from_db()
        self.assertEqual(app.status, 'SCHEDULING')
        self.assertIsNone(app.tutor_joined_at)

        # Even with the room open (INTERVIEWING), the tutor is bounced to
        # chat until the guardian's presence is live
        app.status = 'INTERVIEWING'
        app.save()
        room_resp = self.client.get(reverse('interview_room', args=[app.id]))
        self.assertRedirects(room_resp, reverse('structured_chat', args=[app.id]))

    def test_video_room_presence_heartbeat_and_leave(self):
        app = Application.objects.create(tutor=self.tutor_profile, job_post=self.job, status='SCHEDULING')

        # Tutor's panel has no Join Now button before the guardian joins
        self.client.login(username='tutor1', password='password123')
        panel_resp = self.client.get(reverse('video_room_panel', args=[app.id]))
        self.assertEqual(panel_resp.status_code, 200)
        self.assertNotContains(panel_resp, '>Join Now<')

        # Guardian joins; heartbeat refreshes presence without re-joining
        self.client.login(username='guardian1', password='password123')
        self.assertRedirects(
            self.client.post(reverse('join_video_room', args=[app.id])),
            reverse('interview_room', args=[app.id]),
        )
        app.refresh_from_db()
        first_seen = app.guardian_joined_at
        self.assertIsNotNone(first_seen)
        self.assertEqual(self.client.post(reverse('video_heartbeat', args=[app.id])).status_code, 204)
        app.refresh_from_db()
        self.assertGreaterEqual(app.guardian_joined_at, first_seen)

        # Tutor joins, then leaves -> tutor presence cleared
        self.client.login(username='tutor1', password='password123')
        self.assertRedirects(
            self.client.post(reverse('join_video_room', args=[app.id])),
            reverse('interview_room', args=[app.id]),
        )
        app.refresh_from_db()
        self.assertIsNotNone(app.tutor_joined_at)
        self.assertRedirects(
            self.client.post(reverse('leave_video_room', args=[app.id])),
            reverse('structured_chat', args=[app.id]),
        )
        app.refresh_from_db()
        self.assertIsNone(app.tutor_joined_at)

        # Guardian leaves -> tutor's Join Now disappears again
        self.client.login(username='guardian1', password='password123')
        self.assertRedirects(
            self.client.post(reverse('leave_video_room', args=[app.id])),
            reverse('structured_chat', args=[app.id]),
        )
        app.refresh_from_db()
        self.assertIsNone(app.guardian_joined_at)

        self.client.login(username='tutor1', password='password123')
        panel_resp = self.client.get(reverse('video_room_panel', args=[app.id]))
        self.assertNotContains(panel_resp, '>Join Now<')

    def test_video_leave_saves_last_session_duration_and_message(self):
        from datetime import timedelta

        app = Application.objects.create(tutor=self.tutor_profile, job_post=self.job, status='SCHEDULING')
        self.client.login(username='guardian1', password='password123')
        self.client.post(reverse('join_video_room', args=[app.id]))
        app.refresh_from_db()
        # Backdate the session start to simulate a 5-minute call.
        app.guardian_session_started_at = timezone.now() - timedelta(minutes=5)
        app.save(update_fields=['guardian_session_started_at'])

        self.client.login(username='tutor1', password='password123')
        self.client.post(reverse('join_video_room', args=[app.id]))
        app.refresh_from_db()
        app.tutor_session_started_at = timezone.now() - timedelta(minutes=3)
        app.save(update_fields=['tutor_session_started_at'])

        self.client.post(reverse('leave_video_room', args=[app.id]))
        app.refresh_from_db()
        self.assertIsNone(app.tutor_joined_at)
        self.assertIsNotNone(app.tutor_last_session_duration_seconds)
        self.assertGreaterEqual(app.tutor_last_session_duration_seconds, 170)
        self.assertLessEqual(app.tutor_last_session_duration_seconds, 190)
        leave_msgs = Message.objects.filter(application=app, is_system=True, body__contains='left the Interview (Video Call)')
        self.assertTrue(leave_msgs.exists())
        self.assertTrue(any('3 min' in m.body for m in leave_msgs))

        # Panel (guardian view) shows the tutor as left with the duration.
        self.client.login(username='guardian1', password='password123')
        panel = self.client.get(reverse('video_room_panel', args=[app.id]))
        self.assertContains(panel, '3 min')

        # Rejoining starts a fresh session (last duration replaced on next leave).
        self.client.login(username='tutor1', password='password123')
        self.client.post(reverse('join_video_room', args=[app.id]))
        app.refresh_from_db()
        self.assertIsNotNone(app.tutor_session_started_at)
        self.assertIsNone(app.tutor_session_ended_at)
        self.assertIsNotNone(app.tutor_joined_at)

    def test_stale_video_session_finalized_on_panel_poll(self):
        from datetime import timedelta

        app = Application.objects.create(tutor=self.tutor_profile, job_post=self.job, status='INTERVIEWING')
        now = timezone.now()
        app.guardian_session_started_at = now - timedelta(minutes=10)
        app.guardian_joined_at = now - timedelta(minutes=5)  # stale heartbeat
        app.save()
        self.assertFalse(app.guardian_in_video_room)

        self.client.login(username='tutor1', password='password123')
        panel = self.client.get(reverse('video_room_panel', args=[app.id]))
        self.assertEqual(panel.status_code, 200)
        app.refresh_from_db()
        self.assertIsNone(app.guardian_joined_at)
        self.assertIsNotNone(app.guardian_last_session_duration_seconds)
        # Expiry ends at the last heartbeat, so ~5 minutes, not 10.
        self.assertTrue(290 <= app.guardian_last_session_duration_seconds <= 310)
        self.assertTrue(
            Message.objects.filter(application=app, is_system=True, body__contains='left the Interview (Video Call)').exists()
        )

    def test_guardian_dashboard_shows_accept_and_education(self):
        app = Application.objects.create(tutor=self.tutor_profile, job_post=self.job, status='PENDING')
        self.client.login(username='guardian1', password='password123')
        resp = self.client.get(reverse('guardian_dashboard'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Accept & Chat')
        self.assertNotContains(resp, 'Shortlist &amp; Chat')
        self.assertContains(resp, '3.80')
        self.assertContains(resp, 'BUET')
        self.assertContains(resp, 'Ideal School')
        self.assertContains(resp, 'Notre Dame College')

        detail = self.client.get(reverse('tutor_detail', args=[self.tutor_profile.id]))
        self.assertContains(detail, '3.80')
        self.assertContains(detail, '4.75')

    def test_withdraw_application_workflow(self):
        app = Application.objects.create(tutor=self.tutor_profile, job_post=self.job, status='PENDING')
        self.client.login(username='tutor1', password='password123')
        resp = self.client.post(reverse('withdraw_application', args=[app.id]))
        self.assertRedirects(resp, reverse('tutor_applications'))
        app.refresh_from_db()
        self.assertEqual(app.status, 'WITHDRAWN')
        self.assertTrue(
            Notification.objects.filter(recipient=self.guardian_user, kind='WITHDRAW').exists()
        )

    def test_chat_messages_conversations_notifications_and_reviews(self):
        app = Application.objects.create(tutor=self.tutor_profile, job_post=self.job, status='SCHEDULING')

        # Guardian sends message -> renders on right (justify-end) for Guardian
        self.client.login(username='guardian1', password='password123')
        post_msg = self.client.post(
            reverse('application_messages', args=[app.id]),
            {'body': 'Can you bring your ID card?'},
            HTTP_HX_REQUEST='true',
        )
        self.assertEqual(post_msg.status_code, 200)
        self.assertContains(post_msg, 'Can you bring your ID card?')
        self.assertContains(post_msg, 'justify-end')

        # Tutor views structured_chat -> Guardian message on left (justify-start), Tutor reply on right (justify-end)
        self.client.login(username='tutor1', password='password123')
        chat_resp = self.client.get(reverse('structured_chat', args=[app.id]))
        self.assertContains(chat_resp, 'justify-start')
        tutor_post = self.client.post(
            reverse('application_messages', args=[app.id]),
            {'body': 'Yes, I will bring it.'},
            HTTP_HX_REQUEST='true',
        )
        self.assertContains(tutor_post, 'justify-end')

        # Tutor sees thread in conversations & receives notification
        conv_resp = self.client.get(reverse('conversations'))
        self.assertEqual(conv_resp.status_code, 200)
        self.assertContains(conv_resp, 'Yes, I will bring it.')

        notif_resp = self.client.get(reverse('notifications_partial'))
        self.assertContains(notif_resp, '1 New')
        self.client.post(reverse('notifications_mark_read'))
        self.assertEqual(Notification.objects.filter(recipient=self.tutor_user, is_read=False).count(), 0)

        # Incremental polling with after cursor returns empty when caught up
        latest_id = Message.objects.filter(application=app).latest('id').id
        poll_resp = self.client.get(reverse('application_messages', args=[app.id]), {'after': latest_id})
        self.assertEqual(poll_resp.status_code, 200)
        self.assertNotContains(poll_resp, 'Can you bring your ID card?')

        # Move to HIRED and submit Guardian Review
        app.status = 'INTERVIEWING'
        app.save()
        self.client.login(username='guardian1', password='password123')
        self.client.post(reverse('finalize_hire', args=[app.id]))
        rev_resp = self.client.post(reverse('submit_review', args=[app.id]), {
            'rating': '5',
            'comment': 'Clear explanations and punctual.',
        })
        self.assertRedirects(rev_resp, reverse('interview_room', args=[app.id]))
        self.assertEqual(Review.objects.filter(application=app, rating=5).count(), 1)

        # Duplicate review blocked
        dup_resp = self.client.post(reverse('submit_review', args=[app.id]), {'rating': '4'})
        self.assertEqual(dup_resp.status_code, 409)

        # Tutor detail page displays rating & review
        detail_resp = self.client.get(reverse('tutor_detail', args=[self.tutor_profile.id]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, 'Clear explanations and punctual.')

    @override_settings(DAILY_API_KEY='test-daily-key')
    @patch('core.services.daily.requests.post')
    def test_daily_embed_url_appends_meeting_token(self, mock_post):
        room_resp = MagicMock(ok=True)
        room_resp.json.return_value = {'name': 'private-room-1', 'url': 'https://example.daily.co/private-room-1'}
        token_resp = MagicMock(ok=True)
        token_resp.json.return_value = {'token': 'signed-participant-jwt'}
        mock_post.side_effect = [room_resp, token_resp]

        app = Application.objects.create(tutor=self.tutor_profile, job_post=self.job, status='INTERVIEWING')
        embed_url = get_interview_embed_url(app, self.guardian_user, is_owner=True)

        self.assertEqual(embed_url, 'https://example.daily.co/private-room-1?t=signed-participant-jwt')
        self.assertEqual(mock_post.call_count, 2)

    def test_all_primary_pages_and_htmx_partials_render_cleanly(self):
        """Smoke test every major Guardian, Tutor, onboarding, and HTMX route."""
        # Unauthenticated landing & signup shortcuts
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)
        self.assertEqual(self.client.get(reverse('account_login')).status_code, 200)
        self.assertEqual(self.client.get(reverse('account_reset_password')).status_code, 200)
        self.assertRedirects(self.client.get(reverse('signup_guardian')), reverse('account_signup'))

        # User without role is redirected to select-role and can pick a role
        new_user = User.objects.create_user(username='newbie', password='password123', email='new@etuition.com')
        self.client.login(username='newbie', password='password123')
        self.assertRedirects(self.client.get(reverse('dashboard_dispatch')), reverse('select_role'))
        self.assertEqual(self.client.get(reverse('select_role')).status_code, 200)
        self.assertRedirects(self.client.post(reverse('select_role'), {'role': 'GUARDIAN'}), reverse('dashboard_dispatch'))
        self.assertTrue(GuardianProfile.objects.filter(profile=new_user.profile).exists())

        # Guardian full & HTMX views + profile edit + pass from dashboard
        app = Application.objects.create(tutor=self.tutor_profile, job_post=self.job, status='PENDING')
        self.client.login(username='guardian1', password='password123')
        for url in (
            reverse('dashboard_dispatch'),
            reverse('guardian_dashboard'),
            reverse('create_job'),
            reverse('profile_edit'),
            reverse('conversations'),
            reverse('tutor_detail', args=[self.tutor_profile.id]),
        ):
            self.assertEqual(self.client.get(url).status_code, 200)
            self.assertEqual(self.client.get(url, HTTP_HX_REQUEST='true').status_code, 200)

        self.assertRedirects(
            self.client.post(reverse('profile_edit'), {'phone_number': '+8801911', 'city': 'Dhaka', 'area': 'Banani'}),
            reverse('dashboard_dispatch'),
        )
        self.assertRedirects(
            self.client.post(reverse('reject_tutor', args=[app.id]), {'next': 'guardian_dashboard'}),
            reverse('guardian_dashboard'),
        )

        # Tutor full & HTMX views (guardian presence unlocks tutor's Join Now)
        app.status = 'INTERVIEWING'
        app.guardian_joined_at = timezone.now()
        app.save()
        self.client.login(username='tutor1', password='password123')
        for url in (
            reverse('dashboard_dispatch'),
            reverse('job_board'),
            reverse('tutor_applications'),
            reverse('profile_edit'),
            reverse('conversations'),
            reverse('structured_chat', args=[app.id]),
            reverse('interview_room', args=[app.id]),
        ):
            self.assertEqual(self.client.get(url).status_code, 200)
            self.assertEqual(self.client.get(url, HTTP_HX_REQUEST='true').status_code, 200)




class LanguageSwitchTests(TestCase):
    """Bangla-default site with an English toggle (django i18n cookie flow)."""

    def setUp(self):
        self.guardian_user = User.objects.create_user(
            username='lang_guardian', password='password123', email='lg@etuition.com'
        )
        self.guardian_profile = self.guardian_user.profile
        self.guardian_profile.role = 'GUARDIAN'
        self.guardian_profile.save()
        guardian_gp, _ = GuardianProfile.objects.get_or_create(profile=self.guardian_profile)
        guardian_gp.city = 'Dhaka'
        guardian_gp.area = 'Banani'
        guardian_gp.save()
        self.job = TuitionJobPost.objects.create(
            guardian=self.guardian_profile, subject='Mathematics', student_class='Class 10',
            medium='English Medium', salary_offer=5000, days_per_week=3,
            location='Banani, Dhaka', status='OPEN',
            division='Dhaka', district='Dhaka', upazila='Gulshan',
            ward_union='Ward 19', area='Banani',
        )

    def test_pages_use_compiled_css_not_tailwind_cdn(self):
        """No page may load the Tailwind Play CDN runtime (typing jank)."""
        for url in (reverse('home'), reverse('job_board'), reverse('account_login')):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, url)
            self.assertNotContains(resp, 'cdn.tailwindcss.com')
            self.assertContains(resp, 'core/css/app.css')

    def test_robots_txt_served_and_excludes_private_areas(self):
        resp = self.client.get('/robots.txt')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'text/plain; charset=utf-8')
        body = resp.content.decode()
        self.assertIn('User-agent: *', body)
        self.assertIn('Disallow: /admin-panel/', body)
        self.assertIn('Disallow: /dashboard/', body)

    def test_language_toggle_visible_label_is_accessible_name(self):
        """Label-in-name: the toggle button's accessible name must be its
        visible text (no conflicting aria-label)."""
        resp = self.client.get(reverse('job_board'))
        html = resp.content.decode()
        self.assertIn('<span>English</span>', html)
        self.assertNotIn('aria-label="View in English"', html)

    def test_default_language_is_bangla_for_guest(self):
        client = Client()
        resp = client.get(reverse('job_board'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'পাওয়া যাওয়া টিউশন খুঁজে নিন')
        self.assertContains(resp, 'lang="bn"')
        # Toggle flips to English by default
        self.assertContains(resp, 'action="/i18n/setlang/"')
        self.assertContains(resp, 'value="en"')

    def test_set_language_persists_cookie_and_redirects_back(self):
        client = Client()
        resp = client.post(reverse('set_language'), {
            'language': 'en', 'next': '/jobs/?area=Banani',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, '/jobs/?area=Banani')
        self.assertEqual(resp.cookies['django_language'].value, 'en')

        page = client.get(reverse('job_board'))
        self.assertContains(page, 'Find available tuitions')
        self.assertContains(page, 'Login to Apply')
        self.assertContains(page, 'lang="en"')
        self.assertNotContains(page, 'পাওয়া যাওয়া টিউশন খুঁজে নিন')

    def test_set_language_rejects_open_redirect(self):
        client = Client()
        resp = client.post(reverse('set_language'), {
            'language': 'en', 'next': 'https://evil.example/phish',
        })
        self.assertEqual(resp.status_code, 302)
        self.assertNotIn('evil.example', resp.url)

    def test_bangla_digits_on_salary_but_code_stays_latin(self):
        client = Client()
        resp = client.get(reverse('job_board'))
        self.assertContains(resp, '৳৫০০০')
        self.assertContains(resp, f'FMHT-{self.job.id:05d}')
        client.cookies['django_language'] = 'en'
        resp_en = client.get(reverse('job_board'))
        self.assertContains(resp_en, '৳5000')

    def test_toggle_present_on_standalone_pages(self):
        client = Client()
        for url in ('/', reverse('account_login'), reverse('account_signup')):
            resp = client.get(url)
            self.assertEqual(resp.status_code, 200, url)
            self.assertContains(resp, '/i18n/setlang/')

    def test_choice_labels_and_catalog_translate(self):
        from django.utils import translation

        translation.activate('bn')
        try:
            self.assertEqual(self.job.get_status_display(), 'খোলা আছে')
            self.assertEqual(translation.gettext('Login to Apply'), 'আবেদন করতে লগইন করুন')
            from core.templatetags.i18n_extras import bengali_digits
            self.assertEqual(bengali_digits(5000), '৫০০০')
        finally:
            translation.deactivate_all()
        translation.activate('en')
        try:
            self.assertEqual(self.job.get_status_display(), 'Open')
            from core.templatetags.i18n_extras import bengali_digits
            self.assertEqual(bengali_digits(5000), 5000)
        finally:
            translation.deactivate_all()

class UXImprovementTests(TestCase):
    """Coverage for the UI/UX improvement pass (items 1-15)."""

    def setUp(self):
        self.client = Client()
        self.client.cookies['django_language'] = 'en'
        self.guardian_user = User.objects.create_user(
            username='ux_guardian', password='password123', email='uxg@example.com')
        self.guardian_profile = self.guardian_user.profile
        self.guardian_profile.role = 'GUARDIAN'
        self.guardian_profile.save()

        self.tutor_user = User.objects.create_user(
            username='ux_tutor', password='password123', email='uxt@example.com')
        self.tutor_user.profile.role = 'TUTOR'
        self.tutor_user.profile.save()
        self.tutor = self.tutor_user.profile.tutor_profile
        self.tutor.phone_number = '+8801700000001'
        self.tutor.city = 'Dhaka'
        self.tutor.current_area = 'Dhanmondi'
        self.tutor.institution = 'BUET'
        self.tutor.academic_year = '3rd Year'
        self.tutor.medium = 'English Medium'
        self.tutor.expertise = 'Math, Physics'
        self.tutor.education_background = 'B.Sc. in CSE'
        self.tutor.expected_salary = 6000
        complete_tutor_education(self.tutor)
        self.tutor.save()

        self.job = TuitionJobPost.objects.create(
            guardian=self.guardian_profile,
            subject='Mathematics',
            student_class='Class 10',
            medium='English Medium',
            wanted_teacher_gender='ANY',
            salary_offer=5000,
            days_per_week=3,
            location='Dhanmondi, Dhaka',
            status='OPEN',
        )

    # --- Saved searches + alerts ---

    def test_saved_search_create_update_list_and_delete(self):
        self.client.login(username='ux_tutor', password='password123')
        resp = self.client.post(reverse('save_saved_search'), {
            'q': 'Math', 'student_class': 'Class 10', 'name': 'Math Class 10',
        })
        self.assertRedirects(resp, reverse('job_board') + '?saved=1')
        saved = SavedSearch.objects.get(user=self.tutor_user)
        self.assertEqual(saved.name, 'Math Class 10')
        self.assertEqual(saved.filters, {'q': 'Math', 'student_class': 'Class 10'})
        self.assertTrue(saved.notify)

        # Saving the same filters updates the name instead of duplicating.
        self.client.post(reverse('save_saved_search'), {
            'q': 'Math', 'student_class': 'Class 10', 'name': 'Renamed search',
        })
        self.assertEqual(SavedSearch.objects.filter(user=self.tutor_user).count(), 1)
        saved.refresh_from_db()
        self.assertEqual(saved.name, 'Renamed search')

        board = self.client.get(reverse('job_board'), {'q': 'Math'})
        self.assertContains(board, 'Saved searches & alerts')
        self.assertContains(board, 'Save this search')
        self.assertIn('saved_searches', board.context)
        self.assertEqual(len(board.context['saved_searches']), 1)

        # Dashboard lists the saved search.
        dash = self.client.get(reverse('dashboard_dispatch'))
        self.assertContains(dash, 'Renamed search')
        self.assertContains(dash, reverse('delete_saved_search', args=[saved.id]))
        self.assertContains(dash, reverse('job_board'))

        # Other users cannot delete it.
        self.client.login(username='ux_guardian', password='password123')
        self.client.post(reverse('delete_saved_search', args=[saved.id]))
        self.assertTrue(SavedSearch.objects.filter(id=saved.id).exists())

        self.client.login(username='ux_tutor', password='password123')
        delete_resp = self.client.post(
            reverse('delete_saved_search', args=[saved.id]),
            {'next': reverse('job_board')},
        )
        self.assertRedirects(delete_resp, reverse('job_board') + '?deleted=1')
        self.assertFalse(SavedSearch.objects.filter(id=saved.id).exists())

    def test_saved_search_ui_hidden_from_guests(self):
        resp = self.client.get(reverse('job_board'))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, reverse('save_saved_search'))
        self.assertFalse(resp.context['can_save_search'])
        # Saving requires login/role.
        post = self.client.post(reverse('save_saved_search'), {'q': 'Math'})
        self.assertEqual(post.status_code, 302)
        self.assertIn('/accounts/login/', post.url)

    def test_saved_search_alert_notifies_matching_tutor_only(self):
        SavedSearch.objects.create(
            user=self.tutor_user, name='Math 10',
            filters={'q': 'Math', 'student_class': 'Class 10', 'gender': 'ANY'}, notify=True,
        )
        other_tutor = User.objects.create_user(
            username='ux_other', password='password123', email='uxo@example.com')
        other_tutor.profile.role = 'TUTOR'
        other_tutor.profile.save()
        SavedSearch.objects.create(
            user=other_tutor, name='Physics only', filters={'q': 'Physics'}, notify=True,
        )
        # Guardian-owned saved searches must never be alerted.
        SavedSearch.objects.create(
            user=self.guardian_user, name='Guardian filter', filters={'q': 'Math'}, notify=True,
        )

        self.client.login(username='ux_guardian', password='password123')
        resp = self.client.post(reverse('create_job'), {
            'subject': 'Mathematics',
            'student_class': 'Class 10',
            'medium': 'English Medium',
            'wanted_teacher_gender': 'ANY',
            'days_per_week': '3',
            'salary_offer': '7000',
            'location': 'Dhanmondi',
        })
        self.assertRedirects(resp, reverse('guardian_dashboard'))

        notes = Notification.objects.filter(recipient=self.tutor_user, kind='SAVED_SEARCH')
        self.assertEqual(notes.count(), 1)
        self.assertIn('Mathematics', notes.first().title)
        self.assertIn('FMHT-', notes.first().body)
        self.assertIn('code=FMHT-', notes.first().target_url)
        self.assertFalse(Notification.objects.filter(recipient=other_tutor).exists())
        self.assertFalse(Notification.objects.filter(recipient=self.guardian_user).exists())
        # Non-matching filters return False.
        new_job = TuitionJobPost.objects.exclude(id=self.job.id).first()
        self.assertFalse(saved_search_matches_job({'q': 'Physics'}, new_job))

    # --- Job board filter wall, plural wording, empty state ---

    def test_job_board_more_filters_chips_and_singular_plural_count(self):
        self.client.login(username='ux_tutor', password='password123')
        resp = self.client.get(reverse('job_board'), {'q': 'Mathematics', 'student_class': 'Class 10', 'gender': 'ANY'})
        html = resp.content.decode()
        self.assertIn('id="more-filters"', html)
        self.assertIn('More filters', html)
        self.assertIn('Active filters', html)
        self.assertTrue(resp.context['has_advanced_filters'])
        self.assertEqual(len(resp.context['active_filters']), 3)
        chip_keys = [c['key'] for c in resp.context['active_filters']]
        self.assertEqual(chip_keys, ['q', 'student_class', 'gender'])
        self.assertIn('tuition found', html)
        self.assertNotIn('1 tuitions found', html)
        # Removing one chip keeps the other filters.
        remove = resp.context['active_filters'][0]['remove_url']
        self.assertIn('student_class=Class', remove)
        self.assertNotIn('q=Mathematics', remove)

        # Bangla plural/singular wording is valid.
        self.client.cookies['django_language'] = 'bn'
        resp_bn = self.client.get(reverse('job_board'), {'q': 'Mathematics'})
        self.assertContains(resp_bn, '>১</span>')
        self.assertContains(resp_bn, 'টি টিউশন পাওয়া গেছে')
        self.client.cookies['django_language'] = 'en'
        multi = self.client.get(reverse('job_board'))
        self.assertEqual(multi.context['page_obj'].paginator.count, 1)

        empty = self.client.get(reverse('job_board'), {'q': 'NoSuchSubjectXYZ'})
        self.assertContains(empty, 'Reset filters')
        self.assertContains(empty, 'empty-action')

    # --- Profile completeness meter + deep link ---

    def test_tutor_profile_completeness_meter_and_deep_link(self):
        self.tutor.hsc_college = ''
        self.tutor.save()
        data = tutor_profile_completeness(self.tutor)
        self.assertFalse(data['complete'])
        self.assertEqual(data['total'], 5)
        self.assertEqual(data['completed'], 4)
        self.assertEqual(data['next_missing']['key'], 'hsc')
        self.assertEqual(data['next_missing']['anchor'], 'hsc_group')

        self.client.login(username='ux_tutor', password='password123')
        dash = self.client.get(reverse('dashboard_dispatch'))
        self.assertContains(dash, 'Profile completeness')
        self.assertContains(dash, 'role="progressbar"')
        self.assertContains(dash, 'Action needed')
        self.assertContains(dash, 'focus=hsc_group')
        self.assertContains(dash, 'tab=academic')

        # Completed profile reports ready to apply.
        complete_tutor_education(self.tutor)
        self.tutor.expected_salary = 6000
        self.tutor.save()
        full = tutor_profile_completeness(self.tutor)
        self.assertTrue(full['complete'])
        self.assertEqual(full['completed'], 5)
        self.assertIsNone(full['next_missing'])
        dash2 = self.client.get(reverse('dashboard_dispatch'))
        self.assertContains(dash2, 'Ready to apply')

        # Profile edit honours deep-link params.
        edit = self.client.get(reverse('profile_edit') + '?tab=academic&focus=honours_dept')
        self.assertEqual(edit.context['open_tab'], 'academic')
        self.assertEqual(edit.context['focus_field'], 'honours_dept')
        self.assertContains(edit, 'honours_dept')

    # --- Application timeline ---

    def test_application_status_timeline_states(self):
        self.client.login(username='ux_tutor', password='password123')
        app = Application.objects.create(tutor=self.tutor, job_post=self.job, status='PENDING')
        for status, next_step in [
            ('PENDING', 'Next step: the guardian will review your application'),
            ('SCHEDULING', 'Next step: chat with the guardian'),
            ('INTERVIEWING', 'Next step: join the video interview'),
            ('HIRED', 'You are hired!'),
            ('REJECTED', 'This application was not selected.'),
        ]:
            Application.objects.filter(id=app.id).update(status=status)
            resp = self.client.get(reverse('tutor_applications'))
            self.assertContains(resp, 'Application progress')
            self.assertContains(resp, 'Interview (Video Call)')
            self.assertContains(resp, next_step)
            if status in ('REJECTED',):
                self.assertContains(resp, 'Not selected')

    # --- Chat quick replies + system messages + trust snippet ---

    def test_chat_quick_replies_system_messages_and_trust_snippet(self):
        app = Application.objects.create(tutor=self.tutor, job_post=self.job, status='SCHEDULING')
        Message.objects.create(
            application=app, sender=self.guardian_user, is_system=True,
            body='Tutor left the Interview (Video Call). Last session: 2 min.',
        )
        self.client.login(username='ux_tutor', password='password123')
        chat = self.client.get(reverse('structured_chat', args=[app.id]))
        self.assertContains(chat, 'id="chat-compose-form"')
        self.assertContains(chat, 'data-quick-reply=')
        self.assertContains(chat, 'Quick replies')
        self.assertContains(chat, 'chat-system-message')
        # Review stats / new tutor trust snippet context.
        self.assertIn('tutor_review_count', chat.context)
        self.assertContains(chat, 'New tutor')

        # Empty chat shows onboarding state.
        job2 = TuitionJobPost.objects.create(
            guardian=self.guardian_profile, subject='Physics', student_class='Class 9',
            salary_offer=3000, days_per_week=2, location='Mirpur', status='OPEN')
        app2 = Application.objects.create(tutor=self.tutor, job_post=job2, status='PENDING')
        # PENDING chat allows messages; ensure endpoint renders empty state without messages.
        chat2 = self.client.get(reverse('structured_chat', args=[app2.id]))
        self.assertContains(chat2, 'No messages yet')

    # --- Interview lobby vs active room ---

    def test_interview_lobby_before_join_and_room_after_join(self):
        app = Application.objects.create(tutor=self.tutor, job_post=self.job, status='INTERVIEWING')
        self.client.login(username='ux_guardian', password='password123')
        lobby = self.client.get(reverse('interview_room', args=[app.id]))
        self.assertEqual(lobby.status_code, 200)
        self.assertTemplateUsed(lobby, 'core/interview_lobby.html')
        self.assertContains(lobby, 'Pre-join check')
        self.assertContains(lobby, 'Test camera & mic')
        self.assertContains(lobby, 'Join Interview (Video Call)')
        app.refresh_from_db()
        self.assertIsNone(app.guardian_joined_at)
        self.assertIsNone(app.guardian_session_started_at)

        join = self.client.post(reverse('join_video_room', args=[app.id]))
        self.assertRedirects(join, reverse('interview_room', args=[app.id]))
        room = self.client.get(reverse('interview_room', args=[app.id]))
        self.assertTemplateUsed(room, 'core/interview_room.html')
        self.assertNotContains(room, 'Pre-join check')

        # Leaving returns to lobby with a "Call ended" duration banner.
        self.client.post(reverse('leave_video_room', args=[app.id]))
        lobby_again = self.client.get(reverse('interview_room', args=[app.id]))
        self.assertTemplateUsed(lobby_again, 'core/interview_lobby.html')
        self.assertContains(lobby_again, 'Call ended — duration')

    # --- Compare applicants ---

    def test_guardian_compare_applicants_and_actions(self):
        app1 = Application.objects.create(tutor=self.tutor, job_post=self.job, status='PENDING')
        other_guardian = User.objects.create_user(
            username='ux_other_g', password='password123', email='uxog@example.com')
        other_guardian.profile.role = 'GUARDIAN'
        other_guardian.profile.save()
        other_job = TuitionJobPost.objects.create(
            guardian=other_guardian.profile, subject='Physics', student_class='Class 9',
            salary_offer=3000, days_per_week=2, location='Mirpur', status='OPEN')

        self.client.login(username='ux_guardian', password='password123')
        resp = self.client.get(reverse('guardian_compare', args=[self.job.id]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Compare applicants side by side')
        self.assertContains(resp, 'ux_tutor')
        self.assertContains(resp, 'Expected salary')
        self.assertContains(resp, 'Accept & Chat')
        self.assertContains(resp, 'View full profile')
        self.assertContains(resp, 'B.Sc. in CSE')

        # Cross-guardian access denied (404 because scoped to guardian).
        self.assertEqual(self.client.get(reverse('guardian_compare', args=[other_job.id])).status_code, 404)

        # Passing from compare redirects back to compare.
        pass_resp = self.client.post(
            reverse('reject_tutor', args=[app1.id]), {'next': 'guardian_compare'})
        self.assertRedirects(pass_resp, reverse('guardian_compare', args=[self.job.id]))
        app1.refresh_from_db()
        self.assertEqual(app1.status, 'REJECTED')

        # Passing from compare leaves the card marked Rejected; a job with no
        # applicants shows the empty state with a next-step CTA.
        after_pass = self.client.get(reverse('guardian_compare', args=[self.job.id]))
        self.assertContains(after_pass, 'Rejected')
        blank_job = TuitionJobPost.objects.create(
            guardian=self.guardian_profile, subject='Chemistry', student_class='Class 9',
            salary_offer=3000, days_per_week=2, location='Mirpur', status='OPEN')
        empty = self.client.get(reverse('guardian_compare', args=[blank_job.id]))
        self.assertContains(empty, 'No applicants to compare yet')

    # --- Trust signals on guardian dashboard ---

    def test_guardian_dashboard_trust_signals_and_compare_link(self):
        app = Application.objects.create(tutor=self.tutor, job_post=self.job, status='PENDING')
        job2 = TuitionJobPost.objects.create(
            guardian=self.guardian_profile, subject='Physics', student_class='Class 9',
            salary_offer=3000, days_per_week=2, location='Mirpur', status='OPEN')
        Review.objects.create(
            application=Application.objects.create(tutor=self.tutor, job_post=job2, status='HIRED'),
            reviewer=self.guardian_user, tutor=self.tutor, rating=5, comment='Great',
        )
        self.client.login(username='ux_guardian', password='password123')
        resp = self.client.get(reverse('guardian_dashboard'))
        self.assertContains(resp, reverse('guardian_compare', args=[self.job.id]))
        self.assertContains(resp, 'Compare applicants')
        self.assertContains(resp, '5.0')
        self.assertContains(resp, 'ux_tutor')
        self.assertTrue(any(app.tutor_review_count >= 1 for app in resp.context['jobs'][0].applications.all()))

    # --- Landing page, dark mode, mobile nav, admin mobile tables ---

    def test_landing_has_how_it_works_safety_faq_and_theme(self):
        self.client.cookies['django_language'] = 'bn'
        resp = self.client.get(reverse('home'))
        html = resp.content.decode()
        self.assertEqual(html.count('<html'), 1)
        self.assertIn('id="how-it-works"', html)
        self.assertIn('id="safety"', html)
        self.assertIn('id="faq"', html)
        self.assertIn('core/css/dark.css', html)
        self.assertIn('core/js/theme.js', html)
        self.assertIn('data-theme-toggle', html)
        self.assertIn('href="#main"', html)
        self.assertIn('মূল কন্টেন্টে যান', html)
        self.assertEqual(html.count('<main'), 1)
        self.assertNotIn('{%%', html)

    def test_dark_mode_auth_pages_and_mobile_nav_assets(self):
        for url in ('/', reverse('account_login'), reverse('account_signup'), reverse('admin_login')):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, url)
            self.assertContains(resp, 'core/css/dark.css')
            self.assertContains(resp, 'core/js/theme.js')
            self.assertContains(resp, 'data-theme-toggle')
        self.client.login(username='ux_tutor', password='password123')
        dash = self.client.get(reverse('dashboard_dispatch'))
        self.assertContains(dash, 'core/js/ui.js')
        self.assertContains(dash, 'core/js/toast.js')
        self.assertContains(dash, 'Mobile bottom navigation')
        self.assertContains(dash, 'id="toast-container"')
        self.assertContains(dash, 'core/css/dark.css')
        # Admin shell also gets UI assets + mobile table styling.
        admin_user = User.objects.create_user(
            username='ux_admin', password='password123', email='uxa@example.com')
        admin_user.is_staff = True
        admin_user.save()
        from core.models import AdminProfile
        AdminProfile.objects.create(user=admin_user, email='uxa@example.com', role='ADMIN', is_active=True)
        self.client.force_login(admin_user)
        panel_resp = self.client.get(reverse('admin_panel_users'))
        self.assertEqual(panel_resp.status_code, 200)
        self.assertContains(panel_resp, 'admin-table')
        self.assertContains(panel_resp, 'data-label=')
        self.assertContains(panel_resp, 'core/js/ui.js')
        self.assertContains(panel_resp, 'core/css/dark.css')
