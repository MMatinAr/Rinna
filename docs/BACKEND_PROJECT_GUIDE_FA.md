# سند راهنمای بک‌اند RINNA

این سند برای عامل هوش مصنوعی بعدی نوشته شده است تا بدون خواندن کل تاریخچهٔ پروژه بتواند توسعه را ادامه دهد. پیش از هر کاری، این سند و دو فایل منبع حقیقت (بخش ۱) خوانده شوند.

- تاریخ نگارش: 2026-12-13
- شاخهٔ کاری و منبع حقیقت کد بک‌اند: `backend`
- شاخهٔ منبع حقیقت رابط کاربری: `frontend` (روی شاخهٔ `backend` قدیمی است؛ کد فرانت فقط از همان شاخه خوانده شود)
- مخزن: `https://github.com/MMatinAr/Rinna.git`

---

## ۱. منابع حقیقت و ترتیب اعتبار

| موضوع | فایل |
|---|---|
| طراحی و مدل داده (ERD) | `D:\rinna\marketplace_erd_v2.dbml` (خارج از مخزن) |
| تصمیم‌های ثبت‌شده و موارد باز | `D:\rinna\marketplace_erd_v2_notes_fa.md` (خارج از مخزن) |
| معماری مرجع (لایهٔ سرویس، ماشین وضعیت) | `C:\Users\Afra\Downloads\backend_architecture_and_patterns_fa.md` |
| این سند (راهنمای عملیاتی) | `docs/BACKEND_PROJECT_GUIDE_FA.md` |
| قرارداد پیشنهادی فرانت برای کارتابل کافه | `docs/CAFE_MANAGER_API_CONTRACT_FA.md` — فقط پیشنهاد؛ بیشتر آن هنوز پیاده نشده (بخش ۹) |
| سند تحویل کافه به فرانت | `docs/cafe-onboarding-backend-handoff.md` |

قاعدهٔ کار با ERD:

- هیچ جدول، فیلد یا رابطه‌ای بدون دلیل و بدون ثبت در ERD عوض نمی‌شود.
- تصمیم قطعی و مورد باز جدا نگه داشته می‌شوند؛ موارد باز در بخش «موارد باز» فایل یادداشت‌هاست.
- ترتیب کار: ابتدا تصمیم در فایل ERD/یادداشت‌ها ثبت شود، بعد کد نوشته شود.
- هر تصمیم جدیدی که در طول توسعه گرفته می‌شود باید همان‌جا ثبت شود؛ سند حاضر خلاصه است، نه جایگزین.
- PDF موجود در `D:\rinna` نسخهٔ قدیمی است و معتبر نیست.

---

## ۲. وضعیت فعلی پروژه

فازهای پیاده‌شده و سبز:

1. پایهٔ پروژه: Django 6.1.4، DRF، احراز هویت JWT، اپ‌های `accounts`، `leads`، `marketplace` (نسخهٔ قدیمی)، تنظیمات محیطی.
2. فاز رستری (MVP): درخواست همکاری رستری و تأیید ادمین، کارتابل رستری (پروفایل، کارمند، محصول با سه وضعیت، بسته‌بندی/واریانت، روش ارسال)، بازار عمومی رستری‌ها، سبد و سفارش خریدار، نظرات، تغییر وضعیت سفارش از سمت رستری.
3. فاز کافه ۱: هویت کافه، عضویت کارکنان (نقش‌های مدیر، صندوق‌دار، کارمند و حسابدار)، میز و توکن QR، درخواست همکاری کافه و تأیید ادمین.
4. فاز کافه ۲: منوی کافه — دسته‌بندی، محصول با چهار وضعیت (`draft/published/unavailable/archived`)، افزودنی با دو وضعیت، جدول اتصال محصول-افزودنی، و منوی عمومی مشتری بدون ورود (`GET /cafe/<slug>/menu/`).
5. فاز کافه ۳: QR هر میز و چرخش توکن، منوی مهمان با اسکن QR، سبد سروری مهمان با افزودنی‌ها، ثبت و پیگیری سفارش مهمان، و مدیریت وضعیت و پرداخت نقدی سفارش از سوی مدیر کافه.
6. فاز کافه ۴: خرید کافه از رستری‌ها، انبار مواد اولیه با واحد پایهٔ ثابت و گردش تغییرناپذیر، دستور تهیهٔ محصول و افزودنی، و کسر/بازگشت خودکار موجودی با تغییر وضعیت سفارش.
7. فاز کافه ۵: ثبت هزینه و دسته‌بندی آن با ابطال بدون حذف، شیفت صندوق‌دار با بستن و تأیید نهایی مدیر، اتصال خودکار فاکتور پرداخت‌شده به شیفت باز و روش‌های پرداخت، داشبورد و گزارش‌های فروش/محصولات/پرداخت/هزینه/شیفت/انبار (گزارش سود ناخالص و حسابداری دوطرفه فعلاً کنار گذاشته شده‌اند).
8. فاز کافه ۶ (فروش و مالی): فاکتور باز دستی صندوق بدون سفارش مهمان، ردیف‌های snapshot فاکتور، تخفیف درصدی/مبلغی با محاسبه سرور، پرداخت/تسویه اتمیک، ابطال بدون حذف با بازگشت انبار، مرجوعی کامل/جزئی مدیر با سند جداگانه (فاکتور متصل به شیفت بسته رد می‌شود؛ فروش بدون شیفت هم قابل مرجوعی است)، هم‌گام‌کردن فاکتور و وضعیت پرداخت هنگام لغو سفارش مهمان، سرآیند اختیاری `Idempotency-Key` با قفل هم‌زمانی و خالص‌کردن جمع شیفت/گزارش‌ها از مرجوعی‌ها؛ درآمد محصولات با تخفیف فاکتور توزیع می‌شود، ترتیب قفل تراکنش‌های مالی سفارش←فاکتور←شیفت است و ردیف منفی مرجوعی بین‌بازه‌ای در گزارش محصولات نگه داشته می‌شود تا جمع آن با گزارش فروش برابر بماند.
9. فاز کافه ۷ (خرید و بهای تمام‌شده): تأمین‌کنندگان کافه، رسید خرید دستی با ردیف‌های snapshot و ثبت اتمیک ورود انبار، بهای میانگین موزون از کل رسیدهای فعال روی هر مادهٔ اولیه، ابطال رسید با سند معکوس `purchase_return` و بازگشت موجودی، و `Idempotency-Key` اختیاری روی ساخت/ابطال رسید.
10. فاز کافه ۸ (گروه‌های همراه‌غذا): گروه همراه‌غذا در سطح کافه با حداقل/حداکثر انتخاب (پیش‌فرض حداقل صفر)، گزینه‌های گروه از افزودنی‌های فعال همان کافه، اتصال گروه به محصول، نمایش گروه‌ها در منوی عمومی و اعتبارسنجی تعداد انتخاب در سبد مهمان، سفارش و فاکتور دستی؛ قواعد انتخاب فقط روی گزینه‌های فعالِ متصل به همان محصول اعمال می‌شود و حداقل/حداکثر به تعداد آن گزینه‌ها محدود می‌شود تا گروه غیرقابل‌انجام نسازد.
11. فاز کافه ۹ (حسابداری): `unit_cost` فروزن در snapshot مواد، مالیات داخل جمع فاکتور، `recipe_version` و پیش‌نمایش هزینهٔ رسپی، مدل `FiscalPeriod` با ساخت دستی و بستن فقط-قفل، فهرست خواندنی سرفصل‌ها، گزارش‌های سود و زیان/ترازنامه/دفتر کل هر حساب، و سند بهای تمام‌شده فروش (`invoice_cogs`) با برگشت در مرجوعی (`refund_cogs`) و ابطال (`void_cogs`). ثبت سند جدید با تاریخ داخل دوره بسته رد می‌شود.
12. فاز کافه ۱۰ (تبدیل واحد رسپی): واحدهای `kilogram` و `liter` کنار `gram`, `milliliter`, `piece`، تبدیل استاندارد خودکار kg↔g و L↔ml و رد جرم↔حجم، اعتبارسنجی هم‌بعدی اتصال ماده به کالای مرجع، نمایش کالای مرجع در خط رسپی و پیش‌نمایش هزینه، و تبدیل خودکار مقدار سفارش توزیع‌کننده به واحد ماده هنگام ورود به انبار.
13. فاز کافه ۱۱ (جریان کارمند): دعوت با شماره موبایل و توکن فعال‌سازی یک‌بارمصرف (اعتبار ۷ روز) و پذیرش در `/auth/accept-invite/`، ارسال مجدد دعوت، ابطال همهٔ نشست‌های Refresh کارمند، حذف عضو به‌صورت غیرفعال‌سازی، سوابق عملیات کارمند با فهرست فقط مدیر، و سفت‌کردن ماتریس دسترسی (خواندن مالی/گزارش‌ها مدیر و حسابدار، نوشتن منو/رسپی/کارکنان فقط مدیر).
14. فاز کافه ۱۲ (سفارش‌های تأمین و پیشنهاد قیمت منو): endpoint تجمیعی `supply-orders/` برای سفارش‌های رستری/توزیع‌کننده با تأیید تحویل/لغو متصل به سرویس منبع، ثبت رسید خرید برای سفارش رستری تحویل‌شده با نگاشت کاتالوگ و تبدیل واحد، و پیشنهاد بازبینی قیمت محصول/افزودنی پس از تغییر میانگین بهای ماده در هر رسید خرید با بررسی/رد فقط توسط مدیر و بدون تغییر خودکار قیمت.
15. فاز کافه ۱۳ (API مشتری و تنظیمات عملیاتی): autocomplete مشتری در پروفایل‌های پلتفرم با حداقل ۲ کاراکتر، مدیریت روش‌های پرداخت ثابت با اعتبارسنجی روش غیرفعال در تسویه، مدل تنظیمات عملیاتی (`timezone`، `allow_negative_stock`، `allow_discounts`) با اعمال واقعی در کسر انبار و تخفیف فاکتورها، endpointهای `settings/` و `operational-policies/`، و فهرست فاکتورهای باز هر میز.

آمار سلامت در آخرین اجرا: `manage.py check` بدون خطا، `makemigrations --check --dry-run` بدون تغییر؛ `apps.cafes.tests.CustomerSettingsAndPoliciesTests` ۶ تست سبز و `InvoicePosFinanceTests` + `CartOrderTests` ۴۳ تست سبز (شمار تست‌های کافه ۲۰۲ و کل پروژه ۳۹۰ تست؛ اجرای کامل کل تست‌ها پس از تغییر اخیر انجام نشده). مایگریشن‌های اعمال‌شده: `accounts/0001..0004`، `leads` و `marketplace` اولیه، `roasteries/0001..0004` و `0012..0015`، `cafes/0001..0021`، `commerce/0001..0002`، `finance/0001..0002` (و `token_blacklist`).

فازهای باقی‌مانده در بخش ۱۰ آمده است.

---

## ۳. راه‌اندازی محیط توسعه

- سیستم: ویندوز؛ شل: Git Bash؛ پایتون 3.13.5؛ Node فقط برای ابزار جانبی لازم است.
- محیط مجازی: `backend/.venv` — همیشه از پایتون داخل آن استفاده شود.
- پایگاه داده: PostgreSQL (بستهٔ `psycopg` نسخهٔ ۳). تست‌ها هم روی همان سرور پستگرس دیتابیس موقت می‌سازند؛ پس سرور دیتابیس باید روشن باشد.

دستورها (از داخل `backend/`):

```bash
.venv/Scripts/python.exe manage.py migrate
.venv/Scripts/python.exe manage.py check
.venv/Scripts/python.exe manage.py makemigrations --check --dry-run
PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe manage.py runserver
.venv/Scripts/python.exe manage.py test          # کل تست‌ها
.venv/Scripts/python.exe manage.py test apps.cafes   # یک اپ
```

نکتهٔ ویندوز: برای خروجی فارسی در ترمینال، `PYTHONIOENCODING=utf-8` بگذارید. تست کامل حدود ۵ دقیقه طول می‌کشد.

### متغیرهای `.env` (در `backend/.env`؛ ایگنور شده و هرگز کامیت نمی‌شود)

| کلید | کاربرد | پیش‌فرض |
|---|---|---|
| `DJANGO_SECRET_KEY` | کلید امنیتی | مقدار توسعهٔ ناامن |
| `DJANGO_DEBUG` | حالت اشکال‌زدایی | `1` |
| `DEV_SESSION_AUTH` | فعال‌سازی ورود سشن توسعه (`POST /auth/session-login/`) | مقدار `DJANGO_DEBUG` |
| `DJANGO_ALLOWED_HOSTS` | دامنه‌های مجاز، جداشده با کاما | `localhost,127.0.0.1` |
| `POSTGRES_DB`، `POSTGRES_USER`، `POSTGRES_PASSWORD`، `POSTGRES_HOST`، `POSTGRES_PORT` | اتصال دیتابیس | — |
| `CORS_ALLOWED_ORIGINS` | مبدأهای مجاز فرانت، جداشده با کاما | `http://localhost:5173,http://127.0.0.1:5173` |
| `LEADS_THROTTLE_RATE` | محدودیت ثبت لید | `20/hour` |
| `PARTNERSHIP_REQUESTS_THROTTLE_RATE` | محدودیت درخواست همکاری رستری | `10/hour` |
| `CAFE_PARTNERSHIP_REQUESTS_THROTTLE_RATE` | محدودیت درخواست همکاری کافه | `10/hour` |
| `AUTH_LOGIN_THROTTLE_RATE` | محدودیت ورود | `10/min` |
| `AUTH_REGISTER_THROTTLE_RATE` | محدودیت ثبت‌نام | `5/hour` |
| `CAFE_QR_THROTTLE_RATE` | محدودیت خواندن مسیرهای مهمان کافه | `200/min` |
| `CAFE_QR_WRITE_THROTTLE_RATE` | محدودیت نوشتن مسیرهای مهمان کافه | `120/min` |
| `CAFE_CART_EXPIRY_HOURS` | مهلت عدم فعالیت سبد مهمان به ساعت | `3` |
| `CAFE_TABLE_MAX_ACTIVE_CARTS` | سقف سبدهای فعال هم‌زمان هر میز | `20` |

اطلاعات اتصال دیتابیس فقط در `.env` نگهداری می‌شود. فایل رسانه (`media/`) در حالت دیباگ توسط جنگو سرو می‌شود. پنل ادمین جنگو روی `/admin/` است.

---

## ۴. نقشهٔ معماری

```
backend/
  config/            settings.py, urls.py, routers.py (NoPutRouter), pagination.py, tests.py (گارد PUT)
  apps/
    accounts/        کاربر سفارشی، مشتری، احراز هویت JWT
    leads/           ثبت لید عمومی (نسخهٔ قدیمی)
    marketplace/     محصول/تأمین‌کنندهٔ نسخهٔ قدیمی (فقط خواندن عمومی)
    roasteries/      رستری: مدل‌ها، سرویس‌ها، ویوهای فضای کاری/عمومی/خریدار/ادمین
    cafes/           کافه: مدل‌ها، سرویس‌ها، ویوهای فضای کاری/عمومی/ادمین
  .venv/
  .env               (ایگنور شده)
  requirements.txt
docs/                مستندهای پروژه
```

### اتصال ریشه‌ها در `config/urls.py` (بدون پیشوند مشترک `api/v1`)

| ریشه | اپ | توضیح |
|---|---|---|
| `/admin/partnership-requests/...` و `/admin/cafe-partnership-requests/...` | `roasteries.admin_urls`، `cafes.admin_urls` | **قبل از** `admin.site.urls` قرار می‌گیرند؛ وگرنه ادمین جنگو آن‌ها را می‌بلعد |
| `/admin/` | پنل ادمین جنگو | |
| `/auth/...` | `accounts.urls` | ثبت‌نام/ورود/توکن/پروفایل |
| `/roastery/...` | `roasteries.urls` | کارتابل رستری |
| `/cafe/...` | `cafes.urls` | کارتابل کافه + منوی عمومی |
| `/market/...` | `roasteries.public_urls` + `buyer_urls` | بازار عمومی و خرید خریدار |
| `/marketplace/...`، `/leads/` | `marketplace.urls`، `leads.urls` | مسیرهای قدیمی |

ترتیب includeها مهم است؛ مسیر جدید را طوری اضافه کنید که با مسیرهای موجود تداخل نکند.

---

## ۵. قراردادهای کد (الزامی)

1. **همهٔ ویوها `ModelViewSet` هستند**، حتی مسیرهای تک‌عملیاتی؛ مسیرها با `as_view({"get": "list", ...})` صریح نوشته می‌شوند (مسیرهای action دار مثل `me`، `cancel`، `set_status` به همین شکل).
2. **PUT در کل سامانه ممنوع است؛ فقط PATCH.** `config/routers.py` کلاس `NoPutRouter` دارد که PUT را از مسیرهای روتر حذف می‌کند و تست گارد `config/tests.py::NoPutRouteTests` مطمئن می‌شود هیچ مسیری به PUT نگاشت نشود. هرگز PUT اضافه نکنید.
3. **قواعد کسب‌وکار در `services.py`** همان اپ است، نه در ویو یا سریالایزر. خطاها با `ValidationError` فارسی؛ در ویو با `run_service` (از `apps/roasteries/api_errors.py`) فراخوانی می‌شود تا به ۴۰۰ استاندارد DRF تبدیل شود. اگر سرویس با رشته raise کند، پاسخ ۴۰۰ با `detail` لیستی برمی‌گردد؛ برای خطای فیلد از دیکشنری استفاده کنید.
4. **کنترل دسترسی با mixin**: `RoasteryAccessMixin` عضویت رستری را از کاربر (نه از ورودی) در `initial()` حل می‌کند؛ `CafeAccessMixin` عضویت کافه را از `cafe_slug` حل می‌کند. هر دو: نبود عضویت یا غیرفعال بودن → `PermissionDenied` فارسی؛ نوشتن فقط برای نقش مدیر (کافه: `manager`، رستری: `admin`)؛ کافه/رستری بلوکه‌شده پیام مناسب می‌دهد. شیء والد به `get_serializer_context()` تزریق می‌شود و در `get_serializer_context` مقدار `None` هم مدیریت می‌شود (رندر خطا قبل از `initial`).
5. **سریالایزرها**:
   - وقتی یکی از فیلدهای یکتای مرکب فیلد سریالایزر نیست (مثل `cafe`)، `UniqueTogetherValidator` خودکار ساخته نمی‌شود؛ باید `validate()` صریح با پیام فارسی نوشت (الگوی موجود: دسته‌بندی، میز، کد محصول).
   - فیلدهای پول/قیمت را صریح تعریف کنید (`DecimalField` با `min_value=0` و پیام «قیمت نمی‌تواند منفی باشد.») تا پیام خطا فارسی شود.
   - فیلدهای خواندنی و `read_only_fields` کامل تعریف شوند؛ فیلدهای وضعیت/فعال‌سازی که تصمیم پلتفرم‌اند خواندنی بمانند (مثل `status` کافه) و نامک خودکار هم فقط‌خواندنی است.
   - تزریق والد در `create` با `perform_create(serializer.save(cafe=...))` انجام شود.
6. **مدل‌ها**:
   - `on_delete=PROTECT` برای ردیف‌های متعلق به یک مجموعه (کافه/رستری/محصول)، `CASCADE` برای ترکیب‌ها (آیتم سبد/سفارش، اتصال محصول-افزودنی، نظر روی محصول).
   - نام قیدها: پیشوند `chk_`، `uq_`، `idx_`؛ طول نام حداکثر ۳۰ کاراکتر (محدودیت سیستم‌های قدیمی؛ قبلاً خطا داده).
   - وضعیت‌ها با `TextChoices` و `max_length` کافی (۲۰ یا ۴۰ مطابق مدل‌های موجود)؛ برچسب‌ها فارسی.
   - `created_at`/`updated_at` (`auto_now_add`/`auto_now`) در همهٔ مدل‌ها.
   - قیدهای دیتابیسی حتماً گذاشته شوند (`CheckConstraint(condition=...)` — در این نسخهٔ جنگو پارامتر `condition` است، نه `check`؛ `UniqueConstraint`). تست‌های IntegrityError برای قیدها نوشته می‌شود.
   - `slug` فارسی نیاز به `allow_unicode=True` دارد و در URL باید `<str:slug>` باشد نه `<slug:...>`.
7. **مایگریشن‌ها**: مایگریشن پوش‌شده هرگز بازنویسی نمی‌شود؛ تغییر جدید = مایگریشن جدید. برای تغییر مدل ابتدا `makemigrations <app>` و سپس migrate.
8. **URLها**: وقتی `lookup_field` با نام آرگومان URL یکی نیست، `lookup_url_kwarg` هم ست شود (نمونه: `CafeProductAddonViewSet` با `lookup_field="addon_id"` و `lookup_url_kwarg="addon_pk"`؛ `PublicCafeMenuViewSet` با `lookup_field="slug"` و `lookup_url_kwarg="cafe_slug"`).
9. **عملکرد کوئری‌ها**: `select_related`/`prefetch_related` در `get_queryset` همهٔ ویوهای فهرست. برای منوی عمومی از `Prefetch(..., to_attr="menu_addons")` استفاده شده؛ با `to_attr` منبع نقطه‌دار در سریالایزر کار **نمی‌کند** — از `SerializerMethodField` استفاده کنید.
10. **صفحه‌بندی**: پیش‌فرض DRF با `config.pagination.StandardResultsSetPagination`، اندازهٔ صفحه ۲۰.
11. **زبان و منطقه**: `LANGUAGE_CODE="fa-ir"`، `TIME_ZONE="Asia/Tehran"`، `USE_TZ=True`. همهٔ پیام‌های خطای کاربر فارسی. کد و نام فنی لاتین می‌ماند.
12. **احراز هویت**: پیش‌فرض `IsAuthenticated`؛ JWT (simplejwt): دسترسی ۳۰ دقیقه، تازه‌سازی ۱۴ روز، چرخش تازه‌سازی + بلک‌لیست. سشن جنگو فقط با `DEV_SESSION_AUTH` فعال است (ورود مرورگرپذیری تست/توسعه).
13. **تست‌ها**: `APITestCase` + `reverse()` با نام مسیر؛ برای هر قابلیت: مسیر موفق، خطای اعتبارسنجی فارسی، نبود دسترسی (کارمند/دیگری ۴۰۳)، ردیف اپ دیگر (۴۰۴)، بی‌نام (۴۰۱)، و تست قید دیتابیس با `IntegrityError`. قبل از گزارش پایان کار، کل تست‌ها اجرا شود.
14. **فایل‌ها**: هیچ رمز یا اطلاعات اتصال دیتابیس در کد/تست/کامیت نباشد.

---

## ۶. مدل دادهٔ پیاده‌شده

### `accounts`
- `CustomUser`: `AbstractUser` + `phone` + زمان‌ها.
- `Customer`: پروفایل خریدار؛ `user` یک‌به‌یک (`PROTECT`)، `province`، `city`، `postal_code`، `default_address`.

### `leads` (قدیمی)
- `Lead`: `name`، `phone`، `role` (`cafe/supplier/roastery`)، `status` (`new/contacted/archived`).

### `marketplace` (قدیمی/موازی)
- `Supplier`، `Category`، `Product` (`price` به تومان، `PositiveBigIntegerField`). فقط مسیرهای خواندن عمومی فعال است.

### `roasteries` (۱۱ جدول)
- `Roastery`: `owner` چند‌به‌یک (یک حساب می‌تواند مالک چند رستری باشد، `related_name="owned_roasteries"`)، `slug` یونیک یونیکد و فقط‌خواندنی، وضعیت `pending/active/rejected/suspended`، فیلدهای `province`/`address_text`/تماس/معرفی/آواتار؛ `mobile_phone` در API اجباری است. رستری در وضعیت `active` کامل کار می‌کند.
- `RoasteryEmployee`: `user` چند‌به‌یک (یک کاربر می‌تواند در چند رستری عضو باشد، `related_name="roastery_memberships"`؛ یکتایی فقط روی `(roastery, user)`)، نقش `admin/employee`، `is_active`. نوشتن فقط `admin`. تأیید درخواست همکاری برای کاربری که مغازه یا عضویت دیگری دارد پذیرفته می‌شود.
- `RoasteryProduct`: وضعیت انتشار `draft/published/archived`؛ انتشار فقط وقتی رستری `active` است («تا تأیید رستری، انتشار محصول مجاز نیست.»)؛ `roast_level` (`light/medium/medium_dark/dark`)، `origin_type` (`single_origin/blend`)، `roasted_at` نباید بعد از امروز باشد؛ `product_code` خالی به NULL تبدیل می‌شود (برای مجاز بودن چند محصول بدون کد با قید یونیک `(roastery, product_code)`)؛ ایندکس `(roastery, publication_status)`.
- `RoasteryProductVariant`: `quantity`، `unit`، `price`، `stock_quantity`، `is_active`؛ کیلو/لیتر در `save()` به گرم/میلی‌لیتر تبدیل می‌شوند و قید دیتابیس فقط `gram/milliliter` را می‌پذیرد؛ یونیک `(product, quantity, unit)`؛ قیدهای غیرمنفی قیمت و موجودی.
- `RoasteryShippingMethod`: `courier/post`، `shipping_cost >= 0`، `is_active`.
- `RoasteryPartnershipRequest`: `pending/approved/rejected` + قید حالت تصمیم (تأیید = رستری ساخته‌شده + بازبین + زمان؛ رد = بدون رستری + بازبین + زمان).
- `RoasteryCart`: برای هر (رستری، خریدار) فقط یک سبد `active` (قید یونیک شرطی)؛ وضعیت `active/converted/abandoned`.
- `RoasteryCartItem`: یونیک (سبد، واریانت)؛ قیمت لحظهٔ افزودن ذخیره می‌شود و در تسویه دوباره اعتبارسنجی می‌شود.
- `RoasteryPurchaseOrder`: وضعیت `registered/processing/shipped/delivered/cancelled`؛ اسنپ‌شات روش ارسال و آدرس و مبالغ؛ `inventory_deducted_at`/`inventory_returned_at`؛ `payment_status`/`payment_method` عمداً آزاد ماندند (قواعد پرداخت تصمیم‌گیری نشده).
- `RoasteryPurchaseOrderItem`: اسنپ‌شات نام محصول، بسته‌بندی، قیمت واحد، تعداد، جمع؛ واریانت با `PROTECT`.
- `RoasteryProductReview`: یونیک (محصول، کاربر)؛ امتیاز ۱ تا ۵؛ فقط خریدار با سفارش `delivered` آن محصول و فقط یک‌بار (قاعده در سرویس).

قواعد سفارش (در `roasteries/services.py`): ساخت سفارش از سبد اتمیک است، موجودی کسر می‌شود و سبد `converted` می‌شود؛ لغو موجودی را برمی‌گرداند و `inventory_returned_at` می‌زند؛ انتقال وضعیت فقط طبق نقشهٔ `ORDER_STATUS_TRANSITIONS` (ثبت‌شده → در حال آماده‌سازی/لغو، در حال آماده‌سازی → ارسال‌شده/لغو، ارسال‌شده → تحویل‌شده)؛ خریدار فقط تا قبل از شروع آماده‌سازی می‌تواند لغو کند («فقط سفارش ثبت‌شده پیش از شروع آماده‌سازی قابل لغو است.»).

### `cafes` (۸ جدول)
- `Cafe`: بدون مالک؛ مدیریت از طریق عضویت. `slug` یونیک یونیکد و فقط‌خواندنی؛ `brand_color` هگز اعتبارسنجی‌شده؛ `province`، `landline_phone` و `mobile_phone` (اجباری در API)؛ `status` چهارحالته `pending/active/rejected/suspended` جای `is_active` (تصمیم پلتفرم، از API خواندنی).
- `CafeEmployee`: کاربر می‌تواند عضو چند کافه باشد (چند‌به‌یک)؛ نقش `manager/employee/cashier`؛ یونیک (کافه، کاربر). **نوشتن فقط `manager`**؛ قرائت برای همهٔ اعضای فعال. قاعدهٔ «حداقل یک مدیر» با `ensure_not_last_manager` (آخرین مدیر حذف/غیرمدیر نمی‌شود).
- `CafeTable`: `table_number` یونیک در هر کافه؛ `capacity` اختیاری؛ `qr_token` UUID یونیک (فقط خواندنی)؛ حذف = غیرفعال‌سازی (`deactivate_table`).
- `CafePartnershipRequest`: مثل همتای رستری با قید حالت تصمیم؛ شمارهٔ تماس با نرمال‌ساز موبایل ایران (`normalize_iran_mobile`).
- `ProductCategory`: نام یونیک در هر کافه (قید + اعتبارسنجی صریح)؛ `sort_order`؛ `is_active`؛ حذف فقط وقتی محصولی ندارد (`ensure_category_has_no_products` با پیام «این دسته‌بندی محصول دارد؛ ابتدا محصول‌های آن را جابه‌جا یا بایگانی کنید.»).
- `CafeProduct`: وضعیت `draft/published/unavailable/archived` با برچسب «موقتاً ناموجود» برای `unavailable`؛ دسته اختیاری (`PROTECT`)؛ قیمت `Decimal(14,2) >= 0`؛ `image`؛ حذف = بایگانی (`archive_product`).
- `Addon`: وضعیت `active/inactive`؛ قیمت ثابت `Decimal(14,2)` با پیش‌فرض ۰ (یعنی رایگان)؛ حذف = غیرفعال‌سازی (`deactivate_addon`).
- `CafeProductAddon`: یونیک (محصول، افزودنی)؛ قاعدهٔ هم‌کافه بودن در سریالایزر («این افزودنی متعلق به این کافه نیست.»).

منوی عمومی (`public_menu` در `cafes/services.py`): فقط کافهٔ `active`؛ دسته‌های فعال با ترتیب `sort_order,id`؛ محصولات `published` و `unavailable` (دومی با `is_orderable=false` نمایش داده می‌شود تا منو ناپدید نشود)؛ محصولات بدون دسته در `uncategorized_products`؛ دستهٔ خالی یا غیرفعال در خروجی نیست؛ فقط افزودنی‌های `active` ارائه می‌شوند.

### جدول‌های ERD که هنوز پیاده نشده‌اند
فقط `Recipe`/نسخه‌های دستور پخت، `InventoryTransaction` (پیشنهاد تأییدنشده)، `Article`، جداول انبار/خرید کافه و گزارش‌ها. هیچ‌کدام بدون تأیید تصمیم‌ها در فایل یادداشت‌ها ساخته نشوند.

- `CafeCart`، `CafeCartItem`، `CafeCartItemAddon`، `CafeOrder`، `CafeOrderItem`، `CafeOrderItemAddon` در مایگریشن `cafes/0004` پیاده شدند: سبد مهمان سروری با `session_token` و `table` اجباری؛ افزودنی هر خط سبد و سفارش با جدول جدا و قیمت لحظهٔ انتخاب؛ سفارش با چرخهٔ `registered → preparing → served` و `cancelled`، پرداخت جدا (`unpaid`/`paid`، فعلاً نقدی دستی). مسیرهای مهمان: `qr/<uuid:qr_token>/cart/` و `orders/`؛ مسیرهای مدیر: `<slug>/orders/` با `POST .../status/` و `.../payment/` فقط برای مدیر کافه. جزئیات در `marketplace_erd_v2_notes_fa.md`.

---

## ۷. سطح API فعلی (همه بدون پیشوند `api/v1`)

اعتبارسنجی: هدر `Authorization: Bearer <access>`؛ تازه‌سازی با `POST /auth/refresh/`؛ در توسعه `POST /auth/session-login/` سشن می‌سازد.

### احراز هویت و کاربران — ریشه `/`
| متد و مسیر | دسترسی | کار |
|---|---|---|
| `POST /auth/` و `POST /auth/register/` | عمومی | ثبت‌نام + خروجی `{access, refresh, user}` (۲۰۱) |
| `POST /auth/login/` | عمومی | ورود با نام کاربری **یا** شماره موبایل |
| `POST /auth/refresh/` | عمومی | توکن تازه (چرخشی) |
| `POST /auth/logout/` | ورود | بلک‌لیست توکن تازه‌سازی |
| `GET/PATCH /auth/me/` | ورود | پروفایل |
| `POST /auth/change-password/` | ورود | تغییر رمز |
| `POST /auth/session-login/` | فقط توسعه | ورود سشن برای مرورگر |
| `GET/PATCH/DELETE /auth/<id>/` | فقط staff | مدیریت کاربران (PUT ندارد) |

### کارتابل رستری — `/roastery/`
| متد و مسیر | دسترسی |
|---|---|
| `GET/PATCH /roastery/me/` | عضو رستری (نوشتن: مدیر) |
| CRUD `/roastery/employees/` | عضو رستری (نوشتن: مدیر) — افزودن با نام کاربری موجود |
| CRUD `/roastery/products/` | عضو (نوشتن: مدیر) |
| CRUD `/roastery/products/<product_pk>/variants/` | عضو (نوشتن: مدیر) |
| CRUD `/roastery/shipping-methods/` | عضو (نوشتن: مدیر) |
| `GET /roastery/orders/` و `GET /roastery/orders/<id>/` | عضو |
| `POST /roastery/orders/<id>/status/` | مدیر (طبق نقشهٔ انتقال) |
| `POST /roastery/partnership-requests/` | عمومی + throttle |

### بازار رستری — `/market/`
| متد و مسیر | دسترسی |
|---|---|
| `GET /market/roasteries/` و `GET /market/roasteries/<slug>/` | عمومی (فقط فعال‌ها) |
| `GET /market/roastery-products/` و `<id>/` | عمومی؛ فیلترها: `search`، `roast_level`، `origin_type`، `coffee_type`، `roastery` (شناسه)، `roastery_slug`، `min_price`، `max_price`، `in_stock`، `sort` (`newest/roast/price_asc/price_desc`) |
| `GET/POST /market/roastery-products/<product_pk>/reviews/` | خواندن عمومی؛ نوشتن فقط خریدار تحویل‌گرفته |
| `PATCH/DELETE /market/roastery-products/<product_pk>/reviews/<id>/` | صاحب نظر/مدیر |
| `GET /market/roastery-shipping-methods/` | عمومی (فیلتر با `roastery` یا `roastery_slug`) |
| `GET /market/cart/`، `POST /market/cart/items/`، `PATCH/DELETE /market/cart/items/<id>/` | خریدار وارد 
| `GET/POST /market/orders/`، `GET /market/orders/<id>/`، `POST /market/orders/<id>/cancel/` | خریدار وارد |

### مدیریت سامانه — `/admin/`
| متد و مسیر | دسترسی |
|---|---|
| `GET /admin/partnership-requests/` و `/<id>/`، `POST /admin/partnership-requests/<id>/approve/` و `reject/` | staff |
| `GET /admin/cafe-partnership-requests/` و `/<id>/`، `POST /admin/cafe-partnership-requests/<id>/approve/` و `reject/` | staff |
| `/admin/` | پنل جنگو |

تأیید درخواست همکاری، کافه/رستری و عضویت مدیر را می‌سازد (با نام کاربری موجود)؛ رد شدن دلیل اختیاری دارد.

### کارتابل کافه — `/cafe/`
| متد و مسیر | دسترسی |
|---|---|
| `POST /cafe/partnership-requests/` | عمومی + throttle |
| `GET/PATCH /cafe/<slug>/me/` | عضو کافه (نوشتن: مدیر) |
| CRUD `/cafe/<slug>/employees/` | عضو (نوشتن: مدیر) |
| CRUD `/cafe/<slug>/tables/` | عضو (نوشتن: مدیر) — حذف = غیرفعال |
| `GET /cafe/<slug>/tables/<id>/qr/` و `POST .../qr-rotate/` | عضو (چرخش توکن: مدیر) |
| `GET/POST /cafe/<slug>/invoices/` و `GET/PATCH .../<id>/` | خواندن عضو، ساخت/ویرایش فاکتور باز دستی: مدیر یا صندوق‌دار (فیلتر `?status=&from=&to=&cashierId=&q=`؛ ردیف‌های فاکتور سفارش مهمان و فاکتور پرداخت‌شده/لغوشده قابل ویرایش نیست) |
| `POST /cafe/<slug>/invoices/<id>/items/` و `PATCH/DELETE .../items/<item_id>/` | مدیر یا صندوق‌دار؛ فقط فاکتور باز دستی (محصول باید منتشرشده و افزودنی‌ها معتبر باشند) |
| `POST /cafe/<slug>/invoices/<id>/payments/` و `checkout/` | مدیر یا صندوق‌دار؛ تسویه اتمیک فاکتور، اتصال به شیفت باز، کسر یک‌باره انبار فاکتور دستی؛ `Idempotency-Key` اختیاری |
| `POST /cafe/<slug>/invoices/<id>/void/` | مدیر یا صندوق‌دار؛ ابطال بدون حذف، لغو سفارش مرتبط و بازگشت یک‌باره انبار؛ `Idempotency-Key` اختیاری |
| `POST /cafe/<slug>/invoices/<id>/refunds/` | فقط مدیر کافه؛ مرجوعی کامل/جزئی فاکتور پرداخت‌شده با سقف تعداد هر ردیف؛ اگر فاکتور به شیفت وصل باشد آن شیفت باید باز باشد، فاکتور بدون شیفت هم قابل مرجوعی است؛ `Idempotency-Key` اختیاری |
| `GET /cafe/<slug>/orders/` و `<id>/` | عضو (فیلتر `?status=` با اعتبارسنجی) |
| `POST /cafe/<slug>/orders/<id>/status/` | مدیر کافه |
| `POST /cafe/<slug>/orders/<id>/accept/`، `.../reject/`، `.../payment/` | مدیر یا صندوق‌دار (پرداخت: `paid` و `payment_method` اختیاری با پیش‌فرض نقدی؛ اتصال خودکار به شیفت باز همان کاربر) |
| `GET /cafe/<slug>/shifts/current/` | عضو (شیفت باز خود کاربر؛ در نبود شیفت ۴۰۴) |
| `GET/POST /cafe/<slug>/shifts/` و `GET .../<id>/` | خواندن عضو، شروع شیفت: مدیر یا صندوق‌دار (فیلتر `?status=&cashierId=&from=&to=`) |
| `POST /cafe/<slug>/shifts/<id>/close/` | صندوق‌دار همان شیفت یا مدیر (محاسبهٔ مغایرت در سرور؛ شیفت بسته تغییرناپذیر) |
| `POST /cafe/<slug>/shifts/<id>/finalize/` | فقط مدیر کافه (شیفت بسته و نهایی تغییرناپذیر) |
| `GET/POST /cafe/<slug>/expense-categories/` و `GET/PATCH/DELETE .../<id>/` | خواندن عضو، نوشتن مدیر یا حسابدار (`DELETE` = غیرفعال‌سازی) |
| `GET/POST /cafe/<slug>/expenses/`، `GET/PATCH .../<id>/`، `POST .../<id>/void/` | خواندن عضو، نوشتن مدیر یا حسابدار (ویرایش فقط پیش از ابطال؛ ابطال بدون حذف؛ فیلتر `?from=&to=&categoryId=`) |
| `GET /cafe/<slug>/dashboard/` | عضو (پیش‌فرض امروز؛ `?from=&to=`) |
| `GET /cafe/<slug>/reports/sales/` و `products/` | عضو (`?from=&to=&groupBy=day|week|month` و `?sort=quantity|revenue`) |
| `GET /cafe/<slug>/reports/payments/`، `expenses/` (`?categoryId=`)، `shifts/` (`?cashierId=`)، `inventory/` | عضو (بازهٔ پیش‌فرض ۳۰ روز؛ `[from, to)`) |
| `GET /cafe/<slug>/roastery-cart/` | عضو (سبدهای فعال خرید کافه از رستری‌ها) |
| `POST /cafe/<slug>/roastery-cart/items/` و `PATCH/DELETE .../<id>/` | مدیر کافه |
| `GET /cafe/<slug>/roastery-orders/` و `<id>/` | عضو |
| `POST /cafe/<slug>/roastery-orders/` و `.../<id>/cancel/` | مدیر کافه (نشانی پیش‌فرض از پروفایل کافه با امکان بازنویسی) |
| `GET/POST /cafe/<slug>/inventory/ingredients/` و `GET/PATCH/DELETE .../<id>/` | خواندن عضو، نوشتن مدیر (`?low_stock=true` و `?active=true`؛ حذف = غیرفعال‌سازی؛ `average_cost` خواندنی) |
| `GET/POST /cafe/<slug>/inventory/transactions/` و `GET .../<id>/` | خواندن عضو، ثبت دستی مدیر (`purchase`، `waste`، `adjustment`؛ کسر/بازگشت سفارش خودکار؛ `purchase_return` فقط با ابطال رسید خرید) |
| `GET/POST /cafe/<slug>/suppliers/` و `GET/PATCH/DELETE .../<id>/` | خواندن عضو، نوشتن مدیر یا حسابدار (`?active=true/false` و `?q=`؛ حذف = غیرفعال‌سازی) |
| `GET/POST /cafe/<slug>/purchase-receipts/` و `GET .../<id>/` | خواندن عضو، ثبت مدیر یا حسابدار (`?from=&to=&supplierId=&status=&q=`؛ ردیف‌ها و قیمت واحد در سرور؛ `Idempotency-Key` اختیاری) |
| `POST /cafe/<slug>/purchase-receipts/<id>/void/` | مدیر یا حسابدار؛ ابطال بدون حذف با بازگشت موجودی و بازمحاسبهٔ بهای میانگین؛ `Idempotency-Key` اختیاری |
| `GET/POST/PATCH/DELETE /cafe/<slug>/menu/products/<pid>/recipe/` و `addons/<aid>/recipe/` | خواندن عضو، نوشتن مدیر (دستور تهیه برای محصول و افزودنی) |
| CRUD `/cafe/<slug>/menu/categories/` | عضو (نوشتن: مدیر) |
| CRUD `/cafe/<slug>/menu/products/` | عضو (نوشتن: مدیر) — حذف = بایگانی؛ سریالایزر `addons` و `category_name` خواندنی دارد |
| CRUD `/cafe/<slug>/menu/addons/` | عضو (نوشتن: مدیر) — حذف = غیرفعال |
| `GET/POST /cafe/<slug>/menu/products/<product_pk>/addons/`، `DELETE .../<addon_pk>/` | عضو (نوشتن: مدیر) — کلید جزئیات شناسهٔ افزودنی است |
| CRUD `/cafe/<slug>/menu/companion-groups/` | عضو (نوشتن: مدیر) — حذف = غیرفعال؛ `min_select` پیش‌فرض ۰ و `max_select` حداقل ۱ |
| `GET/POST /cafe/<slug>/menu/companion-groups/<group_pk>/options/`، `DELETE .../<pk>/` | عضو (نوشتن: مدیر) — گزینه‌ها فقط از افزودنی‌های فعال همان کافه و گروه فعال |
| `GET/POST /cafe/<slug>/menu/products/<product_pk>/companion-groups/`، `DELETE .../<pk>/` | عضو (نوشتن: مدیر) — اتصال گروه همراه‌غذا به محصول |
| `GET /cafe/<slug>/menu/` | **عمومی بدون ورود** — خروجی `{cafe, categories, uncategorized_products}` |
| `GET /cafe/qr/<qr_token>/` | **عمومی بدون ورود** + throttle (`cafe-qr`) — منوی مهمان و اطلاعات میز |
| `POST /cafe/qr/<qr_token>/cart/` و `GET .../cart/<session_token>/` | **عمومی بدون ورود** + throttle (`cafe-qr`) — ساخت و بازیابی سبد مهمان |
| `POST /cafe/qr/<qr_token>/cart/items/` و `PATCH/DELETE .../items/<id>/` | **عمومی بدون ورود** + throttle (`cafe-qr`) — مدیریت اقلام سبد مهمان |
| `POST /cafe/qr/<qr_token>/orders/` و `GET .../orders/<order_number>/?session_token=` | **عمومی بدون ورود** + throttle (`cafe-qr`) — ثبت و پیگیری سفارش مهمان |

### مسیرهای قدیمی — ریشه `/`
`POST /leads/` (عمومی + throttle)، `GET /marketplace/products/`، `GET /marketplace/suppliers/` (عمومی).

---

## ۸. قواعد کاری الزامی برای عامل توسعه‌دهنده

این‌ها تصمیم‌های قطعی کارفرماست و تخلف از آن‌ها پذیرفته نیست:

1. پاسخ‌ها و گزارش‌ها **فارسی** و تا حد امکان بدون کلمات لاتین؛ کد و مسیر فایل لاتین می‌ماند.
2. **قبل از هر کامیت یا پوش، اجازهٔ صریح بگیرید.** بعد از هر تسک، گزارش کوتاه فارسی بدهید (چه شد، نتیجه، قدم بعدی).
3. هر مورد نامشخص را **بپرسید** و خودسر تصمیم نگیرید؛ سؤال‌ها یکی‌یکی و با توضیح کوتاه.
4. **همهٔ ویوها `ModelViewSet`**؛ مسیرها صریح؛ **PUT در هیچ‌جا اضافه نشود؛ فقط PATCH.**
5. منبع حقیقت دیتابیس همان فایل‌های ERD/یادداشت‌هاست؛ تغییر بدون ثبت ممنوع. تصمیم‌ها و موارد باز جدا ثبت شوند.
6. مایگریشن پوش‌شده بازنویسی نشود؛ مایگریشن جدید ساخته شود.
7. رمز و اطلاعات اتصال دیتابیس فقط در `backend/.env`؛ هرگز کامیت نشود.
8. روی بک‌اند کار می‌کنیم؛ **به کد فرانت دست نزنید**. اطلاعات فرانت اگر لازم شد، فقط از شاخهٔ `frontend`.
9. شاخهٔ کاری `backend` است؛ تاریخچهٔ کامیت با عنوان کوتاه انگلیسی امری و بدنهٔ توضیحی. پیش از پوش، اگر ریموت جلو رفته باشد، `fetch` سپس `rebase` (بدون force).
10. پیش از گزارش پایان کار: `check`، `makemigrations --check --dry-run` و کل تست‌ها اجرا و سبز شوند.
11. زبان و پیام‌های کاربر فارسی؛ قیمت‌ها `Decimal` با پیام‌های خطای فارسی؛ شماره موبایل با نرمال‌ساز ایران.
12. دادهٔ آزمایشی در دیتابیس توسعه با اسکریپت موقت ساخته و **بعد از تست پاک شود**؛ اسکریپت موقت هم حذف شود.

---

## ۹. نسبت با سند قرارداد پیشنهادی کافه (`docs/CAFE_MANAGER_API_CONTRACT_FA.md`)

آن سند پیشنهاد فرانت است، نه قرارداد پیاده‌شده. تفاوت‌های مهم با کد فعلی:

- پیشوند `/api/v1/cafes/{slug}/...` پیشنهاد شده ولی کد فعلی بدون پیشوند و روی `/cafe/<slug>/` است. تغییر پیشوند یک تصمیم جدا و نیازمند تأیید است.
- پاکت خطای `{code, detail, fields}` پیاده نشده؛ DRF استاندارد برمی‌گردد.
- نقش حسابدار به عضویت کافه اضافه شده و ثبت/ویرایش/ابطال هزینه‌ها و مدیریت تأمین‌کنندگان/رسیدهای خرید را همراه مدیر انجام می‌دهد؛ نام کاربری و نقش‌ها فعلی: مدیر، حسابدار، صندوق‌دار، کارمند. مجوزهای ریزتر و تفکیک کامل Permissionها هنوز پیاده نشده است.
- «همراه‌غذا اجباری» فعلاً مدل نشده؛ گروه‌های همراه‌غذا با حداقل انتخاب صفر پیاده شده‌اند و فعال‌کردن اجبار فقط با تغییر داده/قاعده در آینده انجام می‌شود. نوع جداگانه برای افزودنی (مصرفی/کالای همراه) هم هنوز اضافه نشده و هر دو افزودنی فعلی‌اند.
- دعوت کارمند با پیامک/لینک وجود ندارد؛ توکن فعال‌سازی در پاسخ API برگردانده می‌شود.
- دستور پخت، انبار، بهای میانگین موزون، رسید خرید تأمین‌کننده، نسخه‌بندی رسپی، گزارش سود ناخالص، مالیات فروش، سرفصل/دفتر حسابداری دوطرفه و دورهٔ مالی پیاده شده‌اند. اتصال رسید خرید به سفارش‌های تأمین رینا (توزیع‌کننده و رستری) و پیشنهاد بازبینی قیمت منو پیاده شده‌اند؛ هنوز سرفصل‌های قابل‌مدیریت، سند اختتامیه دوره، سن بدهی (نیازمند تاریخ سررسید) و نسخه‌بندی منوی دیجیتال ساخته نشده‌اند. فاکتور دستی، تخفیف، ابطال، مرجوعی و `Idempotency-Key` اختیاری پیاده شده‌اند.
- انتشار منوی دیجیتال عمومی عمداً بدون نسخه است؛ فقط منوی زندهٔ کافهٔ فعال.

اگر خواستید چیزی از آن سند را پیاده کنید، اول با کارفرما تأیید بگیرید و تصمیم را در ERD/یادداشت‌ها ثبت کنید.

---

## ۱۰. کارهای باقی‌مانده و موارد باز

### کافه
- ارسال پیامک واقعی دعوت کارمند و جدول مجوزهای بسیار ریزتر در دیتابیس (فعلاً ماتریس نقش ثابت و مستند است).
- تکمیل‌های باقی‌ماندهٔ حسابداری: سرفصل‌های غیرسیستمی قابل‌مدیریت، سند اختتامیه دوره و سن بدهی (نیاز به فیلد سررسید فاکتور/رسید).
- تطبیق کامل قرارداد پیشنهادی: پیشوند `/api/v1`، پاکت خطای یکسان، همراه‌غذای اجباری و مجوزهای ریزتر نقش‌ها.

### رستری
- تکمیل پرداخت (زرین‌پال) و پیامک OTP وقتی اطلاعات دسترسی برسد.

### عمومی
- پیشوند `/api/v1`: فرانت روی شاخهٔ `frontend` همهٔ درخواست‌ها را به `http://localhost:8000/api/v1` می‌فرستد، ولی بک‌اند پیشوند ندارد؛ این ناسازگاری هنوز حل نشده و تصمیم گرفته نشده.
- مسیرهای `/marketplace/coffee/...` که فرانت صدا می‌زند (محصول، سفارش، اشتراک، وفاداری، استعلام عمده، پیشنهاد) در بک‌اند وجود ندارند؛ بک‌اند فعلی `/market/...` دارد.
- نوشتن README نصبی و راهنمای استقرار.
- بازبینی امنیتی تولید (SECRET_KEY، DEBUG=False، ALLOWED_HOSTS، CORS، HTTPS).

موارد باز دقیق‌تر در `D:\rinna\marketplace_erd_v2_notes_fa.md` (بخش پایان فایل) نگهداری می‌شوند؛ این فهرست خلاصه است.

---

## ۱۱. چک‌لیست شروع کار

1. این سند + `marketplace_erd_v2_notes_fa.md` + بخش‌های مرتبط `marketplace_erd_v2.dbml` را بخوانید.
2. `git status` و `git log --oneline -10` روی شاخهٔ `backend`؛ مطمئن شوید `origin/backend` همگام است.
3. `.env` موجود است؟ سرور پستگرس روشن است؟ `migrate` و `check`.
4. تست‌ها را یک‌بار کامل اجرا کنید (حدود ۵ دقیقه) تا نقطهٔ شروع سبز تأیید شود.
5. برای هر قابلیت: تصمیم → ثبت در ERD/یادداشت → مدل و مایگریشن → سرویس → سریالایزر → ویو/مسیر → تست → اجرای کامل تست‌ها → گزارش فارسی → اجازهٔ کامیت/پوش.
