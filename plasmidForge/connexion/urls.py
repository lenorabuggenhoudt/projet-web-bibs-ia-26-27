from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="connexion-home"),
    path("login", views.login, name="connexion-login"),
    path("create_account", views.create_account, name="connexion-createaccount"),
    path('logout/', views.logout, name='connexion-logout'),
    path('profil/', views.profil, name='connexion-profil'),
    path('admin_interface/', views.display_users, name='connexion-admin-interface'),
    path('admin_interface/change-role/', views.change_role, name='connexion-change-role'),
]