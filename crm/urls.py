from django.urls import path

from .views import auth, calls, contacts, deals, files, messaging, overview, shell

urlpatterns = [
    path("signup/", auth.signup, name="signup"),
    path("login/", auth.login_view, name="login"),
    path("logout/", auth.logout_view, name="logout"),
    path("settings/", auth.settings_view, name="settings"),
    path("settings/password/", auth.password_change, name="password_change"),
    path("settings/team/new/", auth.team_edit, name="team_new"),
    path("settings/team/<int:pk>/", auth.team_edit, name="team_edit"),
    path("settings/team/<int:pk>/delete/", auth.team_delete, name="team_delete"),

    path("search/", shell.search, name="search"),
    path("notifications/", shell.notifications, name="notifications"),
    path("badges/", shell.badges, name="badges"),

    path("", overview.overview, name="overview"),
    path("agenda/", overview.agenda, name="agenda"),
    path("tasks/new/", overview.task_edit, name="task_new"),
    path("tasks/<int:pk>/", overview.task_edit, name="task_edit"),
    path("tasks/<int:pk>/toggle/", overview.task_toggle, name="task_toggle"),
    path("tasks/<int:pk>/delete/", overview.task_delete, name="task_delete"),

    path("deals/", deals.deal_list, name="deals"),
    path("deals/new/", deals.deal_edit, name="deal_new"),
    path("deals/<int:pk>/", deals.deal_edit, name="deal_edit"),
    path("deals/<int:pk>/move/", deals.deal_move, name="deal_move"),
    path("deals/<int:pk>/delete/", deals.deal_delete, name="deal_delete"),

    path("contacts/", contacts.contact_list, name="contacts"),
    path("contacts/new/", contacts.contact_edit, name="contact_new"),
    path("contacts/<int:pk>/", contacts.contact_edit, name="contact_edit"),
    path("contacts/<int:pk>/delete/", contacts.contact_delete, name="contact_delete"),
    path("contacts/<int:pk>/message/", messaging.contact_message, name="contact_message"),

    path("files/", files.file_list, name="files"),
    path("files/upload/", files.file_upload, name="file_upload"),
    path("files/<int:pk>/download/", files.file_download, name="file_download"),
    path("files/<int:pk>/delete/", files.file_delete, name="file_delete"),
    path("files/folders/new/", files.folder_edit, name="folder_new"),
    path("files/folders/<int:pk>/", files.folder_edit, name="folder_edit"),
    path("files/folders/<int:pk>/delete/", files.folder_delete, name="folder_delete"),

    path("calls/", calls.call_list, name="calls"),
    path("calls/new/", calls.call_edit, name="call_new"),
    path("calls/<int:pk>/", calls.call_edit, name="call_edit"),
    path("calls/<int:pk>/delete/", calls.call_delete, name="call_delete"),

    path("messages/", messaging.conversation_view, name="messages"),
    path("messages/new/", messaging.conversation_new, name="conversation_new"),
    path("messages/list/", messaging.conversation_items, name="conversation_items"),
    path("messages/<int:pk>/", messaging.conversation_view, name="conversation"),
    path("messages/<int:pk>/poll/", messaging.message_poll, name="message_poll"),
    path("messages/<int:pk>/send/", messaging.message_send, name="message_send"),
]
