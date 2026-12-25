from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from core.forms import StyledAuthenticationForm
from core.throttling import rate_limited_login

urlpatterns = [
    path("admin/login/", rate_limited_login(admin.site.login)),
    path("admin/", admin.site.urls),
    path(
        "accounts/login/",
        rate_limited_login(
            auth_views.LoginView.as_view(authentication_form=StyledAuthenticationForm)
        ),
        name="login",
    ),
    path("accounts/", include("django.contrib.auth.urls")),
    path("api/v1/", include("core.api.urls")),
    path("", include("django_prometheus.urls")),
    path("", include("core.urls")),
]
