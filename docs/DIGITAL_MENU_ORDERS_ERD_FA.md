# ERD افزوده‌های منوی دیجیتال و سفارش‌گیری میزها

> سند طراحی اولیه برای توسعه بک‌اند RINNA — نسخه ۱  
> این سند مدل داده و قرارداد پیشنهادی را مشخص می‌کند؛ ایجاد این سند به‌تنهایی به معنای پیاده‌سازی endpointهای سفارش آنلاین نیست.

## ۱. محدوده تغییرات

- چهار قالب مستقل منو: minimal، classic، modern، editorial
- حالت نمایش روشن، تاریک یا هماهنگ با دستگاه مهمان
- تصویر اختصاصی و بهینه‌شده برای هر محصول
- رنگ QR: مشکی، رنگ سازمانی یا رنگ دلخواه
- دو روش QR: یک QR عمومی کافه یا QR اختصاصی هر میز
- سفارش آنلاین اختیاری؛ منوی صرفاً نمایشی باید بدون فعال‌سازی سفارش نیز قابل انتشار باشد.
- ورود سفارش مهمان به صف تأیید کافه و سپس اتصال به POS

## ۲. نمودار ارتباط موجودیت‌ها

~~~mermaid
erDiagram
  CAFE ||--|| DIGITAL_MENU_SETTING : configures
  CAFE ||--o{ DIGITAL_MENU_PUBLICATION : publishes
  CAFE ||--o{ CAFE_TABLE : owns
  CAFE ||--o{ MENU_CATEGORY : contains
  MENU_CATEGORY ||--o{ CATALOG_ITEM : groups
  CATALOG_ITEM ||--o{ MENU_ITEM_MEDIA : has
  CAFE_TABLE ||--o{ TABLE_QR_TOKEN : identifies
  CAFE ||--o{ GUEST_ORDER : receives
  CAFE_TABLE o|--o{ GUEST_ORDER : assigned_to
  GUEST_ORDER ||--|{ GUEST_ORDER_ITEM : contains
  CATALOG_ITEM ||--o{ GUEST_ORDER_ITEM : ordered_as
  GUEST_ORDER ||--o{ GUEST_ORDER_EVENT : tracks
  GUEST_ORDER ||--o{ PAYMENT : may_have
~~~

## ۳. موجودیت‌ها و فیلدهای کلیدی

### digital_menu_settings
- cafe_id (FK, unique)
- theme: minimal | classic | modern | editorial
- appearance: light | dark | system
- show_prices، show_unavailable
- is_published، ordering_enabled
- qr_mode: single | per_table
- qr_color_mode: black | brand | custom
- qr_custom_color (HEX معتبر)
- updated_at، updated_by

### digital_menu_publications
- id، cafe_id (FK)
- version (افزایشی و یکتا برای هر کافه)
- snapshot_json (نسخه تغییرناپذیر منوی منتشرشده)
- published_at، published_by، revoked_at
- انتشار مجدد snapshot جدید بسازد؛ انتشار قبلی حذف یا بازنویسی نشود.

### menu_categories و catalog_items
- هر دو متعلق به کافه و دارای sort_order باشند.
- catalog_items به کاتالوگ اصلی محصول متصل باشد؛ کپی موازی قیمت و محصول ساخته نشود.
- فیلدهای منوی عمومی فقط شامل نام، توضیح، قیمت قابل نمایش، وضعیت موجودی، دسته و رسانه عمومی باشد.
- قیمت و موجودی هنگام انتشار/سفارش از منبع معتبر سرور خوانده شوند.

### menu_item_media
- id، catalog_item_id (FK)، storage_key، public_url، mime_type
- width، height، file_size، alt_text، sort_order
- فایل در Object Storage نگهداری شود؛ Base64 در دیتابیس یا localStorage برای Production استفاده نشود.
- نوع فایل، اندازه، ابعاد و دسترسی عمومی فایل اعتبارسنجی شود.

### cafe_tables و table_qr_tokens
- cafe_tables: id، cafe_id، table_number، display_name، is_active
- table_qr_tokens: id، table_id، token_hash، created_at، revoked_at، last_rotated_at
- توکن QR تصادفی، غیرقابل حدس و قابل ابطال باشد؛ فقط hash آن ذخیره شود.
- شماره میز یا شناسه ترتیبی دیتابیس به‌تنهایی اعتبارنامه QR محسوب نشود.
- تغییر نام میز نباید QR را بی‌دلیل عوض کند؛ ابطال/چرخش توکن باید عملیات مدیریتی مستقل باشد.

### guest_orders
- id، public_order_number، cafe_id، table_id (nullable)
- table_token_id (nullable)، source: public_menu
- status: pending | accepted | rejected | preparing | ready | served | cancelled
- guest_name و guest_phone اختیاری و فقط در صورت نیاز تجاری
- subtotal، discount_total، grand_total، currency
- created_at، accepted_at، rejected_at، completed_at
- سفارش QR عمومی تا زمان انتخاب میز معتبر ثبت نشود.
- سفارش QR اختصاصی فقط با توکن معتبر و فعال میز پذیرفته شود.

### guest_order_items
- id، order_id، catalog_item_id
- item_name_snapshot، unit_price_snapshot، quantity
- modifiers_snapshot، line_total، guest_note
- snapshot لازم است تا تغییر بعدی نام/قیمت محصول سفارش قبلی را تغییر ندهد.

### guest_order_events و payments
- رویدادهای تغییر وضعیت با actor_id، from_status، to_status، created_at و note ثبت شوند.
- پرداخت آنلاین یا پرداخت در صندوق، رکورد پرداخت مستقل و مرجع به درگاه/فاکتور POS داشته باشد.
- سفارش مهمان نباید بدون سیاست مشخص به‌عنوان فروش قطعی یا مصرف قطعی انبار ثبت شود.

## ۴. مسیرهای API پیشنهادی

| متد | مسیر | کاربرد |
|---|---|---|
| GET | /api/v1/cafes/{slug}/digital-menu/settings/ | دریافت تنظیمات |
| PATCH | /api/v1/cafes/{slug}/digital-menu/settings/ | ذخیره تنظیمات |
| POST | /api/v1/cafes/{slug}/digital-menu/publication/ | انتشار snapshot |
| POST | /api/v1/cafes/{slug}/digital-menu/unpublish/ | لغو انتشار عمومی |
| POST | /api/v1/cafes/{slug}/tables/{tableId}/qr/rotate/ | چرخش توکن QR میز |
| GET | /api/v1/public/cafes/{slug}/menu/ | دریافت منوی منتشرشده |
| POST | /api/v1/public/cafes/{slug}/orders/ | ثبت سفارش مهمان |
| GET | /api/v1/cafes/{slug}/guest-orders/ | صف سفارش‌های آنلاین |
| GET | /api/v1/cafes/{slug}/guest-orders/{orderId}/ | جزئیات سفارش |
| POST | /api/v1/cafes/{slug}/guest-orders/{orderId}/accept/ | تأیید سفارش |
| POST | /api/v1/cafes/{slug}/guest-orders/{orderId}/reject/ | رد سفارش |
| POST | /api/v1/cafes/{slug}/guest-orders/{orderId}/status/ | تغییر وضعیت مجاز |

## ۵. قواعد امنیت و تراکنش

1. تمام مسیرهای مدیریتی با احراز هویت، نقش مجاز و tenant isolation محافظت شوند.
2. API عمومی فقط snapshot منتشرشده را برگرداند؛ اطلاعات رسپی، بهای تمام‌شده، موجودی داخلی، کارکنان و داده‌های مشتری افشا نشود.
3. ثبت سفارش باید با قیمت و وضعیت معتبر سرور انجام شود؛ مبلغ ارسالی مرورگر مرجع نیست.
4. ثبت سفارش از Idempotency-Key پشتیبانی کند تا retry یا دوبار کلیک سفارش تکراری نسازد.
5. اعتبار توکن میز، فعال بودن میز، فعال بودن سفارش‌گیری و منتشر بودن منو در یک مسیر اتمیک اعتبارسنجی شود.
6. وضعیت اولیه سفارش pending باشد. فقط نقش مجاز کافه بتواند آن را تأیید یا رد کند.
7. تأیید سفارش و ایجاد فاکتور POS باید idempotent و قابل ردیابی باشد؛ از ساخت دو فاکتور برای یک سفارش جلوگیری شود.
8. پرداخت، وضعیت سفارش و گردش انبار از هم تفکیک شوند. پرداخت ناموفق یا سفارش ردشده نباید فروش قطعی یا مصرف انبار بسازد.
9. برای سفارش‌های هر میز، امکان چند سفارش هم‌زمان وجود دارد؛ تجمیع در یک صورتحساب میز باید سیاست مستقل و قابل حسابرسی داشته باشد.
10. فایل‌های تصویر از طریق Object Storage و URL عمومی پایدار ارائه شوند؛ لینک موقت برای QR چاپی مناسب نیست.

## ۶. ترتیب اجرای بک‌اند

1. Migration و مدل‌های تنظیمات، انتشار و رسانه محصول
2. اتصال تصویر به محصول canonical و سرویس ذخیره‌سازی امن
3. مدل میز و توکن QR غیرقابل حدس
4. API عمومی منو و cache invalidation
5. ثبت سفارش مهمان با snapshot قیمت و idempotency
6. صف تأیید، وضعیت‌ها و audit event
7. اتصال تأیید سفارش به POS و سپس سیاست پرداخت/انبار
8. تست tenant isolation، مجوزها، retry، توکن باطل‌شده و سفارش هم‌زمان

## ۷. معیار پذیرش

- QR عمومی، شماره میز معتبر را از ورودی مهمان دریافت کند.
- QR اختصاصی میز بدون تایپ شماره میز، میز را از روی توکن امن شناسایی کند.
- توکن باطل‌شده، میز غیرفعال یا کافه غیرفعال سفارش نپذیرد.
- چهار قالب و سه حالت نمایش بدون تغییر داده محصول قابل انتخاب باشند.
- عکس محصول در منوی عمومی با URL پایدار و بهینه نمایش داده شود.
- خاموش بودن سفارش‌گیری، منوی نمایشی را مختل نکند.
- سفارش تکراری، قیمت دستکاری‌شده یا سفارش برای محصول ناموجود رد شود.
- تأیید سفارش تنها یک فاکتور POS بسازد و تمام تغییر وضعیت‌ها audit شوند.
