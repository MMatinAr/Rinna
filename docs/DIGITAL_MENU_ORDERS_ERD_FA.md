# ERD و قرارداد منوی دیجیتال و سفارش‌گیری POS در RINNA

> نسخه ۳ — همسو با مدل‌های موجود اپلیکیشن apps.cafes (به‌روزرسانی ۲۰۲۶-۱۲-۱۷)  
> این سند مکمل زیرساخت فعلی کافه است؛ مدل میز، QR، سبد مهمان، محصول و سفارش قبلاً وجود داشته‌اند و نباید با جداول موازی جایگزین شوند.

## ۱. تصمیم‌های محصول

- منوی دیجیتال چهار قالب واقعاً متفاوت دارد: minimal، classic، modern و editorial.
- حالت رنگ: light، dark یا system.
- گزینه «منوی عکس‌دار» فقط تعیین می‌کند تصویر محصولات در منوی مهمان نمایش داده شود یا خیر. تصویر و قیمت از همان محصول اصلی خوانده می‌شوند.
- عکس محصول در مرحله سوم فرم مدیریت محصول، کنار قیمت و انتشار، بارگذاری می‌شود.
- پیش‌نمایش مسیر مستقل دارد و حتی پیش از انتشار قابل مشاهده است؛ پیش‌نمایش سفارش واقعی ثبت نمی‌کند.
- منوی عمومی بدون فعال‌سازی سفارش نیز قابل استفاده است.
- سفارش مهمان ابتدا با وضعیت pending_approval وارد صف صندوق می‌شود. هیچ سفارش تازه‌ای فروش قطعی یا پرداخت‌شده محسوب نمی‌شود.
- فقط پس از تأیید صندوق‌دار، سفارش به فاکتور محلی POS در وضعیت «در انتظار پرداخت» منتقل می‌شود. پس از پرداخت، وضعیت پرداخت سفارش در API ثبت می‌شود.

## ۲. مدل‌های موجود و ارتباط آن‌ها

~~~mermaid
erDiagram
  CAFE ||--|| DIGITAL_MENU_SETTINGS : configures
  CAFE ||--o{ DIGITAL_MENU_PUBLICATION : publishes
  DIGITAL_MENU_SETTINGS |o--o| DIGITAL_MENU_PUBLICATION : active
  CAFE ||--o{ CAFE_TABLE : owns
  CAFE ||--o{ PRODUCT_CATEGORY : groups
  PRODUCT_CATEGORY ||--o{ CAFE_PRODUCT : contains
  CAFE_PRODUCT ||--o{ CAFE_PRODUCT_ADDON : offers
  ADDON ||--o{ CAFE_PRODUCT_ADDON : linked
  CAFE ||--o{ COMPANION_GROUP : owns
  COMPANION_GROUP ||--o{ COMPANION_GROUP_OPTION : has
  ADDON ||--o{ COMPANION_GROUP_OPTION : option
  CAFE_PRODUCT ||--o{ CAFE_PRODUCT_COMPANION_GROUP : linked
  COMPANION_GROUP ||--o{ CAFE_PRODUCT_COMPANION_GROUP : applies
  CAFE_TABLE ||--o{ CAFE_CART : has
  CAFE_CART ||--o{ CAFE_CART_ITEM : contains
  CAFE_PRODUCT ||--o{ CAFE_CART_ITEM : selected
  CAFE ||--o{ CAFE_ORDER : receives
  CAFE_TABLE o|--o{ CAFE_ORDER : assigned
  CAFE_ORDER ||--|| CAFE_INVOICE : invoiced
  CAFE_ORDER ||--|{ CAFE_ORDER_ITEM : snapshots
  CAFE_PRODUCT ||--o{ CAFE_ORDER_ITEM : source
  CAFE_ORDER_ITEM ||--o{ CAFE_ORDER_ITEM_ADDON : snapshots
  ADDON ||--o{ CAFE_ORDER_ITEM_ADDON : source
  CAFE ||--o{ CAFE_INVOICE : issues
  CAFE_INVOICE ||--o{ CAFE_INVOICE_ITEM : contains
  CAFE_INVOICE_ITEM ||--o{ CAFE_INVOICE_ITEM_ADDON : snapshots
  CAFE_INVOICE_ITEM ||--o{ CAFE_INVOICE_ITEM_INGREDIENT : consumes
  CAFE_INVOICE ||--o{ CAFE_INVOICE_REFUND : refunds
  CAFE_INVOICE_REFUND ||--o{ CAFE_INVOICE_REFUND_ITEM : lines
  CAFE ||--o{ CAFE_SHIFT : shifts
  CAFE_SHIFT ||--o{ CAFE_INVOICE : sells
  CAFE_SHIFT ||--o{ CAFE_INVOICE_REFUND : refunds
  CAFE ||--o{ EXPENSE_CATEGORY : groups
  EXPENSE_CATEGORY ||--o{ EXPENSE : contains
  CAFE ||--o{ INGREDIENT : tracks
  INGREDIENT ||--o{ PRODUCT_RECIPE_ITEM : used_in
  CAFE_PRODUCT ||--o{ PRODUCT_RECIPE_ITEM : recipe
  ADDON ||--o{ ADDON_RECIPE_ITEM : recipe
  INGREDIENT ||--o{ ADDON_RECIPE_ITEM : used_in
  INGREDIENT ||--o{ INVENTORY_TRANSACTION : ledger
  CAFE_ORDER ||--o{ INVENTORY_TRANSACTION : deduct_return
  CAFE_INVOICE ||--o{ INVENTORY_TRANSACTION : deduct_return
  CAFE ||--o{ SUPPLIER : buys_from
  SUPPLIER ||--o{ PURCHASE_RECEIPT : supplies
  PURCHASE_RECEIPT ||--o{ PURCHASE_RECEIPT_ITEM : lines
  INGREDIENT ||--o{ PURCHASE_RECEIPT_ITEM : bought
  PURCHASE_RECEIPT ||--o{ INVENTORY_TRANSACTION : receives
  CAFE ||--o{ CAFE_IDEMPOTENCY_RECORD : remembers
~~~

### DigitalMenuSettings (جدید)

یک رکورد به ازای هر کافه:

| فیلد | کاربرد |
|---|---|
| theme | قالب چهارگانه منو |
| appearance | روشن، تاریک یا هماهنگ با دستگاه |
| show_images | نمایش یا عدم نمایش جایگاه تصویر محصولات |
| show_prices | نمایش قیمت |
| show_unavailable | نمایش محصولات ناموجود |
| is_published | وضعیت انتشار منوی عمومی |
| ordering_enabled | فعال بودن ثبت سفارش آنلاین |
| qr_mode | single یا per_table |
| require_table_number | درخواست شماره میز در حالت QR عمومی |
| qr_color_mode | مشکی، سازمانی یا رنگ دلخواه |
| qr_custom_color | رنگ سفارشی با قالب HEX |
| active_publication | آخرین نسخهٔ منتشرشدهٔ فعال (کلید خارجی به DigitalMenuPublication؛ با حذف نسخه NULL می‌شود) |

### DigitalMenuPublication (نسخه‌دار)

نسخهٔ تغییرناپذیر منوی دیجیتال هر کافه که خروجی عمومی از روی آن ساخته می‌شود:

| فیلد | کاربرد |
|---|---|
| cafe | کافهٔ صاحب نسخه |
| version | شمارهٔ نسخه از ۱ و افزایشی؛ یکتایی در `(cafe, version)` |
| published_at | زمان انتشار |
| published_by | کاربر منتشرکننده (مدیر کافه؛ با حذف کاربر NULL می‌شود) |
| note | یادداشت اختیاری انتشار |
| snapshot | JSON کامل خروجی `PublicCafeMenuSerializer` در لحظهٔ انتشار (کافه، تنظیمات، دسته‌ها و محصولات) |
| scan_count | شمارندهٔ بازدید/اسکن موفق مسیرهای عمومی همان نسخه |
| created_at | زمان ساخت رکورد |

نسخه‌ها هیچ‌گاه ویرایش یا حذف نمی‌شوند؛ با حذف کافه هر دو جدول CASCADE می‌شوند. «منتشرشده» یعنی `DigitalMenuSettings.is_published=True` و `active_publication` موجود باشد. انتشار اتمیک است (قفل ردیف تنظیمات) و نسخهٔ `last + 1` را می‌سازد. لغو انتشار فقط `is_published=False` می‌کند و تاریخچه می‌ماند. انتشار دوباره نسخهٔ بعدی را می‌سازد. ویرایش زندهٔ منو تا انتشار بعدی روی نمای عمومی دیده نمی‌شود، اما تنظیمات نمایش (قالب، رنگ، روشن/تاریک و…) از رکورد زندهٔ `DigitalMenuSettings` خوانده می‌شوند. مایگریشن داده‌ای `0023_backfill_digital_menu_publications` (نسخهٔ اصلی) و مکمل آن `0026_fix_digital_menu_publication_backfill` backfill را انجام می‌دهند: برای هر کافه‌ای که `is_published=False` ندارد و نسخهٔ فعال ندارد (شامل کافه‌های بدون ردیف تنظیمات و کافه‌هایی که فقط نسخهٔ غیرفعال/قدیمی دارند) نسخهٔ `last + 1` با snapshot مستقل از مدل‌های زنده و `published_by=None` ساخته می‌شود؛ snapshot شامل قیمت‌های رشته‌ای دو رقم اعشار، حذف محصولات دسته‌های غیرفعال از دسته‌های نامرتبط و شکل همسان با `PublicCafeMenuSerializer` است؛ کافه‌های `is_published=False` دست‌نخورده می‌مانند. مایگریشن داده‌ای `0029_repair_backfilled_digital_menu_snapshots` فقط snapshot انتشارهای فعال بک‌فیل‌شده (`published_by=None`) را بازسازی می‌کند تا داده‌های قدیمی‌تر هم `sort_order`/ترتیب `sort_order, id` و حذف محصولات دستهٔ غیرفعال را داشته باشند؛ انتشارهای دستی (`published_by` مقداردار) تغییر نمی‌کنند. `PATCH settings` اتمیک است و خطای انتشار همهٔ تغییرات را برمی‌گرداند.

### مدل‌های موجود

- CafeTable: شماره و نام میز، وضعیت فعال و qr_token یکتای UUID.
- CafeProduct: نام، توضیح، تصویر، قیمت و وضعیت انتشار محصول.
- ProductCategory: دسته‌بندی و ترتیب نمایش.
- Addon و CafeProductAddon: افزودنی‌های مجاز هر محصول.
- CompanionGroup، CompanionGroupOption و CafeProductCompanionGroup: گروه همراه‌غذا با `min_select`/`max_select`، گزینه‌های آن از افزودنی‌های همان کافه و اتصال گروه به محصول.
- CafeCart و اقلام آن: سبد مهمان در جریان QR میز.
- CafeOrder، CafeOrderItem و CafeOrderItemAddon: سفارش و snapshot نام/قیمت/افزودنی‌ها.
- CafeInvoice، CafeInvoiceItem و CafeInvoiceItemAddon: فاکتور POS (دستی یا سفارش مهمان) با snapshot ردیف‌ها و افزودنی‌ها؛ `discount_type`/`discount_value`/`discount_total`/`tax_total`/`total_price`، `recipe_version` (نسخهٔ رسپی محصول/افزودنی در زمان snapshot) و اتصال اختیاری به `shift`. قفل‌گذاری تراکنش‌های مالی به ترتیب سفارش←فاکتور←شیفت است.
- CafeInvoiceItemIngredient: snapshot مصرف مواد اولیه هر ردیف در زمان کسر موجودی؛ شامل `quantity` کل دستور و `unit_cost` بهای میانگین موزون زمان فروش (فروزن) برای محاسبه بهای تمام‌شدهٔ تاریخی.
- CafeInvoiceRefund و CafeInvoiceRefundItem: سند مرجوعی کامل/جزئی با اتصال به شیفت و مبلغ خالص هر ردیف؛ `refunded_quantity` روی ردیف فاکتور. گزارش‌های بازه‌ای مرجوعی را بر اساس تاریخ ثبت مرجوعی کم می‌کنند و ردیف محصول می‌تواند منفی باشد تا جمع گزارش محصولات با گزارش فروش برابر بماند.
- CafeShift: شیفت صندوق‌دار با وضعیت open/closed/finalized، موجودی اولیه/شمارش‌شده، مغایرت نقدی و اطلاعات تسویه.
- CafeEmployee، CafeEmployeeInvitation و CafeEmployeeActivity: عضویت کاربر در کافه با نقش‌های `manager/cashier/employee/accountant` و `is_active`؛ دعوت با شماره موبایل و توکن هش‌شدهٔ یک‌بارمصرف با اعتبار ۷ روز و وضعیت `pending/accepted/revoked/expired`؛ پیامک دعوت (نام کافه، نقش و لینک `{FRONTEND_BASE_URL}/invite/{token}`) در `SmsMessage` اپ `notifications` ثبت می‌شود؛ دعوت‌نامه با لینک، شمارهٔ جدید را ثبت‌نام و حساب موجود را با ورود همان حساب عضویت را فعال می‌کند؛ سوابق عملیات کارمند (دعوت، ارسال مجدد، پذیرش، تغییر نقش، غیرفعال/فعال‌سازی، حذف دسترسی، ابطال نشست) با کاربر انجام‌دهنده و جزئیات. حذف عضو به‌صورت غیرفعال‌سازی است و دعوت در انتظار را لغو و نشست‌های Refresh را باطل می‌کند.
- ماتریس دسترسی فعلی: خواندن اطلاعات مالی، هزینه‌ها، تأمین‌کنندگان، رسیدهای خرید و گزارش‌ها فقط مدیر و حسابدار؛ نوشتن کارکنان، تنظیمات، منو و رسپی فقط مدیر؛ فاکتور و شیفت برای مدیر و صندوق‌دار؛ سوابق عملیات کارکنان فقط مدیر.
- CafeIdempotencyRecord: پاسخ ذخیره‌شده برای هر `Idempotency-Key` در هر کافه (کلید یکتای `cafe` + `key`).
- FiscalPeriod (اپ `finance`): دوره مالی دستی هر کافه با نام یکتا، بازهٔ شروع/پایان بدون هم‌پوشانی و وضعیت open/closed همراه با زمان و کاربر بستن. سند جدید با تاریخ داخل دوره بسته رد می‌شود؛ بستن دوره فقط قفل می‌کند و سند اختتامیه ندارد.
- LedgerAccount، JournalEntry، JournalLine (اپ `finance`): سرفصل‌های سیستمی (نقد، بانک، موجودی، دریافتنی، پرداختنی، مالیات، سرمایه، درآمد فروش، مرجوعی، تخفیف، بهای تمام‌شده، هزینه عملیاتی)، سند دوطرفهٔ متوازن با سند معکوس و ردیف‌های بدهکار/بستانکار. منابع سند: فروش (`invoice`)، بهای تمام‌شده (`invoice_cogs`)، برگشت آن در مرجوعی (`refund_cogs`) و ابطال (`void_cogs`)، مرجوعی (`refund`)، هزینه (`expense`)، رسید خرید (`purchase_receipt`)، تسویه (`settlement`) و سند معکوس (`reversal`).
- FinanceSettlement (اپ `finance`): تسویهٔ کامل/جزئی بدهی تأمین‌کننده یا طلب مشتری با روش پرداخت، کد یکتایی و سند حسابداری پیوسته.
- ExpenseCategory و Expense: دسته و هزینه عملیاتی با وضعیت active/voided و اطلاعات ابطال بدون حذف.
- CatalogItem (اپ commerce): کالای مرجع مشترک با نام، sku/barcode، نوع و `base_unit`؛ واحدهای مجاز `gram`, `kilogram`, `milliliter`, `liter`, `piece`. تبدیل واحد استاندارد و خودکار است (kg↔g و L↔ml با ضریب ۱۰۰۰) و تبدیل جرم↔حجم بدون چگالی رد می‌شود.
- Ingredient، ProductRecipeItem و AddonRecipeItem: مواد اولیه با واحد ثابت، موجودی، آستانه هشدار و `average_cost` میانگین موزون، اتصال اختیاری به `catalog_item` و دستور تهیه محصول/افزودنی. واحد ماده می‌تواند با واحد کالای مرجع متفاوت ولی هم‌بعد باشد؛ دریافت سفارش توزیع‌کننده مقدار را خودکار به واحد ماده تبدیل می‌کند و هزینه/مقدار رسپی به واحد ماده ثبت می‌شود. پاسخ خط رسپی و پیش‌نمایش هزینه `catalog_item_id`، `catalog_item_name` و `catalog_item_unit` را برمی‌گرداند و اتصال به کالای مرجع غیرهم‌بعد رد می‌شود. `recipe_version` روی `CafeProduct` و `Addon` با هر تغییر رسپی زیاد می‌شود.
- InventoryTransaction: دفتر تغییرناپذیر گردش انبار با نوع purchase/purchase_return/order_deduction/order_return/invoice_deduction/refund_return/adjustment/waste.
- Supplier، PurchaseReceipt و PurchaseReceiptItem: تأمین‌کننده، رسید خرید با ردیف‌های snapshot و بهای میانگین موزون، و وضعیت active/voided. هر رسید فعال یک `purchase_receipt` روی سفارش توزیع‌کننده یا سفارش بازار رستری (`RoasteryPurchaseOrder.purchase_receipt` با `received_at/received_by`) دارد؛ سفارش رستری فقط پس از وضعیت `delivered` و با نگاشت بسته‌ها به کالای کاتالوگ/ماده کافه رسید می‌سازد. سفارش‌های تأمین در API فقط نمایش تجمیعی دارند و سفارش موازی ذخیره نمی‌شود.
- MenuPriceProposal: پیشنهاد بازبینی قیمت محصول یا افزودنی پس از تغییر میانگین بهای ماده اولیه در رسید خرید؛ مبلغ/هزینهٔ قبلی و جدید، قیمت فعلی و پیشنهادی (با حفظ درصد سود فعلی)، رسید مبنا، وضعیت `pending/reviewed/dismissed`، یادداشت و `reviewed_by/reviewed_at`. قیمت منو خودکار تغییر نمی‌کند.
- CafePaymentMethod: فعال/غیرفعال‌کردن چهار روش پرداخت ثابت (`cash`، `card`، `card_to_card`، `online`) برای هر کافه؛ پیش‌فرض همه فعال و انتخاب روش غیرفعال در تسویه/پرداخت جدید رد می‌شود.
- CafeOperationalSettings: سیاست‌های عملیاتی هر کافه با `timezone` (پیش‌فرض `Asia/Tehran`)، `allow_negative_stock` (پیش‌فرض فعال) و `allow_discounts` (پیش‌فرض فعال)؛ منع منفی‌شدن موجودی در کسر انبار و منع ثبت تخفیف وقتی غیرفعال باشند. فاکتورهای باز هر میز فاکتورهای `pending_payment` متصل به سفارش‌های آن میز هستند.

تصویر محصول در فیلد CafeProduct.image ذخیره می‌شود. منوی دیجیتال نباید نسخه جداگانه‌ای از عکس یا قیمت بسازد.

## ۳. چرخه وضعیت سفارش

~~~mermaid
flowchart TD
  A[مهمان منو را باز می‌کند] --> B[انتخاب محصول و افزودنی]
  B --> C[ارسال سفارش به API عمومی]
  C --> D{اعتبارسنجی میز، محصول و قیمت}
  D -->|نامعتبر| E[خطای قابل نمایش به مهمان]
  D -->|معتبر| F[ثبت سفارش pending_approval]
  F --> G[اعلان صندوق و صدای هشدار]
  G --> H{تصمیم صندوق‌دار}
  H -->|رد| I[rejected]
  H -->|تأیید| J[registered]
  J --> K[ساخت فاکتور POS در انتظار پرداخت]
  K --> L{پرداخت}
  L -->|پرداخت شد| M[ثبت payment_status=paid]
  L -->|هنوز پرداخت نشده| N[باقی ماندن فاکتور در انتظار پرداخت]
~~~

وضعیت‌های سفارش:

- pending_approval: منتظر تصمیم صندوق
- registered: تأیید شده و آماده ادامه فرایند
- preparing: در حال آماده‌سازی
- served: سرو شده
- cancelled: لغو شده
- rejected: توسط صندوق رد شده

پرداخت سفارش ردشده، لغوشده یا هنوز تأییدنشده ممنوع است. پرداخت سفارش تأییدشده از endpoint پرداخت ثبت می‌شود.

## ۴. مسیرهای API پیاده‌سازی‌شده/موجود

| متد | مسیر | کاربرد |
|---|---|---|
| GET / PATCH | /cafe/{slug}/digital-menu/settings/ | دریافت و ذخیره تنظیمات منو (فقط مدیر)؛ تغییر `is_published` از همین مسیر هم به انتشار/لغو نسخه‌دار نگاشت می‌شود |
| GET | /cafe/{slug}/menu/ | منوی عمومی به شکل قبلی از نسخهٔ منتشرشدهٔ فعال + تنظیمات زنده + `publication: {version, published_at}`؛ در نبود نسخهٔ فعال ۴۰۴ «منوی این کافه منتشر نشده است.» |
| GET | /public/cafes/{slug}/menu/ | مسیر عمومی قرارداد جدید از نسخهٔ فعال: `{cafe, publication, settings, categories, items}`؛ در نبود نسخهٔ فعال ۴۰۴ |
| GET | /cafe/{slug}/digital-menu/preview/ | پیش‌نمایش احراز هویت‌شده (فقط مدیر)، حتی پیش از انتشار و بدون ساخت نسخه |
| POST | /cafe/{slug}/digital-menu/publication/ | انتشار نسخهٔ جدید (فقط مدیر)؛ ۲۰۱ با `is_published`، `published_at`، `publication_version`، `public_url`؛ بدنهٔ اختیاری `{"note": "..."}` |
| POST | /cafe/{slug}/digital-menu/unpublish/ | لغو انتشار بدون حذف تاریخچه (فقط مدیر)؛ خروجی `{"is_published": false}` |
| GET | /cafe/{slug}/digital-menu/stats/ | آمار اسکن (فقط مدیر): `total_scans`، `is_published`، `active_version` و فهرست `publications` با `version`، `published_at`، `scan_count`، `is_current` |
| POST | /cafe/{slug}/public-orders/ | ثبت سفارش از QR عمومی یا اختصاصی؛ فقط وقتی نسخهٔ فعال منو وجود دارد (وگرنه ۴۰۰ «منوی این کافه منتشر نشده است.»)؛ اعتبارسنجی محصول، افزودنی، قیمت و تنظیمات سفارش‌گیری از snapshot نسخهٔ فعال است |
| GET | /cafe/{slug}/orders/?status=pending_approval | صف سفارش‌های منتظر تأیید در POS |
| GET | /cafe/{slug}/invoices/?status=pending_payment | فاکتورهای پرداخت‌نشده POS برای بازیابی پس از refresh |
| POST | /cafe/{slug}/orders/{id}/accept/ | تأیید سفارش توسط مدیر یا صندوق‌دار |
| POST | /cafe/{slug}/orders/{id}/reject/ | رد سفارش توسط مدیر یا صندوق‌دار |
| POST | /cafe/{slug}/orders/{id}/payment/ | ثبت پرداخت سفارش تأییدشده |
| POST | /cafe/{slug}/orders/{id}/status/ | تغییر وضعیت آماده‌سازی |
| GET | /cafe/{slug}/tables/{id}/qr/ | دریافت PNG QR میز |
| POST | /cafe/{slug}/tables/{id}/qr-rotate/ | چرخش توکن QR میز |
| GET | /cafe/qr/{qr_token}/ | دریافت منوی QR میز از نسخهٔ فعال + `table`؛ در نبود نسخهٔ فعال ۴۰۴ |
| GET | /cafe/{slug}/digital-menu/qr/ | دریافت PNG QR عمومی منو با تنظیمات رنگ ذخیره‌شده (فقط مدیر) |
| GET | /cafe/{slug}/tables/{id}/qr/ | دریافت QR اختصاصی میز با همان تنظیمات رنگ |

همهٔ مسیرها بدون پیشوند `/api/v1` هستند. هر فراخوانی موفق مسیرهای عمومی منو (`/cafe/{slug}/menu/`، `/cafe/qr/{qr_token}/` و `/public/cafes/{slug}/menu/`) `scan_count` نسخهٔ فعال را یک واحد افزایش می‌دهد. جزئیات کامل‌تر در `docs/marketplace_erd_v2_notes_fa.md` (بخش «منوی دیجیتال و انتشار نسخه‌دار») آمده است.

QR میز به آدرس فرانت‌اند /menu/{slug}?tableToken={uuid} اشاره می‌کند. توکن QR از شناسه ترتیبی میز مستقل است و در صورت چرخش، QR چاپ‌شده قبلی از کار می‌افتد.

## ۵. قرارداد ثبت سفارش عمومی

نمونه درخواست:

~~~json
{
  "table_number": "12",
  "items": [
    {
      "cafe_product": 42,
      "quantity": 2,
      "addon_ids": [5]
    }
  ],
  "notes": "بدون شکر"
}
~~~

برای QR اختصاصی میز، به‌جای table_number از table_token استفاده شود.

قواعد:

1. سرور قیمت محصول و افزودنی را از دیتابیس می‌خواند؛ مبلغ ارسالی مرورگر معتبر نیست.
2. محصول باید متعلق به همان کافه و در وضعیت قابل سفارش باشد.
3. افزودنی باید برای همان محصول مجاز و فعال باشد.
4. میز باید متعلق به همان کافه و فعال باشد.
5. در حالت per_table، توکن QR معتبر و متعلق به کافه الزامی است.
6. در حالت single، اگر require_table_number=true باشد شماره میز باید وجود داشته و اعتبارسنجی شود.
7. مقدار اولیه payment_status برابر unpaid است.
8. سفارش با وضعیت pending_approval ذخیره می‌شود.
9. سفارش عمومی فقط وقتی پذیرفته می‌شود که منو نسخهٔ منتشرشدهٔ فعال داشته باشد؛ در غیر این صورت ۴۰۰ «منوی این کافه منتشر نشده است.».
10. قیمت و موجودی از منوی زندهٔ سرور خوانده می‌شوند، نه از snapshot نمایش‌داده‌شده به مشتری.

## ۵.۱ قرارداد مسیر عمومی جدید منو

`GET /public/cafes/{slug}/menu/` بدون احراز هویت و فقط برای کافهٔ `active`؛ پاسخ از snapshot نسخهٔ فعال ساخته می‌شود:

- `cafe`: اطلاعات عمومی کافه از snapshot (`id`, `name`, `slug`, `description`, `logo`, `brand_color`, `address_text`, `city`).
- `publication`: `{version, published_at}` نسخهٔ فعال.
- `settings`: تنظیمات نمایش زنده (`theme`, `appearance`, `show_images`, `show_prices`, `show_unavailable`, `ordering_enabled`, `qr_mode`, `require_table_number`, `complementary_color`).
- `categories`: فهرست `{id, name, description, sortOrder}` دسته‌های دارای محصول در snapshot.
- `items`: فهرست `{id, name, categoryId, description, image, price, available, companions, companionGroups}`؛ محصولات بدون دسته `categoryId=null`؛ `price` رشتهٔ اعشاری؛ `available` فقط برای محصول `published` در snapshot برابر true؛ `companions` از افزودنی‌های فعال همان محصول در snapshot با `{id, name, price}`؛ `companionGroups` فهرست گروه‌های همراه‌غذای همان محصول با `{id, name, minSelect, maxSelect, companions: [{id, name, price}]}` (در صورت نبود گروه، آرایهٔ خالی).

در نبود نسخهٔ فعال (هرگز منتشر نشده یا لغو شده) پاسخ ۴۰۴ با پیام «منوی این کافه منتشر نشده است.» است. مسیرهای عمومی قبلی (`/cafe/{slug}/menu/` و `/cafe/qr/{qr_token}/`) همان snapshot را به شکل قبلی برمی‌گردانند و `publication` (و در QR، `table`) به آن‌ها اضافه می‌شود.

## ۶. قواعد امنیت و دسترسی

- مسیرهای عمومی منو، منوی QR و ثبت سفارش بدون احراز هویت هستند؛ هر سه مسیر عمومی منو (`/cafe/{slug}/menu/`، `/cafe/qr/{qr_token}/` و `/public/cafes/{slug}/menu/`) از throttle `cafe-qr` استفاده می‌کنند و منوی مهمان QR و ثبت سفارش از سطل نوشتن `cafe-qr-write` هم بهره می‌برند. مسیرهای منوی غیر QR هدر احراز هویت را نادیده می‌گیرند.
- تنظیمات، پیش‌نمایش، انتشار، لغو انتشار، آمار اسکن، صف سفارش و تصمیم‌گیری فقط برای عضو همان کافه قابل دسترسی‌اند؛ تنظیمات/پیش‌نمایش/انتشار/لغو/آمار فقط برای مدیر کافه است و صندوق‌دار و حسابدار و کارمند عادی به آن‌ها دسترسی ندارند (۴۰۳).
- مدیر کافه تنظیمات و مدیریت کامل سفارش را انجام می‌دهد؛ صندوق‌دار فقط می‌تواند سفارش را تأیید/رد و پرداخت را ثبت کند.
- کارمند عادی حق تأیید یا پرداخت سفارش را ندارد.
- تمام QuerySetهای سفارش بر اساس کافه عضو احراز هویت‌شده محدود می‌شوند.
- تصویر فقط از فیلد عمومی محصول ارائه می‌شود؛ رسپی، بهای تمام‌شده و موجودی داخلی در API عمومی افشا نمی‌شوند.
- پرداخت سفارش ردشده، لغوشده یا در انتظار تأیید ممنوع است.

## ۷. نکته اتصال POS و وضعیت تحویل

صف سفارش آنلاین از API بک‌اند خوانده می‌شود و POS بعد از تأیید، یک فاکتور محلی با sourceOrderId در بخش «در انتظار پرداخت» ایجاد می‌کند. پس از پرداخت، endpoint سفارش به paid تغییر می‌کند.

**وضعیت فعلی:** مدل و endpointهای فاکتور POS، ردیف‌ها، تخفیف، مالیات، پرداخت/تسویه، ابطال، مرجوعی، شیفت، هزینه، تأمین‌کننده و رسید خرید در بک‌اند `apps.cafes` پیاده شده‌اند. دفترکل دوطرفه، سرفصل‌ها، دوره‌های مالی و گزارش‌های سود و زیان/ترازنامه/دفتر کل در `apps.finance` اضافه شده‌اند و سند بهای تمام‌شده فروش با مرجوعی/ابطال برمی‌گردد. اتصال کامل ماژول فاکتور فرانت‌اند به این APIها و حذف وابستگی localStorage یک کار جداگانه در فرانت‌اند است.

## ۸. معیارهای پذیرش

- چهار قالب منو از نظر چیدمان و سبک واقعاً متفاوت باشند.
- انیمیشن ورود محتوا هنگام اسکرول با احترام به prefers-reduced-motion اجرا شود.
- خاموش بودن گزینه منوی عکس‌دار، جایگاه عکس را از منوی مهمان حذف کند؛ روشن بودن آن جایگاه تصویر یا عکس محصول را نشان دهد.
- عکس و قیمت فقط از فرم اصلی محصول مدیریت شوند.
- پیش‌نمایش مستقل حتی در حالت پیش‌نویس باز شود.
- سفارش آنلاین ابتدا در صف تأیید POS نمایش داده شود و اعلان صوتی قابل فعال‌سازی داشته باشد.
- رد سفارش، فاکتور POS نسازد.
- تأیید سفارش یک فاکتور در انتظار پرداخت ایجاد کند.
- پرداخت فاکتور، وضعیت پرداخت سفارش اصلی را نیز به‌روزرسانی کند.


## ۹. تکمیل هویت بصری و QR Code

تنظیمات جدید در مدل `DigitalMenuSettings` نگهداری می‌شوند و برای پیش‌نمایش و منوی منتشرشده یکسان هستند:

| فیلد | کاربرد |
|---|---|
| `complementary_color` | رنگ مکمل قالب؛ رنگ اصلی از `Cafe.brand_color` خوانده می‌شود |
| `qr_color_mode` | رنگ ماژول‌های QR: مشکی، سازمانی یا دلخواه |
| `qr_custom_color` | رنگ HEX دلخواه QR |
| `qr_background_mode` | شفاف، مشکی، سفید، سازمانی یا دلخواه |
| `qr_custom_background` | رنگ HEX پس‌زمینه دلخواه |

### APIهای تنظیمات

بدون پیشوند `/api/v1`:

- `GET /cafe/{slug}/digital-menu/settings/` دریافت تنظیمات (فقط مدیر)
- `PATCH /cafe/{slug}/digital-menu/settings/` ذخیره تنظیمات (فقط مدیر)؛ تغییر `is_published` به انتشار/لغو نسخه‌دار نگاشت می‌شود
- `GET /cafe/{slug}/digital-menu/preview/` دریافت همان ساختار منوی عمومی زنده، بدون الزام انتشار (فقط مدیر)
- `POST /cafe/{slug}/digital-menu/publication/` انتشار نسخهٔ جدید (فقط مدیر)
- `POST /cafe/{slug}/digital-menu/unpublish/` لغو انتشار (فقط مدیر)
- `GET /cafe/{slug}/digital-menu/stats/` آمار اسکن نسخه‌ها (فقط مدیر)
- `GET /cafe/{slug}/digital-menu/qr/` دریافت PNG QR عمومی با تنظیمات رنگ و پس‌زمینه ذخیره‌شده (فقط مدیر)
- `GET /cafe/{slug}/tables/{id}/qr/` دریافت QR اختصاصی میز با همان تنظیمات رنگ
- `GET /public/cafes/{slug}/menu/` دریافت منوی منتشرشده با شکل قراردادی جدید (عمومی)

نمونه PATCH:

~~~json
{
  "theme": "editorial",
  "appearance": "dark",
  "complementary_color": "#c9a66b",
  "qr_color_mode": "brand",
  "qr_background_mode": "transparent",
  "show_images": true,
  "show_prices": true
}
~~~

اعتبارسنجی رنگ‌های HEX در Serializer و مدل انجام می‌شود. رنگ دلخواه QR در زمان ذخیره (PATCH تنظیمات) هم اعتبارسنجی می‌شود: روشنایی نسبی رنگ (`luminance`) باید حداکثر ۰٫۴۸ باشد (هم‌راستا با فرانت‌اند) وگرنه خطای ۴۰۰ روی `qr_custom_color` برمی‌گردد؛ این بررسی وقتی `qr_color_mode="custom"` باشد روی رنگ ذخیره‌شدهٔ قبلی هم اعمال می‌شود. در تولید PNG، کنتراست رنگ ماژول‌ها و پس‌زمینه کنترل می‌شود؛ پس‌زمینه شفاف با کانال Alpha تولید می‌شود. برای زمینه‌های تیره، رنگ ماژول‌ها روشن انتخاب می‌شود. توجه: QR معکوس (ماژول روشن روی زمینه تیره) ممکن است در برخی دوربین‌ها و اسکنرهای قدیمی پشتیبانی نشود؛ قبل از چاپ انبوه باید با دستگاه‌های هدف آزمایش شود.

پیش‌نمایش و منوی عمومی از کامپوننت مشترک `PublicCafeMenu` و همان Serializer عمومی استفاده می‌کنند؛ تفاوت پیش‌نمایش فقط نوار هشدار و غیرفعال بودن ارسال سفارش واقعی است. پیش‌نمایش همیشه منوی زندهٔ فعلی را نشان می‌دهد، در حالی که نمای عمومی از آخرین نسخهٔ منتشرشدهٔ فعال (snapshot) خوانده می‌شود و در نبود آن ۴۰۴ می‌دهد. در نتیجه رنگ‌ها، قالب، حالت روشن/تاریک، عکس‌ها، قیمت‌ها و دسته‌بندی‌ها از یک قرارداد داده خوانده می‌شوند.

## ۱۰. جمع‌بندی رفتار انتشار نسخه‌دار

- نخستین انتشار: نسخه ۱ ساخته می‌شود، `active_publication` به آن اشاره می‌کند و `is_published=True` می‌شود.
- انتشار دوباره: نسخهٔ بعدی از منوی زندهٔ لحظهٔ انتشار ساخته می‌شود؛ نسخه‌های قبلی دست‌نخورده می‌مانند.
- لغو انتشار: `is_published=False`؛ مسیرهای عمومی ۴۰۴ می‌دهند، اما نسخه‌ها و شمارنده‌ها باقی می‌مانند و انتشار بعدی نسخه را ادامه می‌دهد.
- آمار: مجموع `scan_count` همهٔ نسخه‌ها، `is_published` بر اساس وجود نسخهٔ فعال، `active_version` (در حالت لغوشده `null`) و فهرست نزولی نسخه‌ها با `is_current`.
- هر تغییر در کد انتشار یا قرارداد عمومی باید حداقل تست‌های `DigitalMenuPublicationTests` در `apps/cafes/tests.py` را به‌روز کند.
