from django.urls import path
from . import views
from django.contrib.auth import views as auth_views
from .forms import BootstrapAuthenticationForm

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.RegisterView.as_view(), name='register'),
    path('verify-email/<uidb64>/<token>/', views.verify_email, name='verify_email'),
    path('resend-verification/', views.resend_verification, name='resend_verification'),
    path('login/', auth_views.LoginView.as_view(template_name='login.html', form_class=BootstrapAuthenticationForm), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('assessment/', views.assessment, name='assessment'),
    path('assessments/', views.assessment_history, name='assessment_history'),
    path('assessments/<int:assessment_id>/edit/', views.assessment_edit, name='assessment_edit'),
    path('assessments/<int:assessment_id>/delete/', views.assessment_delete, name='assessment_delete'),
    path('recommendations/', views.recommendations, name='recommendations'),
    path('recommendations/batch/<uuid:batch_id>/delete/', views.delete_recommendation_batch, name='delete_recommendation_batch'),
    path('profile/', views.profile, name='profile'),
    path('roadmap/', views.learning_roadmap, name='roadmap'),
    path('roadmap/<int:roadmap_id>/delete/', views.delete_roadmap, name='delete_roadmap'),
    path('roadmap/week/<int:week_id>/toggle/', views.toggle_roadmap_week, name='toggle_roadmap_week'),
    path('career-guidance/', views.career_guidance, name='career_guidance'),
    path('resources/', views.resources_view, name='resources'),
    path('bookmarks/', views.bookmarks_view, name='bookmarks'),
    path('bookmarks/toggle/', views.toggle_bookmark, name='toggle_bookmark'),
    path('videos/watched/toggle/', views.toggle_watched_video, name='toggle_watched_video'),
    path('settings/', views.settings_view, name='settings'),
    path('settings/delete-account/', views.delete_account, name='delete_account'),
    path('privacy/', views.privacy_view, name='privacy'),
    path(
        'password-change/',
        auth_views.PasswordChangeView.as_view(template_name='password_change_form.html'),
        name='password_change',
    ),
    path(
        'password-change/done/',
        auth_views.PasswordChangeDoneView.as_view(template_name='password_change_done.html'),
        name='password_change_done',
    ),
    path('password-reset/', views.HerAscendPasswordResetView.as_view(), name='password_reset'),
    path(
        'password-reset/done/',
        auth_views.PasswordResetDoneView.as_view(template_name='password_reset_done.html'),
        name='password_reset_done',
    ),
    path(
        'reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(template_name='password_reset_confirm.html'),
        name='password_reset_confirm',
    ),
    path(
        'reset/done/',
        auth_views.PasswordResetCompleteView.as_view(template_name='password_reset_complete.html'),
        name='password_reset_complete',
    ),
]