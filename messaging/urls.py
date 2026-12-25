from django.urls import path

from . import views


urlpatterns = [
    path("", views.inbox, name="messages_inbox"),
    path("open/<int:user_id>/", views.open_conversation, name="messages_open"),
    path("<int:conversation_id>/", views.conversation_page, name="messages_conversation"),
    path("<int:conversation_id>/upload/", views.upload_attachment, name="messages_upload"),
    path("<int:conversation_id>/send/", views.send_message, name="messages_send"),
]
