from django.apps import AppConfig


class CrmConfig(AppConfig):
    name = "crm"
    verbose_name = "CRM"

    def ready(self):
        from django.contrib.auth.signals import user_logged_in

        from . import services

        # createsuperuser orqali yaratilgan foydalanuvchida ham bosqichlar va profil bo'lsin.
        user_logged_in.connect(
            lambda sender, user, **kwargs: services.ensure_workspace(user),
            dispatch_uid="crm.ensure_workspace",
            weak=False,
        )
