# سند راهنمای بک‌اند RINNA

این سند برای عامل هوش مصنوعی بعدی نوشته شده است تا بدون خواندن کل تاریخچهٔ پروژه بتواند توسعه را ادامه دهد. پیش از هر کاری، این سند و دو فایل منبع حقیقت (بخش ۱) خوانده شوند.

- تاریخ نگارش: 2026-12-17 (بازبینی و همگام‌سازی کامل با کد)
- شاخهٔ کاری و منبع حقیقت کد بک‌اند: `backend`
- شاخهٔ منبع حقیقت رابط کاربری: `frontend` (روی شاخهٔ `backend` قدیمی است؛ کد فرانت فقط از همان شاخه خوانده شود)
- مخزن: `https://github.com/MMatinAr/Rinna.git`

---

## ۱. منابع حقیقت و ترتیب اعتبار

| موضوع | فایل |
|---|---|
| طراحی و مدل داده (ERD) | `docs/marketplace_erd_v2.dbml` (نسخهٔ مخزن برای دسترسی همه؛ نسخهٔ اصلی/همسان: `D:\rinna\marketplace_erd_v2.dbml`) |
| تصمیم‌های ثبت‌شده و موارد باز | `docs/marketplace_erd_v2_notes_fa.md` (نسخهٔ مخزن؛ نسخهٔ اصلی/همسان: `D:\rinna\marketplace_erd_v2_notes_fa.md`) |
| معماری مرجع (لایهٔ سرویس، ماشین وضعیت) | `C:\Users\Afra\Downloads\backend_architecture_and_patterns_fa.md` |
| این سند (راهنمای عملیاتی) | `docs/BACKEND_PROJECT_GUIDE_FA.md` |
| قرارداد منوی دیجیتال، سفارش و QR | `docs/DIGITAL_MENU_ORDERS_ERD_FA.md` |
| سابقهٔ کارهای کافه | `docs/CAFE_BACKEND_BACKLOG_FA.md` |
| قرارداد پیشنهادی فرانت برای کارتابل کافه | `docs/CAFE_MANAGER_API_CONTRACT_FA.md` — فقط پیشنهاد؛ تفاوت‌هایش با کد فعلی در بخش ۹ |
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

1. پایهٔ پروژه: Django 6.1.4، DRF، احراز هویت JWT، اپ‌های `accounts`، `leads`، `marketplace` (نسخهٔ قدیمی)، `notifications` (صندوق خروجی پیامک)، تنظیمات محیطی.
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
13. فاز کافه ۱۱ (جریان کارمند): دعوت با شماره موبایل و توکن فعال‌سازی یک‌بارمصرف (اعتبار ۷ روز)، ثبت پیامک دعوت (نام کافه، نقش و لینک `{FRONTEND_BASE_URL}/invite/{token}`) در صندوق خروجی `SmsMessage`، جزئیات عمومی دعوت در `GET /auth/accept-invite/<token>/` و پذیرش/ثبت‌نام در `POST /auth/accept-invite/` (شمارهٔ جدید نام کاربری/گذرواژه/ایمیل اختیاری ثبت می‌کند؛ حساب موجود با ورود همان حساب عضویت را فعال می‌کند)، ارسال مجدد دعوت، ابطال همهٔ نشست‌های Refresh کارمند، حذف عضو به‌صورت غیرفعال‌سازی، سوابق عملیات کارمند با فهرست فقط مدیر، و سفت‌کردن ماتریس دسترسی (خواندن مالی/گزارش‌ها مدیر و حسابدار، نوشتن منو/رسپی/کارکنان فقط مدیر).
14. فاز کافه ۱۲ (سفارش‌های تأمین و پیشنهاد قیمت منو): endpoint تجمیعی `supply-orders/` برای سفارش‌های رستری/توزیع‌کننده با تأیید تحویل/لغو متصل به سرویس منبع، ثبت رسید خرید برای سفارش رستری تحویل‌شده با نگاشت کاتالوگ و تبدیل واحد، و پیشنهاد بازبینی قیمت محصول/افزودنی پس از تغییر میانگین بهای ماده در هر رسید خرید با بررسی/رد فقط توسط مدیر و بدون تغییر خودکار قیمت.
15. فاز کافه ۱۳ (API مشتری و تنظیمات عملیاتی): autocomplete مشتری در پروفایل‌های پلتفرم با حداقل ۲ کاراکتر، مدیریت روش‌های پرداخت ثابت با اعتبارسنجی روش غیرفعال در تسویه، مدل تنظیمات عملیاتی (`timezone`، `allow_negative_stock`، `allow_discounts`) با اعمال واقعی در کسر انبار و تخفیف فاکتورها، endpointهای `settings/` و `operational-policies/`، و فهرست فاکتورهای باز هر میز.
16. فاز کافه ۱۴ (انتشار نسخه‌دار منوی دیجیتال — کامیت `d0449f3`، مایگریشن‌های `cafes/0022` و `0023`): مدل `DigitalMenuPublication` با snapshot غیرقابل‌تغییر JSON و `scan_count`، فیلد `active_publication` روی تنظیمات، سرویس‌های انتشار/لغو انتشار، مسیرهای مدیر `POST /cafe/<slug>/digital-menu/publication/`، `POST .../unpublish/` و `GET .../stats/`، مسیر عمومی قرارداد `GET /public/cafes/<slug>/menu/` با شکل `{cafe, publication, settings, categories, items}`، سرو منوی عمومی قبلی و منوی QR از snapshot فعال (۴۰۴ در نبود نسخهٔ فعال)، نگاشت `is_published` در PATCH تنظیمات به انتشار/لغو نسخه‌دار (اتمیک با قفل ردیف تنظیمات)، الزام نسخهٔ فعال برای ثبت سفارش عمومی، و تست‌های `DigitalMenuPublicationTests`. اصلاحات پس از ریویو: مایگریشن داده‌ای `0023` (بازگردانده‌شده به نسخهٔ اصلی) و مکمل آن `0026` (مستقل از سرویس زنده؛ پوشش کافه‌های بدون تنظیمات و نسخهٔ بعدی تاریخچهٔ غیرفعال، snapshot هم‌شکل قرارداد با قیمت رشته‌ای و حذف محصولات دستهٔ غیرفعال) و مایگریشن داده‌ای `0029` (بازسازی snapshot انتشارهای فعال بک‌فیل‌شده با `published_by=None`، حذف محصولات دستهٔ غیرفعال و ترتیب `sort_order, id`؛ snapshotهای دستی دست‌نخورده)، throttle (`cafe-qr`) و حذف احراز هویت روی دو مسیر عمومی منو، افزودن `companionGroups` به آیتم‌های قرارداد جدید، و برگشت اتمیک PATCH هنگام خطای انتشار. جزئیات در `docs/DIGITAL_MENU_ORDERS_ERD_FA.md` و بخش منوی دیجیتال یادداشت‌ها.
17. فاز کافه ۱۵ (ورود مرحله‌ای اکسل رسپی و کتابخانه رسپی — مایگریشن `cafes/0027`): مدل‌های `RecipeImportJob`/`RecipeImportRow`، بارگذاری فایل با ستون‌های اختیاری خروجی/بازده و واحد خروجی، ارزیابی ردیف‌ها به وضعیت‌های `valid`/`needs_review`/`duplicate`/`ignored` (تکراری هم‌مقدار `duplicate` و با مقدار متفاوت `needs_review`؛ ردیف ناقص/مبهم commit را مسدود می‌کند)، اصلاح/نادیده‌گرفتن ردیف (`is_ignored`)، مسیرهای `menu/recipes/imports/...` و کتابخانهٔ رسپی `menu/recipes/library/` با بهای واحد و جمع هزینه و فیلترهای `q`/`incomplete`.
18. فاز رستری ۲ و توزیع‌کننده (دفتر گردش موجودی و گزارش‌ها، صورت‌حساب/تسویه): مدل `RoasteryInventoryMovement` (مایگریشن `roasteries/0016`) با ثبت خودکار در ساخت/ویرایش واریانت، فروش و برگشت لغو خریدار؛ ساخت/ویرایش بسته اتمیک با قفل ردیف واریانت است و مایگریشن داده‌ای `roasteries/0018_backfill_variant_opening_movements` برای بسته‌های قدیمی دارای موجودی مثبت و بدون حرکت، حرکت `opening` با `created_by=None` می‌سازد (idempotent)؛ اصلاح موجودی فقط مدیر با علت اجباری؛ گزارش‌های فروش/موجودی/بدهکاران رستری و مسیرهای `inventory/` با خروجی CSV/XLSX؛ مدل‌های `DistributorInvoice` و `DistributorPayment` (مایگریشن `commerce/0004`) با صدور تکرارپذیر صورت‌حساب، ثبت پرداخت با سقف مانده و به‌روزرسانی خودکار `payment_status` (با احتساب اعتبار مرجوعی‌های تأییدشده)، فهرست صورت‌حساب/پرداخت‌ها برای شرکت پخش و صورت‌حساب‌های کافه در `procurement/invoices/`، گزارش‌های فروش/موجودی/مانده‌های سررسیدگذشته توزیع‌کننده با خروجی CSV/XLSX؛ اصلاح امضای اکشن‌های `CafeProcurementViewSet` برای پذیرش `cafe_slug` و افزودن ردیف لحظه‌ای گزارش/خروجی.
19. فاز تکمیلی بخش ۴ یادداشت‌های ERD (مایگریشن‌های `cafes/0028`، `roasteries/0017`، `accounts/0006`): ترتیب نمایش محصولات منو (`CafeProduct.sort_order` با ترتیب `sort_order, id` در فهرست مدیر و منوی عمومی)؛ نگه‌داشتن واحد نمایشی بستهٔ رستری (`display_quantity`/`display_unit`، برچسب `package_size_display()` در سریالایزرها/سبد/سفارش/گزارش انبار)؛ قواعد پرداخت رستری (`PaymentMethod`: `cash-on-delivery`/`online`، `PaymentStatus`: `unpaid`/`paid`/`refunded`، اعتبارسنجی `payment_method` در ثبت سفارش و اکشن مدیر `POST /roastery/orders/<id>/payment/` با نقشهٔ انتقال `unpaid → paid → refunded`، رد پرداخت سفارش لغوشده و no-op بودن تکرار همان وضعیت)؛ روش ارسال `pickup` با هزینهٔ صفر اجباری و بدون نیاز به نشانی در ثبت سفارش؛ تأیید/رد نظرها (`pending/approved/rejected`) و پاسخ رستری (`reply`/`replied_at`) با میانگین فقط از نظرهای `approved`، مسیرهای `/roastery/reviews/...` و اجازهٔ پاسخ فقط برای نظر `approved`؛ پروفایل مشتری (`birth_date`، `latitude`/`longitude` با قیدهای بازه و مسیر `GET/PATCH /customer/profile/` که `GET` ردیف نمی‌سازد و فقط `PATCH`/افزودن به سبد ردیف را می‌سازد)؛ و پاک‌سازی فایل تصاویر قدیمی هنگام جایگزینی/حذف (`apps/upload_cleanup.py` با `transaction.on_commit`، احترام به `update_fields` و حفظ فایل دارای ارجاع دیگر). صفحه‌بندی فهرست سفارش‌های کافه به‌صورت عمدی استاندارد DRF نگه داشته شد.
20. تغییرات پس از تست: ایمیل اختیاری یکتای کاربران (`accounts/0007`)؛ صندوق خروجی پیامک `SmsMessage` (`notifications/0001`) و دعوت همکاری کارمند کافه با لینک، متن پیامک، اطلاعات دعوت و ثبت‌نام/ورود در `/auth/accept-invite/`؛ افزودن `instagram_url`/`website_url` به رستری و تبدیل `RoasteryProduct.coffee_type` به enum (`roasteries/0019`).
21. تأیید پیامکی ثبت‌نام و اتصال درخواست همکاری به کاربر (`accounts/0008`، `notifications/0002`، `cafes/0031`، `roasteries/0020`): ثبت‌نام دیگر بلافاصله کاربر و توکن نمی‌سازد؛ با `POST /auth/register/` چالش کوتاه‌مدت (`RegistrationChallenge`؛ کد ۴ رقمی هش‌شده، اعتبار ۵ دقیقه، حداکثر ۵ تلاش، کد یک‌بارمصرف) ساخته و پیامک با `purpose=registration_otp` در صندوق خروجی ثبت می‌شود؛ `POST /auth/register/verify/` کاربر با `role=user` را می‌سازد و توکن می‌دهد و `POST /auth/register/resend/` پس از ۶۰ ثانیه کد تازه می‌فرستد. درخواست همکاری کافه/رستری فقط برای کاربر واردشده پذیرفته می‌شود، `applicant` به کاربر متصل می‌گردد و `GET .../partnership-requests/me/` آخرین درخواست کاربر را برمی‌گرداند؛ تأیید مدیر کاربر متصل را مدیر/مالک می‌کند و فقط برای درخواست‌های قدیمی بدون `applicant` به تطبیق شماره برمی‌گردد.

آمار سلامت (۲۰۲۶-۱۲-۲۱): `manage.py check` بدون خطا، `makemigrations --check --dry-run` بدون تغییر؛ اجرای کامل `manage.py test --noinput` با ۵۵۹ تست سبز در حدود ۸۴۰ ثانیه (بدون هشدار `min_value` در DRF). تست‌ها حتماً با `--noinput` اجرا شوند تا پرسش دیتابیس تست پیش نیاید. مایگریشن‌های موجود در کد: `accounts/0001..0007` (0005 `tokens_revoked_at`؛ 0006 تاریخ تولد و مختصات مشتری؛ 0007 ایمیل اختیاری یکتا و نرمال‌سازی ایمیل‌های قبلی)، `notifications/0001` (صندوق خروجی `SmsMessage`)، `leads` و `marketplace` اولیه، `cafes/0001..0029` (0022 شامل `DigitalMenuPublication` و `active_publication`؛ 0023 مایگریشن داده‌ای backfill منوهای منتشرشده با نسخهٔ اصلی؛ 0024 قیدهای کیفیت ردیف رسید خرید؛ 0025 فیلد `due_date` رسید خرید؛ 0026 مکمل backfill نسخهٔ فعال منو؛ 0027 مدل‌های `RecipeImportJob`/`RecipeImportRow`؛ 0028 `CafeProduct.sort_order`؛ 0029 بازسازی snapshot انتشارهای فعال بک‌فیل‌شده)، `commerce/0001..0004` (0003 مدل‌های مرجوعی توزیع‌کننده؛ 0004 صورت‌حساب و پرداخت توزیع‌کننده)، `roasteries/0001..0019` (0016 دفتر گردش موجودی رستری؛ 0017 واحد نمایشی بسته، پرداخت/pickup سفارش و تأیید/پاسخ نظرها همراه backfill داده‌های قبلی؛ 0018 backfill حرکت `opening` برای بسته‌های قدیمی دارای موجودی؛ 0019 اینستاگرام/وب‌سایت رستری و تبدیل `coffee_type` به enum همراه نگاشت داده‌های قبلی)، `finance/0001..0003` (0003 برای بازگشایی دوره و اتصال سند اصلاحی؛ و `token_blacklist`).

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
| `DEV_SESSION_AUTH` | فعال‌سازی ورود سشن توسعه (`POST /auth/session-login/`) | `0` (فقط برای توسعه با `1` فعال کنید) |
| `DJANGO_ALLOWED_HOSTS` | دامنه‌های مجاز، جداشده با کاما | `localhost,127.0.0.1` |
| `POSTGRES_DB`، `POSTGRES_USER`، `POSTGRES_PASSWORD`، `POSTGRES_HOST`، `POSTGRES_PORT` | اتصال دیتابیس | — |
| `CORS_ALLOWED_ORIGINS` | مبدأهای مجاز فرانت، جداشده با کاما | `http://localhost:5173,http://127.0.0.1:5173` |
| `LEADS_THROTTLE_RATE` | محدودیت ثبت لید | `20/hour` |
| `PARTNERSHIP_REQUESTS_THROTTLE_RATE` | محدودیت درخواست همکاری رستری | `10/hour` |
| `CAFE_PARTNERSHIP_REQUESTS_THROTTLE_RATE` | محدودیت درخواست همکاری کافه | `10/hour` |
| `AUTH_LOGIN_THROTTLE_RATE` | محدودیت ورود | `10/min` |
| `AUTH_REGISTER_THROTTLE_RATE` | محدودیت شروع ثبت‌نام | `5/hour` |
| `AUTH_REGISTER_VERIFY_THROTTLE_RATE` | محدودیت تأیید کد ثبت‌نام | `10/min` |
| `AUTH_REGISTER_RESEND_THROTTLE_RATE` | محدودیت ارسال دوبارهٔ کد ثبت‌نام | `5/hour` |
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
    cafes/           کافه: مدل‌ها، سرویس‌ها، ویوهای فضای کاری/عمومی/ادمین + public_urls.py (مسیر عمومی قرارداد منو)
    commerce/        کالای مرجع کاتالوگ، شرکت‌های پخش و سفارش تأمین کافه (cafe_urls.py برای مسیرهای کافه)
    finance/         حسابداری دوطرفه: دوره مالی، سرفصل، سند، تسویه و گزارش‌های مالی کافه
  .venv/
  .env               (ایگنور شده)
  requirements.txt
docs/                مستندهای پروژه (شامل نسخهٔ مخزن ERD و یادداشت‌های طراحی)
```

### اتصال ریشه‌ها در `config/urls.py` (بدون پیشوند مشترک `api/v1`)

| ریشه | اپ | توضیح |
|---|---|---|
| `/admin/partnership-requests/...` و `/admin/cafe-partnership-requests/...` | `roasteries.admin_urls`، `cafes.admin_urls` | **قبل از** `admin.site.urls` قرار می‌گیرند؛ وگرنه ادمین جنگو آن‌ها را می‌بلعد |
| `/admin/` | پنل ادمین جنگو | |
| `/auth/...` | `accounts.urls` | ثبت‌نام تأییدپیامکی (`register/`، `register/verify/`، `register/resend/`)/ورود/توکن/پروفایل و `POST /auth/accept-invite/` (پذیرش دعوت کارمند کافه) |
| `/roastery/...` | `roasteries.urls` | کارتابل رستری |
| `/cafe/...` | `cafes.urls` + `commerce.cafe_urls` + `finance.urls` | کارتابل کافه، منوی عمومی، تأمین کافه از شرکت‌های پخش و مالی/حسابداری کافه |
| `/public/...` | `cafes.public_urls` | مسیر عمومی قرارداد منوی دیجیتال: `GET /public/cafes/<slug>/menu/` (بدون ورود) |
| `/commerce/...` | `commerce.urls` | کاتالوگ مرجع کالا و کارتابل شرکت پخش |
| `/market/...` | `roasteries.public_urls` + `buyer_urls` | بازار عمومی و خرید خریدار |
| `/marketplace/...` | `marketplace.urls` | مسیرهای قدیمی محصول/تأمین‌کننده |
| `/leads/` | `leads.urls` | ثبت لید عمومی |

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
- `CustomUser`: `AbstractUser` + `email` اختیاری (قالب معتبر، ذخیرهٔ trim/lowercase، یکتای شرطی غیرخالی با قید `uq_user_email_nonempty` روی `lower(email)`) + `phone` + زمان‌ها.
- `Customer`: پروفایل خریدار؛ `user` یک‌به‌یک (`PROTECT`)، `province`، `city`، `postal_code`، `default_address`، `birth_date` اختیاری و `latitude`/`longitude` اعشاری `(9,6)` اختیاری (قیدهای `chk_customer_latitude_range` و `chk_customer_longitude_range`؛ در API باید با هم ثبت شوند). خواندن/ویرایش پروفایل با `GET/PATCH /customer/profile/` برای کاربر واردشده؛ `GET` هرگز ردیف `Customer` نمی‌سازد (برای کاربر بدون پروفایل مقادیر پیش‌فرض با `id=null`) و ردیف فقط با `PATCH` یا نخستین افزودن به سبد ساخته می‌شود.

### `leads` (قدیمی)
- `Lead`: `name`، `phone`، `role` (`cafe/supplier/roastery`)، `status` (`new/contacted/archived`).

### `marketplace` (قدیمی/موازی)
- `Supplier`، `Category`، `Product` (`price` به تومان، `PositiveBigIntegerField`). فقط مسیرهای خواندن عمومی فعال است.

### `roasteries` (۱۱ جدول)
- `Roastery`: `owner` چند‌به‌یک (یک حساب می‌تواند مالک چند رستری باشد، `related_name="owned_roasteries"`)، `slug` یونیک یونیکد و فقط‌خواندنی، وضعیت `pending/active/rejected/suspended`، فیلدهای `province`/`address_text`/تماس/معرفی/آواتار و `instagram_url`/`website_url` اختیاری (نشانی بدون طرحواره با `https://` نرمال می‌شود)؛ `mobile_phone` در API اجباری است. رستری در وضعیت `active` کامل کار می‌کند.
- `RoasteryEmployee`: `user` چند‌به‌یک (یک کاربر می‌تواند در چند رستری عضو باشد، `related_name="roastery_memberships"`؛ یکتایی فقط روی `(roastery, user)`)، نقش `admin/employee`، `is_active`. نوشتن فقط `admin`. تأیید درخواست همکاری برای کاربری که مغازه یا عضویت دیگری دارد پذیرفته می‌شود. برای کاربر با یک عضویت فعال، رستری خودکار انتخاب می‌شود؛ برای چند عضویت فعال باید هدر `X-Roastery-Slug` با اسلاگ رستری موردنظر فرستاده شود (بدون هدر ۴۰۰ و هدر غیرمرتبط با عضویت‌های کاربر ۴۰۳).
- `RoasteryProduct`: وضعیت انتشار `draft/published/archived`؛ انتشار فقط وقتی رستری `active` است («تا تأیید رستری، انتشار محصول مجاز نیست.»)؛ `coffee_type` enum اختیاری (`arabica/robusta/blend`)، `roast_level` (`light/medium/medium_dark/dark`)، `origin_type` (`single_origin/blend`)، `roasted_at` نباید بعد از امروز باشد؛ `product_code` خالی به NULL تبدیل می‌شود (برای مجاز بودن چند محصول بدون کد با قید یونیک `(roastery, product_code)`)؛ ایندکس `(roastery, publication_status)`.
- `RoasteryProductVariant`: `quantity`، `unit`، `price`، `stock_quantity`، `is_active`، اتصال اختیاری `catalog_item` به کالای مرجع هم‌بعد (گرم/کیلوگرم و میلی‌لیتر/لیتر؛ جرم↔حجم رد می‌شود) و رد کالای مرجع غیرفعال؛ پاسخ API شامل `catalog_item_name` و `catalog_item_unit` است؛ کیلو/لیتر در `save()` به گرم/میلی‌لیتر تبدیل می‌شوند و قید دیتابیس فقط `gram/milliliter` را می‌پذیرد؛ یونیک `(product, quantity, unit)`؛ قیدهای غیرمنفی قیمت و موجودی؛ `display_quantity`/`display_unit` اختیاری مقدار/واحد انتخابی کاربر را برای نمایش نگه می‌دارد (در `save()` هنگام تغییر اندازه به‌روز می‌شود) و برچسب بسته در سبد/سفارش/گزارش‌ها با `package_size_display()` ساخته می‌شود.
- `RoasteryShippingMethod`: `courier/post/pickup`، `shipping_cost >= 0` (برای `pickup` باید صفر باشد)، `is_active`.
- `RoasteryPurchaseOrder`: (در ادامه) `payment_method` ثابت `cash-on-delivery/online` (پیش‌فرض `cash-on-delivery`) و `payment_status` ثابت `unpaid/paid/refunded` (پیش‌فرض `unpaid`)؛ روش `pickup` استان/شهر/نشانی را اختیاری می‌کند و هزینهٔ ارسال آن در ثبت سفارش صفر اجباری است.
- `RoasteryPartnershipRequest`: `pending/approved/rejected` + قید حالت تصمیم (تأیید = رستری ساخته‌شده + بازبین + زمان؛ رد = بدون رستری + بازبین + زمان).
- `RoasteryCart`: برای هر (رستری، خریدار) فقط یک سبد `active` (قید یونیک شرطی)؛ وضعیت `active/converted/abandoned`.
- `RoasteryCartItem`: یونیک (سبد، واریانت)؛ قیمت لحظهٔ افزودن ذخیره می‌شود و در تسویه دوباره اعتبارسنجی می‌شود.
- `RoasteryPurchaseOrder`: وضعیت `registered/processing/shipped/delivered/cancelled`؛ اسنپ‌شات روش ارسال و آدرس و مبالغ؛ `inventory_deducted_at`/`inventory_returned_at`؛ اتصال یکتای `purchase_receipt` به رسید خرید کافه (هنگام تأیید تحویل توسط کافه از سفارش `delivered`) همراه `received_at`/`received_by`؛ `payment_method` (`cash-on-delivery`/`online`، پیش‌فرض `cash-on-delivery`) و `payment_status` (`unpaid`/`paid`/`refunded`، پیش‌فرض `unpaid`) بسته‌اند؛ `payment_method` نامعتبر در ثبت سفارش رد می‌شود و تغییر `payment_status` فقط با اکشن مدیر `POST /roastery/orders/<id>/payment/` است (بدون اتصال به درگاه) و از انتقال‌های `unpaid → paid → refunded` پیروی می‌کند (`refunded` نهایی، تکرار همان وضعیت no-op، سفارش لغوشده قابل `paid` شدن نیست؛ خطا با کلید `payment_status` و کد ۴۰۰).
- `RoasteryPurchaseOrderItem`: اسنپ‌شات نام محصول، بسته‌بندی (با `package_size_display()`)، قیمت واحد، تعداد، جمع؛ واریانت با `PROTECT`.
- `RoasteryProductReview`: یونیک (محصول، کاربر)؛ امتیاز ۱ تا ۵؛ فقط خریدار با سفارش `delivered` آن محصول و فقط یک‌بار (قاعده در سرویس)؛ `status` (`pending` پیش‌فرض، `approved`، `rejected`)؛ `reply`/`replied_at` با قید `chk_roastery_review_reply_state`؛ فقط نظرهای `approved` در فهرست عمومی و میانگین امتیاز شمرده می‌شوند و ویرایش نظر آن را به `pending` برمی‌گرداند و پاسخ را پاک می‌کند؛ ثبت پاسخ رستری فقط روی نظر `approved` مجاز است.
- پاک‌سازی فایل‌ها: ماژول `apps/upload_cleanup.py` (`register_image_cleanup`) با سیگنال‌ها فایل قدیمی `Cafe.logo`، `CafeProduct.image`، `Roastery.avatar` و `RoasteryProduct.image` را هنگام جایگزینی یا حذف ردیف پاک می‌کند؛ حذف با `transaction.on_commit` انجام می‌شود (rollback فایل را نگه می‌دارد)، فقط فیلدهای واقعاً نوشته‌شده با احتساب `update_fields` بررسی می‌شوند و فایلی که ردیف دیگری هنوز به آن ارجاع دارد حذف نمی‌شود.

قواعد سفارش (در `roasteries/services.py`): ساخت سفارش از سبد اتمیک است، موجودی کسر می‌شود و سبد `converted` می‌شود؛ لغو موجودی را برمی‌گرداند و `inventory_returned_at` می‌زند؛ انتقال وضعیت فقط طبق نقشهٔ `ORDER_STATUS_TRANSITIONS` (ثبت‌شده → در حال آماده‌سازی/لغو، در حال آماده‌سازی → ارسال‌شده/لغو، ارسال‌شده → تحویل‌شده)؛ خریدار فقط تا قبل از شروع آماده‌سازی می‌تواند لغو کند («فقط سفارش ثبت‌شده پیش از شروع آماده‌سازی قابل لغو است.»).

### `cafes` (۴۱ جدول)
- `Cafe`: بدون مالک؛ مدیریت از طریق عضویت. `slug` یونیک یونیکد و فقط‌خواندنی؛ `brand_color` هگز اعتبارسنجی‌شده؛ `province`، `landline_phone` و `mobile_phone` (اجباری در API)؛ `tax_rate` اعشاری `(5,2)` با پیش‌فرض ۰ و قید `chk_cafe_tax_rate_range` (بین ۰ تا ۱۰۰)؛ `status` چهارحالته `pending/active/rejected/suspended` جای `is_active` (تصمیم پلتفرم، از API خواندنی).
- `DigitalMenuSettings`: یک‌به‌یک با کافه؛ `theme` (`minimal/classic/modern/editorial`)، `appearance` (`light/dark/system`)، `show_images`، `show_prices`، `show_unavailable`، `is_published` (پیش‌فرض False)، `ordering_enabled`، `qr_mode` (`single/per_table`)، `require_table_number`، `qr_color_mode` (`black/brand/custom`)، `qr_custom_color`، `qr_background_mode` (`transparent/black/white/brand/custom`)، `qr_custom_background`، `complementary_color` و `active_publication` (FK به `DigitalMenuPublication` با `SET_NULL`). رنگ‌ها هگز با `RegexValidator`؛ رنگ دلخواه QR هنگام ذخیره باید روشنایی نسبی حداکثر ۰٫۴۸ داشته باشد (در غیر این صورت خطای ۴۰۰ روی `qr_custom_color`) و کنتراست نهایی هنگام تولید PNG هم کنترل می‌شود.
- `DigitalMenuPublication`: نسخهٔ تغییرناپذیر منوی هر کافه؛ `version` افزایشی از ۱ با یکتایی `(cafe, version)` (`uq_digital_menu_publication_version`)، `published_at`، `published_by` (`SET_NULL`)، `note`، `snapshot` JSON (خروجی کامل `PublicCafeMenuSerializer` در لحظهٔ انتشار)، `scan_count` و `created_at`. مسیرهای عمومی منو (`/cafe/<slug>/menu/`، `/cafe/qr/<qr_token>/` و `/public/cafes/<slug>/menu/`) فقط از نسخهٔ فعال سرو می‌کنند و در نبود آن ۴۰۴ «منوی این کافه منتشر نشده است.» می‌دهند؛ هر سه از throttle `cafe-qr` استفاده می‌کنند و دو مسیر غیر QR احراز هویت را نادیده می‌گیرند. مایگریشن داده‌ای `0023` (نسخهٔ اصلی) و مکمل `0026` برای کافه‌های منتشرشده/بدون تنظیمات نسخهٔ فعال (با `last + 1` در صورت وجود تاریخچه) می‌سازند و مایگریشن داده‌ای `0029` snapshot انتشارهای فعال بک‌فیل‌شده (`published_by=None`) را با حذف محصولات دستهٔ غیرفعال و ترتیب `sort_order, id` بازسازی می‌کند (snapshotهای دستی دست‌نخورده). تنظیمات، پیش‌نمایش، انتشار، لغو انتشار و آمار فقط برای نقش مدیر کافه است. `PATCH settings` اتمیک است؛ تغییر `is_published` به انتشار/لغو نسخه‌دار نگاشت می‌شود، خطای انتشار کل تغییر را برمی‌گرداند، و ردیف ناسازگار `is_published=True` بدون نسخهٔ فعال با اولین PATCH نسخهٔ ۱ می‌گیرد. ثبت سفارش عمومی فقط با وجود نسخهٔ فعال ممکن است.
- `CafeEmployee`: کاربر می‌تواند عضو چند کافه باشد (چند‌به‌یک)؛ نقش `manager/cashier/employee/accountant`؛ یونیک (کافه، کاربر). **نوشتن فقط `manager`**؛ قرائت برای همهٔ اعضای فعال. قاعدهٔ «حداقل یک مدیر» با `ensure_not_last_manager` (آخرین مدیر حذف/غیرمدیر نمی‌شود).
- `CafeEmployeeInvitation`: دعوت عضویت با `membership`، `token_hash` یکتای ۶۴ کاراکتری، وضعیت `pending/accepted/revoked/expired`، `expires_at` (اعتبار ۷ روز)، `accepted_at` و `created_by`؛ یکتایی شرطی یک دعوت `pending` برای هر عضویت (`uq_pending_invitation_per_membership`). ساخت/ارسال مجدد دعوت پیامک با متن دعوت و لینک `{FRONTEND_BASE_URL}/invite/{token}` را در صندوق خروجی ثبت می‌کند و توکن/لینک یک بار در پاسخ API هم می‌آید.
- `SmsMessage` (اپ `notifications`): صندوق خروجی پیامک با `phone`، `body`، `purpose` (`cafe_employee_invitation`)، `status` (`queued/sent/failed`، پیش‌فرض `queued`)، `metadata` JSON، `error` و زمان‌ها. سرویس واقعی پیامک هنوز وصل نیست؛ `queue_sms` فقط ردیف می‌سازد و لاگ می‌کند.
- `CafeEmployeeActivity`: سوابق عملیات کارمند با `membership`، `actor`، `action` (`invited/invitation_resent/invitation_accepted/role_changed/deactivated/reactivated/removed/sessions_revoked`)، `details` JSON و `created_at`؛ فهرست فقط برای مدیر.
- `CafeTable`: `table_number` یونیک در هر کافه؛ `capacity` اختیاری؛ `qr_token` UUID یونیک (فقط خواندنی)؛ حذف = غیرفعال‌سازی (`deactivate_table`). آدرس QR: `<FRONTEND_BASE_URL>/menu/<slug>?tableToken=<qr_token>`.
- `CafePartnershipRequest`: مثل همتای رستری با قید حالت تصمیم؛ شمارهٔ تماس با نرمال‌ساز موبایل ایران (`normalize_iran_mobile`).
- `ProductCategory`: نام یونیک در هر کافه (قید + اعتبارسنجی صریح)؛ `sort_order`؛ `is_active`؛ حذف فقط وقتی محصولی ندارد (`ensure_category_has_no_products` با پیام «این دسته‌بندی محصول دارد؛ ابتدا محصول‌های آن را جابه‌جا یا بایگانی کنید.»).
- `CafeProduct`: وضعیت `draft/published/unavailable/archived` با برچسب «موقتاً ناموجود» برای `unavailable`؛ دسته اختیاری (`PROTECT`)؛ قیمت `Decimal(14,2) >= 0`؛ `image`؛ `recipe_version` با پیش‌فرض ۱ (با هر تغییر رسپی افزایش می‌یابد)؛ `sort_order` (پیش‌فرض ۰؛ ترتیب نمایش `sort_order, id` در فهرست مدیر و منوی عمومی)؛ حذف = بایگانی (`archive_product`).
- `Addon`: وضعیت `active/inactive`؛ قیمت ثابت `Decimal(14,2)` با پیش‌فرض ۰ (یعنی رایگان)؛ `recipe_version` با پیش‌فرض ۱؛ حذف = غیرفعال‌سازی (`deactivate_addon`).
- `CafeProductAddon`: یونیک (محصول، افزودنی)؛ قاعدهٔ هم‌کافه بودن در سریالایزر («این افزودنی متعلق به این کافه نیست.»).
- `CompanionGroup`، `CompanionGroupOption`، `CafeProductCompanionGroup`: گروه همراه‌غذا در سطح کافه با `min_select` (پیش‌فرض ۰) و `max_select` (حداقل ۱)، گزینه‌ها فقط از افزودنی‌های فعال همان کافه، و اتصال گروه به محصول؛ حذف گروه = غیرفعال‌سازی؛ اعتبارسنجی انتخاب فقط روی گزینه‌های فعالِ متصل به همان محصول و با سقف‌گذاری روی تعداد گزینه‌ها.
- `CafeCart`، `CafeCartItem`، `CafeCartItemAddon`: سبد مهمان سروری با `session_token` و `table` اجباری؛ افزودنی هر خط با قیمت لحظهٔ انتخاب؛ انقضای سبد با `CAFE_CART_EXPIRY_HOURS` و سقف سبد فعال هر میز با `CAFE_TABLE_MAX_ACTIVE_CARTS`.
- `CafeOrder`، `CafeOrderItem`، `CafeOrderItemAddon`: سفارش با ماشین وضعیت `CAFE_ORDER_STATUS_TRANSITIONS` در `cafes/services.py`: `pending_approval` (پیش‌فرض، «در انتظار تأیید صندوق») → `registered` یا `rejected`؛ `registered` → `preparing` یا `cancelled`؛ `preparing` → `served` یا `cancelled`؛ `served/cancelled/rejected` پایانی. تأیید/رد و پرداخت با مدیر یا صندوق‌دار؛ تغییر وضعیت فقط مدیر؛ `payment_status` `unpaid/paid`.
- `CafeInvoice`، `CafeInvoiceItem`، `CafeInvoiceItemAddon`: فاکتور POS دستی یا حاصل تأیید سفارش مهمان؛ `discount_type/value/total`، `tax_total` (سهم مالیات داخل جمع: `round(after_discount * tax_rate / (100 + tax_rate))`)، `total_price = after_discount`؛ `recipe_version` روی ردیف و افزودنی؛ اتصال اختیاری به `shift`؛ ترتیب قفل تراکنش‌های مالی سفارش←فاکتور←شیفت.
- `CafeInvoiceItemIngredient`: snapshot مصرف مواد اولیهٔ هر ردیف با `quantity` کل دستور و `unit_cost` فروزن (بهای میانگین موزون زمان فروش) با قید غیرمنفی.
- `CafeInvoiceRefund`، `CafeInvoiceRefundItem`: مرجوعی کامل/جزئی فاکتور پرداخت‌شده با سقف تعداد هر ردیف و الزام شیفت باز (اگر فاکتور به شیفت وصل باشد)؛ `refunded_quantity` روی ردیف فاکتور؛ بازگشت انبار و سند مالی/بهای تمام‌شده.
- `CafeIdempotencyRecord`: پاسخ ذخیره‌شدهٔ هر `Idempotency-Key` در هر کافه (کلید یکتای `cafe` + `key`) برای ساخت/ابطال رسید خرید و عملیات فاکتور.
- `Ingredient`: مواد اولیه با واحد `gram/kilogram/milliliter/liter/piece`، موجودی، آستانه هشدار، `average_cost` میانگین موزون، اتصال اختیاری به `catalog_item` با اعتبارسنجی هم‌بعدی و تبدیل خودکار واحد در دریافت سفارش توزیع‌کننده؛ حذف = غیرفعال‌سازی.
- `ProductRecipeItem`، `AddonRecipeItem`: خطوط دستور تهیهٔ محصول/افزودنی با `quantity > 0`؛ با هر تغییر، `recipe_version` والد افزایش می‌یابد.
- `InventoryTransaction`: دفتر تغییرناپذیر گردش انبار با انواع `purchase/purchase_return/order_deduction/order_return/invoice_deduction/refund_return/adjustment/waste`.
- `Supplier`، `PurchaseReceipt`، `PurchaseReceiptItem`: تأمین‌کننده و رسید خرید دستی با ردیف‌های snapshot و وضعیت `active/voided`؛ ورود اتمیک انبار و بهای میانگین موزون؛ ابطال با `purchase_return` و بازگشت موجودی؛ اتصال یکتای `purchase_receipt` به سفارش توزیع‌کننده یا سفارش رستری تحویل‌شده.
- `ExpenseCategory`، `Expense`: دسته و هزینهٔ عملیاتی با وضعیت `active/voided` و اطلاعات ابطال بدون حذف؛ نوشتن مدیر یا حسابدار.
- `CafeShift`: شیفت صندوق‌دار با وضعیت `open/closed/finalized`، موجودی اولیه/شمارش‌شده، مغایرت نقدی و اطلاعات تسویه؛ بستن با صندوق‌دار همان شیفت یا مدیر؛ نهایی‌سازی فقط مدیر؛ شیفت بسته/نهایی تغییرناپذیر.
- `MenuPriceProposal`: پیشنهاد بازبینی قیمت محصول/افزودنی پس از تغییر میانگین بهای ماده در رسید خرید؛ `target_type`، `cafe_product`/`addon`/`ingredient`/`purchase_receipt`، مبالغ قبلی/جدید هزینه و قیمت فعلی/پیشنهادی، وضعیت `pending/reviewed/dismissed`، `note`، `reviewed_by/reviewed_at`؛ بررسی/رد فقط مدیر و بدون تغییر خودکار قیمت؛ قیدهای هدف/مبالغ/بازبینی و یکتایی پیشنهاد `pending` برای هر محصول/افزودنی.
- `CafePaymentMethod`: فعال/غیرفعال‌کردن چهار روش ثابت `cash/card/card_to_card/online` با یکتایی `(cafe, code)`؛ پیش‌فرض همه فعال؛ انتخاب روش غیرفعال در پرداخت/تسویهٔ جدید رد می‌شود.
- `CafeOperationalSettings`: یک‌به‌یک با کافه؛ `timezone` (پیش‌فرض `Asia/Tehran`)، `allow_negative_stock` (پیش‌فرض فعال) و `allow_discounts` (پیش‌فرض فعال) با اعمال واقعی در کسر انبار و ثبت تخفیف فاکتورها.

منوی عمومی (`public_menu` در `cafes/services.py`): فقط کافهٔ `active`؛ دسته‌های فعال با ترتیب `sort_order,id`؛ محصولات `published` و `unavailable` (دومی با `is_orderable=false` تا منو ناپدید نشود)؛ محصولات بدون دسته در `uncategorized_products`؛ دستهٔ خالی یا غیرفعال در خروجی نیست؛ فقط افزودنی‌های `active` ارائه می‌شوند. خروجی عمومی از snapshot نسخهٔ فعال ساخته می‌شود و پیش‌نمایش مدیر (`digital-menu/preview/`) منوی زندهٔ فعلی را نشان می‌دهد.

### `commerce` (۱۱ جدول)
- `CatalogItem`: کالای مرجع مشترک با `name`، `normalized_name` (در `save()`)، `sku`، `barcode`، `kind` (`ingredient/packaged/equipment/other`)، `category`، `base_unit` (`gram/kilogram/milliliter/liter/piece`)، `description`، `image`، `is_active`؛ یونیک `(normalized_name, base_unit)` و یونیک شرطی `barcode`. خواندن برای کاربران وارد؛ ساخت/ویرایش/غیرفعال‌سازی فقط staff پلتفرم؛ `DELETE` فقط `is_active=False` می‌کند و تغییر `base_unit` کالای دارای اتصال ممنوع است؛ نام یا بارکد تکراری ۴۰۰ می‌دهد.
- `Distributor`: شرکت پخش با `owner_user`، `name`، `slug` یونیک (در `save()` با `slugify(allow_unicode=True)`)، `city/province/address/phone`، `status` (`pending/active/suspended/rejected`).
- `DistributorEmployee`: عضویت کاربر در شرکت پخش با نقش `owner/sales/warehouse/delivery` و `is_active`؛ یونیک `(distributor, user)`.
- `DistributorProduct`: کالای قابل عرضهٔ شرکت با `catalog_item`، `sku`، `package_label`، `base_quantity` (پیش‌فرض ۱)، `price`، `stock_quantity`، `reserved_quantity`، `low_stock_threshold`، `minimum_order_quantity` (پیش‌فرض ۱)، `is_active`؛ قیدهای غیرمنفی و `reserved <= stock`؛ یونیک `(distributor, sku)`.
- `DistributorPriceHistory`: تاریخ تغییر قیمت با `previous_price`، `new_price`، `effective_at`، `changed_by`، `note` و زمان؛ قید غیرمنفی.
- `DistributorOrder`، `DistributorOrderItem`: سفارش خرید کافه از شرکت پخش با شمارهٔ یکتا، `idempotency_key` شرطی، وضعیت `pending/accepted/processing/shipped/delivered/cancelled`، `payment_status` (`unpaid/partial/paid`)، مبالغ `subtotal/shipping_fee/total`، تاریخ تحویل/آدرس/یادداشت، اتصال یکتای `purchase_receipt` و زمان‌های `received/accepted/shipped/delivered/cancelled`؛ اقلام snapshot نام/قیمت/بسته‌بندی با یونیک `(order, product)`.
- `DistributorOrderEvent`: رویداد تغییر وضعیت سفارش با `from_status/to_status`، `actor` و `note`.
- `DistributorInventoryMovement`: دفتر گردش موجودی/رزرو کالای شرکت با `movement_type` (`opening/adjustment/reservation/release/shipment/return`)، دلتای غیرصفر موجودی/رزرو، مقادیر پس از تغییر، `reference` و `created_by`.

### `finance` (۵ جدول)
- `FiscalPeriod`: دورهٔ مالی دستی هر کافه با نام یکتا، بازهٔ `start_date/end_date` معتبر، وضعیت `open/closed`، `closed_at/closed_by`، `reopened_at/reopened_by/reopen_reason` (بازگشایی کنترل‌شده با دلیل الزامی)؛ ثبت سند جدید با تاریخ داخل دورهٔ بسته رد می‌شود؛ بستن دوره سند اختتامیه خودکار می‌سازد و بازگشایی آن سند اختتامیه را برمی‌گرداند؛ بازگشایی وقتی دورهٔ بستهٔ بعدی وجود دارد مجاز نیست.
- `LedgerAccount`: سرفصل حساب با `code` یکتا در کافه، `name`، `account_type` (`asset/liability/equity/revenue/expense`)، `is_system` و `is_active`؛ سرفصل‌های سیستمی با `ensure_accounts` ساخته می‌شوند؛ سرفصل‌های سیستمی فقط‌خواندنی‌اند و سرفصل‌های غیرسیستمی از API مدیریت می‌شوند.
- `JournalEntry`، `JournalLine`: سند دوطرفهٔ متوازن با `entry_number` یکتا در کافه، `source_type/source_id` با یکتایی شرطی برای منبع‌های غیر `manual`، `entry_date`، `status` (`posted/reversed`)، `reversal_of` یک‌به‌یک و `replaces` برای اتصال سند اصلاحی به سند اصلی؛ هر خط فقط یک طرف بدهکار یا بستانکار مثبت دارد، مبالغ غیرمنفی و اطلاعات طرف اختیاری (`party_type`: `supplier/customer/distributor/other`، `party_id`، `party_label`). منابع سند: `invoice`، `invoice_cogs`، `refund_cogs`، `void_cogs`، `refund`، `expense`، `purchase_receipt`، `settlement`، `reversal`، `manual`.
- `FinanceSettlement`: تسویهٔ کامل/جزئی با `direction` (`payable/receivable`)، طرف حساب، `amount > 0`، `payment_method` (`cash/bank/card/other`)، `reference`، `idempotency_key` شرطی در کافه، اتصال یک‌به‌یک به `journal_entry` و `created_by`.
- گزارش‌های خلاصهٔ مالی، تراز آزمایشی، سود و زیان، ترازنامه، دفتر کل، ماندهٔ طرف‌ها و سندها/تسویه‌ها از همین جدول‌ها خوانده می‌شوند.

### جدول‌های ERD که هنوز پیاده نشده‌اند
همهٔ ۷۲ جدول ERD پیاده شده‌اند؛ تنها `Article` هنوز مدل و مایگریشن ندارد. `Recipe` در قالب `ProductRecipeItem`/`AddonRecipeItem` و انبار/خرید کافه در فازهای ۴ تا ۷ پیاده شده‌اند. جزئیات کامل در `docs/marketplace_erd_v2_notes_fa.md` آمده است.

---

## ۷. سطح API فعلی (همه بدون پیشوند `api/v1`)

اعتبارسنجی: هدر `Authorization: Bearer <access>`؛ تازه‌سازی با `POST /auth/refresh/`؛ در توسعه `POST /auth/session-login/` سشن می‌سازد.

### احراز هویت و کاربران — ریشه `/`
| متد و مسیر | دسترسی | کار |
|---|---|---|
| `POST /auth/` و `POST /auth/register/` | عمومی + throttle | شروع ثبت‌نام با `username`، `phone` اجباری (موبایل ایران، نرمال‌شده به `09xxxxxxxxx`)، `password` و `email` اختیاری (نرمال‌شده و یکتا)؛ `password_confirm` اختیاری است. کاربر ساخته نمی‌شود و کد ۴ رقمی به صندوق `SmsMessage` (`purpose=registration_otp`) می‌رود؛ خروجی ۲۰۱ `{challenge_id, phone, masked_destination, expires_in, next_step: "otp", detail}` (کد در پاسخ API نیست) |
| `POST /auth/register/verify/` | عمومی + throttle | تأیید ثبت‌نام با `{challenge_id, code}` (ارقام فارسی هم پذیرفته می‌شود)؛ کد ۵ دقیقه اعتبار، حداکثر ۵ تلاش و یک‌بارمصرف است؛ در صورت موفقیت کاربر با `role="user"` ساخته می‌شود و `{access, refresh, user, detail}` (۲۰۰؛ `user` شامل `role`) برمی‌گردد |
| `POST /auth/register/resend/` | عمومی + throttle | `{challenge_id}`؛ پس از ۶۰ ثانیه از ارسال قبلی کد تازه با اعتبار و شمارندهٔ تلاش نو صادر و کد قبلی باطل می‌شود؛ خروجی مانند شروع ثبت‌نام |
| `POST /auth/login/` | عمومی | ورود با نام کاربری **یا** شماره موبایل (فقط پس از تأیید ثبت‌نام) |
| `GET /auth/accept-invite/<token>/` | عمومی + throttle | جزئیات دعوت کافه (`cafe`, `role`, `role_display`, `phone`, `expires_at`, `mode`: `register`/`login`) برای صفحهٔ ثبت‌نام یا ورود |
| `POST /auth/accept-invite/` | عمومی + throttle | پذیرش دعوت عضویت کافه با `token`: شمارهٔ جدید `username`، `password` و `email` اختیاری ثبت می‌کند؛ حساب موجود `username` (نام کاربری/موبایل) و `password` فعلی می‌خواهد؛ خروجی `{access, refresh, user, cafe, detail}` |
| `POST /auth/refresh/` | عمومی | توکن تازه (چرخشی) |
| `POST /auth/logout/` | ورود | بلک‌لیست توکن تازه‌سازی |
| `GET/PATCH /auth/me/` | ورود | پروفایل |
| `GET/PATCH /customer/profile/` | ورود | پروفایل خریدار (`birth_date`، نشانی پیش‌فرض، `latitude`/`longitude` که باید با هم ثبت شوند)؛ `GET` ردیف نمی‌سازد (بدون پروفایل `id=null`)، `PATCH` ردیف را می‌سازد؛ PUT ندارد |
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
| `POST /roastery/orders/<id>/payment/` | فقط مدیر رستری — ثبت `payment_status` (`unpaid`/`paid`/`refunded`) با انتقال‌های مجاز `unpaid → paid → refunded` (تکرار همان وضعیت no-op؛ سفارش لغوشده `paid` نمی‌شود) |
| `GET /roastery/reviews/` و `GET /roastery/reviews/<id>/` | عضو رستری (فیلتر `?status=`) — صف بررسی نظرهای محصولات همان رستری |
| `POST /roastery/reviews/<id>/approve/`، `reject/`، `reply/` | فقط مدیر رستری — تأیید/رد نظر و ثبت پاسخ (`reply` غیرخالی؛ `replied_at` خودکار؛ فقط برای نظر `approved`) |
| `GET /roastery/products/<product_pk>/variants/<id>/stock-movements/` | عضو — گردش موجودی همان بسته |
| `GET /roastery/inventory/` و `GET /roastery/reports/inventory/` | عضو — گزارش موجودی با فیلترهای `low_stock`، `threshold` (پیش‌فرض ۵) و `search`؛ `?export=csv\|xlsx` |
| `GET /roastery/inventory/movements/` | عضو — دفتر گردش موجودی با فیلترهای `variant` و `type` (`opening`/`adjustment`/`sale`/`cancel_return`) |
| `POST /roastery/inventory/<id>/adjustments/` | فقط مدیر — اصلاح موجودی بسته با `delta` عدد صحیح غیرصفر و `note` اجباری |
| `GET /roastery/reports/sales/` | عضو — گزارش فروش بازهٔ شامل `from`/`to` (پیش‌فرض ۳۰ روز) به تفکیک محصول؛ سفارش لغوشده جدا شمرده می‌شود؛ `?export=csv\|xlsx` |
| `GET /roastery/reports/outstanding/` | عضو — سفارش‌های غیرلغو و غیرپرداخت‌شده به تفکیک خریدار (کافه/مشتری)؛ `?export=csv\|xlsx` |
| `POST /roastery/partnership-requests/` | ورود + throttle — ثبت درخواست همکاری رستری با `roastery_name`، `manager_full_name`، `phone`، `city`؛ `applicant` خودکار به کاربر متصل می‌شود؛ هر کاربر فقط یک درخواست `pending` می‌تواند داشته باشد؛ خروجی ۲۰۱ `{request_id, status, detail}` |
| `GET /roastery/partnership-requests/me/` | ورود — آخرین درخواست همکاری رستری خود کاربر `{has_request, request}` (یا `request=null`)؛ `request` شامل `applicant` و پس از تأیید `roastery_slug` است |

### بازار رستری — `/market/`
| متد و مسیر | دسترسی |
|---|---|
| `GET /market/roasteries/` و `GET /market/roasteries/<slug>/` | عمومی (فقط فعال‌ها) |
| `GET /market/roastery-products/` و `<id>/` | عمومی؛ فیلترها: `search`، `roast_level`، `origin_type`، `coffee_type`، `roastery` (شناسه)، `roastery_slug`، `min_price`، `max_price`، `in_stock`، `sort` (`newest/roast/price_asc/price_desc`) |
| `GET/POST /market/roastery-products/<product_pk>/reviews/` | خواندن عمومی (فقط نظرهای `approved` + نظر خودِ کاربر واردشده)؛ نوشتن فقط خریدار تحویل‌گرفته (نظر جدید `pending` می‌شود) |
| `PATCH/DELETE /market/roastery-products/<product_pk>/reviews/<id>/` | صاحب نظر/مدیر (ویرایش، نظر را `pending` و پاسخ را پاک می‌کند) |
| `GET /market/roastery-shipping-methods/` | عمومی (فیلتر با `roastery` یا `roastery_slug`) |
| `GET /market/cart/`، `POST /market/cart/items/`، `PATCH/DELETE /market/cart/items/<id>/` | خریدار وارد 
| `GET/POST /market/orders/`، `GET /market/orders/<id>/`، `POST /market/orders/<id>/cancel/` | خریدار وارد |

### مدیریت سامانه — `/admin/`
| متد و مسیر | دسترسی |
|---|---|
| `GET /admin/partnership-requests/` و `/<id>/`، `POST /admin/partnership-requests/<id>/approve/` و `reject/` | staff؛ تأیید/رد بدون فیلد ورودی؛ مالک = `applicant` درخواست (برای درخواست‌های قدیمی بدون `applicant`: کاربر ثبت‌نام‌شده با شمارهٔ همان درخواست) |
| `GET /admin/cafe-partnership-requests/` و `/<id>/`، `POST /admin/cafe-partnership-requests/<id>/approve/` و `reject/` | staff؛ تأیید/رد بدون فیلد ورودی؛ مدیر = `applicant` درخواست (برای درخواست‌های قدیمی بدون `applicant`: کاربر ثبت‌نام‌شده با شمارهٔ همان درخواست) |
| پنل جنگو برای درخواست‌های همکاری کافه و رستری | اطلاعات فقط‌خواندنی؛ فقط دکمه‌های «قبول درخواست» و «رد درخواست»؛ افزودن و حذف غیرفعال |
| `/admin/` | پنل جنگو |

مدیر سامانه در پنل جنگو و API فقط می‌تواند درخواست همکاری را قبول یا رد کند و هیچ فیلد ورودی دیگری ندارد؛ در پنل جنگو اطلاعات فقط‌خواندنی است و فقط دو دکمهٔ قبول/رد نمایش داده می‌شود. تأیید درخواست، کافه/رستری و عضویت مدیر را برای `applicant` همان درخواست می‌سازد؛ فقط درخواست‌های قدیمی که `applicant` ندارند با تطبیق شمارهٔ موبایل کاربر پیدا می‌شوند و اگر چنین کاربری نباشد خطای `phone` برمی‌گردد. حساب غیرفعال با خطای `applicant` رد می‌شود.

### کارتابل کافه — `/cafe/`
| متد و مسیر | دسترسی |
|---|---|
| `POST /cafe/partnership-requests/` | ورود + throttle — ثبت درخواست همکاری کافه با `cafe_name`، `manager_full_name`، `phone`، `city`؛ `applicant` خودکار به کاربر متصل می‌شود؛ هر کاربر فقط یک درخواست `pending` می‌تواند داشته باشد؛ خروجی ۲۰۱ `{request_id, status, detail}` |
| `GET /cafe/partnership-requests/me/` | ورود — آخرین درخواست همکاری کافهٔ خود کاربر `{has_request, request}` (یا `request=null`)؛ `request` شامل `applicant` و پس از تأیید `cafe_slug` است |
| `GET/PATCH /cafe/<slug>/me/` | عضو کافه (نوشتن: مدیر) |
| CRUD `/cafe/<slug>/employees/` | عضو (نوشتن: مدیر) |
| `GET /cafe/<slug>/employees/activity/` | فقط مدیر کافه — تاریخچهٔ عملیات کارکنان |
| `POST /cafe/<slug>/employees/<id>/resend-invite/` و `.../revoke-sessions/` | فقط مدیر کافه — ارسال دوبارهٔ دعوت (توکن و پیامک تازه) / ابطال نشست‌های عضو |
| CRUD `/cafe/<slug>/tables/` | عضو (نوشتن: مدیر) — حذف = غیرفعال |
| `GET /cafe/<slug>/tables/<id>/qr/` و `POST .../qr-rotate/` | عضو (چرخش توکن: مدیر) |
| `GET /cafe/<slug>/tables/<id>/open-invoices/` | مدیر، صندوق‌دار یا حسابدار — فاکتورهای باز میز |
| `GET /cafe/<slug>/customers/` | مدیر، صندوق‌دار یا حسابدار — جست‌وجوی مشتریان کافه |
| `GET/PATCH /cafe/<slug>/settings/` | خواندن مدیر/صندوق‌دار/حسابدار، نوشتن مدیر — تنظیمات کافه |
| `GET/PATCH /cafe/<slug>/operational-policies/` | خواندن مدیر/صندوق‌دار/حسابدار، نوشتن مدیر — سیاست‌های عملیاتی (منطقهٔ زمانی، موجودی منفی، تخفیف) |
| `GET/PATCH /cafe/<slug>/payment-methods/` | خواندن مدیر/صندوق‌دار/حسابدار، نوشتن مدیر — فعال/غیرفعال کردن روش‌های پرداخت |
| `GET/PATCH /cafe/<slug>/digital-menu/settings/` | فقط مدیر کافه — `PATCH is_published` به انتشار/لغو نسخه‌دار نگاشت می‌شود |
| `GET /cafe/<slug>/digital-menu/qr/` | فقط مدیر کافه — QR منوی عمومی |
| `GET /cafe/<slug>/digital-menu/preview/` | فقط مدیر کافه — پیش‌نمایش منوی زنده |
| `POST /cafe/<slug>/digital-menu/publication/` | فقط مدیر کافه — انتشار نسخهٔ جدید (۲۰۱؛ `note` اختیاری، نسخهٔ افزایشی، نشانی عمومی) |
| `POST /cafe/<slug>/digital-menu/unpublish/` | فقط مدیر کافه — لغو انتشار با حفظ تاریخچه |
| `GET /cafe/<slug>/digital-menu/stats/` | فقط مدیر کافه — آمار بازدید بر اساس نسخهٔ فعال |
| `GET/POST /cafe/<slug>/invoices/` و `GET/PATCH .../<id>/` | خواندن عضو، ساخت/ویرایش فاکتور باز دستی: مدیر یا صندوق‌دار (فیلتر `?status=&from=&to=&cashierId=&q=`؛ ردیف‌های فاکتور سفارش مهمان و فاکتور پرداخت‌شده/لغوشده قابل ویرایش نیست) |
| `POST /cafe/<slug>/invoices/<id>/items/` و `PATCH/DELETE .../items/<item_id>/` | مدیر یا صندوق‌دار؛ فقط فاکتور باز دستی (محصول باید منتشرشده و افزودنی‌ها معتبر باشند) |
| `POST /cafe/<slug>/invoices/<id>/payments/` و `checkout/` | مدیر یا صندوق‌دار؛ تسویه اتمیک فاکتور، اتصال به شیفت باز، کسر یک‌باره انبار فاکتور دستی؛ `Idempotency-Key` اختیاری |
| `POST /cafe/<slug>/invoices/<id>/void/` | مدیر یا صندوق‌دار؛ ابطال بدون حذف، لغو سفارش مرتبط و بازگشت یک‌باره انبار؛ `Idempotency-Key` اختیاری |
| `POST /cafe/<slug>/invoices/<id>/refunds/` | فقط مدیر کافه؛ مرجوعی کامل/جزئی فاکتور پرداخت‌شده با سقف تعداد هر ردیف؛ اگر فاکتور به شیفت وصل باشد آن شیفت باید باز باشد، فاکتور بدون شیفت هم قابل مرجوعی است؛ `Idempotency-Key` اختیاری |
| `GET /cafe/<slug>/orders/` و `<id>/` | عضو (فیلتر `?status=` با اعتبارسنجی) |
| `POST /cafe/<slug>/orders/<id>/status/` (شامل served → cancelled فقط برای سفارش سرو‌شدهٔ پرداخت‌نشده با ابطال فاکتور و برگشت موجودی؛ پرداخت‌شده باید از مرجوعی فاکتور استفاده کند) | مدیر کافه |
| `POST /cafe/<slug>/orders/<id>/accept/`، `.../reject/`، `.../payment/` | مدیر یا صندوق‌دار (پرداخت: `paid` و `payment_method` اختیاری با پیش‌فرض نقدی؛ اتصال خودکار به شیفت باز همان کاربر) |
| `GET /cafe/<slug>/shifts/current/` | عضو (شیفت باز خود کاربر؛ در نبود شیفت ۴۰۴) |
| `GET/POST /cafe/<slug>/shifts/` و `GET .../<id>/` | خواندن عضو، شروع شیفت: مدیر یا صندوق‌دار (فیلتر `?status=&cashierId=&from=&to=`) |
| `POST /cafe/<slug>/shifts/<id>/close/` | صندوق‌دار همان شیفت یا مدیر (محاسبهٔ مغایرت در سرور؛ شیفت بسته تغییرناپذیر) |
| `POST /cafe/<slug>/shifts/<id>/finalize/` | فقط مدیر کافه (شیفت بسته و نهایی تغییرناپذیر) |
| `GET/POST /cafe/<slug>/expense-categories/` و `GET/PATCH/DELETE .../<id>/` | خواندن عضو، نوشتن مدیر یا حسابدار (`DELETE` = غیرفعال‌سازی) |
| `GET/POST /cafe/<slug>/expenses/`، `GET/PATCH .../<id>/`، `POST .../<id>/void/` | خواندن عضو، نوشتن مدیر یا حسابدار (ویرایش فقط پیش از ابطال؛ ابطال بدون حذف؛ فیلتر `?from=&to=&categoryId=`) |
| `GET /cafe/<slug>/dashboard/` | عضو (پیش‌فرض امروز؛ `?from=&to=`) |
| `GET /cafe/<slug>/reports/sales/` و `products/` | عضو (`?from=&to=&groupBy=day|week|month` و `?sort=quantity|revenue`) |
| خروجی CSV گزارش‌ها: افزودن `?export=csv` به همهٔ مسیرهای `reports/` | همان دسترسی گزارش (مدیر یا حسابدار) — فایل CSV با UTF-8 و BOM و `Content-Disposition: attachment`؛ مقدار `export` غیر از `csv` خطای ۴۰۰ می‌دهد |
| `GET /cafe/<slug>/reports/payments/`، `expenses/` (`?categoryId=`)، `shifts/` (`?cashierId=`)، `inventory/` | عضو (بازهٔ پیش‌فرض ۳۰ روز؛ `[from, to)`) |
| `GET /cafe/<slug>/reports/profitability/` | عضو — سود ناخالص با بهای تمام‌شدهٔ فروش رفته |
| `GET /cafe/<slug>/roastery-cart/` | عضو (سبدهای فعال خرید کافه از رستری‌ها) |
| `POST /cafe/<slug>/roastery-cart/items/` و `PATCH/DELETE .../<id>/` | مدیر کافه |
| `GET /cafe/<slug>/roastery-orders/` و `<id>/` | عضو |
| `POST /cafe/<slug>/roastery-orders/` و `.../<id>/cancel/` | مدیر کافه (نشانی پیش‌فرض از پروفایل کافه با امکان بازنویسی) |
| `GET /cafe/<slug>/supply-orders/` و `<order_id>/` | مدیر یا حسابدار — سفارش‌های تأمین رستری و توزیع‌کننده (`roastery-<id>`/`distributor-<id>`) |
| `POST /cafe/<slug>/supply-orders/<order_id>/confirm-delivery/` و `.../cancel/` | مدیر یا حسابدار — تأیید تحویل (ساخت رسید خرید، ورود انبار و تبدیل واحد) / لغو سفارش تأمین؛ برای سفارش توزیع‌کننده بدنهٔ اختیاری `items: [{item_id, received_quantity, rejected_quantity, discrepancy_note}]` برای دریافت جزئی/مغایرت می‌پذیرد |
| `GET/POST /cafe/<slug>/supply-orders/<order_id>/returns/` | مدیر یا حسابدار — فهرست و ثبت درخواست مرجوعی سفارش توزیع‌کنندهٔ دریافت‌شده (`items: [{order_item_id, quantity}]`، `reason`) |
| `GET /cafe/<slug>/procurement/catalog/` | عضو فعال کافه — کالاهای کاتالوگ شرکت‌های پخش |
| `GET/POST /cafe/<slug>/procurement/orders/` | خواندن عضو فعال، ثبت مدیر یا حسابدار — سفارش خرید از شرکت پخش (`Idempotency-Key` اختیاری)؛ `shipping_fee` فقط سمت سرور تعیین می‌شود (فعلاً صفر) و مقدار ارسالی خریدار نادیده گرفته می‌شود |
| `POST /cafe/<slug>/procurement/orders/<id>/cancel/` | عضو فعال کافه — لغو سفارش در وضعیت‌های `pending/accepted/processing` |
| `POST /cafe/<slug>/procurement/orders/<id>/receive/` | مدیر یا حسابدار — دریافت کالا و ساخت رسید خرید با ورود انبار |
| `GET /cafe/<slug>/procurement/invoices/` | عضو فعال کافه — صورت‌حساب‌های صادرشدهٔ شرکت‌های پخش برای سفارش‌های همین کافه همراه با مبالغ و مانده |
| `GET /cafe/<slug>/menu-price-proposals/`، `<id>/`، `POST .../<id>/review/` | فقط مدیر کافه — پیشنهادهای بازبینی قیمت و بررسی/رد آن‌ها |
| `GET/POST /cafe/<slug>/inventory/ingredients/` و `GET/PATCH/DELETE .../<id>/` | خواندن عضو، نوشتن مدیر (`?low_stock=true` و `?active=true`؛ حذف = غیرفعال‌سازی؛ `average_cost` خواندنی) |
| `GET/POST /cafe/<slug>/inventory/transactions/` و `GET .../<id>/` | خواندن عضو، ثبت دستی مدیر (`purchase`، `waste`، `adjustment`؛ کسر/بازگشت سفارش خودکار؛ `purchase_return` فقط با ابطال رسید خرید) |
| `GET/POST /cafe/<slug>/suppliers/` و `GET/PATCH/DELETE .../<id>/` | خواندن عضو، نوشتن مدیر یا حسابدار (`?active=true/false` و `?q=`؛ حذف = غیرفعال‌سازی) |
| `GET/POST /cafe/<slug>/purchase-receipts/` و `GET .../<id>/` | خواندن عضو، ثبت مدیر یا حسابدار (`?from=&to=&supplierId=&status=&q=`؛ ردیف‌ها و قیمت واحد در سرور؛ `due_date` اختیاری و نمی‌تواند قبل از `purchased_at` باشد؛ `Idempotency-Key` اختیاری) |
| `POST /cafe/<slug>/purchase-receipts/<id>/void/` | مدیر یا حسابدار؛ ابطال بدون حذف با بازگشت موجودی و بازمحاسبهٔ بهای میانگین؛ `Idempotency-Key` اختیاری |
| `GET/POST/PATCH/DELETE /cafe/<slug>/menu/products/<pid>/recipe/` و `addons/<aid>/recipe/` | خواندن عضو، نوشتن مدیر (دستور تهیه برای محصول و افزودنی) |
| `POST /cafe/<slug>/menu/recipes/import/` | فقط مدیر — ورود فایل XLSX (`file`) با ستون‌های «نام محصول»، «نام ماده اولیه»، «مقدار مصرف»؛ اتمیک و با گزارش خطای ردیف‌ها؛ نسخهٔ رسپی محصولات تغییرکرده افزایش می‌یابد |
| `GET/POST /cafe/<slug>/menu/recipes/imports/`، `GET .../<job_id>/`، `POST .../<job_id>/validate/` و `.../commit/` | فقط مدیر — ورود مرحله‌ای اکسل رسپی (`file` با ستون‌های «نام محصول»، «نام ماده اولیه»، «مقدار مصرف» و ستون‌های اختیاری خروجی/بازده و واحد خروجی)؛ هر ردیف وضعیت `valid`/`needs_review`/`duplicate`/`ignored` دارد؛ commit تا رفع ردیف‌های باز مسدود است؛ تکراری هم‌مقدار `duplicate` و با مقدار متفاوت `needs_review` است |
| `GET /cafe/<slug>/menu/recipes/imports/<job_id>/rows/` و `PATCH .../rows/<row_id>/` | فقط مدیر — فهرست ردیف‌ها (`?status=`) و اصلاح مقدار/واحد/نام ماده/خروجی یا نادیده‌گرفتن ردیف (`is_ignored`) |
| `GET /cafe/<slug>/menu/recipes/library/` | عضو — کتابخانهٔ رسپی محصولات غیربایگانی با مواد، مقدار، بهای واحد (`average_cost`) و جمع هزینه؛ فیلترهای `q`/`search` و `incomplete=true` |
| `POST /cafe/<slug>/menu/products/bulk/` | فقط مدیر — عملیات گروهی روی `product_ids`: تغییر `status`، `category` (یا `null` برای حذف دسته) و `price_change_type` (`percent`/`amount`) با `price_change_value`؛ در صورت خطا هیچ تغییری ثبت نمی‌شود |
| `GET /cafe/<slug>/menu/products/<pid>/cost-preview/` و `.../addons/<aid>/cost-preview/` | عضو — پیش‌نمایش بهای تمام‌شده از رسپی و میانگین بهای مواد |
| CRUD `/cafe/<slug>/menu/categories/` | عضو (نوشتن: مدیر) |
| CRUD `/cafe/<slug>/menu/products/` | عضو (نوشتن: مدیر) — حذف = بایگانی؛ سریالایزر `addons` و `category_name` خواندنی دارد |
| CRUD `/cafe/<slug>/menu/addons/` | عضو (نوشتن: مدیر) — حذف = غیرفعال |
| `GET/POST /cafe/<slug>/menu/products/<product_pk>/addons/`، `DELETE .../<addon_pk>/` | عضو (نوشتن: مدیر) — کلید جزئیات شناسهٔ افزودنی است |
| CRUD `/cafe/<slug>/menu/companion-groups/` | عضو (نوشتن: مدیر) — حذف = غیرفعال؛ `min_select` پیش‌فرض ۰ و `max_select` حداقل ۱ |
| `GET/POST /cafe/<slug>/menu/companion-groups/<group_pk>/options/`، `DELETE .../<pk>/` | عضو (نوشتن: مدیر) — گزینه‌ها فقط از افزودنی‌های فعال همان کافه و گروه فعال |
| `GET/POST /cafe/<slug>/menu/products/<product_pk>/companion-groups/`، `DELETE .../<pk>/` | عضو (نوشتن: مدیر) — اتصال گروه همراه‌غذا به محصول |
| `POST /cafe/<slug>/public-orders/` | **عمومی بدون ورود** + throttle (`cafe-qr-write`) — ثبت سفارش عمومی منو؛ نیازمند نسخهٔ فعال انتشار؛ محصولات، افزودنی‌ها، قیمت‌ها و تنظیمات سفارش‌گیری از snapshot همان نسخه خوانده می‌شود |
| `GET /cafe/<slug>/menu/` | **عمومی بدون ورود** — فقط با نسخهٔ فعال انتشار: snapshot نسخه‌دار + تنظیمات زندهٔ عمومی + `publication` (`{cafe, settings, categories, uncategorized_products, publication}`)؛ در نبود نسخهٔ فعال ۴۰۴ «منوی این کافه منتشر نشده است.» |
| `GET /cafe/qr/<qr_token>/` | **عمومی بدون ورود** + throttle (`cafe-qr`) — همان snapshot نسخهٔ فعال به‌همراه اطلاعات میز؛ بدون نسخهٔ فعال ۴۰۴ |
| `POST /cafe/qr/<qr_token>/cart/` و `GET .../cart/<session_token>/` | **عمومی بدون ورود** + throttle (`cafe-qr`) — ساخت و بازیابی سبد مهمان |
| `POST /cafe/qr/<qr_token>/cart/items/` و `PATCH/DELETE .../items/<id>/` | **عمومی بدون ورود** + throttle (`cafe-qr`) — مدیریت اقلام سبد مهمان |
| `POST /cafe/qr/<qr_token>/orders/` و `GET .../orders/<order_number>/?session_token=` | **عمومی بدون ورود** + throttle (`cafe-qr`) — ثبت و پیگیری سفارش مهمان؛ ثبت سفارش فقط با نسخهٔ فعال انتشار |

### مسیر عمومی قرارداد منوی دیجیتال — `/public/`
| متد و مسیر | دسترسی | کار |
|---|---|---|
| `GET /public/cafes/<slug>/menu/` | **عمومی بدون ورود** + throttle (`cafe-qr`) | منوی نسخهٔ فعال در شکل قراردادی `{cafe, publication: {version, published_at}, settings, categories: [{id, name, description, sortOrder}], items: [{id, name, categoryId, description, image, price, available, companions: [{id, name, price}], companionGroups: [{id, name, minSelect, maxSelect, companions: [{id, name, price}]}]}]}`؛ محصول بدون دسته `categoryId: null`؛ `available` فقط برای محصول با وضعیت `published` در snapshot؛ کافهٔ غیرفعال یا بدون نسخهٔ فعال ۴۰۴ |

### بازرگانی — `/commerce/`
برای کاربری که عضو چند شرکت پخش فعال است، همهٔ مسیرهای زیر باید هدر `X-Distributor-Slug` را با اسلاگ شرکت موردنظر بفرستند؛ بدون هدر ۴۰۰ و اسلاگ غیرمرتبط با عضویت‌های کاربر ۴۰۳ برمی‌گردد. کاربر تک‌عضویتی بدون هدر کار می‌کند، ولی اگر هدر بفرستد باید با همان عضویت منطبق باشد.

| متد و مسیر | دسترسی | کار |
|---|---|---|
| `GET/PATCH /commerce/distributor/me/` | کارمند شرکت پخش (نوشتن: مالک) | پروفایل شرکت پخش |
| `GET/POST /commerce/catalog/` و `PATCH/DELETE /commerce/catalog/<id>/` | خواندن: ورود؛ نوشتن: فقط staff پلتفرم | کالاهای مرجع؛ خواندن فقط فعال‌ها (staff همه و فیلتر `is_active`)، ساخت/ویرایش، غیرفعال‌سازی با `DELETE` |
| CRUD `/commerce/distributor/products/` | کارمند شرکت پخش؛ نوشتن مالک یا انباردار؛ حذف مالک | کالاهای قابل عرضه (`sku`، بسته‌بندی، `base_quantity`، قیمت، موجودی، رزرو) |
| `POST /commerce/distributor/products/<id>/adjust-stock/` | مالک یا انباردار | اصلاح موجودی با یادداشت اجباری |
| `GET /commerce/distributor/products/<id>/price-history/` | کارمند شرکت پخش | تاریخچهٔ تغییر قیمت |
| `GET /commerce/distributor/products/<id>/stock-movements/` | کارمند شرکت پخش | گردش موجودی/رزرو |
| `GET /commerce/distributor/orders/` و `GET .../<id>/` | کارمند شرکت پخش | سفارش‌های خرید کافه‌ها از این شرکت |
| `POST /commerce/distributor/orders/<id>/status/` | هر نقش شرکت پخش | تغییر وضعیت سفارش طبق ماشین وضعیت با رزرو/کسر موجودی و ثبت رویداد |
| `GET /commerce/distributor/returns/` و `POST .../<id>/review/` | مدیر/فروش/انبار شرکت پخش — فهرست مرجوعی‌ها و تأیید یا رد (`action`: `approved`/`rejected`، `note`)؛ با تأیید، موجودی کافه کم و موجودی پخش زیاد، رسید خرید و سند حسابداری متناسب اصلاح می‌شود و اعتبار مرجوعی از ماندهٔ سفارش و وضعیت پرداخت کم می‌شود |
| `GET/POST /commerce/distributor/orders/<id>/invoice/` | خواندن: هر عضو شرکت پخش (در نبود صورت‌حساب ۴۰۴)؛ صدور: مالک یا فروش — صدور تکرارپذیر صورت‌حساب سفارش (`INV-...`؛ سفارش لغوشده ۴۰۰)؛ مبالغ به‌صورت زنده از سفارش، مرجوعی‌های تأییدشده و پرداخت‌ها محاسبه می‌شوند |
| `GET/POST /commerce/distributor/orders/<id>/payments/` | خواندن: هر عضو؛ ثبت پرداخت: مالک یا فروش — `amount`، `method` (`cash`/`card`/`transfer`/`cheque`/`other`)، `reference`، `note`، `paid_at` اختیاری؛ مبلغ از ماندهٔ بدهی بیشتر نشود؛ `payment_status` سفارش خودکار به‌روز می‌شود؛ سفارش دارای پرداخت قابل لغو نیست |
| `GET /commerce/distributor/invoices/` و `GET .../<id>/` | هر عضو شرکت پخش — فهرست صورت‌حساب‌ها با فیلترهای `cafe`، `payment_status` و `search`؛ جزئیات شامل ردیف‌ها، پرداخت‌ها، اعتبار مرجوعی و مانده |
| `GET /commerce/distributor/payments/` و `GET .../<id>/` | هر عضو شرکت پخش — فهرست پرداخت‌ها با فیلترهای `cafe`، `order` و `method` |
| `GET /commerce/distributor/reports/sales/` | هر عضو شرکت پخش — گزارش فروش بازهٔ شامل `from`/`to` (پیش‌فرض ۳۰ روز) به تفکیک محصول و کافه؛ سفارش لغوشده جدا شمرده می‌شود؛ `?export=csv\|xlsx` |
| `GET /commerce/distributor/reports/inventory/` | هر عضو شرکت پخش — موجودی، رزروشده و قابل فروش با فیلترهای `low_stock` و `search` و ارزش موجودی؛ `?export=csv\|xlsx` |
| `GET /commerce/distributor/reports/outstanding/` | هر عضو شرکت پخش — مانده‌های تسویه‌نشده به تفکیک کافه و سفارش با `term_days` (پیش‌فرض ۳۰) برای تشخیص سررسیدگذشته؛ `?export=csv\|xlsx` |

### حسابداری کافه — `/cafe/<slug>/finance/`
| متد و مسیر | دسترسی | کار |
|---|---|---|
| `GET /cafe/<slug>/finance/summary/` | مدیر یا حسابدار | خلاصهٔ مالی (`?from=&to=`) |
| `GET/POST /cafe/<slug>/finance/accounts/` و `GET/PATCH/DELETE .../<id>/` | مدیر یا حسابدار | فهرست و مدیریت سرفصل‌ها؛ سرفصل‌های سیستمی خودکار ساخته و فقط‌خواندنی‌اند؛ سرفصل جدید غیرسیستمی است؛ حذف سرفصل بدون سند واقعی و دارای سند غیرفعال‌سازی است و در گزارش‌ها می‌ماند |
| `GET/POST /cafe/<slug>/finance/periods/` و `GET .../<id>/` | مدیر یا حسابدار | دوره‌های مالی |
| `POST /cafe/<slug>/finance/periods/<id>/close/` | مدیر یا حسابدار | بستن دوره (قفل اسناد آن بازه + سند اختتامیه خودکار در تاریخ پایان دوره؛ صفرکردن درآمد/هزینه و انتقال سود یا زیان خالص به حساب ۳۱۰۰ «سود و زیان انباشته») |
| `POST /cafe/<slug>/finance/periods/<id>/reopen/` | مدیر یا حسابدار | بازگشایی کنترل‌شده دورهٔ بسته با `reason` الزامی؛ برگشت سند اختتامیه و ثبت بازگشایی؛ اگر دورهٔ بستهٔ بعدی وجود دارد رد می‌شود |
| `GET /cafe/<slug>/finance/reports/income-statement/` | مدیر یا حسابدار | صورت سود و زیان (`?from=&to=`؛ سند اختتامیه در آن لحاظ نمی‌شود؛ `?export=csv|xlsx`) |
| `GET /cafe/<slug>/finance/reports/balance-sheet/` | مدیر یا حسابدار | ترازنامه (`?as_of=`؛ `?export=csv|xlsx`) |
| `GET /cafe/<slug>/finance/reports/general-ledger/` | مدیر یا حسابدار | دفتر کل (`?account=<کد حساب>&from=&to=`؛ `?export=csv|xlsx`) |
| `GET /cafe/<slug>/finance/reports/aging/` | مدیر یا حسابدار | سن بدهی تأمین‌کنندگان به روش FIFO روی رسیدهای خرید (`?as_of=`؛ سررسید پیش‌فرض ۳۰ روز بعد از خرید؛ دسته‌های سررسیدنشده، ۱–۳۰، ۳۱–۶۰، ۶۱–۹۰، بیش از ۹۰ و بدون سند؛ `?export=csv|xlsx` برای خروجی) |
| `GET /cafe/<slug>/finance/party-balances/` | مدیر یا حسابدار | ماندهٔ طرف‌ها |
| `GET /cafe/<slug>/finance/trial-balance/` | مدیر یا حسابدار | تراز آزمایشی (`?from=&to=`؛ `?export=csv|xlsx`) |
| `GET/POST /cafe/<slug>/finance/journal-entries/` و `GET .../<id>/` | مدیر یا حسابدار | فهرست اسناد (`?source=&status=`) و ثبت سند دستی (`memo`، `entry_date` اختیاری، `lines` با `account`/`debit`/`credit`؛ سند باید تراز و حساب‌ها فعال باشند و تاریخ در دوره بسته نباشد) |
| `POST /cafe/<slug>/finance/journal-entries/<id>/correct/` | مدیر یا حسابدار | سند اصلاحی فقط برای سند دستیِ برگشت‌نخورده: برگشت سند اصلی با دلیل الزامی و ثبت سند دستی جایگزین (`memo`، `lines`، `entry_date` اختیاری) به‌صورت اتمیک؛ سند جدید `replaces` سند اصلی را دارد |
| `GET/POST /cafe/<slug>/finance/settlements/` | مدیر یا حسابدار | تسویهٔ کامل/جزئی طرف‌ها با سند دوطرفه؛ `Idempotency-Key` پشتیبانی می‌شود |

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
- نقش حسابدار به عضویت کافه اضافه شده و ثبت/ویرایش/ابطال هزینه‌ها، مدیریت تأمین‌کنندگان/رسیدهای خرید/سفارش‌های تأمین/خرید از شرکت‌های پخش و کل حسابداری (دفتر، دوره‌ها، گزارش‌ها، تسویه) را همراه مدیر انجام می‌دهد؛ نام کاربری و نقش‌ها فعلی: مدیر، حسابدار، صندوق‌دار، کارمند. مجوزهای ریزتر و تفکیک کامل Permissionها هنوز پیاده نشده است.
- «همراه‌غذا اجباری» فعلاً مدل نشده؛ گروه‌های همراه‌غذا با حداقل انتخاب صفر پیاده شده‌اند و فعال‌کردن اجبار فقط با تغییر داده/قاعده در آینده انجام می‌شود. نوع جداگانه برای افزودنی (مصرفی/کالای همراه) هم هنوز اضافه نشده و هر دو افزودنی فعلی‌اند.
- دعوت کارمند با پیامک در صندوق خروجی `SmsMessage` ثبت می‌شود (سرویس واقعی پیامک هنوز وصل نیست)؛ لینک `{FRONTEND_BASE_URL}/invite/{token}` و توکن در پاسخ API هم می‌آیند، جزئیات با `GET /auth/accept-invite/<token>/` و پذیرش/ثبت‌نام با `POST /auth/accept-invite/` انجام می‌شود؛ تاریخچهٔ عملیات کارکنان ثبت می‌شود.
- کد تأیید ثبت‌نام هم فعلاً به‌صورت پیامک در صندوق خروجی `SmsMessage` با `purpose=registration_otp` ثبت می‌شود (سرویس واقعی پیامک هنوز وصل نیست)؛ کد خام فقط داخل متن پیامک است و در دیتابیس هش و در پاسخ API هرگز برنمی‌گردد. تأیید با `POST /auth/register/verify/` است و تا آن زمان کاربری ساخته نمی‌شود.
- دستور پخت، انبار، بهای میانگین موزون، رسید خرید تأمین‌کننده، نسخه‌بندی رسپی، گزارش سود ناخالص، مالیات فروش، سرفصل/دفتر حسابداری دوطرفه و دورهٔ مالی پیاده شده‌اند. اتصال رسید خرید به سفارش‌های تأمین رینا (توزیع‌کننده و رستری)، دریافت جزئی/مغایرت تعداد و کیفیت روی ردیف‌های سفارش و رسید خرید (`received_quantity`، `rejected_quantity`، `discrepancy_note`، `shortfall_quantity`)، مدل‌های `DistributorReturn`/`DistributorReturnItem` با درخواست کافه و بررسی شرکت پخش، و سند حسابداری `purchase_return` پیاده شده‌اند؛ اعتبارسنجی عددی API محصول توزیع‌کننده هم اضافه شد؛ سرفصل‌های غیرسیستمی قابل‌مدیریت، سند اختتامیه خودکار دوره مالی (انتقال به حساب ۳۱۰۰ سود و زیان انباشته) و گزارش سن بدهی تأمین‌کنندگان با سررسید رسید خرید ساخته شده‌اند. فاکتور دستی، تخفیف، ابطال، مرجوعی و `Idempotency-Key` اختیاری پیاده شده‌اند.
- **نسخه‌بندی منوی دیجیتال پیاده شده است** (مایگریشن `cafes/0022`، مدل `DigitalMenuPublication`): هر انتشار یک نسخهٔ تغییرناپذیر با snapshot کامل می‌سازد؛ مسیرهای عمومی (دو مسیر قدیمی منو/QR و مسیر قراردادی جدید `/public/cafes/<slug>/menu/`) فقط از نسخهٔ فعال سرو می‌کنند و بدون آن ۴۰۴ می‌دهند؛ لغو انتشار فقط `is_published` را برمی‌دارد (تاریخچهٔ نسخه‌ها و شمارش بازدید حفظ می‌شود؛ منو مخفی می‌شود و آمار `is_published=false` و `active_version=null` می‌دهد)؛ تنظیمات زندهٔ کافه (مثل `ordering_enabled`) بدون انتشار جدید اعمال می‌شوند؛ `scan_count` با هر بازدید موفق عمومی افزایش می‌یابد؛ `PATCH settings` با `is_published` برای سازگاری با فرانت قدیمی به انتشار/لغو نسخه‌دار نگاشت می‌شود و ثبت سفارش عمومی هم نسخهٔ فعال می‌خواهد.

اگر خواستید چیزی از آن سند را پیاده کنید، اول با کارفرما تأیید بگیرید و تصمیم را در ERD/یادداشت‌ها ثبت کنید.

---

## ۱۰. کارهای باقی‌مانده و موارد باز

### کافه
- اتصال سرویس واقعی پیامک به صندوق خروجی `SmsMessage` (فعلاً پیام‌ها فقط `queued` می‌شوند) و جدول مجوزهای بسیار ریزتر در دیتابیس (فعلاً ماتریس نقش ثابت و مستند است).
- تطبیق کامل قرارداد پیشنهادی: پیشوند `/api/v1`، پاکت خطای یکسان، همراه‌غذای اجباری و مجوزهای ریزتر نقش‌ها.
- منوی دیجیتال نسخه‌دار: اتصال فرانت به مسیرهای `digital-menu/publication|unpublish|stats` و مسیر قراردادی `/public/cafes/<slug>/menu/` (فرانت فعلی فقط `PATCH settings` با `is_published` را صدا می‌زند که با نگاشت سازگار کار می‌کند و می‌تواند `companionGroups` را هم از قرارداد جدید بخواند)؛ توجه به اینکه هر بازدید موفق عمومی `scan_count` نسخهٔ فعال را زیاد می‌کند.

### رستری
- تکمیل پرداخت (زرین‌پال) و پیامک OTP وقتی اطلاعات دسترسی برسد.

### عمومی
- پیشوند `/api/v1`: فرانت روی شاخهٔ `frontend` همهٔ درخواست‌ها را به `http://localhost:8000/api/v1` می‌فرستد، ولی بک‌اند پیشوند ندارد؛ این ناسازگاری هنوز حل نشده و تصمیم گرفته نشده.
- مسیرهای `/marketplace/coffee/...` که فرانت صدا می‌زند (محصول، سفارش، اشتراک، وفاداری، استعلام عمده، پیشنهاد) در بک‌اند وجود ندارند؛ بک‌اند فعلی `/market/...` دارد.
- نوشتن README نصبی و راهنمای استقرار.
- بازبینی امنیتی تولید (SECRET_KEY، DEBUG=False، ALLOWED_HOSTS، CORS، HTTPS).

موارد باز دقیق‌تر در `docs/marketplace_erd_v2_notes_fa.md` (بخش پایان فایل؛ نسخهٔ اصلی در `D:\rinna\marketplace_erd_v2_notes_fa.md`) نگهداری می‌شوند؛ این فهرست خلاصه است.

---

## ۱۱. چک‌لیست شروع کار

1. این سند + `docs/marketplace_erd_v2_notes_fa.md` + `docs/marketplace_erd_v2.dbml` (نسخهٔ اصلی هر دو در `D:\rinna` است و باید همگام بمانند) + `docs/DIGITAL_MENU_ORDERS_ERD_FA.md` + `docs/CAFE_BACKEND_BACKLOG_FA.md` را بخوانید.
2. `git status` و `git log --oneline -10` روی شاخهٔ `backend`؛ مطمئن شوید `origin/backend` همگام است.
3. `.env` موجود است؟ سرور پستگرس روشن است؟ `migrate` و `check`.
4. تست‌ها را یک‌بار کامل اجرا کنید (حدود ۵ دقیقه) تا نقطهٔ شروع سبز تأیید شود.
5. برای هر قابلیت: تصمیم → ثبت در ERD/یادداشت → مدل و مایگریشن → سرویس → سریالایزر → ویو/مسیر → تست → اجرای کامل تست‌ها → گزارش فارسی → اجازهٔ کامیت/پوش.
