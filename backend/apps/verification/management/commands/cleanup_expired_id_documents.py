"""Management command to purge expired encrypted national ID images past their retention policy."""
from django.core.management.base import BaseCommand

from apps.verification.services import cleanup_expired_id_documents


class Command(BaseCommand):
    help = "Delete expired encrypted national ID images past retention period."

    def handle(self, *args, **options):
        purged = cleanup_expired_id_documents()
        self.stdout.write(self.style.SUCCESS(f"Purged {purged} expired national ID document(s)."))
