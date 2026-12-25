from django.urls import path

from . import views


urlpatterns = [
    path("", views.registry, name="notification_registry"),
    path("api/unread/", views.unread, name="notification_unread"),
    path("<int:pk>/read/", views.mark_read, name="notification_mark_read"),
    path("mark-all-read/", views.mark_all_read, name="notification_mark_all_read"),
]
