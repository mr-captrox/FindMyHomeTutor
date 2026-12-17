from django.urls import path
from . import admin_views, views

urlpatterns = [
    path('healthz', views.healthz_view, name='healthz'),
    path('health', views.healthz_view, name='health'),
    path('favicon.ico', views.favicon_view, name='favicon'),
    path('robots.txt', views.robots_txt_view, name='robots_txt'),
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
    path('jobs/<int:job_id>/compare/', views.guardian_compare_view, name='guardian_compare'),
    path('saved-searches/save/', views.save_saved_search_view, name='save_saved_search'),
    path('saved-searches/<int:search_id>/delete/', views.delete_saved_search_view, name='delete_saved_search'),
    path('jobs/<int:job_id>/apply/', views.apply_to_job, name='apply_to_job'),
    path('profile/edit/', views.profile_edit_view, name='profile_edit'),
    path('tutors/<int:tutor_id>/', views.tutor_detail_view, name='tutor_detail'),

    # Tutor Application & Conversations management
    path('tutor/applications/', views.tutor_applications_view, name='tutor_applications'),
    path('conversations/', views.conversations_view, name='conversations'),

    # Admin panel (custom dashboard; Django /admin/ remains the super-admin backup)
    path('admin-login/', admin_views.admin_login_view, name='admin_login'),
    path('admin-logout/', admin_views.admin_logout_view, name='admin_logout'),
    path('admin-invite/<str:token>/', admin_views.admin_invite_accept_view, name='admin_invite_accept'),
    path('admin-panel/', admin_views.panel_home_view, name='admin_panel_home'),
    path('admin-panel/password/', admin_views.admin_password_change_view, name='admin_panel_password_change'),
    path('admin-panel/admins/', admin_views.manage_admins_view, name='admin_panel_admins'),
    path('admin-panel/activity/', admin_views.activity_log_view, name='admin_panel_activity'),
    path('admin-panel/tickets/', admin_views.tickets_queue_view, name='admin_panel_tickets'),
    path('admin-panel/tickets/<int:ticket_id>/', admin_views.ticket_detail_admin_view, name='admin_panel_ticket_detail'),
    path('admin-panel/banned/', admin_views.banned_users_view, name='admin_panel_banned'),
    path('admin-panel/users/', admin_views.users_search_view, name='admin_panel_users'),
    path('admin-panel/users/tutor/<int:tutor_id>/edit/', admin_views.edit_tutor_profile_admin_view, name='admin_panel_edit_tutor'),
    path('admin-panel/users/guardian/<int:guardian_id>/edit/', admin_views.edit_guardian_profile_admin_view, name='admin_panel_edit_guardian'),
    path('admin-panel/posts/new/', admin_views.create_post_on_behalf_view, name='admin_panel_create_post'),

    # Report tickets (tutor/guardian side)
    path('reports/new/', admin_views.create_report_view, name='create_report'),
    path('reports/', admin_views.my_reports_view, name='my_reports'),
    path('reports/<int:ticket_id>/', admin_views.report_detail_view, name='report_detail'),
    path('tickets/<int:ticket_id>/images/<int:image_id>/', admin_views.ticket_image_view, name='ticket_image'),

    # Notifications
    path('notifications/', views.notifications_partial_view, name='notifications_partial'),
    path('notifications/mark-read/', views.notifications_mark_read_view, name='notifications_mark_read'),

    # Step-by-Step Matchmaking State Machine & Messaging paths
    path('applications/<int:app_id>/shortlist/', views.shortlist_tutor, name='shortlist_tutor'),
    path('applications/<int:app_id>/chat/', views.structured_chat_view, name='structured_chat'),
    path('applications/<int:app_id>/messages/', views.application_messages_view, name='application_messages'),
    path('applications/<int:app_id>/status-panel/', views.application_status_panel_view, name='application_status_panel'),
    path('applications/<int:app_id>/join-video/', views.join_video_room_view, name='join_video_room'),
    path('applications/<int:app_id>/leave-video/', views.leave_video_room_view, name='leave_video_room'),
    path('applications/<int:app_id>/video-heartbeat/', views.video_heartbeat_view, name='video_heartbeat'),
    path('applications/<int:app_id>/video-panel/', views.video_room_panel_view, name='video_room_panel'),
    path('applications/<int:app_id>/interview/', views.interview_room_view, name='interview_room'),
    path('applications/<int:app_id>/hire/', views.finalize_hire_view, name='finalize_hire'),
    path('applications/<int:app_id>/reject/', views.reject_tutor_view, name='reject_tutor'),
    path('applications/<int:app_id>/withdraw/', views.withdraw_application_view, name='withdraw_application'),
    path('applications/<int:app_id>/review/', views.submit_review_view, name='submit_review'),
]
