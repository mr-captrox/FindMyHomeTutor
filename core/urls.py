from django.urls import path
from . import views

urlpatterns = [
    path('healthz', views.healthz_view, name='healthz'),
    path('health', views.healthz_view, name='health'),
    path('favicon.ico', views.favicon_view, name='favicon'),
    path('', views.landing_view, name='home'),
    path('dashboard/', views.dashboard_home_view, name='dashboard_dispatch'),
    path('signup/guardian/', views.signup_role_view, {'role': 'GUARDIAN'}, name='signup_guardian'),
    path('signup/tutor/', views.signup_role_view, {'role': 'TUTOR'}, name='signup_tutor'),
    path('select-role/', views.select_role_view, name='select_role'),
    path('jobs/', views.job_board_view, name='job_board'),
    path('api/locations/', views.locations_api, name='locations_api'),
    path('guardian/dashboard/', views.guardian_dashboard_view, name='guardian_dashboard'),
    path('jobs/create/', views.create_job_view, name='create_job'),
    path('jobs/<int:job_id>/edit/', views.edit_job_view, name='edit_job'),
    path('jobs/<int:job_id>/status/', views.update_job_status_view, name='update_job_status'),
    path('jobs/<int:job_id>/apply/', views.apply_to_job, name='apply_to_job'),
    path('profile/edit/', views.profile_edit_view, name='profile_edit'),
    path('tutors/<int:tutor_id>/', views.tutor_detail_view, name='tutor_detail'),

    # Tutor Application & Conversations management
    path('tutor/applications/', views.tutor_applications_view, name='tutor_applications'),
    path('conversations/', views.conversations_view, name='conversations'),

    # Notifications
    path('notifications/', views.notifications_partial_view, name='notifications_partial'),
    path('notifications/mark-read/', views.notifications_mark_read_view, name='notifications_mark_read'),

    # Step-by-Step Matchmaking State Machine & Messaging paths
    path('applications/<int:app_id>/shortlist/', views.shortlist_tutor, name='shortlist_tutor'),
    path('applications/<int:app_id>/chat/', views.structured_chat_view, name='structured_chat'),
    path('applications/<int:app_id>/messages/', views.application_messages_view, name='application_messages'),
    path('applications/<int:app_id>/status-panel/', views.application_status_panel_view, name='application_status_panel'),
    path('applications/<int:app_id>/propose/', views.propose_scheduling_view, name='propose_scheduling'),
    path('applications/<int:app_id>/accept/', views.accept_scheduling_view, name='accept_scheduling'),
    path('applications/<int:app_id>/interview/', views.interview_room_view, name='interview_room'),
    path('applications/<int:app_id>/hire/', views.finalize_hire_view, name='finalize_hire'),
    path('applications/<int:app_id>/reject/', views.reject_tutor_view, name='reject_tutor'),
    path('applications/<int:app_id>/withdraw/', views.withdraw_application_view, name='withdraw_application'),
    path('applications/<int:app_id>/review/', views.submit_review_view, name='submit_review'),
]
