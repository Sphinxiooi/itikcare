"""Create the demo accounts that the manual test cases need (accounts A and C).

Run as:
    python manage.py seed_test_accounts --email-a ADDR --email-c ADDR
                                        [--password PASSWORD] [--reset]

The data follows the Test Case Preparation Guide:

* Account A ("DemoA", established farm): Flock #1 started 75 days ago, 12 daily
  logs in the last 14 days (2 dates skipped on purpose), 3 older logs from an earlier
  month, today left empty, no profile picture.
* Account C ("DemoB", gap / free-range / deletion): flock started 35 days ago,
  8 daily logs from 16 to 9 days ago, nothing in the last 8 days.

Account B and the Google account are deliberately NOT created: creating them is itself
part of the test (cases 2 and 7).

All dates are counted back from today, so run this on the day testing starts. To start
over, run it again with --reset, which deletes only these two demo accounts and their
records.

Run it where the app's model files live (on Railway: inside the web service, via
`railway ssh`), because each account gets a starter forecasting model, exactly like
signup. The model is trained BEFORE any log is saved, so the seeded records stay
unlocked and can still be edited and deleted.
"""

import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.forms import expand_barangay_address
from accounts.libmanan_barangays import BARANGAYS
from accounts.models import User
from farm.models import DailyLog, DailyLogReminder, Flock
from farm.services import operational_today
from farm.weather import geocode_address
from forecasting.models import Forecast

# Signup only generates lowercase usernames, so these capitalised ones never clash with a
# real farmer's account
USERNAME_A = "DemoA"
USERNAME_C = "DemoB"  # plays "Account C" in the guide

# Steady values taken from the preparation guide
FLOCK_SIZE = 100
FLOCK_AGE_WEEKS = 30
FEED_INTAKE_KG = 13
TEMPERATURE_C = 26
HUMIDITY_PCT = 60
# Repeated in order, so every egg count stays between 68 and 72
EGG_PATTERN = [70, 71, 69, 72, 68, 70]

# "Days before today" for each seeded log
A_FLOCK_STARTED_DAYS_AGO = 75
A_SKIPPED_DAYS_AGO = (5, 10)  # past dates with no record (cases 20 and 25)
A_RECENT_DAYS_AGO = [d for d in range(14, 0, -1) if d not in A_SKIPPED_DAYS_AGO]
A_OLDER_DAYS_AGO = [47, 46, 45]  # always an earlier month than the recent logs (case 27)

C_FLOCK_STARTED_DAYS_AGO = 35
C_DAYS_AGO = list(range(16, 8, -1))  # 8 logs, the newest 9 days old (case 43)


class Command(BaseCommand):
    help = "Create demo accounts A and C with the data the manual test cases need."

    def add_arguments(self, parser):
        parser.add_argument("--email-a", required=True, help="Email address for Account A.")
        parser.add_argument("--email-c", required=True, help="Email address for Account C.")
        parser.add_argument(
            "--password",
            help="Password for both accounts. A random one is generated and printed if omitted.",
        )
        parser.add_argument(
            "--reset", action="store_true",
            help="Delete the two demo accounts and their records first, then create them again.",
        )

    def handle(self, *args, **options):
        email_a = options["email_a"].strip().lower()
        email_c = options["email_c"].strip().lower()
        if email_a == email_c:
            raise CommandError("Account A and Account C need different email addresses.")

        if not User.objects.filter(is_foundation_farmer=True).exists():
            raise CommandError(
                "No foundation farmer exists in this database, so a starter model can't be trained."
            )

        password = options["password"] or f"Itik-{secrets.token_urlsafe(9)}"
        try:
            validate_password(password)
        except ValidationError as error:
            raise CommandError("Password rejected: " + " ".join(error.messages))

        today = operational_today()

        # All or nothing: a failure part-way leaves the database as it was
        with transaction.atomic():
            if options["reset"]:
                self._delete_demo_accounts()
            self._check_free(email_a, email_c)

            account_a = self._create_account(USERNAME_A, "Account A", email_a, password)
            self._create_flock_with_logs(
                account_a, today, A_FLOCK_STARTED_DAYS_AGO, A_OLDER_DAYS_AGO + A_RECENT_DAYS_AGO
            )
            account_c = self._create_account(USERNAME_C, "Account C", email_c, password)
            self._create_flock_with_logs(account_c, today, C_FLOCK_STARTED_DAYS_AGO, C_DAYS_AGO)

        self.stdout.write(self.style.SUCCESS("\nDemo accounts created."))
        for label, user in (("A", account_a), ("C", account_c)):
            logs = DailyLog.objects.filter(flock__owner=user).order_by("date")
            self.stdout.write(
                f"  Account {label}: log in with {user.email} (farmer id {user.pk}), "
                f"{logs.count()} logs from {logs.first().date} to {logs.last().date}"
            )
        skipped = ", ".join(str(today - timedelta(days=d)) for d in sorted(A_SKIPPED_DAYS_AGO, reverse=True))
        self.stdout.write(f"  Account A dates left empty on purpose: {skipped} and today ({today})")
        self.stdout.write(f"  Password for both: {password}")

    def _check_free(self, email_a, email_c):
        """Fail with a clear message instead of a database error if anything is taken."""
        if User.objects.filter(username__in=[USERNAME_A, USERNAME_C]).exists():
            raise CommandError("The demo accounts already exist. Use --reset to recreate them.")
        for email in (email_a, email_c):
            if User.objects.filter(email__iexact=email).exists():
                raise CommandError(f"{email} is already used by another account.")

    def _delete_demo_accounts(self):
        """Remove the two demo accounts and everything that belongs to them."""
        users = User.objects.filter(username__in=[USERNAME_A, USERNAME_C])
        for user in users:
            # Safety net: never delete a privileged or foundation account, whatever its name
            if user.is_foundation_farmer or user.is_staff or user.is_superuser:
                raise CommandError(f"Refusing to delete {user.username}: it is not a plain demo account.")
            # Order matters, because these relations are protected against cascading
            Forecast.objects.filter(flock__owner=user).delete()  # recommendations cascade
            DailyLogReminder.objects.filter(owner=user).delete()
            DailyLog.objects.filter(flock__owner=user).delete()  # edit history cascades
            Flock.objects.filter(owner=user).delete()
            if user.avatar:
                user.avatar.delete(save=False)
            self.stdout.write(f"Removed old {user.username}.")
            user.delete()

    def _create_account(self, username, last_name, email, password):
        """A farmer account like signup makes, including its starter forecasting model."""
        user = User(
            username=username,
            first_name="Demo",
            last_name=last_name,
            email=email,
            address=expand_barangay_address(BARANGAYS[0]),
            privacy_consented_at=timezone.now(),
        )
        coordinates = geocode_address(user.address)
        if coordinates is not None:
            user.latitude, user.longitude = coordinates
        user.set_password(password)
        user.save()
        # The user has no logs yet, so training here locks nothing
        call_command(
            "train_forecast_model",
            owner_id=user.id,
            strict=True,
            output_dir=str(settings.MODEL_DIR),
            stdout=self.stdout,
        )
        return user

    def _create_flock_with_logs(self, user, today, started_days_ago, days_ago_list):
        """One caged flock with a daily log on each of the given past days."""
        flock = Flock.objects.create(
            owner=user, generation_number=1, started_on=today - timedelta(days=started_days_ago)
        )
        # Oldest first. A logging gap while caged stays in the same caging period.
        for index, days_ago in enumerate(sorted(days_ago_list, reverse=True)):
            log = DailyLog(
                flock=flock,
                date=today - timedelta(days=days_ago),
                flock_size=FLOCK_SIZE,
                flock_age_weeks=FLOCK_AGE_WEEKS,
                egg_count=EGG_PATTERN[index % len(EGG_PATTERN)],
                feed_intake_kg=FEED_INTAKE_KG,
                temperature_c=TEMPERATURE_C,
                humidity_pct=HUMIDITY_PCT,
                caging_period=1,
                recorded_by=user,
            )
            log.full_clean()
            log.save()
