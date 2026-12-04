"""Management command to seed AI-supported trade categories, subcategories, and Egyptian cities."""
from django.core.management.base import BaseCommand

from apps.categories.seed import seed_categories
from apps.locations.seed import seed_cities


class Command(BaseCommand):
    help = "Seed initial trade categories, subcategories, and supported Egyptian cities."

    def handle(self, *args, **options):
        seed_categories()
        seed_cities()
        self.stdout.write(self.style.SUCCESS("Seeded categories, subcategories, and supported cities."))
