"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.urls import include, path, reverse_lazy
from django.views.generic import TemplateView

from experience.sample import HOME_SAMPLE

from .views import SignoutView, SignupView, account_settings

urlpatterns = [
    path("", TemplateView.as_view(template_name="experience/home.html", extra_context=HOME_SAMPLE), name="home"),
    path("", include("experience.urls")),
    path("resume/", include("resume.urls")),
    path("cv-imports/", include("CVImport.urls")),
    path("accounts/login/", LoginView.as_view(), name="login"),
    path("accounts/signup/", SignupView.as_view(), name="signup"),
    path("accounts/logout/", SignoutView.as_view(), name="logout"),
    path("accounts/settings/", account_settings, name="account_settings"),
    path("accounts/password/", PasswordChangeView.as_view(
        template_name="registration/change_password.html", success_url=reverse_lazy("account_settings"),
    ), name="change_password"),
    path("admin/", admin.site.urls),
]
