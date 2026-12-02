from django.db import migrations, models
from django.utils import timezone


def mark_existing_users_onboarded(apps, schema_editor):
    """Existing accounts already know the system -- only new sign-ups get the tour."""
    User = apps.get_model("accounts", "User")
    User.objects.filter(onboarding_completed_at__isnull=True).update(
        onboarding_completed_at=timezone.now()
    )


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0010_user_phone_number_privacy_consent'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='onboarding_completed_at',
            field=models.DateTimeField(blank=True, null=True, help_text="When the farmer finished (or skipped) the first-login guided tour (templates/includes/onboarding_tour.html, static/js/itik-tour.js). Null means the tour still has to be shown. Accounts that existed before the tour was added are back-filled by migration 0011 so only brand-new accounts see it."),
        ),
        migrations.RunPython(mark_existing_users_onboarded, migrations.RunPython.noop),
    ]
