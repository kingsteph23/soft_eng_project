"""UC5 Run Weekly Plan Update. Run hourly by the scheduler container (see scheduler/crontab).

Run it by hand:
    docker compose exec backend python manage.py run_weekly_update

Demo / testing: run it NOW for one user, as if their next week had started (prepares next
Monday's week: refined calorie estimate, and a generated plan in automatic mode):
    docker compose exec backend python manage.py run_weekly_update --user demo@mealprep.test
"""

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User
from apps.scheduling.services import process_user_week, run_weekly_update
from common.weeks import local_today, week_start_of


class Command(BaseCommand):
    help = "Roll over each user's week during their local Monday 00:00-04:00 window (UC5)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--user",
            metavar="EMAIL",
            help="Run the update now for this user only, preparing next week (for demos).",
        )

    def handle(self, *args, **options):
        if options["user"]:
            user = User.objects.filter(email=options["user"]).first()
            if user is None:
                raise CommandError(f"No user with email {options['user']}.")
            next_week = week_start_of(local_today(user.timezone)) + timedelta(days=7)
            done = process_user_week(user.pk, next_week)
            state = "processed" if done else "already processed"
            self.stdout.write(self.style.SUCCESS(f"Week of {next_week} {state} for {user.email}."))
            return

        summary = run_weekly_update()
        message = (
            f"Weekly update: {summary.due} due, {summary.processed} processed, "
            f"{summary.skipped} already done, {len(summary.failed)} failed"
        )
        if summary.failed:
            self.stderr.write(self.style.ERROR(f"{message} (user ids: {summary.failed})"))
        else:
            self.stdout.write(self.style.SUCCESS(message))
