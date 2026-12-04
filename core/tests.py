from unittest.mock import patch, MagicMock
from django.test import TestCase, Client, override_settings
from django.contrib.auth.models import User
from django.urls import reverse
from core.models import Profile, TutorProfile, TuitionJobPost, Application
from core.services.daily import create_or_get_daily_room

class MatchmakingStateMachineTests(TestCase):
    def setUp(self):
        self.client = Client()
        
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

        # 3. Guardian proposes 3 interview times
        propose_url = reverse('propose_scheduling', args=[app.id])
        response = self.client.post(propose_url, {
            'proposed_time_1': 'Monday 4PM',
            'proposed_time_2': 'Tuesday 5PM',
            'proposed_time_3': 'Wednesday 6PM',
            'guardian_phone_provided': '+8801999999999'
        })
        self.assertRedirects(response, reverse('structured_chat', args=[app.id]))
        
        app.refresh_from_db()
        self.assertEqual(app.proposed_time_1, 'Monday 4PM')
        self.assertEqual(app.proposed_time_2, 'Tuesday 5PM')
        self.assertEqual(app.proposed_time_3, 'Wednesday 6PM')
        self.assertEqual(app.guardian_phone_provided, '+8801999999999')

        # 4. Tutor selects and confirms a slot
        self.client.login(username='tutor', password='password123')
        accept_url = reverse('accept_scheduling', args=[app.id])
        response = self.client.post(accept_url, {
            'selected_slot': 'Tuesday 5PM'
        })
        self.assertRedirects(response, reverse('structured_chat', args=[app.id]))
        
        app.refresh_from_db()
        self.assertEqual(app.status, 'INTERVIEWING')
        self.assertEqual(app.selected_time, 'Tuesday 5PM')
        self.assertIsNotNone(app.interview_room_name)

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

        resp_q = self.client.get(reverse('job_board'), {'q': 'Chemistry'})
        self.assertEqual(len(resp_q.context['jobs']), 1)
        self.assertEqual(resp_q.context['jobs'][0].subject, 'Chemistry')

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
