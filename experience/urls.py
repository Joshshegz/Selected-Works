from django.urls import path

from . import views

app_name = "experience"

urlpatterns = [
    path("experience/", views.entry_list, name="entry_list"),
    path("experience/skills-and-languages/", views.profile_items, name="profile_items"),
    path("entries/add/", views.entry_form, name="entry_add"),
    path("experience/remove/<str:kind>/<int:item_id>/", views.remove_item, name="remove_item"),
    path("experience/credentials/<str:kind>/add/", views.credential_form, name="credential_add"),
    path("experience/credentials/<str:kind>/<int:credential_id>/edit/", views.credential_form, name="credential_edit"),
    path("entries/<int:entry_id>/", views.entry_detail, name="entry_detail"),
    path("entries/<int:entry_id>/edit/", views.entry_form, name="entry_edit"),
    path(
        "entries/<int:entry_id>/achievements/add/",
        views.achievement_form,
        name="achievement_add",
    ),
    path(
        "entries/<int:entry_id>/achievements/<int:achievement_id>/edit/",
        views.achievement_form,
        name="achievement_edit",
    ),
]
