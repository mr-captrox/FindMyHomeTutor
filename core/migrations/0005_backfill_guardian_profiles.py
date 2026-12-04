# Generated manually to backfill GuardianProfile rows for pre-existing GUARDIAN profiles.

from django.db import migrations


def backfill_guardian_profiles(apps, schema_editor):
    Profile = apps.get_model('core', 'Profile')
    GuardianProfile = apps.get_model('core', 'GuardianProfile')
    for profile in Profile.objects.filter(role='GUARDIAN'):
        GuardianProfile.objects.get_or_create(profile=profile)


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0004_guardianprofile_message_notification_review_and_more'),
    ]

    operations = [
        migrations.RunPython(backfill_guardian_profiles, migrations.RunPython.noop),
    ]
