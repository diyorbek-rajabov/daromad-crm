from django.contrib import admin

from . import models


@admin.register(models.Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "quarter_target"]


class OwnedAdmin(admin.ModelAdmin):
    list_filter = ["owner"]
    list_select_related = True


@admin.register(models.TeamMember)
class TeamMemberAdmin(OwnedAdmin):
    list_display = ["name", "role", "owner"]
    search_fields = ["name"]


@admin.register(models.Company)
class CompanyAdmin(OwnedAdmin):
    list_display = ["name", "industry", "city", "owner"]
    search_fields = ["name"]


@admin.register(models.Contact)
class ContactAdmin(OwnedAdmin):
    list_display = ["full_name", "email", "company", "status", "temperature", "owner"]
    list_filter = ["status", "temperature", "owner"]
    search_fields = ["first_name", "last_name", "email"]


@admin.register(models.Stage)
class StageAdmin(OwnedAdmin):
    list_display = ["name", "order", "probability", "kind", "owner"]


@admin.register(models.Deal)
class DealAdmin(OwnedAdmin):
    list_display = ["title", "amount", "stage", "assignee", "expected_close", "owner"]
    search_fields = ["title"]


@admin.register(models.Task)
class TaskAdmin(OwnedAdmin):
    list_display = ["title", "kind", "due_at", "is_done", "owner"]
    list_filter = ["kind", "is_done", "owner"]


@admin.register(models.Call)
class CallAdmin(OwnedAdmin):
    list_display = ["contact", "direction", "status", "starts_at", "duration_seconds", "owner"]
    list_filter = ["status", "direction", "owner"]


class MessageInline(admin.TabularInline):
    model = models.Message
    extra = 1


@admin.register(models.Conversation)
class ConversationAdmin(OwnedAdmin):
    list_display = ["contact", "owner"]
    inlines = [MessageInline]


@admin.register(models.Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ["conversation", "direction", "body", "is_read", "created_at"]
    list_filter = ["direction", "is_read"]


@admin.register(models.Folder)
class FolderAdmin(OwnedAdmin):
    list_display = ["name", "owner"]


@admin.register(models.File)
class FileAdmin(OwnedAdmin):
    list_display = ["name", "category", "size", "folder", "owner"]
    readonly_fields = ["size", "category"]
