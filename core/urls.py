from django.urls import path
from . import views

urlpatterns = [
    path('', views.landing_view, name='home'),
    path('dashboard/', views.dashboard_home_view, name='dashboard_dispatch'),
    path('signup/guardian/', views.signup_role_view, {'role': 'GUARDIAN'}, name='signup_guardian'),
    path('signup/tutor/', views.signup_role_view, {'role': 'TUTOR'}, name='signup_tutor'),
    path('select-role/', views.select_role_view, name='select_role'),
    path('jobs/', views.job_board_view, name='job_board'),
    path('guardian/dashboard/', views.guardian_dashboard_view, name='guardian_dashboard'),
    path('jobs/<int:job_id>/apply/', views.apply_to_job, name='apply_to_job'),
    path('profile/edit/', views.profile_edit_view, name='profile_edit'),
    path('jobs/create/', views.create_job_view, name='create_job'),
    
    # Tutor Application management
    path('tutor/applications/', views.tutor_applications_view, name='tutor_applications'),
    
    # Step-by-Step State Machine paths
    path('applications/<int:app_id>/shortlist/', views.shortlist_tutor, name='shortlist_tutor'),
    path('applications/<int:app_id>/chat/', views.structured_chat_view, name='structured_chat'),
    path('applications/<int:app_id>/propose/', views.propose_scheduling_view, name='propose_scheduling'),
    path('applications/<int:app_id>/accept/', views.accept_scheduling_view, name='accept_scheduling'),
    path('applications/<int:app_id>/interview/', views.interview_room_view, name='interview_room'),
    path('applications/<int:app_id>/hire/', views.finalize_hire_view, name='finalize_hire'),
    path('applications/<int:app_id>/reject/', views.reject_tutor_view, name='reject_tutor'),
]

