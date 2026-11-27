from django.urls import path
from . import views

urlpatterns = [
    path('', views.welcome_view, name='welcome'),
    path('login/', views.login_view, name='login'),
    path('login/demo/', views.demo_login_view, name='demo_login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('onboarding/role/', views.choose_role_view, name='choose_role'),
    path('profile/', views.profile_view, name='profile'),
    path('profile/edit/', views.profile_edit_view, name='profile_edit'),
    path('home/', views.home_redirect_view, name='home'),

    # Dualidad principal
    path('grupos/', views.discover_groups_view, name='discover_groups'),
    path('tutores/', views.discover_tutors_view, name='discover_tutors'),
    path('grupos/crear/', views.create_group_view, name='create_group'),

    # Acciones de Swipe y Match inmediato
    path('swipe/pass/', views.swipe_pass_view, name='swipe_pass'),
    path('swipe/reset/<str:section>/', views.reset_passes_view, name='reset_passes'),
    path('match/<str:kind>/<int:target_id>/<int:course_id>/', views.match_confirm_view, name='match_confirm'),

    # Calendario de Sesiones y Reseñas
    path('sesiones/', views.sessions_view, name='sessions'),
    path('sesiones/<int:session_id>/cancelar/', views.cancel_session_view, name='cancel_session'),
    path('sesiones/<int:session_id>/calificar/', views.rate_session_view, name='rate_session'),
]