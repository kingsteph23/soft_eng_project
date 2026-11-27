"""UC5 Run Weekly Plan Update. Run hourly by the scheduler container (see scheduler/crontab).

Run it by hand:
    docker compose exec backend python manage.py run_weekly_update
"""

from django.core.management.base import BaseCommand

from apps.scheduling.services import run_weekly_update


class Command(BaseCommand):
    help = "Roll over each user's week during their local Monday 00:00-04:00 window (UC5)."

    def handle(self, *args, **options):
        summary = run_weekly_update()
        message = (
            f"Weekly update: {summary.due} due, {summary.processed} processed, "
            f"{summary.skipped} already done, {len(summary.failed)} failed"
        )
        if summary.failed:
            self.stderr.write(self.style.ERROR(f"{message} (user ids: {summary.failed})"))
        else:
            self.stdout.write(self.style.SUCCESS(message))
