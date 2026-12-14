from django.core.management.base import BaseCommand

from apps.cafes.services import abandon_expired_cafe_carts


class Command(BaseCommand):
    help = "سبدهای مهمان کافه که بیش از مهلت مجاز غیرفعال مانده‌اند را رهاشده می‌کند."

    def handle(self, *args, **options):
        count = abandon_expired_cafe_carts()
        self.stdout.write(f"{count} سبد منقضی‌شده به وضعیت رهاشده تغییر یافت.")
