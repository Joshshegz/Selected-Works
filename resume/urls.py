from django.urls import path

from . import views

app_name = "resume"

urlpatterns = [
    path("", views.posting_list, name="posting_list"),
    path("jobs/add/", views.posting_add, name="posting_add"),
    path("jobs/<int:posting_id>/", views.posting_detail, name="posting_detail"),
    path("jobs/<int:posting_id>/generate/", views.generate_existing, name="generate"),
    path("drafts/<int:draft_id>/", views.draft_detail, name="draft"),
    path("versions/", views.saved_versions, name="versions"),
    path("versions/<int:draft_id>/export/", views.export_preview, name="export_preview"),
    path("versions/<int:draft_id>/duplicate/", views.duplicate_version, name="duplicate"),
    path("versions/<int:draft_id>/export/<str:file_type>/", views.download, name="download"),
]
