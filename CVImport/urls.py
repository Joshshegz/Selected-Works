from django.urls import path

from . import views

app_name = "cv_import"

urlpatterns = [
    path("", views.import_list, name="list"),
    path("upload/", views.upload, name="upload"),
    path("<int:import_id>/", views.review, name="review"),
    path("<int:import_id>/blocks/<int:block_id>/", views.review_block, name="block"),
    path("<int:import_id>/blocks/<int:block_id>/edit/", views.edit_saved_block, name="block_edit"),
]
