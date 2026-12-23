from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from paper_setter.views import index

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("paper_setter.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

# Clean SPA fallback for unmatched frontend paths
urlpatterns += [
    re_path(r"^(?!api/|admin/|static/|media/).*$", index),
]
