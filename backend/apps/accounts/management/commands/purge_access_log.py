import calendar

from django.core.management.base import BaseCommand
from django.db import models, transaction
from django.utils import timezone

from accounts.models import DataAccessLog, ActorType, Action, Purpose
from common.models import PlatformConfig


def _months_ago(now, months):
    total = now.year * 12 + (now.month - 1) - months
    year, month0 = divmod(total, 12)
    month = month0 + 1
    day = min(now.day, calendar.monthrange(year, month)[1])
    return now.replace(year=year, month=month, day=day)


class Command(BaseCommand):
    help = "Видаляє записи data_access_log старші за PlatformConfig.data_access_log_retention_months."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--batch", type=int, default=5000)

    def handle(self, *args, dry_run, batch, **opts):
        cfg = PlatformConfig.get_solo()
        cutoff = _months_ago(timezone.now(), cfg.data_access_log_retention_months)
        old = DataAccessLog.objects.filter(accessed_at__lt=cutoff)

        if dry_run:
            self.stdout.write(f"Would delete {old.count()} rows older than {cutoff:%Y-%m-%d}")
            return

        deleted = 0
        while True:
            ids = list(old.values_list("pk", flat=True)[:batch])
            if not ids:
                break
            with transaction.atomic():
                # осознанный обход AppendOnlyQuerySet.delete(): только здесь
                models.QuerySet.delete(DataAccessLog.objects.filter(pk__in=ids))
            deleted += len(ids)

        if deleted:
            # удаление не должно быть невидимым: одна итоговая запись, subject_count = сколько удалено
            DataAccessLog.objects.create(
                actor_user=None, actor_type=ActorType.SYSTEM,
                action=Action.DELETE, target_table="data_access_log", target_id=None,
                subject_count=deleted, purpose=Purpose.RETENTION,
            )
        self.stdout.write(f"Deleted {deleted} rows older than {cutoff:%Y-%m-%d}")