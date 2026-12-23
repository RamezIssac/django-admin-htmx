from django.urls import path

from tests.testapp.admin import live_site, site

urlpatterns = [path("admin/", site.urls), path("live/", live_site.urls)]
