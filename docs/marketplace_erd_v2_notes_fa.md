# ERD بازطراحی‌شده بازار رستری و کافه

## فایل اصلی
`marketplace_erd_v2.dbml` در `D:\rinna` نگهداری می‌شود و نسخهٔ همسان آن داخل مخزن در `docs/marketplace_erd_v2.dbml` (شاخهٔ `backend`) قرار دارد تا همه به آن دسترسی داشته باشند. هر دو نسخه باید هم‌زمان به‌روز شوند. فایل را می‌توان در https://dbdiagram.io وارد کرد؛ منبع DBML نسخهٔ قابل نگهداری و ویرایش‌پذیر ساختار است. این ERD در ۱۴۰۵-۰۹-۲۶ (۲۰۲۶-۱۲-۱۷) با مدل‌های واقعی Django یکسان شد: ۷۲ جدول در اپ‌های `accounts`، `roasteries`، `cafes`، `commerce`، `finance`، `marketplace` و `leads`. جدول‌های Article در کد پیاده نشده‌اند و در ERD نیستند.

## اصول
- نمودار به چند نمای دامنه‌ای (TableGroup) تقسیم شده است.
- هر جدول نام فنی انگلیسی دارد؛ ستون‌های PK و FK در هر جدول مشخص شده‌اند.
- رابطهٔ FK با `Ref:` در انتهای فایل آمده است. `>` یعنی FK به جدول والد؛ `-` یعنی رابطهٔ مستقیم یک‌به‌یک.
- نام جدول واقعی PostgreSQL در Note هر جدول آمده است (مثلاً `cafes_cafeorder`).
- حذف‌ها: بیشتر FKها `PROTECT` هستند؛ موارد `CASCADE` و `SET_NULL` در انتهای DBML فهرست شده‌اند.

## تصمیم‌های قطعی ثبت‌شده
- هر شعبه کافه یک رکورد مستقل `Cafe` است و `CafeBranch` نداریم.
- حساب احراز هویت مشترک `CustomUser` استفاده می‌شود.
- کارمند کافه می‌تواند در چند کافه کار کند؛ یکتایی عضویت روی `(cafe_id, user_id)` است.
- کارمند یا مالک رستری می‌تواند در چند رستری عضو باشد؛ `user_id` در `RoasteryEmployee` دیگر یکتا نیست.
- سفارش QR داخل کافه بدون ورود ممکن است.
- `CafeCart` برای هر کافه مستقل است و مشتری می‌تواند برای چند کافه هم‌زمان سبد داشته باشد.
- سفارش خرید کافه از رستری با سفارش مشتری از کافه دو جریان جدا هستند.
- در خرید مستقیم از رستری، ورود به حساب الزامی است.
- هر سبد خرید رستری فقط به یک رستری تعلق دارد؛ سبد مشتری از چند رستری مستقل است.
- خریدار هنگام افزودن محصول رستری اندازه بسته (وزن یا حجم) را انتخاب می‌کند؛ هر اندازه قیمت و موجودی مستقل دارد.
- موجودی Variant تعداد بسته آماده فروش است.
- هنگام نهایی‌سازی سفارش رستری موجودی کم و در لغو سفارش بازگردانده می‌شود.
- آدرس زمان ثبت سفارش snapshot می‌شود؛ ویرایش آدرس سفارش، پروفایل را تغییر نمی‌دهد.
- خریدار روش ارسال را از روش‌های فعال رستری انتخاب می‌کند؛ نام، نوع و هزینه در سفارش snapshot می‌شوند.
- سفارش خرید رستری نیازمند تأیید دستی رستری نیست.
- وضعیت رستری فقط با `status` چهارحالته (`pending`، `active`، `rejected`، `suspended`) مشخص می‌شود؛ فیلد `is_verified` حذف شد.
- هر رستری یک مالک دارد ولی `owner_user_id` دیگر یکتا نیست؛ مالک خودکار عضویت مدیر در همان رستری می‌گیرد.
- تصویر پروفایل رستری و تصویر محصول هر دو فایل آپلودی هستند.
- نامک رستری می‌تواند فارسی باشد.
- اندازه بسته با `quantity` و `unit` ذخیره می‌شود؛ کیلوگرم و لیتر ورودی مجازند ولی پیش از ذخیره به گرم و میلی‌لیتر تبدیل می‌شوند.
- فعلاً همهٔ بسته‌های یک محصول یک واحد دارند (وزنی یا حجمی).
- کد محصول خالی یا فاصله‌دار به NULL تبدیل می‌شود.
- حذف محصول دارای بسته مجاز نیست؛ API محصول را بایگانی می‌کند.
- رستری پیش از ساخت، با `RoasteryPartnershipRequest` درخواست همکاری می‌دهد؛ تأیید مدیر سامانه رستری فعال و عضویت مدیر مالک را می‌سازد و رد درخواست هیچ رستری نمی‌سازد.
- چرخه وضعیت سفارش رستری پنج‌حالته است: `registered` → `processing` → `shipped` → `delivered` و `cancelled`. مدیر رستری وضعیت را جلو می‌برد و تا پیش از `shipped` می‌تواند لغو کند؛ خریدار فقط در وضعیت `registered` می‌تواند لغو کند. موجودی در لغو فقط یک‌بار بازمی‌گردد و سفارش لغوشده دیگر تغییر نمی‌کند.
- نشانی سفارش رستری ساختاریافته است: `province`، `city`، `postal_code` و `delivery_address`. استان، شهر و متن نشانی اجباری‌اند و کدپستی اختیاری ولی ۱۰ رقمی است.
- پروفایل `Customer` نشانی پیش‌فرض ساختاریافته دارد (`province`، `city`، `postal_code`، `default_address`) و در اولین افزودن به سبد خرید خودکار ساخته می‌شود. در این گام `birth_date` (اختیاری) و مختصات جغرافیایی نشانی (`latitude` بین ۹۰- تا ۹۰ و `longitude` بین ۱۸۰- تا ۱۸۰، هر دو اختیاری ولی باید با هم ثبت شوند) اضافه شدند و از `GET/PATCH /customer/profile/` برای کاربر واردشده قابل خواندن/ویرایش‌اند.
- سبد و سفارش رستری از دو نوع خریدار پشتیبانی می‌کند: مشتری شخصی (`customer_id`) یا کافه (`cafe_id`)، با قید انحصار متقابل (XOR) در سطح پایگاه داده (`chk_rcart_buyer_xor` و `chk_rorder_buyer_xor`). یکتایی سبد فعال برای هر `(roastery_id, cafe_id)` با قید شرطی `uq_active_cart_roastery_cafe` تضمین می‌شود.
- مسیرهای خرید کافه از رستری زیر کارتابل همان کافه قرار دارند (`/cafe/<slug>/roastery-cart/...` و `/cafe/<slug>/roastery-orders/...`). همهٔ اعضای فعال کافه می‌توانند سبد و سفارش‌های خرید کافه را ببینند، اما افزودن/ویرایش/حذف اقلام سبد، ثبت سفارش و لغو سفارش فقط مجاز برای مدیر کافه است.
- در ثبت سفارش خرید کافه از رستری، فیلدهای گیرنده و نشانی تحویل (`recipient_name`، `recipient_phone`، `province`، `city`، `delivery_address`) به‌طور پیش‌فرض از پروفایل همان کافه برداشته می‌شوند و در هر سفارش قابل بازنویسی هستند؛ اگر پس از اعمال پیش‌فرض هرکدام خالی بماند خطای اعتبارسنجی فارسی برگردانده می‌شود.
- `payment_method` سفارش رستری اکنون انتخاب ثابت `cash-on-delivery` (پیش‌فرض) یا `online` دارد و `payment_status` با مقادیر `unpaid` (پیش‌فرض هنگام ثبت سفارش)، `paid` و `refunded` ذخیره می‌شود؛ ثبت سفارش با روش نامعتبر رد می‌شود. تغییر وضعیت پرداخت فقط با اکشن مدیر رستری `POST /roastery/orders/<id>/payment/` ممکن است. پرداخت آنلاین فعلاً به درگاه متصل نیست و سفارش با وضعیت `unpaid` ثبت می‌شود.
- `unit_price` قلم سبد (رستری و کافه) قیمت زمان افزودن است؛ سفارش قیمت لحظهٔ ثبت را snapshot می‌کند.
- هر روش ارسال رستری یک نوع دارد (`method_type`): `courier` (پیک)، `post` (پست) یا `pickup` (تحویل حضوری). نوع در تعریف روش انتخاب می‌شود و در API رستری اجباری است. نوع روش در سفارش هم snapshot می‌شود (`shipping_method_type`) تا تغییر بعدی نوع، سفارش‌های ثبت‌شده را عوض نکند.
- تحویل حضوری (`pickup`) پشتیبانی می‌شود: هزینهٔ ارسال آن باید صفر باشد (اعتبارسنجی API و صفر اجباری در ثبت سفارش)، و در ثبت سفارش خریدار شخصی یا کافه، استان/شهر/نشانی تحویل برای آن اجباری نیست. `payment_method` نامعتبر در ثبت سفارش رد می‌شود.
- ثبت نظر و امتیاز محصول رستری فقط برای خریداری مجاز است که سفارش تحویل‌شده (`delivered`) شامل یکی از بسته‌های همان محصول دارد.
- هر کاربر برای هر محصول فقط یک نظر دارد (`uq_product_review_user`) و می‌تواند نظر خودش را ویرایش یا حذف کند؛ ثبت دوباره برای همان محصول رد می‌شود.
- نظرها وضعیت بررسی دارند (`status`: `pending` پیش‌فرض، `approved`، `rejected`)؛ فقط نظرهای `approved` در فهرست عمومی و میانگین امتیازها شمرده می‌شوند و صاحب نظر نظر خودش را در هر وضعیتی می‌بیند. ویرایش نظر آن را به `pending` برمی‌گرداند و پاسخ قبلی رستری را پاک می‌کند. رستری می‌تواند از مسیرهای `GET /roastery/reviews/` و اکشن‌های `approve`/`reject`/`reply` (فقط مدیر) وضعیت را تغییر دهد و پاسخ ثبت کند (`reply`، `replied_at`)؛ قید `chk_roastery_review_reply_state` خالی‌بودن هم‌زمان متن پاسخ و زمان پاسخ یا پرشدگی هم‌زمان هر دو را تضمین می‌کند. متن نظر اختیاری و امتیاز ۱ تا ۵ اجباری است.
- میانگین (با دو رقم اعشار) و تعداد امتیاز هر محصول و هر رستری فقط از نظرهای `approved` محاسبه و در فهرست و جزئیات برگردانده می‌شود؛ محصول یا رستری بدون نظر تأییدشده میانگین `null` و تعداد صفر دارد.
- محصولات منوی کافه `sort_order` دارند (پیش‌فرض ۰) و در فهرست مدیر و منوی عمومی به ترتیب `sort_order, id` نمایش داده می‌شوند.
- بسته‌های رستری علاوه بر مقدار/واحد پایه (`quantity`/`unit`)، مقدار/واحد انتخابی کاربر را در `display_quantity`/`display_unit` نگه می‌دارند (مثلاً «۱ کیلوگرم» به‌جای «۱۰۰۰ گرم») و برچسب اندازهٔ بسته در سبد، سفارش و گزارش انبار از همین نمایش استفاده می‌کند. تبدیل به واحد پایه همچنان در ذخیره‌سازی و قید `chk_roastery_variant_base_unit` برقرار است.
- فایل‌های تصویر قدیمی (`Cafe.logo`، `CafeProduct.image`، `Roastery.avatar`، `RoasteryProduct.image`) هنگام جایگزینی یا حذف ردیف از فضای ذخیره‌سازی پاک می‌شوند.
- با حذف محصول، نظرهای آن هم حذف می‌شوند (CASCADE)؛ اتصال نظر به کاربر PROTECT است.
- کافه مثل رستری با `CafePartnershipRequest` درخواست همکاری می‌دهد؛ تأیید مدیر سامانه کافهٔ فعال و عضویت `manager` را برای نام کاربری داده‌شده می‌سازد و رد درخواست هیچ کافه‌ای نمی‌سازد.
- کافه فیلد مالک ندارد؛ مدیریت کافه با عضویت `CafeEmployee` با نقش `manager` است و یک کاربر می‌تواند هم‌زمان در چند کافه کار کند.
- مسیرهای فضای کاری کافه نامک کافه را در مسیر دارند (`/cafe/<slug>/...`) و دسترسی بر اساس عضویت کاربر در همان کافه است.
- در گام هویت کافه و سفارش کافه، در فضای کاری فقط مدیر کافه اجازهٔ نوشتن دارد (پروفایل، کارمندان، میزها، تغییر وضعیت و پرداخت سفارش) و صندوق‌دار و کارمند فقط می‌خوانند. (ماتریس نقش در فاز ۱۱ دقیق‌تر شد؛ پایین‌تر ببینید.)
- کافهٔ غیر‌فعال (وضعیت غیر از `active`) از فضای کاری مسدود می‌شود.
- یک حساب می‌تواند چند مغازه داشته باشد: مالک چند رستری و عضو چند رستری. قید یکتای قبلی روی `user_id` برداشته شد؛ یکتایی فقط `(roastery_id, user_id)` است و تأیید درخواست همکاری برای کاربری که مغازه یا عضویت دیگری دارد پذیرفته می‌شود.
- رستری دو فیلد تازه دارد: `province` و `address_text`. `mobile_phone` در API اجباری است ولی ردیف‌های قدیمی می‌توانند خالی باشند.
- نامک کافه و رستری فقط‌خواندنی و خودکار است؛ ویرایش آن از API ممکن نیست.
- وضعیت کافه جای `is_active` را گرفت: `pending`، `active`، `rejected`، `suspended`. فضای کاری فقط کافهٔ `active` را می‌پذیرد و منوی عمومی فقط کافهٔ فعال را نشان می‌دهد.
- کافه سه فیلد تماس و مکان تازه دارد: `province`، `landline_phone`، `mobile_phone` (در API اجباری).
- شماره تماس کاربر (`CustomUser.phone`) وقتی خالی نباشد یکتاست؛ شماره خالی برای حساب کارکنان مجاز است (`uq_user_phone_nonempty`).
- ورود و ثبت‌نام سقف نرخ دارند: ورود ۱۰ بار در دقیقه و ثبت‌نام ۵ بار در ساعت؛ هر دو با متغیر محیطی قابل تغییرند.
- دسته‌بندی‌های منو (`ProductCategory`) و افزودنی‌ها (`Addon`) اختصاصی هر کافه هستند؛ نام دسته‌بندی در همان کافه یکتا است و نام افزودنی محدودیت یکتایی ندارد.
- وضعیت محصول منو چهارحالته است: `draft` (پیش‌نویس)، `published` (منتشرشده)، `unavailable` (موقتاً ناموجود؛ در منوی مشتری دیده می‌شود ولی قابل سفارش نیست)، `archived` (بایگانی‌شده).
- وضعیت افزودنی دوحالته است: `active` (فعال؛ در منوی مشتری دیده و انتخاب می‌شود) و `inactive` (غیرفعال؛ پنهان و غیرقابل انتخاب).
- قیمت افزودنی یک قیمت ثابت روی خود افزودنی است و قیمت صفر یعنی رایگان؛ قیمت اختصاصی هر محصول فعلاً وجود ندارد.
- محصول منو می‌تواند بدون دسته‌بندی باشد؛ در منوی مشتری، محصولاتِ دسته‌بندی‌های غیرفعال و دسته‌بندی‌های بدون محصول قابل نمایش پنهان می‌مانند.
- محصول و افزودنی متصل باید متعلق به یک کافه باشند.
- حذف محصول منو از طریق API آن را بایگانی می‌کند؛ حذف افزودنی آن را غیرفعال می‌کند؛ دسته‌بندی دارای محصول حذف نمی‌شود.
- منوی عمومی مشتری بدون ورود: `GET /cafe/<slug>/menu/` فقط کافهٔ فعال را نشان می‌دهد (از نسخهٔ منتشرشدهٔ فعال؛ پایین‌تر ببینید).
- QR هر میز در بک‌اند ساخته می‌شود؛ تصویر PNG از `GET /cafe/<slug>/tables/<id>/qr/` و نشانی داخل آن صفحهٔ فرانت `<FRONTEND_BASE_URL>/menu/<slug>?tableToken=<qr_token>` است.
- `POST /cafe/<slug>/tables/<id>/qr-rotate/` توکن تازه می‌دهد و QR چاپ‌شدهٔ قبلی را باطل می‌کند؛ فقط مدیر کافه مجاز است.
- مشتری با اسکن QR منوی همان میز را از `GET /cafe/qr/<qr_token>/` بدون ورود می‌گیرد؛ پاسخ شامل اطلاعات کافه، میز و منو است و `cafe_slug` یا شناسهٔ میز ازسوی مشتری فرستاده نمی‌شود.
- توکن ناشناس، میز غیرفعال و کافهٔ غیرفعال خطای ۴۰۰ فارسی می‌گیرند؛ سقف نرخ مسیرهای مهمان جداگانه است: خواندن منو/سبد/پیگیری ۲۰۰ درخواست در دقیقه (`CAFE_QR_THROTTLE_RATE`) و نوشتن سبد/ثبت سفارش ۱۲۰ درخواست در دقیقه (`CAFE_QR_WRITE_THROTTLE_RATE`).

### سبد و سفارش مهمان کافه (افزوده‌شده در مایگریشن cafes/0004)
- سبد سروری مهمان با `CafeCart`: به کافه **و** میز وصل است (`table` در مدل واقعی اجباری است) و `session_token` یکتا دارد. هر موبایل سبد خودش را می‌گیرد. سبدی که بیش از ۳ ساعت (قابل تنظیم با `CAFE_CART_EXPIRY_HOURS`) بدون تغییر بماند، هنگام مراجعهٔ دوباره یا با دستور مدیریتی `abandon_expired_carts` به وضعیت `abandoned` می‌رود و دیگر قابل استفاده نیست؛ هر تغییر روی اقلام سبد، زمان آخرین فعالیت سبد را تازه می‌کند. سقف سبدهای فعال هم‌زمان هر میز به‌طور پیش‌فرض ۲۰ عدد (قابل تنظیم با `CAFE_TABLE_MAX_ACTIVE_CARTS`) است و پیش از شمارش، سبدهای منقضی‌شدهٔ همان میز رهاشده می‌شوند.
- `CafeCartItem` یک خط سبد است و `unit_price` قیمت یک واحد همراه افزودنی‌ها در زمان افزودن را نگه می‌دارد. قید یکتای `(cart_id, cafe_product_id)` عمداً وجود ندارد، چون یک محصول با افزودنی متفاوت خط جداست. سقف تعداد در سرویس: `CART_MAX_QUANTITY=99`.
- `CafeCartItemAddon` افزودنی انتخاب‌شده برای یک خط سبد است با ستون `price` (قیمت همان لحظه) و قید یکتای `(cart_item_id, addon_id)`.
- ثبت سفارش مهمان: `POST /cafe/qr/<qr_token>/orders/` با سرویس `place_cafe_order`؛ سبد فعال باید باشد، کافه و میز فعال باشند، سبد خالی نباشد. در ثبت سفارش نام و قیمت هر خط و هر افزودنی snapshot می‌شوند (`CafeOrderItem.product_title`، `CafeOrderItemAddon.addon_title` و `price`). وضعیت سبد `converted` می‌شود و سفارش در وضعیت `pending_approval` ساخته می‌شود.
- `CafeOrder.session_token` از سبد کپی می‌شود (نمایه‌شده، یکتا نیست) تا مهمان سفارش خودش را با `GET /cafe/qr/<qr_token>/orders/<order_number>/` پیدا کند؛ توکن اشتباه خطای ۴۰۰ می‌گیرد.
- `CafeOrder.table` در مدل nullable است، ولی در مسیر مهمان فعلی همیشه مقدار دارد. فیلدهای نوع سفارش، مشتری، اطلاعات مهمان، آدرس تحویل و تخفیف در مدل فعلی وجود ندارند.
- چرخه وضعیت سفارش کافه شش‌حالته است: `pending_approval` (در انتظار تأیید صندوق) ← با تأیید `registered` یا با رد `rejected`؛ سپس `registered` ← `preparing` ← `served` و `cancelled` از `registered` یا `preparing`. پرش مرحله ممنوع است (سرویس و جدول `CAFE_ORDER_STATUS_TRANSITIONS`). سفارش `served`، `cancelled` یا `rejected` دیگر جلو نمی‌رود.
- تأیید و رد سفارش در انتظار با مسیرهای `accept/` و `reject/` انجام می‌شود و برای مدیر یا صندوق‌دار کافه مجاز است؛ تغییر وضعیت صفتی (`status/`) فقط مدیر کافه است.
- پرداخت سفارش کافه جدا از وضعیت سفارش است: `payment_status` دوحالته (`unpaid`/`paid`) و نقدی دستی با سرویس `set_cafe_order_payment` (مسیر `payment/` برای مدیر یا صندوق‌دار). سفارش لغوشده یا ردشده پرداخت نمی‌گیرد. درگاه آنلاین هنوز نیست.
- API مدیر کافه: `GET /cafe/<slug>/orders/` (فهرست همان کافه، با فیلتر `?status=`)، `GET /cafe/<slug>/orders/<pk>/`، `POST .../status/` فقط مدیر کافه، و `POST .../accept/`، `.../reject/`، `.../payment/` برای مدیر یا صندوق‌دار. همهٔ اعضا فهرست و جزئیات را فقط برای کافهٔ خودشان می‌خوانند.
- API مهمان (بدون ورود، `AllowAny` با سقف نرخ `cafe-qr`): ساخت سبد `POST /cafe/qr/<qr_token>/cart/`، دیدن سبد `GET /cafe/qr/<qr_token>/cart/<session_token>/`، افزودن قلم `POST /cafe/qr/<qr_token>/cart/items/`، تغییر تعداد و حذف قلم `PATCH` و `DELETE /cafe/qr/<qr_token>/cart/items/<pk>/`، ثبت سفارش `POST /cafe/qr/<qr_token>/orders/`، پیگیری سفارش `GET /cafe/qr/<qr_token>/orders/<order_number>/`.
- خطای لنگر صفحه‌بندی: در `StandardResultsSetPagination` با `page_size=20` فهرست سفارش‌های مدیر به شکل `{count, next, previous, results}` برگردانده می‌شود.

### انبار، دستور تهیه و بهای تمام‌شده (فازهای ۴، ۷، ۹، ۱۰)
- `Ingredient`: ماده اولیهٔ انبار هر کافه با نام یکتا در همان کافه (`uq_ingredient_name_per_cafe`)، واحد `gram`/`kilogram`/`milliliter`/`liter`/`piece`، `current_stock` (می‌تواند منفی شود)، `low_stock_threshold` غیرمنفی، `average_cost` (میانگین موزون از رسیدهای خرید فعال، چهار رقم اعشار) و `is_active`. حذف از API غیرفعال‌سازی است.
- `Ingredient.catalog_item_id`: اتصال اختیاری به کالای مرجع `commerce.CatalogItem` (PROTECT). واحد کالای مرجع و واحد ماده باید هم‌بعد باشند (جرم با جرم، حجم با حجم، عدد با عدد) وگرنه سریالایزر خطای فارسی می‌دهد. تبدیل استاندارد `kilogram↔gram` و `liter↔milliliter` در ماژول `apps.commerce.units` است؛ تبدیل جرم↔حجم رد می‌شود.
- `ProductRecipeItem` و `AddonRecipeItem`: اقلام دستور تهیه با مقدار مثبت به **واحد خود ماده**؛ محصول/افزودنی و ماده باید متعلق به یک کافه باشند. با هر افزودن/ویرایش/حذف قلم رسپی، `recipe_version` روی `CafeProduct`/`Addon` یک واحد بالا می‌رود (`bump_product_recipe_version`/`bump_addon_recipe_version`).
- `InventoryTransaction`: دفتر تغییرناپذیر گردش انبار با قید `quantity_delta <> 0` و انواع `purchase`، `purchase_return`، `order_deduction`، `order_return`، `invoice_deduction`، `refund_return`، `adjustment`، `waste`. ثبت دستی فقط سه نوع `purchase`، `waste`، `adjustment` است. ورود دستی روی `average_cost` اثر ندارد.
- کسر خودکار سفارش مهمان: هنگام ورود به `preparing` مواد اولیهٔ کل اقلام با `select_for_update` مرتب بر اساس شناسه یک‌بار کسر و `inventory_deducted_at` ثبت می‌شود؛ در لغو سفارش کسرشده همان مقادیر یک‌بار برمی‌گردد و `inventory_returned_at` ثبت می‌شود. کسر/بازگشت فاکتور دستی هم با `invoice_deducted_at`/`inventory_returned_at` یک‌بار است.
- `Supplier` (کافه): تأمین‌کنندهٔ داخلی کافه با نام یکتا در همان کافه؛ حذف = غیرفعال‌سازی. `PurchaseReceipt`/`PurchaseReceiptItem`: رسید خرید دستی با شمارهٔ یکتا، تاریخ خرید، تأمین‌کنندهٔ اختیاری، ردیف‌های snapshot (نام و واحد ماده) و `unit_cost = line_total / quantity` با چهار رقم اعشار. ثبت رسید اتمیک است: زیر قفل ردیف ماده، موجودی افزایش، گردش `purchase` با ارجاع به رسید ثبت و `average_cost` از روی همهٔ رسیدهای فعال همان کافه بازمحاسبه می‌شود. رسید پس از ثبت ویرایش نمی‌شود؛ ابطال بدون حذف (`voided` + `voided_at/voided_by/void_reason`) با گردش `purchase_return` و بازگشت موجودی و بازمحاسبهٔ میانگین است. منفی‌شدن موجودی هنگام ابطال مانع ثبت نیست.
- `Cafe.tax_rate`: نرخ مالیات فروش به درصد (۰ تا ۱۰۰، قید `chk_cafe_tax_rate_range`). قیمت‌های منو **شامل مالیات**‌اند: در `_recalculate_invoice_totals` پس از کسر تخفیف، `tax_total = round(after_discount × tax_rate ÷ (100 + tax_rate))` و `total_price = subtotal - discount_total`. مالیات داخل جمع است، نه اضافه بر آن.
- `CafeInvoiceItemIngredient`: snapshot مصرف مواد اولیهٔ هر ردیف فاکتور همراه `unit_cost` (همان `average_cost` ماده در لحظهٔ کسر، چهار رقم اعشار، قید غیرمنفی). این مقدار مبنای محاسبهٔ بهای تمام‌شدهٔ فروش و سند COGS است. مرجوعی و ابطال از همین snapshot برمی‌گردانند.
- `CafeInvoiceItem.recipe_version` و `CafeInvoiceItemAddon.recipe_version`: نسخهٔ رسپی محصول/افزودنی در زمان فروش در ردیف فاکتور snapshot می‌شود. پیش‌نمایش هزینهٔ رسپی (`cost-preview`) از `average_cost` فعلی و اقلام رسپی محاسبه می‌شود.
- تبدیل واحد در فاز ۱۰: ماده می‌تواند `kilogram` یا `liter` باشد؛ اعتبارسنجی هم‌بعدی اتصال به کالای مرجع؛ خط رسپی و پیش‌نمایش هزینه کالای مرجع را نشان می‌دهد؛ مقدار سفارش توزیع‌کننده هنگام ورود به انبار به واحد ماده تبدیل می‌شود (`convert_quantity`).

### فروش و مالی صندوق (فاز ۶)
- `CafeInvoice.order` اختیاری شد تا فاکتور باز دستی صندوق بدون سفارش مهمان ساخته شود (فاکتور سفارش مهمان هم‌زمان با تأیید سفارش ساخته می‌شود). `CafeInvoiceItem` و `CafeInvoiceItemAddon` snapshot اقلام و افزودنی‌ها را نگه می‌دارند؛ فاکتور سفارش مهمان قفل است و فاکتور دستی تا پیش از پرداخت قابل افزودن/ویرایش/حذف ردیف است.
- تخفیف در سطح فاکتور `none`/`percent`/`amount` است؛ جمع ردیف‌ها، تخفیف (سقف جمع ردیف‌ها) و مبلغ نهایی در سرور محاسبه و `subtotal`، `discount_total`، `tax_total` و `total_price` ذخیره می‌شوند. اگر سیاست `allow_discounts` کافه خاموش باشد، تخفیف رد می‌شود.
- `CafeInvoice.status`: `pending_payment`، `paid`، `cancelled`؛ `payment_method`: `cash`/`card`/`card_to_card`/`online` که باید در `CafePaymentMethod` همان کافه فعال باشد وگرنه تسویه رد می‌شود.
- تسویهٔ فاکتور (`POST /cafe/<slug>/invoices/<pk>/payments/` و `checkout/`) اتمیک است، در صورت وجود شیفت باز همان کاربر به آن وصل می‌شود (در نبود شیفت باز مسدود نمی‌شود و فاکتور بدون شیفت ثبت می‌شود) و برای فاکتور دستی مصرف مواد اولیه را یک‌بار از انبار کسر و snapshot می‌کند.
- سرآیند اختیاری `Idempotency-Key` روی تسویه/ابطال/مرجوعی/ساخت و ابطال رسید خرید در `CafeIdempotencyRecord` (یکتا در هر کافه) ذخیره می‌شود؛ تکرار همان کلید همان پاسخ ذخیره‌شده را با سرآیند `Idempotent-Replayed` برمی‌گرداند و استفادهٔ همان کلید برای عملیات دیگر رد می‌شود.
- ترتیب قفل تراکنش‌های مالی سفارش←فاکتور←شیفت است و چند شیفت در یک تراکنش به ترتیب شناسه قفل می‌شوند. فاکتور وابسته به شیفت بسته‌شده یا نهایی‌شده قابل تغییر نیست. بستن شیفت و پرداخت با قفل ردیف شیفت سریال می‌شوند.
- ابطال فاکتور (`POST .../void/`) بدون حذف فیزیکی، وضعیت را `cancelled` و `cancelled_at/cancelled_by/cancel_reason` را ثبت می‌کند؛ سفارش مرتبط نیز لغو و موجودی کسرشده یک‌بار برمی‌گردد. ابطال فاکتور دارای مرجوعی، فاکتور متصل به شیفت بسته و سفارش سروشده مجاز نیست.
- مرجوعی (`POST .../refunds/`) فقط توسط مدیر کافه روی فاکتور پرداخت‌شده (اگر به شیفت وصل باشد آن شیفت باید باز باشد؛ فاکتور بدون شیفت هم قابل مرجوعی است)، کامل یا جزئی با سقف تعداد هر ردیف (`refunded_quantity`)، سند جداگانهٔ `CafeInvoiceRefund`/`CafeInvoiceRefundItem` می‌سازد؛ مبلغ از snapshot فروش و نسبت تخفیف فاکتور محاسبه می‌شود، فاکتور اصلی دست‌نخورده می‌ماند و موجودی بر اساس snapshot مصرف ردیف برمی‌گردد.
- جمع فروش شیفت و گزارش‌های فروش/پرداخت/محصولات خالص از مرجوعی‌ها محاسبه می‌شود؛ گزارش محصولات ردیف منفی مرجوعی بین‌بازه‌ای را نگه می‌دارد تا جمع درآمد آن با گزارش فروش برابر بماند. فاکتورهای قدیمی بدون ردیف snapshot در گزارش محصولات از خطوط سفارش خوانده می‌شوند.
- گردش انبار دو نوع سیستمی `invoice_deduction` و `refund_return` گرفت و فیلدهای `invoice`/`invoice_item`/`refund` برای ردیابی به دفتر کل اضافه شد.

### هزینه، شیفت و گزارش‌ها (فاز ۵)
- `ExpenseCategory` و `Expense`: ثبت هزینهٔ جاری، ویرایش فقط پیش از ابطال، ابطال با سند معکوس (`voided_at/voided_by`) و حفظ سند اصلی (بدون حذف فیزیکی). دسته‌بندی هزینه با `DELETE` غیرفعال می‌شود.
- `CafeShift`: شیفت صندوق‌دار با `open`/`closed`/`finalized`؛ هر صندوق‌دار در هر کافه حداکثر یک شیفت باز دارد (`uq_open_shift_per_cafe_cashier` شرطی روی `status = open`). بستن شیفت با شمارش نقدی و مغایرت محاسبه‌شدهٔ سرور (`cash_variance = counted_cash - expected_cash`) و تأیید نهایی مدیر؛ شیفت بسته/نهایی‌شده تغییرناپذیر است. در نبود شیفت باز، `GET /cafe/<slug>/shifts/current/` پاسخ ۴۰۴ می‌دهد.
- نقش `accountant` به نقش‌های اعضای کافه اضافه شد؛ ثبت/ویرایش/ابطال هزینه‌ها و مدیریت تأمین‌کنندگان/رسیدهای خرید برای مدیر و حسابدار، و شیفت‌ها برای مدیر و صندوق‌دار (خواندن برای همهٔ اعضای فعال) مجاز است. تأیید نهایی شیفت فقط مدیر کافه است.
- داشبورد به‌صورت پیش‌فرض فروش و هزینهٔ امروز را نشان می‌دهد و گزارش‌ها به‌صورت پیش‌فرض ۳۰ روز اخیر را؛ بازه‌ها نیمه‌باز `[from, to)` روی تاریخ و بر اساس منطقهٔ زمانی کافه/سرور هستند. «گزارش شیفت‌ها» شیفت‌های شروع‌شده در بازه را برمی‌گرداند و `cashierId` باید عضو همان کافه باشد. گزارش‌های سود و زیان/ترازنامه/دفتر کل هر حساب از فاز ۹ در اپ `finance` آمده‌اند.

### گروه‌های همراه‌غذا (فاز ۸)
- `CompanionGroup` (نام یکتا در هر کافه، `min_select` پیش‌فرض صفر و `max_select` حداقل ۱ که همیشه `min_select <= max_select` است، حذف از API غیرفعال‌سازی)، `CompanionGroupOption` (گزینه‌های گروه از افزودنی‌های همان کافه) و `CafeProductCompanionGroup` (اتصال گروه به محصول). فعلاً هیچ انتخاب اجباری فعال نیست چون حداقل انتخاب پیش‌فرض صفر است.
- منوی عمومی زیر هر محصول `companion_groups` را با حداقل/حداکثر و گزینه‌های فعالِ متصل به خود محصول برمی‌گرداند و گروه بدون گزینهٔ معتبر نمایش داده نمی‌شود. اعتبارسنجی تعداد انتخاب در سبد مهمان (افزودن و تغییر)، ثبت سفارش، افزودن/ویرایش ردیف فاکتور دستی اعمال می‌شود؛ تجاوز از سقف یا کمتر از حداقل رد می‌شود.
- نوع جداگانه برای افزودنی (مصرفی/کالای همراه) اضافه نشد و هر دو افزودنی فعلی با رسپی مستقل از نوع مادهٔ اولیه هستند.

### جریان کارمند و ماتریس دسترسی (فاز ۱۱)
- `CafeEmployeeInvitation`: دعوت نام کاربری موجود به کارمندی کافه با توکن یک‌بارمصرف (اعتبار ۷ روز). فقط هش SHA-256 توکن در `token_hash` (یکتا) ذخیره می‌شود و توکن خام یک بار در پاسخ API برمی‌گردد. وضعیت‌ها: `pending`، `accepted`، `revoked`، `expired`. برای هر عضویت فقط یک دعوت `pending` مجاز است (`uq_pending_invitation_per_membership` شرطی).
- پذیرش دعوت از مسیر عمومی `POST /auth/accept-invite/` (بدون ورود، با سقف نرخ `auth-login`) انجام می‌شود؛ کاربر نام کاربری/رمز تعیین یا رمز موجود را تأیید می‌کند و عضویت فعال می‌شود. ارسال مجدد دعوت، دعوت قبلی را باطل و توکن تازه صادر می‌کند.
- `CafeEmployeeActivity`: سوابق `invited`، `invitation_resent`، `invitation_accepted`، `role_changed`، `deactivated`، `reactivated`، `removed`، `sessions_revoked` با `details` JSON؛ فهرست فقط برای مدیر کافه.
- حذف عضو = غیرفعال‌سازی (`is_active=false`) و ابطال فوری همهٔ توکن‌های Refresh و Access کاربر با ثبت `tokens_revoked_at` و بررسی آن در احراز هویت JWT (`sessions_revoked`). قاعدهٔ «حداقل یک مدیر فعال» با `ensure_not_last_manager` حفظ می‌شود.
- ماتریس دسترسی: خواندن گزارش‌های مالی/حسابداری و فهرست‌های مالی، ساخت/ویرایش/حذف سرفصل و ثبت سند دستی/اصلاحی برای مدیر و حسابدار؛ ساخت/بستن/بازگشایی دورهٔ مالی و ثبت تسویه فقط مدیر؛ نوشتن منو، رسپی، کارکنان، میزها، گروه‌های همراه‌غذا و انتشار منوی دیجیتال فقط مدیر؛ فروش صندوق (فاکتور، پرداخت، ابطال) مدیر یا صندوق‌دار؛ مرجوعی و تأیید نهایی شیفت فقط مدیر؛ هزینه‌ها و تأمین‌کنندگان/رسیدهای خرید مدیر یا حسابدار؛ خواندن سایر بخش‌ها برای همهٔ اعضای فعال.

### سفارش‌های تأمین و پیشنهاد قیمت منو (فاز ۱۲)
- endpoint تجمیعی `supply-orders/` زیر کارتابل کافه، سفارش‌های تأمین رستری و توزیع‌کننده را یک‌جا نشان می‌دهد؛ تأیید تحویل و لغو هر سفارش به سرویس منبع (رستری/توزیع‌کننده) واگذار می‌شود تا ماشین وضعیت و انبار همان اپ یک‌بار اعمال شود. تأیید تحویل توزیع‌کننده بدنهٔ اختیاری `items` با `received_quantity`/`rejected_quantity`/`discrepancy_note` می‌پذیرد: مقدار سالم وارد انبار و رسید می‌شود، مقدار معیوب و کسری تحویل‌نشده هر دو به موجودی پخش برمی‌گردند و کسری روی ردیف سفارش ثبت می‌شود (`received_quantity`، `rejected_quantity`، `discrepancy_note` و `shortfall_quantity` محاسبه‌شده). مدل‌های `DistributorReturn`/`DistributorReturnItem` درخواست مرجوعی کافه را نگه می‌دارند؛ تأیید شرکت پخش موجودی کافه را کم و موجودی پخش را زیاد می‌کند، ردیف رسید خرید را متناسب کاهش می‌دهد و سند حسابداری `purchase_return` (بدهکار حساب پرداختنی، بستانکار موجودی کالا) ثبت می‌کند. اعتبارسنجی عددی API محصول توزیع‌کننده هم اضافه شده است.
- برای سفارش رستریِ تحویل‌شدهٔ کافه می‌توان رسید خرید ساخت: هر ردیف از طریق `RoasteryProductVariant.catalog_item` به مادهٔ متصل کافه نگاشت و مقدارش با `convert_quantity` به واحد ماده تبدیل می‌شود؛ سفارش از طریق `RoasteryPurchaseOrder.purchase_receipt` (یک‌به‌یک) به رسید گره می‌خورد و `received_at`/`received_by` ثبت می‌شود. سفارش کافه‌ای که قبلاً رسید دارد دوباره رسید نمی‌گیرد.
- `MenuPriceProposal`: پس از هر رسید خرید، برای هر محصول/افزودنی که مادهٔ رسپی‌اش در آن رسید `average_cost` جدید گرفته باشد یک پیشنهاد در انتظار ساخته می‌شود (یکتایی شرطی در هر کافه برای هر محصول/افزودنی+ماده در وضعیت pending). مبالغ `old_unit_cost`/`new_unit_cost` (چهار اعشار) و `old_recipe_cost`/`new_recipe_cost`/`current_price`/`suggested_price` (دو اعشار) ذخیره می‌شوند؛ قید `chk_menu_price_proposal_target` هدف را XOR می‌کند (محصول یا افزودنی) و `chk_menu_price_proposal_review_audit` وضعیت/بازبین/زمان را هم‌خوان نگه می‌دارد. بررسی یا رد فقط توسط مدیر کافه است و قیمت منو را خودکار تغییر نمی‌دهد.

### مشتری، روش‌های پرداخت و تنظیمات عملیاتی (فاز ۱۳)
- autocomplete مشتری در پروفایل‌های پلتفرم با حداقل ۲ کاراکتر (جست‌وجوی نام/شماره).
- `CafePaymentMethod`: فعال/غیرفعال بودن هر روش پرداخت ثابت (`cash`، `card`، `card_to_card`، `online`) در هر کافه با قید یکتای `(cafe_id, code)`؛ روش غیرفعال در تسویهٔ فاکتور رد می‌شود. endpointهای `settings/` و `operational-policies/` زیر کارتابل کافه.
- `CafeOperationalSettings`: رابطهٔ یک‌به‌یک با کافه با `timezone` (پیش‌فرض `Asia/Tehran`)، `allow_negative_stock` (پیش‌فرض true؛ اگر false باشد کسر انبار که موجودی را منفی کند رد می‌شود) و `allow_discounts` (پیش‌فرض true؛ اگر false باشد تخفیف فاکتور رد می‌شود). این سیاست‌ها در کسر انبار و تخفیف فاکتور واقعاً اعمال می‌شوند.
- فهرست فاکتورهای باز هر میز در دسترس است.

### تأمین و توزیع — اپ `commerce`
- `CatalogItem`: کالای مرجع مشترک پلتفرم (`name`، `normalized_name` خودکار در `save()`، `sku`، `barcode`، `kind`: `ingredient/packaged/equipment/other`، `category`، `base_unit`: `gram/kilogram/milliliter/liter/piece`، `description`، `image` URL، `is_active`). یکتایی `(normalized_name, base_unit)` با `uq_catalog_name_unit` و یکتایی شرطی `barcode` غیرخالی با `uq_catalog_barcode`. مادهٔ کافه، بستهٔ رستری و محصول توزیع‌کننده به آن وصل می‌شوند (همه PROTECT).
- `Distributor`: توزیع‌کنندهٔ عمده‌فروش با `owner` (PROTECT، چند توزیع‌کننده برای یک مالک)، `name`، `slug` یکتا و خودکار (`allow_unicode`)، تماس/نشانی و `status`: `pending/active/suspended/rejected`. `DistributorEmployee`: عضویت با نقش `owner/sales/warehouse/delivery`، یکتا در `(distributor, user)`، با حذف توزیع‌کننده CASCADE.
- `DistributorProduct`: عرضهٔ کالای مرجع با `sku` یکتا در توزیع‌کننده، `package_label`، `base_quantity` (> ۰)، `price`، `stock_quantity`، `reserved_quantity`، `low_stock_threshold`، `minimum_order_quantity`، `is_active`؛ قیدهای `chk_distributor_product_amounts` و `chk_distributor_reserved_le_stock` (`reserved <= stock`). `DistributorPriceHistory`: تاریخچهٔ قیمت با `previous_price`، `new_price`، `effective_at`، `changed_by` و قید غیرمنفی.
- `DistributorOrder`: سفارش خرید کافه از توزیع‌کننده با `order_number` یکتا در توزیع‌کننده، `idempotency_key` اختیاری با یکتایی شرطی در هر کافه (`uq_cafe_distributor_order_idempotency`)، `status`: `pending → accepted → processing → shipped → delivered` و `cancelled`، `payment_status`: `unpaid/partial/paid`، `subtotal/shipping_fee/total` غیرمنفی، `requested_delivery_date`، `delivery_address`، `notes`، زمان‌های `accepted_at/shipped_at/delivered_at/cancelled_at`، و اتصال یک‌به‌یک به رسید خرید کافه (`purchase_receipt`، `received_at`، `received_by`). `DistributorOrderItem`: ردیف snapshot با `product_name`، `sku`، `package_label`، `unit_price`، `quantity` (> ۰)، `line_total` و یکتایی `(order, product)`؛ حذف سفارش CASCADE. `DistributorOrderEvent`: تاریخچهٔ تغییر وضعیت با `from_status`/`to_status`/`actor`/`note`.
- `DistributorInventoryMovement`: دفتر گردش موجودی محصول توزیع‌کننده با انواع `opening/adjustment/reservation/release/shipment/return`، ستون‌های `stock_delta`/`reserved_delta` (دست‌کم یکی غیرصفر)، `stock_after`/`reserved_after`، `reference` و `created_by`.
- هنگام تحویل سفارش توزیع‌کننده به کافه، برای هر ردیف رسید خرید ساخته می‌شود؛ مقدار بسته‌ها با `base_quantity` ضرب و از واحد `base_unit` کالای مرجع به واحد مادهٔ کافه تبدیل می‌شود.

### حسابداری و مالی — اپ `finance`
- `FiscalPeriod`: دورهٔ مالی هر کافه با `name` یکتا در کافه، `start_date`/`end_date` (`chk_fiscal_period_range`)، `status`: `open/closed` و `closed_at/closed_by` (`chk_fiscal_period_close_audit`). ساخت دستی است و بستن فقط-قفل؛ ثبت سند جدید با تاریخ داخل دورهٔ بسته رد می‌شود.
- `LedgerAccount`: سرفصل حساب با `code` یکتا در کافه، `name`، `account_type`: `asset/liability/equity/revenue/expense`، `is_system`، `is_active`. سرفصل‌های سیستمی توسط سرویس ساخته و نگهداری می‌شوند؛ فهرست خواندنی است.
- `JournalEntry` و `JournalLine`: سند دوطرفه با `entry_number` یکتا در کافه، `source_type`/`source_id` با یکتایی شرطی `uq_journal_source` برای منبع‌های غیر `manual` (جلوگیری از ثبت دوباره سند یک منبع)، `entry_date`، `status`: `posted/reversed` و `reversal_of` یک‌به‌یک برای سند معکوس. هر خط فقط یک طرف بدهکار یا بستانکار مثبت دارد (`chk_journal_line_one_side`)، `debit`/`credit` غیرمنفی، و اطلاعات طرف حساب اختیاری (`party_type`: `supplier/customer/distributor/other`، `party_id`، `party_label`). خطوط PROTECT هستند.
- انواع منبع سند که در سرویس‌ها ثبت می‌شوند: `invoice` (ثبت فروش: بدهکار صندوق/بانک، بستانکار درآمد و مالیات، بدهکار تخفیف)، `invoice_cogs`/`refund_cogs`/`void_cogs` (بهای تمام‌شده و برگشت آن)، `expense`، `refund`، `purchase_receipt`، `settlement`، `reversal` (سند معکوس) و `manual`.
- `FinanceSettlement`: تسویهٔ حساب با `direction`: `payable/receivable`، `party_type`، `party_id`، `party_label`، `amount` (> ۰)، `payment_method`: `cash/bank/card/other`، `reference`، `note`، `idempotency_key` اختیاری با یکتایی شرطی در هر کافه، اتصال یک‌به‌یک به `journal_entry` و `created_by`.
- گزارش‌های سود و زیان، ترازنامه و دفتر کل هر حساب از روی همین جدول‌ها خوانده می‌شوند؛ ثبت سند جدید با تاریخ داخل دورهٔ بسته رد می‌شود.

### منوی دیجیتال و انتشار نسخه‌دار
- `DigitalMenuSettings`: رابطهٔ یک‌به‌یک با کافه (`CASCADE`) با تنظیمات ظاهر و QR: `theme` (`minimal/classic/modern/editorial`)، `appearance` (`light/dark/system`)، `show_images`، `show_prices`، `show_unavailable`، `is_published`، `ordering_enabled`، `qr_mode` (`single/per_table`)، `require_table_number`، `qr_color_mode` (`black/brand/custom`)، `qr_custom_color`، `qr_background_mode` (`transparent/black/white/brand/custom`)، `qr_custom_background`، `complementary_color` و `active_publication` (FK به آخرین نسخهٔ منتشرشدهٔ فعال، `SET_NULL`). رنگ‌ها هگز با `RegexValidator`.
- `DigitalMenuPublication`: نسخهٔ تغییرناپذیر منوی دیجیتال هر کافه با `version` افزایشی از ۱ (یکتا در `(cafe, version)` با `uq_digital_menu_publication_version`)، `published_at`، `published_by` (`SET_NULL`)، `note`، `snapshot` (JSON کامل خروجی `PublicCafeMenuSerializer` در لحظهٔ انتشار)، `scan_count` و `created_at`. با حذف کافه CASCADE می‌شود؛ هیچ مسیری نسخه‌های قبلی را حذف یا ویرایش نمی‌کند.
- انتشار (`publish_digital_menu`، اتمیک با قفل ردیف تنظیمات): تنظیمات را می‌سازد یا می‌گیرد، از منوی زنده snapshot می‌گیرد، نسخهٔ `last + 1` را می‌سازد، `active_publication` را به آن اشاره می‌دهد و `is_published=True` می‌کند. لغو انتشار (`unpublish_digital_menu`) فقط `is_published=False` می‌کند و تاریخچهٔ نسخه‌ها می‌ماند. «منتشرشده» یعنی `is_published=True` و `active_publication` موجود باشد.
- مسیرهای مدیر (فقط مدیر کافه): `POST /cafe/<slug>/digital-menu/publication/` (خروجی ۲۰۱ شامل `is_published`، `published_at`، `publication_version` و `public_url` = `<FRONTEND_BASE_URL>/menu/<slug>`)؛ `POST /cafe/<slug>/digital-menu/unpublish/`؛ `GET /cafe/<slug>/digital-menu/stats/` (مجموع `scan_count`، `is_published`، `active_version` و فهرست نسخه‌ها با `version`، `published_at`، `scan_count` و `is_current`). تنظیمات و پیش‌نمایش منوی دیجیتال هم فقط برای مدیر کافه‌اند. آمار بر پایهٔ «نسخهٔ فعال» است: در حالت لغوشده `is_published=false` و `active_version=null` است و `is_current` همهٔ نسخه‌ها false است.
- سازگاری تنظیمات: `PATCH /cafe/<slug>/digital-menu/settings/` اگر `is_published` را تغییر دهد از همان مسیر نسخه‌دار رد می‌شود؛ روشن‌کردن از حالت منتشرنشده یک انتشار جدید (نسخهٔ بعدی) می‌سازد و خاموش‌کردن لغو انتشار است. فرستادن دوبارهٔ `is_published=true` وقتی منو منتشر است نسخهٔ تکراری نمی‌سازد و ویرایش بقیهٔ تنظیمات بدون تغییر `is_published` نسخهٔ جدید نمی‌سازد. `GET settings` برای کافهٔ بدون تنظیمات، رکورد را با `is_published=false` می‌سازد.
- مسیر عمومی قرارداد تازه: `GET /public/cafes/<slug>/menu/` (ریشهٔ `/public/`؛ بدون ورود و با throttle `cafe-qr`) فقط کافهٔ `active` را می‌شناسد و در نبود نسخهٔ فعال ۴۰۴ می‌دهد؛ خروجی از snapshot فعال سرو می‌شود: `{cafe, publication: {version, published_at}, settings, categories: [{id, name, description, sortOrder}], items: [{id, name, categoryId, description, image, price, available, companions: [{id, name, price}], companionGroups: [{id, name, minSelect, maxSelect, companions: [{id, name, price}]}]}]}` (محصولات بدون دسته با `categoryId=null`؛ `available` فقط برای محصول با وضعیت `published` در snapshot true است).
- پایداری و انتقال: مایگریشن `cafes/0023` no-op است و backfill در مایگریشن داده‌ای `cafes/0026_fix_digital_menu_publication_backfill` (مستقل از سرویس زنده، فقط با مدل‌های حالت مایگریشن) انجام می‌شود: برای کافه‌های منتشرشده/بدون تنظیمات نسخهٔ `last + 1` می‌سازد و کافه‌های `is_published=False` را دست نمی‌زند (idempotent). snapshot هم‌شکل خروجی `PublicCafeMenuSerializer` با قیمت رشته‌ای است. `PATCH /cafe/<slug>/digital-menu/settings/` اتمیک است: خطای انتشار تغییرات را برمی‌گرداند و ردیف ناسازگار `is_published=True` بدون نسخهٔ فعال با اولین PATCH نسخهٔ ۱ می‌گیرد. مسیرهای عمومی منو throttle دارند و هدر احراز هویت را نادیده می‌گیرند.
- مسیرهای عمومی قبلی (`GET /cafe/<slug>/menu/` و منوی مهمان QR) هم از نسخهٔ فعال سرو می‌شوند: اگر نسخهٔ فعال نباشد ۴۰۴ «منوی این کافه منتشر نشده است.»؛ در غیر این صورت خروجی snapshot به شکل قبلی + تنظیمات زندهٔ `DigitalMenuSettings` + `publication: {version, published_at}` (و در مسیر QR، `table`). هر فراخوانی موفق مسیرهای عمومی `scan_count` همان نسخه را با `F("scan_count") + 1` افزایش می‌دهد.
- ثبت سفارش عمومی (`POST /cafe/<slug>/public-orders/`) هم فقط با وجود نسخهٔ فعال منو ممکن است؛ در غیر این صورت ۴۰۰ «منوی این کافه منتشر نشده است.» برمی‌گردد.
- نتیجهٔ طراحی: ویرایش منوی زنده تا انتشار بعدی روی نمای عمومی مشتری دیده نمی‌شود و هر انتشار یک نسخهٔ قابل ردیابی با شمارش اسکن می‌سازد.

### جدول‌های قدیمی marketplace و leads
- `Supplier`، `Category`، `Product` (اپ قدیمی marketplace؛ قیمت صحیح به تومان) و `Lead` در پایگاه داده واقعی هستند و در ERD با گروه «قدیمی/موازی» آمده‌اند. فقط خواندن عمومی محصول و تأمین‌کننده و ثبت لید فعال است.

## قواعدی که باید در PostgreSQL / Django enforce شوند
1. در `RoasteryCart` و `RoasteryPurchaseOrder` قید انحصار متقابل (XOR) بین `customer_id` و `cafe_id` در سطح پایگاه داده با `chk_rcart_buyer_xor` و `chk_rorder_buyer_xor` اعمال شده است.
2. در `CafeCart` هویت سبد فقط `session_token` است و `table` اجباری است. فیلد `customer_id` در مدل فعلی وجود ندارد.
3. برای سبدهای فعال رستری، یکتایی شرطی روی `(roastery_id, customer_id)` با `uq_active_cart_per_roastery_customer` و روی `(roastery_id, cafe_id)` با `uq_active_cart_roastery_cafe` (هر دو با شرط `status = 'active'`) پیاده شده است.
4. `CafeOrder.table` در مدل nullable است؛ قید نوع سفارش (میز اجباری برای حضوری، ممنوع برای بیرون‌بر/تحویل) در مدل فعلی نیست، چون نوع سفارش وجود ندارد. ثبت سفارش فعلی همیشه از سبد میز می‌آید.
5. `RoasteryProductReview.rating` باید بین ۱ تا ۵ باشد؛ وضعیت پاسخ رستری با `chk_roastery_review_reply_state` هم‌خوان است (یا پاسخ خالی و `replied_at` تهی، یا پاسخ غیرخالی و زمان پاسخ ثبت‌شده).
6. مقادیر quantity و قیمت‌ها باید مثبت یا غیرمنفی بودن مناسب داشته باشند؛ موجودی نباید منفی شود.
7. کسر و بازگشت موجودی در تراکنش اتمیک و به‌صورت idempotent انجام شود؛ از race condition با قفل ردیف یا update شرطی جلوگیری شود.
8. عنوان و قیمت اقلام سفارش (رستری و کافه) باید snapshot باشند تا تغییر محصول، سفارش‌های قدیمی را تغییر ندهد. افزودنیِ اقلام سفارش و سبد کافه هم با نام و قیمت snapshot ذخیره می‌شود.
9. در `RoasteryProductVariant` واحد فقط `gram` یا `milliliter` ذخیره می‌شود؛ واحد نمایشی انتخابی (`display_quantity`/`display_unit`) جدا از واحد پایه نگه داشته می‌شود.
10. در `RoasteryProduct` کد محصول نباید رشتهٔ خالی باشد.
11. هزینهٔ ارسال در `RoasteryShippingMethod` نباید منفی باشد؛ برای روش `pickup` باید صفر باشد (اعتبارسنجی سریالایزر و صفر اجباری در ثبت سفارش).
12. مبالغ سفارش رستری، اقلام آن و قیمت قلم سبد نباید منفی باشند (`chk_roastery_order_amounts_nonnegative`، `chk_roastery_order_item_amounts_nonnegative`، `chk_roastery_cart_item_price_nonnegative`).
13. وضعیت تصمیم درخواست همکاری باید با بررسی‌کننده، زمان بررسی و رستری/کافهٔ ساخته‌شده سازگار باشد (`chk_partnership_request_decision_state`، `chk_cafe_partnership_request_decision_state`).
14. قیمت محصول منو و قیمت افزودنی نباید منفی باشند (`chk_cafe_product_price_nonneg`، `chk_cafe_addon_price_nonneg`).
15. نام دسته‌بندی در هر کافه یکتا است (`uq_cafe_category_name`) و اتصال هر افزودنی به هر محصول فقط یک‌بار ثبت می‌شود (`uq_cafe_product_addon`).
16. مبالغ سفارش کافه نباید منفی باشند (`chk_cafe_order_totals_nonneg`) و تعداد اقلام سبد و سفارش کافه باید مثبت باشد (`chk_cafe_cart_item_quantity_positive`، `chk_cafe_order_item_quantity_positive`).
17. اتصال افزودنی به خط سبد و خط سفارش کافه فقط یک‌بار ثبت می‌شود (`uq_cafe_cart_item_addon`، `uq_cafe_order_item_addon`).
18. شماره سفارش در هر کافه یکتا است (`uq_cafe_order_number`) و شماره سفارش در هر رستری یکتا است (`uq_roastery_order_number`).
19. نرخ مالیات کافه بین ۰ تا ۱۰۰ است (`chk_cafe_tax_rate_range`)؛ `unit_cost` ردیف مصرف فاکتور غیرمنفی است (`chk_cafe_invoice_item_ingredient_unit_cost_nonneg`)؛ مبالغ فاکتور و تخفیف/مالیات آن غیرمنفی و درصد تخفیف حداکثر ۱۰۰ است (`chk_cafe_invoice_totals_nonneg`، `chk_cafe_invoice_discount_percent_range`).
20. هر عضو فقط یک دعوت `pending` دارد (`uq_pending_invitation_per_membership` شرطی) و هش توکن دعوت یکتاست؛ سوابق عملیات کارمند فقط افزودنی‌اند.
21. نسخهٔ منوی دیجیتال در هر کافه یکتاست (`uq_digital_menu_publication_version`)؛ نسخه‌ها تغییرناپذیرند و فقط `scan_count` و اشارهٔ `active_publication`/`is_published` عوض می‌شود.
22. پیشنهاد قیمت هدف را XOR می‌کند (`chk_menu_price_proposal_target`)، مبالغش غیرمنفی است (`chk_menu_price_proposal_amounts`)، وضعیت/بازبین/زمانش هم‌خوان است (`chk_menu_price_proposal_review_audit`) و برای هر هدف+ماده فقط یک پیشنهاد `pending` است (`uq_pending_product_price_proposal`، `uq_pending_addon_price_proposal`).
23. برای هر روش پرداخت فقط یک ردیف در هر کافه هست (`uq_cafe_payment_method`).
24. در `commerce`: نام نرمال‌شده + واحد پایهٔ کالا یکتاست (`uq_catalog_name_unit`) و بارکد غیرخالی یکتاست (`uq_catalog_barcode`)؛ مبالغ و موجودی محصول توزیع‌کننده قیدهای `chk_distributor_product_amounts` و `chk_distributor_reserved_le_stock` را دارند؛ شمارهٔ سفارش در هر توزیع‌کننده یکتاست (`uq_distributor_order_number`) و کلید ایدمپوتنسی غیرخالی سفارش در هر کافه یکتاست (`uq_cafe_distributor_order_idempotency`)؛ هر حرکت انبار دست‌کم یک تغییر غیرصفر دارد (`chk_distributor_movement_nonzero`).
25. در `finance`: دورهٔ مالی بازهٔ معتبر دارد (`chk_fiscal_period_range`) و بستنش هم‌خوان است (`chk_fiscal_period_close_audit`)؛ کد سرفصل در هر کافه یکتاست (`uq_ledger_account_code`)؛ شمارهٔ سند در هر کافه یکتاست (`uq_journal_entry_number`) و منبع غیر `manual` هر سند یکتاست (`uq_journal_source`)؛ هر خط سند فقط یک طرف مثبت دارد (`chk_journal_line_one_side`) و مقادیرش غیرمنفی است (`chk_journal_line_nonnegative`)؛ مبلغ تسویه مثبت است (`chk_settlement_amount_positive`) و کلید ایدمپوتنسی غیرخالی تسویه در هر کافه یکتاست (`uq_settlement_idempotency`).
26. مختصات مشتری در بازهٔ معتبر است (`chk_customer_latitude_range` و `chk_customer_longitude_range`) و هر دو با هم ثبت یا هر دو خالی می‌مانند (اعتبارسنجی سریالایزر پروفایل).

## موارد باز / پیش‌نویس
- درگاه پرداخت آنلاین (سفارش کافه و فاکتور، و اتصال روش `online` سفارش رستری به درگاه): فعلاً پرداخت دستی و روش‌های ثابت بدون درگاه.
- انواع دیگر سفارش کافه (بیرون‌بر و تحویل) و اطلاعات مهمان و تخفیف آن‌ها؛ مدل فعلی فقط سفارش مهمان میز از QR را دارد.
- نیاز یا عدم نیاز به `CafeCustomer` برای رابطه عضویت/اطلاعات اختصاصی مشتری در کافه.
- فیلدهای نویسنده، مالک، دسته‌بندی و وضعیت انتشار Article. در کد نیست.
- ارسال پیامک واقعی دعوت کارمند و جدول مجوزهای بسیار ریزتر در دیتابیس (فعلاً ماتریس نقش ثابت و مستند است و توکن دعوت در پاسخ API برمی‌گردد).
- تکمیل‌های حسابداری: سرفصل‌های غیرسیستمی قابل‌مدیریت (حذف بدون سند واقعی و دارای سند غیرفعال‌سازی؛ سرفصل‌های سیستمی فقط‌خواندنی)، سند اختتامیه خودکار هنگام بستن دوره مالی با انتقال سود/زیان به حساب ۳۱۰۰ «سود و زیان انباشته» (و حذف سند اختتامیه از صورت سود و زیان)، و گزارش سن بدهی تأمین‌کنندگان با تخصیص FIFO روی رسیدهای خرید و سررسید اختیاری `PurchaseReceipt.due_date` (پیش‌فرض ۳۰ روز بعد از خرید) و خروجی CSV/XLSX.
- سند دستی، سند اصلاحی و بازگشایی دوره: ثبت سند دستی با حساب‌های فعال، سند اصلاحی اتمیک (برگشت سند دستی اصلی و ثبت سند جایگزین با `replaces`)، بازگشایی کنترل‌شده دورهٔ بسته با `reason` الزامی و برگشت خودکار سند اختتامیه (مایگریشن `finance/0003`)؛ گزارش‌های مالی و ترازنامه اسناد برگشت‌خورده را برای خنثی‌شدن اثر لحاظ می‌کنند و خروجی CSV/XLSX گزارش‌های تراز آزمایشی، سود و زیان، ترازنامه، دفتر کل و سن بدهی با فیلتر تاریخ فراهم است.
- تطبیق کامل قرارداد پیشنهادی فرانت: پیشوند `/api/v1`، پاکت خطای یکسان `{code, detail, fields}`، همراه‌غذای اجباری و مجوزهای ریزتر نقش‌ها. (پیشوند فعلی بک‌اند بدون `/api/v1` است و تغییرش تصمیم جداست.)
- صفحه‌بندی فهرست سفارش‌های مدیر کافه به‌صورت عمدی استاندارد DRF (`{count, next, previous, results}` با `page_size` تا ۱۰۰) نگه داشته شد و فرانت باید همین قالب را بخواند.
- صفحه‌بندی و شکل پاسخ فهرست‌های تازهٔ منوی دیجیتال/گزارش‌های مالی در صورت نیاز فرانت باید در قرارداد نهایی شود.

## نکته
این سند ERD منطبق با مدل‌های واقعی Django تا ۲۰۲۶-۱۲-۱۷ است و نسخهٔ همسان آن در `docs/marketplace_erd_v2_notes_fa.md` داخل مخزن (شاخهٔ `backend`) قرار دارد. پس از هر تغییر مدل، هر دو نسخهٔ ERD و یادداشت‌ها باید همان گام به‌روز شوند.
- یادآوری فازهای تازه‌تر (جزئیات کامل‌تر در همین سند بالاتر آمده است): اتصال کالای مرجع `CatalogItem` به مادهٔ کافه و بستهٔ رستری و محصول توزیع‌کننده، تبدیل واحد استاندارد، `recipe_version`، `unit_cost` و مالیات داخل قیمت، دورهٔ مالی و دفتر کل دوطرفه با COGS، اپ‌های `commerce` و `finance`، روش‌های پرداخت و تنظیمات عملیاتی کافه، پیشنهاد قیمت منو و endpoint تجمیعی سفارش‌های تأمین، و منوی دیجیتال با انتشار نسخه‌دار و مسیر عمومی `/public/cafes/<slug>/menu/`.
