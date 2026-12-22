# قرارداد کامل API پنل مدیر کافه RINNA

**نسخه:** 1.0  
**مخاطب:** توسعه‌دهنده بک‌اند  
**وضعیت:** قرارداد پیشنهادی برای تکمیل پنل مدیر کافه؛ موارد «موجود» از کد فعلی شاخه backend استخراج شده‌اند و موارد «نیازمند پیاده‌سازی» هنوز در بک‌اند فعلی وجود ندارند.

> نکته مهم: بک‌اند فعلی هنوز API عملیاتی منو، رسپی، انبار، خرید، فروش، گزارش و تنظیمات پنل مدیر کافه را ندارد. مسیرهای این سند برای این ماژول‌ها قرارداد تحویل هستند، نه ادعای وجود endpoint پیاده‌سازی‌شده.

---

## 1. اصول عمومی و قرارداد مشترک

### 1.1 پیشوند و شناسایی کافه

مسیر استاندارد جدید:

`/api/v1/cafes/{cafeSlug}/...`

- `cafeSlug` فقط برای پیدا کردن tenant در URL است؛ مجوز از عضویت احراز‌شده کاربر استخراج شود.
- هر Query و Mutation باید به همان کافه محدود باشد.
- شناسه tenant از body یا query string پذیرفته نشود.
- کاربر عضو کافه دیگر نباید با تغییر slug به اطلاعات آن دسترسی پیدا کند.
- مسیرهای فعلی `/cafe/{slug}/...` تا زمان مهاجرت فرانت‌اند حفظ شوند و سپس deprecated شوند.
- تمام updateهای جزئی با `PATCH` انجام شوند. `PUT` در API این محصول پشتیبانی نشود.

### 1.2 احراز هویت و مجوزها

- تمام مسیرهای پنل مدیر نیازمند Access Token معتبر هستند.
- مدیر کافه: دسترسی مدیریتی به منو، رسپی، مواد، خرید، کارکنان، میزها، گزارش و تنظیمات.
- حسابدار: دسترسی مالی و گزارش/موجودی طبق Permission؛ بدون ویرایش منو و رسپی.
- صندوق‌دار: فروش، فاکتور، پرداخت و شیفت؛ بدون مشاهده بهای خرید و رسپی.
- نقش و مجوز از عضویت سمت سرور خوانده شود؛ نقش داخل URL یا LocalStorage قابل اعتماد نیست.
- پاسخ‌های خطا ساختار ثابت داشته باشند:
  `{ "code": "VALIDATION_ERROR", "detail": "...", "fields": {} }`
- فهرست‌ها صفحه‌بندی استاندارد داشته باشند: `count, next, previous, results`.
- تاریخ‌ها ISO-8601 با timezone کافه باشند. بازه گزارش‌ها نیمه‌باز `[from,to)` باشد.
- مبلغ‌های نمایشی به تومان و به‌صورت عدد صحیح ذخیره/ارسال شوند؛ مقادیر محاسباتی واحد و بهای میانگین می‌توانند Decimal با دقت مشخص باشند.
- مقادیر محاسباتی قیمت، تخفیف، موجودی و بهای رسپی باید در سرور دوباره محاسبه شوند؛ مقدار ارسالی فرانت‌اند مرجع مالی نیست.

### 1.3 هم‌زمانی و ثبت عملیات

- هر عملیات حساس مالی/انبار باید transaction دیتابیس داشته باشد.
- برای پرداخت، ثبت رسید خرید، checkout، refund و close-shift هدر `Idempotency-Key` الزامی باشد.
- اسناد قطعی حذف نشوند؛ اصلاح با سند معکوس یا رویداد اصلاحی انجام شود.
- تغییر قیمت یا رسپی نباید فاکتورهای قدیمی را تغییر دهد.
- همه عملیات تغییر نقش، تغییر قیمت، انتشار رسپی، خرید، اصلاح موجودی، پرداخت، ابطال و مرجوعی Audit شوند.

---

## 2. نقشه وضعیت API فعلی بک‌اند

این مسیرها در شاخه فعلی `backend` وجود دارند. مسیرهای فعلی هنوز پیشوند `/api/v1` ندارند.

### 2.1 حساب و احراز هویت — موجود

| متد | مسیر فعلی | کاربرد |
|---|---|---|
| POST | `/auth/` و `/auth/register/` | شروع ثبت‌نام با کد تأیید پیامکی (خروجی `challenge_id`، بدون توکن) |
| POST | `/auth/register/verify/` | تأیید کد پیامکی، ساخت کاربر با `role=user` و دریافت توکن |
| POST | `/auth/register/resend/` | ارسال دوبارهٔ کد تأیید ثبت‌نام |
| POST | `/auth/login/` | ورود با نام کاربری/تلفن و رمز |
| POST | `/auth/refresh/` | تمدید Access Token |
| POST | `/auth/logout/` | ابطال Refresh Token |
| GET | `/auth/me/` | پروفایل کاربر جاری |
| PATCH | `/auth/me/` | ویرایش جزئی پروفایل |
| POST | `/auth/change-password/` | تغییر رمز با رمز فعلی |

### 2.2 پروفایل کافه — موجود

| متد | مسیر فعلی | مجوز |
|---|---|---|
| GET | `/cafe/{slug}/me/` | عضو فعال کافه |
| PATCH | `/cafe/{slug}/me/` | فقط مدیر کافه |

فیلدهای فعلی کافه: `name, description, logo, brand_color, slug, address_text, city, is_active`. فعال/غیرفعال‌کردن کافه در اختیار مدیر سامانه است و مدیر کافه نباید بتواند `is_active` را تغییر دهد.

### 2.3 کارکنان — موجود، اما ناقص نسبت به فرانت‌اند

| متد | مسیر فعلی | مجوز |
|---|---|---|
| GET | `/cafe/{slug}/employees/` | عضو کافه |
| POST | `/cafe/{slug}/employees/` | فقط مدیر |
| GET | `/cafe/{slug}/employees/{employeeId}/` | عضو کافه |
| PATCH | `/cafe/{slug}/employees/{employeeId}/` | فقط مدیر |
| DELETE | `/cafe/{slug}/employees/{employeeId}/` | فقط مدیر |

**وضعیت فعلی:**
- `POST /cafe/{slug}/employees/` با `phone` و `role`: کاربر را با آن شماره پیدا یا با نام کاربری برابر شماره و بدون رمز فعالسازی می‌سازد، عضویت را غیرفعال نگه می‌دارد و `invitation_token`/`invitation_link` یک‌بارمصرف با اعتبار ۷ روز در پاسخ برمی‌گرداند. پیامک با نام کافه، نقش و لینک `{FRONTEND_BASE_URL}/invite/{token}` در صندوق خروجی ثبت می‌شود. کارمند با لینک، جزئیات دعوت را از `GET /auth/accept-invite/<token>/` می‌گیرد: شمارهٔ جدید در `POST /auth/accept-invite/` نام کاربری، گذرواژه و ایمیل اختیاری ثبت می‌کند و شمارهٔ دارای حساب با ورود همان حساب عضویت را فعال می‌کند؛ خروجی توکن‌های ورود است.
- مسیر قدیمی با `username` همچنان کاربر موجود را به‌صورت فعال به کافه اضافه می‌کند.
- `POST /cafe/{slug}/employees/{id}/resend-invite/`: توکن/دعوت قبلی را باطل و دعوت جدید با لینک و پیامک تازه صادر می‌کند.
- `POST /cafe/{slug}/employees/{id}/revoke-sessions/`: همهٔ توکن‌های Refresh و Access فعال کارمند را فوراً باطل می‌کند (`tokens_revoked_at` روی کاربر ثبت و در احراز هویت JWT بررسی می‌شود؛ ورود بعدی توکن تازه می‌گیرد).
- `DELETE /cafe/{slug}/employees/{id}/`: به‌جای حذف واقعی، عضو را غیرفعال می‌کند، دعوت در انتظار را لغو و نشست‌ها را باطل می‌کند؛ `PATCH` با `is_active=true` فعال‌سازی می‌کند.
- `GET /cafe/{slug}/employees/activity/?employeeId=`: سوابق عملیات کارمند را فقط برای مدیر کافه برمی‌گرداند.
- نقش‌های فعلی `manager, cashier, employee, accountant` هستند. خواندن اطلاعات مالی و گزارش‌ها فقط مدیر و حسابدار؛ ساخت/ویرایش/حذف سرفصل و ثبت سند دستی/اصلاحی برای مدیر و حسابدار؛ ساخت/بستن/بازگشایی دورهٔ مالی و ثبت تسویه فقط مدیر؛ نوشتن منو/رسپی/کارکنان فقط مدیر؛ فاکتور و شیفت برای مدیر و صندوق‌دار.
- ارسال پیامک واقعی هنوز وصل نیست؛ متن و لینک دعوت در صندوق خروجی `SmsMessage` (اپ `notifications`) ثبت می‌شود و توکن/لینک در پاسخ API هم برمی‌گردد.

### 2.4 میزها — موجود

| متد | مسیر فعلی | مجوز |
|---|---|---|
| GET | `/cafe/{slug}/tables/` | عضو کافه |
| POST | `/cafe/{slug}/tables/` | فقط مدیر |
| GET | `/cafe/{slug}/tables/{tableId}/` | عضو کافه |
| PATCH | `/cafe/{slug}/tables/{tableId}/` | فقط مدیر |
| DELETE | `/cafe/{slug}/tables/{tableId}/` | فقط مدیر؛ در عمل soft-deactivate |

شماره میز در هر کافه یکتا است. حذف میز باید آن را غیرفعال کند تا ارجاع فاکتورهای قدیمی حفظ شود.

### 2.5 درخواست همکاری کافه و API مدیر سامانه — موجود، خارج از پنل مدیر کافه

| متد | مسیر فعلی | کاربرد |
|---|---|---|
| POST | `/cafe/partnership-requests/` | ثبت درخواست همکاری با کاربر واردشده (`cafe_name`، `manager_full_name`، `phone`، `city`) |
| GET | `/cafe/partnership-requests/me/` | آخرین درخواست همکاری خود کاربر |
| GET | `/admin/cafe-partnership-requests/` | فهرست درخواست‌ها؛ مدیر سامانه |
| GET | `/admin/cafe-partnership-requests/{id}/` | جزئیات؛ مدیر سامانه |
| POST | `/admin/cafe-partnership-requests/{id}/approve/` | تأیید درخواست بدون ورودی؛ مدیر سامانه (کاربر مدیر = `applicant` درخواست؛ درخواست‌های قدیمی بدون `applicant` با شمارهٔ همان درخواست) |
| POST | `/admin/cafe-partnership-requests/{id}/reject/` | رد درخواست بدون ورودی؛ مدیر سامانه |

این مسیرهای admin را با API مدیر کافه اشتباه نگیرید.

---

## 3. داشبورد و گزارش‌ها — نیازمند پیاده‌سازی

| متد | مسیر پیشنهادی | کاربرد |
|---|---|---|
| GET | `/api/v1/cafes/{slug}/dashboard/?from=&to=` | داشبورد مدیر |
| GET | `/api/v1/cafes/{slug}/reports/sales/?from=&to=&groupBy=day|week|month` | گزارش فروش |
| GET | `/api/v1/cafes/{slug}/reports/products/?from=&to=&sort=quantity|revenue` | فروش محصولات |
| GET | `/api/v1/cafes/{slug}/reports/profitability/?from=&to=&sort=revenue|gross_profit` | سود ناخالص (COGS از snapshot بهای فروش) |
| GET | `/api/v1/cafes/{slug}/menu/products/{id}/cost-preview/?margin=` | پیش‌نمایش هزینه و مصرف مواد و قیمت پیشنهادی محصول |
| GET | `/api/v1/cafes/{slug}/menu/addons/{id}/cost-preview/?margin=` | پیش‌نمایش هزینه و مصرف مواد و قیمت پیشنهادی افزودنی |
| GET | `/api/v1/cafes/{slug}/reports/profitability/?from=&to=` | بهای تمام‌شده و سود ناخالص |
| GET | `/api/v1/cafes/{slug}/reports/inventory/?from=&to=` | گردش و ارزش موجودی |
| GET | `/api/v1/cafes/{slug}/reports/shifts/?from=&to=&cashierId=` | گزارش شیفت‌ها |
| GET | `/api/v1/cafes/{slug}/reports/payments/?from=&to=` | تفکیک روش پرداخت |
| GET | `/api/v1/cafes/{slug}/reports/expenses/?from=&to=&categoryId=` | گزارش هزینه‌ها |

داشبورد حداقل این موارد را برگرداند:
- فروش پرداخت‌شده امروز، تعداد فاکتور پرداخت‌شده و میانگین مبلغ فاکتور
- تعداد فاکتورهای باز/در انتظار پرداخت (جدا از فروش قطعی)
- هزینه‌های امروز و سود ناخالص تخمینی/قطعی با تعریف شفاف
- تفکیک روش پرداخت
- محصولات پرفروش
- هشدار کمبود موجودی
- آخرین فاکتورها

فاکتور در انتظار پرداخت نباید در درآمد قطعی شمرده شود. timezone کافه و مرز روز در سرور تعیین شود.

---

## 4. دسته‌بندی، کاتالوگ و مدیریت منو — نیازمند پیاده‌سازی

### 4.1 دسته‌بندی‌ها

| متد | مسیر | کاربرد |
|---|---|---|
| GET | `/api/v1/cafes/{slug}/menu-categories/` | فهرست دسته‌ها |
| POST | `/api/v1/cafes/{slug}/menu-categories/` | ساخت دسته |
| PATCH | `/api/v1/cafes/{slug}/menu-categories/{categoryId}/` | ویرایش نام/ترتیب/وضعیت |
| DELETE | `/api/v1/cafes/{slug}/menu-categories/{categoryId}/` | آرشیو دسته؛ فقط اگر محصول فعال وابسته ندارد |

### 4.2 محصولات و کاتالوگ واحد

| متد | مسیر | کاربرد |
|---|---|---|
| GET | `/api/v1/cafes/{slug}/menu-items/?q=&categoryId=&status=&page=` | جست‌وجو و فهرست محصولات |
| POST | `/api/v1/cafes/{slug}/menu-items/` | ایجاد محصول |
| GET | `/api/v1/cafes/{slug}/menu-items/{itemId}/` | جزئیات محصول |
| PATCH | `/api/v1/cafes/{slug}/menu-items/{itemId}/` | ویرایش جزئی |
| DELETE | `/api/v1/cafes/{slug}/menu-items/{itemId}/` | آرشیو، نه حذف فیزیکی |
| POST | `/api/v1/cafes/{slug}/menu-items/bulk-actions/` | عملیات گروهی |
| GET | `/api/v1/cafes/{slug}/catalog-library/?q=&category=` | کتابخانه مرکزی/الگوهای آماده |
| POST | `/api/v1/cafes/{slug}/catalog-library/import/` | واردکردن الگو به کافه |

مدل کاتالوگ باید یک شناسه canonical برای هر ماده/محصول/افزودنی داشته باشد. نقش‌ها از هم جدا باشند: `ingredient, preparation, product, companion, modifier`. نام مشابه نباید باعث ایجاد رکورد تکراری شود؛ نرمال‌سازی نام فقط برای پیشنهاد تشابه است و اتصال قطعی با ID انجام می‌شود.

ورود الگوی آماده باید به‌صورت پیش‌نویس باشد. رسپی تأییدنشده نباید خودکار به‌عنوان دستور قطعی منتشر شود. مواد رسپی باید با همان شناسه‌های کاتالوگ/انبار وارد شوند؛ موجودی اولیه صفر است مگر رسید خرید/موجودی افتتاحیه جداگانه ثبت شده باشد.

### 4.3 قیمت‌گذاری محصول

فیلدهای محصول:
- `name, categoryId, description, saleUnit, isActive`
- `recipeId/currentRecipeVersion`
- `profitMultiplier`
- `manualFinalPrice` یا `finalPrice`
- `priceCalculationSnapshot`

فرمول پیشنهادی رابط:
`suggestedBasePrice = round(recipeCost × profitMultiplier)`
`suggestedFinalPrice = suggestedBasePrice + sum(requiredCompanionPrices)`

- قیمت نهایی قابل override است.
- اقلام همراه اجباری خارج از ضریب سود محاسبه می‌شوند.
- قیمت خرید، بهای رسپی و قیمت فروش سه مفهوم جدا هستند.
- بک‌اند قیمت پیشنهادی و هزینه را محاسبه و برگرداند؛ فرانت‌اند فقط پیش‌نمایش کند.

---

## 5. رسپی و نسخه‌بندی — بخشی موجود

| متد | مسیر | کاربرد |
|---|---|---|
| GET | `/api/v1/cafes/{slug}/menu-items/{itemId}/recipe/` | رسپی فعال و اجزای آن |
| POST | `/api/v1/cafes/{slug}/menu-items/{itemId}/recipe-versions/` | ساخت نسخه پیش‌نویس |
| PATCH | `/api/v1/cafes/{slug}/menu-items/{itemId}/recipe-versions/{versionId}/` | ویرایش نسخه پیش‌نویس |
| POST | `/api/v1/cafes/{slug}/menu-items/{itemId}/recipe-versions/{versionId}/validate/` | اعتبارسنجی |
| POST | `/api/v1/cafes/{slug}/menu-items/{itemId}/recipe-versions/{versionId}/publish/` | انتشار نسخه |
| GET | `/api/v1/cafes/{slug}/menu-items/{itemId}/recipe-cost-preview/` | محاسبه هزینه جاری |
| GET | `/api/v1/cafes/{slug}/menu-items/{itemId}/consumption-preview/?quantity=2` | پیش‌نمایش مصرف مواد |
| GET | `/api/v1/cafes/{slug}/catalog-items/{componentId}/usage/` | محصولات وابسته به ماده |
| GET | `/api/v1/cafes/{slug}/recipes/{recipeId}/history/` | تاریخچه نسخه‌ها |

قواعد:
- رسپی هر محصول یا افزودنی از اجزای canonical با `componentItemId, quantity, unitId, role` تشکیل شود.
- قیمت واحد مصرفی در فرم از کاربر گرفته نشود؛ از آخرین میانگین موزون رسیدهای خرید و تبدیل واحد محاسبه شود.
- واحدهای مجاز پایه: g, kg, ml, L, pcs؛ تبدیل kg↔g و L↔ml دقیق و خودکار است.
- تبدیل جرم↔حجم بدون چگالی معتبر ممنوع است.
- مقدار مصرف باید مثبت باشد؛ واحد مصرف باید با واحد پایه ماده سازگار باشد.
- انتشار رسپی با جزء تکراری، ماده غیرفعال، واحد ناسازگار یا چرخه وابستگی رد شود.
- نسخه رسپی منتشرشده immutable باشد؛ تغییر بعدی نسخه جدید بسازد.
- Snapshot رسپی و مصرف هر فاکتور قطعی نگهداری شود.

**وضعیت فعلی:** خطوط رسپی در مسیرهای `menu/products/{id}/recipe/` و `menu/addons/{id}/recipe/` با اتصال به `Ingredient` ذخیره می‌شوند و `recipe_version` روی محصول/افزودنی و snapshot آن در فاکتور وجود دارد (بدون جدول تاریخچهٔ نسخه). اتصال `Ingredient.catalog_item` اختیاری است؛ اگر وصل باشد واحد کالای مرجع و واحد ماده باید هم‌بعد باشند. واحدهای مجاز `gram`, `kilogram`, `milliliter`, `liter`, `piece` هستند و تبدیل kg↔g و L↔ml خودکار است. مقدار خط رسپی به واحد ماده ثبت می‌شود و پاسخ آن `catalog_item_id/name/unit` را برمی‌گرداند. دریافت سفارش توزیع‌کننده مقدار را از واحد کاتالوگ به واحد ماده تبدیل می‌کند.

---

## 6. افزودنی‌ها و گروه‌های همراه‌غذا — پیاده‌شده (فعلاً بدون انتخاب اجباری)

در RINNA گروه همراه‌غذا مجموعه‌ای از افزودنی‌های موجود کافه است که با سقف انتخاب (حداقل/حداکثر) به محصول وصل می‌شود؛ مثل «انتخاب نوشیدنی» برای اسپرسو که گزینه‌هایش بطری آب یا شربت است. فعلاً حداقل انتخاب همهٔ گروه‌ها صفر است و هیچ انتخابی اجباری نیست؛ ساختار برای فعال‌کردن اجبار در آینده آماده است. بطری آب و شربت هر دو همان افزودنی فعلی با رسپی مستقل از نوع مادهٔ اولیه هستند و نوع جداگانه‌ای برای افزودنی وجود ندارد.

| متد | مسیر واقعی | کاربرد |
|---|---|---|
| GET/POST | `/cafes/{slug}/menu/companion-groups/` | فهرست/ساخت گروه همراه‌غذا (`min_select` پیش‌فرض ۰، `max_select` حداقل ۱) |
| GET/PATCH/DELETE | `/cafes/{slug}/menu/companion-groups/{groupId}/` | جزئیات/ویرایش/غیرفعال‌سازی گروه |
| GET/POST | `/cafes/{slug}/menu/companion-groups/{groupId}/options/` | فهرست/افزودن گزینه از افزودنی‌های همان کافه |
| DELETE | `/cafes/{slug}/menu/companion-groups/{groupId}/options/{optionId}/` | حذف گزینه از گروه |
| GET/POST | `/cafes/{slug}/menu/products/{productId}/companion-groups/` | گروه‌های متصل به محصول |
| DELETE | `/cafes/{slug}/menu/products/{productId}/companion-groups/{relationId}/` | قطع اتصال گروه از محصول |

قواعد:
- نوشتن روی گروه‌ها، گزینه‌ها و اتصال‌ها فقط مدیر کافه است؛ خواندن برای همهٔ اعضای فعال کافه آزاد است و `PUT` پشتیبانی نمی‌شود.
- نام گروه در هر کافه یکتاست و `min_select <= max_select` و `max_select >= 1` است.
- گزینه باید افزودنی فعال همان کافه باشد و فقط افزودنی‌هایی که به خود محصول هم وصل‌اند در منوی عمومی زیر گروه نمایش داده می‌شوند؛ گروه بدون گزینهٔ معتبر نمایش داده نمی‌شود.
- منوی عمومی هر محصول `companion_groups` را با `min_select`، `max_select` و فهرست گزینه‌ها برمی‌گرداند. اگر تعداد گزینه‌های قابل‌ارائه به محصول از `min_select` یا `max_select` کمتر باشد، هر دو عدد به تعداد گزینه‌های موجود محدود می‌شوند تا گروه هرگز غیرقابل‌انجام نشود.
- سبد مهمان، ثبت سفارش، فاکتور دستی و افزودن/ویرایش ردیف فاکتور تعداد انتخاب از هر گروه فعال متصل به محصول را اعتبارسنجی می‌کنند؛ فقط گزینه‌هایی که افزودنی فعال و متصل به همان محصول‌اند شمرده می‌شوند، گروه بدون گزینهٔ معتبر نادیده گرفته می‌شود و تجاوز از سقف یا کمتر از حداقل (در صورت تنظیم بزرگ‌تر از صفر) رد می‌شود.
- حذف گروه از مسیر API غیرفعال‌سازی است و حذف گزینه/اتصال فیزیکی است.

---

## 7. مواد اولیه، موجودی و خرید — نیازمند پیاده‌سازی

### 7.1 مواد و مانده انبار

| متد | مسیر | کاربرد |
|---|---|---|
| GET | `/api/v1/cafes/{slug}/inventory/items/?q=&lowStock=&page=` | جست‌وجوی مواد؛ با query خالی همه موارد |
| POST | `/api/v1/cafes/{slug}/inventory/items/` | ایجاد ماده |
| GET | `/api/v1/cafes/{slug}/inventory/items/{itemId}/` | جزئیات ماده و بهای میانگین |
| PATCH | `/api/v1/cafes/{slug}/inventory/items/{itemId}/` | ویرایش نام/واحد/حداقل موجودی |
| DELETE | `/api/v1/cafes/{slug}/inventory/items/{itemId}/` | آرشیو؛ اگر در رسپی یا گردش استفاده شده حذف فیزیکی ممنوع |
| GET | `/api/v1/cafes/{slug}/inventory/balances/` | مانده به تفکیک انبار |
| GET | `/api/v1/cafes/{slug}/inventory/movements/?itemId=&from=&to=&type=` | دفتر گردش |
| POST | `/api/v1/cafes/{slug}/inventory/adjustments/` | اصلاح موجودی با علت |
| GET | `/api/v1/cafes/{slug}/inventory/low-stock/` | هشدار مواد زیر حداقل |

در فیلد جست‌وجوی فرانت‌اند، خالی بودن query باید تمام مواد فعال را برگرداند. ایجاد ماده جدید از UI باید یک رکورد canonical ایجاد کند و سپس همان ID در رسپی ذخیره شود.

### 7.2 تأمین‌کننده و رسید خرید

| متد | مسیر | کاربرد |
|---|---|---|
| GET | `/api/v1/cafes/{slug}/suppliers/?q=` | فهرست تأمین‌کنندگان |
| POST | `/api/v1/cafes/{slug}/suppliers/` | ایجاد تأمین‌کننده |
| PATCH | `/api/v1/cafes/{slug}/suppliers/{supplierId}/` | ویرایش |
| GET | `/api/v1/cafes/{slug}/purchase-receipts/?from=&to=&supplierId=` | فهرست رسیدها |
| POST | `/api/v1/cafes/{slug}/purchase-receipts/` | ثبت رسید خرید |
| GET | `/api/v1/cafes/{slug}/purchase-receipts/{receiptId}/` | جزئیات رسید |
| POST | `/api/v1/cafes/{slug}/purchase-receipts/{receiptId}/void/` | ابطال با سند معکوس |

ساختار POST رسید خرید:
```json
{
  "supplierId": "uuid-or-null",
  "purchasedAt": "2026-12-13T10:00:00+03:30",
  "lines": [
    {
      "inventoryItemId": "uuid",
      "quantity": "1",
      "unitId": "liter",
      "lineTotal": 50000
    }
  ],
  "note": ""
}
```

- کاربر مقدار خرید، واحد خرید و **مبلغ کل ردیف** را وارد می‌کند؛ قیمت هر واحد دستی وارد نمی‌شود.
- بک‌اند `unitCost = lineTotal / normalizedQuantity` را محاسبه می‌کند.
- موجودی به همان canonical inventory item افزایش یابد.
- بهای میانگین موزون با مقدار و ارزش موجودی قبلی محاسبه شود.
- اگر مقدار خرید ۱ لیتر و مبلغ کل ۵۰٬۰۰۰ تومان باشد، قیمت محاسباتی هر ml برابر ۵۰ تومان است؛ این عدد صرفاً خروجی محاسبه است، نه فیلد ورودی.
- رسید و گردش موجودی در یک تراکنش ثبت شوند.
- ایجاد ماده در فرم رسپی بدون خرید، موجودی صفر و قیمت نامشخص/صفر داشته باشد؛ خرید واقعی باید رسید مستقل بسازد.

### 7.3 اتصال مواد رسپی به انبار

| متد | مسیر | کاربرد |
|---|---|---|
| POST | `/api/v1/cafes/{slug}/inventory/recipe-materials/sync/` | اتصال/ایجاد idempotent مواد رسپی به کاتالوگ |
| GET | `/api/v1/cafes/{slug}/inventory/items/{itemId}/recipe-usage/` | مشاهده محل مصرف ماده |

Sync باید بر اساس شناسه انجام شود، نه فقط نام. اگر نام مشابه موجود است، پیشنهاد تطبیق داده شود و بدون تأیید یا قاعده قطعی رکورد تکراری ساخته نشود.

---

## 8. کارکنان و دسترسی‌ها — نیازمند تکمیل

مسیرهای فعلی `/cafe/{slug}/employees/` صرفاً Membership ایجاد می‌کنند. برای فرانت‌اند RINNA، جریان دعوت/فعال‌سازی لازم است.

| متد | مسیر پیشنهادی | کاربرد |
|---|---|---|
| GET | `/api/v1/cafes/{slug}/staff/` | فهرست کارکنان |
| POST | `/api/v1/cafes/{slug}/staff/invitations/` | دعوت حسابدار/صندوق‌دار |
| GET | `/api/v1/cafes/{slug}/staff/{staffId}/` | جزئیات |
| PATCH | `/api/v1/cafes/{slug}/staff/{staffId}/` | ویرایش نام/نقش/وضعیت |
| POST | `/api/v1/cafes/{slug}/staff/{staffId}/resend-invitation/` | ارسال مجدد دعوت |
| POST | `/api/v1/cafes/{slug}/staff/{staffId}/revoke-sessions/` | ابطال نشست‌ها |
| DELETE | `/api/v1/cafes/{slug}/staff/{staffId}/` | غیرفعال‌سازی عضویت |
| GET | `/api/v1/cafes/{slug}/roles/` | نقش‌ها و مجوزها |
| GET | `/api/v1/cafes/{slug}/audit-logs/?actorId=&action=&from=&to=` | سوابق عملیات برای مدیر مجاز |

- نقش‌های مورد نیاز حداقل `manager, accountant, cashier` هستند؛ نقش‌های مدل و API فعلی باید با این‌ها همسان شوند.
- دعوت‌نامه کوتاه‌عمر و یک‌بارمصرف باشد؛ رمز عبور خام در API یا SMS ارسال نشود.
- حداقل یک مدیر فعال در هر کافه حفظ شود.
- حذف کارمند بهتر است soft deactivate باشد؛ فاکتور و Audit قبلی حفظ شوند.
- Permissionهای دقیق باید در سرور اعمال شوند.

---

## 9. میزها — موجود، تکمیل‌های پیشنهادی

مسیرهای فعلی در بخش 2.4 هستند. برای QR میز و وضعیت سفارش، این‌ها اضافه شوند:

| متد | مسیر | کاربرد |
|---|---|---|
| POST | `/api/v1/cafes/{slug}/tables/{tableId}/qr/rotate/` | تعویض توکن QR |
| GET | `/api/v1/cafes/{slug}/tables/{tableId}/open-invoices/` | فاکتورهای باز میز |

QR token محرمانه و غیرقابل حدس باشد. تغییر شماره میز نباید فاکتورهای تاریخی را بازنویسی کند.

---

## 10. صندوق، فاکتور و پرداخت — نیازمند پیاده‌سازی

| متد | مسیر | کاربرد |
|---|---|---|
| GET | `/api/v1/cafes/{slug}/invoices/?status=&from=&to=&cashierId=&q=` | فهرست و جست‌وجوی فاکتورها |
| POST | `/api/v1/cafes/{slug}/invoices/` | ایجاد فاکتور باز |
| GET | `/api/v1/cafes/{slug}/invoices/{invoiceId}/` | جزئیات |
| PATCH | `/api/v1/cafes/{slug}/invoices/{invoiceId}/` | ویرایش فقط تا قبل از پرداخت |
| POST | `/api/v1/cafes/{slug}/invoices/{invoiceId}/items/` | افزودن ردیف |
| PATCH | `/api/v1/cafes/{slug}/invoices/{invoiceId}/items/{lineId}/` | تغییر تعداد/یادداشت |
| DELETE | `/api/v1/cafes/{slug}/invoices/{invoiceId}/items/{lineId}/` | حذف ردیف از فاکتور باز |
| POST | `/api/v1/cafes/{slug}/invoices/{invoiceId}/payments/` | ثبت پرداخت |
| POST | `/api/v1/cafes/{slug}/invoices/{invoiceId}/checkout/` | نهایی‌سازی اتمیک |
| POST | `/api/v1/cafes/{slug}/invoices/{invoiceId}/void/` | ابطال |
| POST | `/api/v1/cafes/{slug}/invoices/{invoiceId}/refunds/` | مرجوعی کامل/جزئی |
| GET | `/api/v1/cafes/{slug}/customers/?q=` | autocomplete مشتری |
| GET | `/api/v1/cafes/{slug}/payment-methods/` | روش‌های پرداخت فعال |

**وضعیت فعلی:** `customers/?q=` فقط با شمارهٔ موبایل کامل و نرمال‌شده (ارقام فارسی/عربی و قالب‌هایی مثل `+98` پذیرفته می‌شوند و هر ورودی ناقص یا غیرمعتبر نتیجه‌ای ندارد) در پروفایل‌های `Customer` پلتفرم تطبیق دقیق انجام می‌دهد و حداکثر یک نتیجه شامل `id`، `full_name` و `phone` به مدیر/صندوق‌دار/حسابدار برمی‌گرداند. `payment-methods/` چهار روش ثابت `cash/card/card_to_card/online` را با وضعیت فعال برمی‌گرداند و `PATCH` با `{enabled_codes: [...]}` (حداقل یک روش) فقط برای مدیر مجاز است؛ روش غیرفعال در تسویه/پرداخت جدید با خطای ۴۰۰ رد می‌شود و فاکتورهای قبلی تغییر نمی‌کنند. `open-invoices/` هر میز فقط فاکتورهای `pending_payment` متصل به سفارش‌های همان میز را برمی‌گرداند.

### قواعد مهم فروش

- مبلغ نهایی، قیمت هر ردیف، تخفیف و مالیات در سرور محاسبه شوند.
- تخفیف درصدی بین ۰ تا ۱۰۰ و تخفیف مبلغی حداکثر برابر subtotal باشد.
- اقلام همراه اجباری در سرور به هر واحد محصول متصل شوند؛ فرانت‌اند نباید بتواند آن‌ها را حذف کند.
- مبلغ اقلام همراه در قیمت نهایی محصول لحاظ شود؛ برای گزارش تفصیلی می‌توان آن را در breakdown جدا نشان داد.
- مصرف مواد محصول و اقلام همراه به تعداد فروش ضرب شود.
- checkout باید با یک تراکنش: قفل فاکتور، اعتبارسنجی شیفت، محاسبه مبلغ، ثبت پرداخت، snapshot رسپی، گردش انبار و تغییر وضعیت را انجام دهد.
- پرداخت تکراری با Idempotency-Key نباید دوباره ثبت شود.
- فاکتور pending درآمد قطعی نیست و تا رویداد قطعی فروش موجودی را مصرف نکند، مگر سیاست رزرو جداگانه فعال باشد.
- قیمت/رسپی فعلی نباید تاریخچه فاکتور را تغییر دهد.
- ابطال/مرجوعی باید گردش معکوس موجودی و سند مالی معکوس ایجاد کند.

---

## 11. شیفت صندوق‌دار — نیازمند پیاده‌سازی

| متد | مسیر | کاربرد |
|---|---|---|
| GET | `/api/v1/cafes/{slug}/shifts/current/` | شیفت فعال کاربر |
| GET | `/api/v1/cafes/{slug}/shifts/?from=&to=&status=&cashierId=` | فهرست شیفت‌ها |
| POST | `/api/v1/cafes/{slug}/shifts/` | شروع شیفت |
| GET | `/api/v1/cafes/{slug}/shifts/{shiftId}/` | جزئیات و تجمیع پرداخت |
| POST | `/api/v1/cafes/{slug}/shifts/{shiftId}/close/` | درخواست بستن شیفت |
| POST | `/api/v1/cafes/{slug}/shifts/{shiftId}/finalize/` | تأیید نهایی توسط نقش مجاز |

شروع شیفت: مبلغ افتتاحیه، صندوق/دستگاه و زمان سرور. بستن شیفت: مبلغ نقد شمارش‌شده، مبالغ/شناسه batch کارت‌خوان، انتقال‌ها، یادداشت و اعلام صندوق‌دار. مبلغ مورد انتظار را سرور از پرداخت‌های ثبت‌شده محاسبه کند؛ مقدار کلاینت مرجع نباشد. اختلاف باید ذخیره و در صورت نیاز تأیید مدیر بخواهد.

---

## 12. هزینه‌ها و حسابداری — بخشی موجود

| متد | مسیر | کاربرد |
|---|---|---|
| GET | `/api/v1/cafes/{slug}/expense-categories/` | دسته‌های هزینه |
| POST | `/api/v1/cafes/{slug}/expense-categories/` | ایجاد دسته |
| GET | `/api/v1/cafes/{slug}/expenses/?from=&to=&categoryId=` | فهرست هزینه‌ها |
| POST | `/api/v1/cafes/{slug}/expenses/` | ثبت هزینه |
| GET | `/api/v1/cafes/{slug}/expenses/{expenseId}/` | جزئیات |
| PATCH | `/api/v1/cafes/{slug}/expenses/{expenseId}/` | ویرایش پیش از قطعی‌شدن |
| POST | `/api/v1/cafes/{slug}/expenses/{expenseId}/void/` | ابطال با سند معکوس |
| GET | `/api/v1/cafes/{slug}/accounting/accounts/` | سرفصل‌ها |
| GET | `/api/v1/cafes/{slug}/accounting/journal-entries/?from=&to=` | اسناد دفتر |
| GET | `/api/v1/cafes/{slug}/accounting/journal-entries/{entryId}/` | جزئیات سند |
| POST | `/api/v1/cafes/{slug}/accounting/periods/{periodId}/close/` | بستن دوره؛ فقط مجاز |

سند قطعی باید تراز باشد. سند قطعی حذف یا ویرایش مستقیم نشود. دسترسی حسابدار به منو و رسپی داده نشود مگر مجوز مستقل تعریف شده باشد.

**وضعیت فعلی:** هزینه‌ها، دسته‌ها و تأمین‌کنندگان پیاده شده‌اند. دفترکل دوطرفه و تسویه در `apps/finance` با مسیرهای بدون `/api/v1` پیاده شده‌اند. حسابدار می‌تواند سرفصل بسازد/ویرایش/حذف کند و سند دستی یا اصلاحی ثبت کند، اما ساخت/بستن/بازگشایی دورهٔ مالی و ثبت تسویه فقط برای مدیر کافه مجاز است:
- `GET /cafe/{slug}/finance/summary/` — خلاصهٔ مالی بازه
- `GET/POST /cafe/{slug}/finance/accounts/` و `GET/PATCH/DELETE .../{id}/` — مدیریت سرفصل‌ها؛ سیستمی‌ها فقط‌خواندنی؛ حذف بدون سند واقعی و دارای سند غیرفعال‌سازی
- `GET/POST /cafe/{slug}/finance/periods/`، `GET .../{id}/`، `POST .../{id}/close/` و `POST .../{id}/reopen/` — دوره‌های مالی (ساخت دستی؛ بستن و بازگشایی کنترل‌شده با دلیل الزامی؛ بستن سند اختتامیه و انتقال سود/زیان به حساب ۳۱۰۰ را ثبت می‌کند و بازگشایی آن را برمی‌گرداند)
- `POST /cafe/{slug}/finance/journal-entries/` و `POST .../{id}/correct/` — ثبت سند دستی و سند اصلاحی (برگشت سند دستی اصلی و ثبت سند جایگزین به‌صورت اتمیک)
- `GET /cafe/{slug}/finance/reports/income-statement/?from=&to=` — صورت سود و زیان
- `GET /cafe/{slug}/finance/reports/balance-sheet/?as_of=` — ترازنامه
- `GET /cafe/{slug}/finance/reports/general-ledger/?account=&from=&to=` — دفتر کل هر حساب
- `GET /cafe/{slug}/finance/reports/aging/?as_of=&export=csv|xlsx` — سن بدهی تأمین‌کنندگان با FIFO و خروجی CSV یا XLSX
- `GET /cafe/{slug}/finance/trial-balance/`، `/finance/party-balances/`، `/finance/journal-entries/`، `/finance/settlements/`

بستن دوره، دوره را قفل می‌کند، سند اختتامیه ثبت می‌کند و سود/زیان را به حساب ۳۱۰۰ (سود و زیان انباشته) منتقل می‌کند؛ بازگشایی با دلیل الزامی این سند را برمی‌گرداند. هر سند جدید با تاریخ داخل دوره بسته رد می‌شود. سرفصل‌ها با `GET/POST/PATCH/DELETE` مدیریت می‌شوند؛ حذف فقط برای سرفصل دستی و بدون سند ممکن است وگرنه غیرفعال می‌شود (سرفصل سیستمی حذف‌شدنی نیست). سند بهای تمام‌شده فروش (`invoice_cogs`) در زمان پرداخت/کسر انبار ثبت و با مرجوعی (`refund_cogs`) و ابطال (`void_cogs`) برمی‌گردد.

---

## 13. سفارش‌های تأمین از بازار RINNA و پیشنهاد تغییر قیمت — پیاده‌سازی‌شده

صفحه «سفارش‌های تأمین کافه» با سفارش مشتریان کافه یکی نیست؛ این صفحه سفارش مواد از تأمین‌کننده/بازار قهوه را پیگیری می‌کند.

| متد | مسیر | کاربرد |
|---|---|---|
| GET | `/api/v1/cafes/{slug}/supply-orders/?status=&from=&to=` | فهرست سفارش‌های تأمین |
| GET | `/api/v1/cafes/{slug}/supply-orders/{orderId}/` | جزئیات سفارش و اقلام |
| POST | `/api/v1/cafes/{slug}/supply-orders/{orderId}/confirm-delivery/` | تأیید تحویل واقعی |
| POST | `/api/v1/cafes/{slug}/supply-orders/{orderId}/cancel/` | لغو سفارش طبق وضعیت مجاز |
| GET | `/api/v1/cafes/{slug}/menu-price-proposals/?status=pending` | پیشنهادهای بازبینی قیمت منو |
| POST | `/api/v1/cafes/{slug}/menu-price-proposals/{proposalId}/review/` | ثبت بررسی/رد پیشنهاد |

قواعد:
- منبع سفارش، وضعیت پرداخت، تأمین‌کننده، ردیف‌های کالا، مقدار، قیمت خرید و وضعیت ارسال باید به سفارش اصلی بازار/تأمین‌کننده ارجاع دهند؛ یک سفارش نمایشی موازی نسازید.
- فقط با تأیید تحویل واقعی، رسید خرید و گردش ورودی انبار ایجاد شود؛ ثبت سفارش به‌تنهایی نباید موجودی قابل مصرف را افزایش دهد.
- خرید قهوه از بازار باید از همان inventory item canonical استفاده کند و برای آن مقدار، واحد، مبلغ کل و بهای خرید ذخیره شود.
- هزینه خرید و رسید انبار باید در یک تراکنش یا با Saga/Outbox قابل بازیابی ثبت شوند تا یک سفارش دوبار موجودی/هزینه ایجاد نکند.
- تغییر قیمت خرید نسبت به خرید قبلی می‌تواند پیشنهاد بازبینی قیمت محصولات وابسته بسازد؛ پیشنهاد به‌صورت خودکار قیمت منوی منتشرشده را تغییر ندهد.
- وضعیت پیشنهادها حداقل `pending, reviewed, dismissed` باشد و actor/time ثبت شود.
- اتصال فعلی فرانت‌اند در `coffeeMarketCafeBridge.ts` صرفاً localStorage است و برای Production باید با رویداد/وب‌هوک سرور جایگزین شود.

**وضعیت فعلی پیاده‌سازی:**
- مسیرهای بخش ۱۳ زیر `/api/v1/cafes/{slug}/` پیاده شده‌اند؛ شناسهٔ یکپارچهٔ سفارش به شکل `roastery-<id>` یا `distributor-<id>` است (`source` و `source_order_id` هم در پاسخ هست) و فیلترهای `status/source/from/to` پشتیبانی می‌شوند. فهرست/جزئیات و اکشن‌های تأیید تحویل/لغو برای مدیر و حسابدار مجاز است و سفارش جدید همچنان از مسیرهای جداگانهٔ توزیع‌کننده/رستری ساخته می‌شود.
- `confirm-delivery` برای توزیع‌کننده همان سرویس دریافت فعلی را صدا می‌زند و برای سفارش رستری فقط در وضعیت `delivered` و با نگاشت کامل بسته‌ها به کالای کاتالوگ/ماده فعال کافه رسید خرید می‌سازد؛ در غیر این صورت ۴۰۰ با کلید `mapping` یا `unit` برمی‌گرداند. تأیید دوباره همان رسید را برمی‌گرداند و رسید دوم نمی‌سازد.
- هر ثبت رسید خرید (دستی/توزیع‌کننده/رستری) که میانگین بهای ماده را تغییر دهد و میانگین قبلی بیشتر از صفر باشد، برای محصولات غیربایگانی و افزودنی‌های فعال دارای آن ماده پیشنهاد `pending` می‌سازد؛ تغییر هم‌زمان همان ماده/هدف پیشنهاد در انتظار را به‌روز می‌کند. قیمت پیشنهادی درصد سود فعلی را حفظ می‌کند و اگر قیمت فعلی کمتر یا مساوی هزینهٔ قدیم باشد مبلغ سود فعلی حفظ می‌شود.
- `review` با `action` برابر `reviewed` یا `dismissed` و `note` اختیاری فقط وضعیت بررسی و کاربر/زمان را ثبت می‌کند و قیمت محصول/افزودنی را تغییر نمی‌دهد؛ فهرست و بررسی پیشنهادها فقط برای مدیر است.

## 14. تنظیمات کافه — بخشی موجود، بخشی نیازمند پیاده‌سازی

| متد | مسیر | کاربرد |
|---|---|---|
| GET | `/api/v1/cafes/{slug}/settings/` | تنظیمات قابل مدیریت کافه |
| PATCH | `/api/v1/cafes/{slug}/settings/` | تغییر تنظیمات |
| GET | `/api/v1/cafes/{slug}/payment-methods/` | روش‌های پرداخت فعال |
| PATCH | `/api/v1/cafes/{slug}/payment-methods/` | فعال/غیرفعال‌کردن روش پرداخت |
| GET | `/api/v1/cafes/{slug}/operational-policies/` | سیاست موجودی منفی، تخفیف، timezone و شیفت |
| PATCH | `/api/v1/cafes/{slug}/operational-policies/` | تغییر سیاست‌ها با مجوز مدیر |

پروفایل پایه کافه از مسیر موجود `/cafe/{slug}/me/` خوانده/ویرایش می‌شود؛ تنظیمات ظاهری دستگاه مانند dark mode می‌تواند محلی بماند، اما brand color، timezone، روش‌های پرداخت، سیاست تخفیف و موجودی منفی باید در سرور ذخیره شوند.

**وضعیت فعلی:** `settings/` (GET/PATCH) خلاصهٔ `brand_color`، `tax_rate`، `timezone`، `allow_negative_stock`، `allow_discounts`، فهرست `payment_methods` و `enabled_payment_codes` را برمی‌گرداند و فیلدهای مجاز را به‌روز می‌کند؛ `operational-policies/` (GET/PATCH) همان سه سیاست عملیاتی را می‌دهد. خواندن این دو مسیر برای مدیر/صندوق‌دار/حسابدار و نوشتن فقط برای مدیر است. timezone با `ZoneInfo` اعتبارسنجی و ذخیره می‌شود و بازهٔ پیش‌فرض «امروز» در گزارش‌ها/داشبورد/فهرست‌ها، مرز روزها (`from/to`) و گروه‌بندی روز/هفته/ماه گزارش فروش بر اساس همین timezone کافه محاسبه می‌شود (اگر ردیف تنظیمات نباشد یا مقدار آن نامعتبر باشد، `Asia/Tehran`). وقتی `allow_discounts` غیرفعال باشد ثبت/ویرایش تخفیف فاکتور رد می‌شود و وقتی `allow_negative_stock` غیرفعال باشد کسر انبار (سفارش/فاکتور/ضایعات و اصلاح منفی) که موجودی را منفی کند رد می‌شود.

---

## 15. منوی دیجیتال و انتشار عمومی — نیازمند پیاده‌سازی

### 15.1 Endpointها

| متد | مسیر | کاربرد |
|---|---|---|
| GET | `/api/v1/cafes/{slug}/digital-menu/settings/` | تنظیمات و وضعیت انتشار |
| PATCH | `/api/v1/cafes/{slug}/digital-menu/settings/` | ویرایش جزئی تنظیمات |
| POST | `/api/v1/cafes/{slug}/digital-menu/publication/` | انتشار نسخه فعلی منو |
| POST | `/api/v1/cafes/{slug}/digital-menu/unpublish/` | لغو انتشار |
| GET | `/api/v1/cafes/{slug}/digital-menu/preview/` | پیش‌نمایش مدیریتی با محصولات ناموجود |
| GET | `/api/v1/public/cafes/{slug}/menu/` | منوی عمومی فقط خواندنی |

تمام مسیرهای مدیریتی نیازمند احراز هویت و نقش manager هستند. مسیر عمومی فقط GET و بدون احراز هویت است و فقط نسخه منتشرشده را برمی‌گرداند.

### 15.2 قرارداد تنظیمات

نمونه PATCH:

```json
{
  "theme": "minimal",
  "showPrices": true,
  "showUnavailable": false
}
```

- `theme`: یکی از `minimal, classic, modern`.
- `showPrices`: نمایش قیمت در صفحه عمومی.
- `showUnavailable`: در صورت true، محصولات ناموجود در صفحه عمومی با برچسب «ناموجود» دیده می‌شوند؛ این گزینه نباید محصولات غیرفعال مدیریتی را منتشر کند.
- رنگ QR جزو تنظیمات محتوای منو نیست. QR از رنگ مشکی یا رنگ سازمانی کافه ساخته می‌شود؛ انتخاب رنگ QR نباید قالب یا محتوای منو را تغییر دهد.
- تنظیمات باید در دیتابیس نگهداری شوند و بین دستگاه‌ها همگام باشند.
- تنظیمات نمایش هم در snapshot انتشار ذخیره می‌شوند؛ تغییر theme/appearance بدون انتشار مجدد روی منوی عمومی (هر دو ساختار قدیم و قرارداد جدید) دیده نمی‌شود.

### 15.3 انتشار و نسخه‌بندی

POST انتشار، body لازم ندارد یا می‌تواند `{ "note": "" }` بپذیرد. سرور باید snapshot immutable از محتوای قابل مشاهده (شامل تنظیمات نمایش) بسازد و `publishedAt` و `publicationVersion` را برگرداند. انتشار مجدد نسخه جدید ایجاد می‌کند. لغو انتشار فقط دسترسی عمومی را می‌بندد و نسخه تاریخی را حذف نمی‌کند. `scan_count` در هر GET از منوی عمومی (منوی کافه، منوی میز با توکن QR و endpoint قرارداد) یک واحد افزایش می‌یابد؛ پیش‌نمایش مدیریتی شمرده نمی‌شود.

پاسخ پیشنهادی:

```json
{
  "isPublished": true,
  "publishedAt": "2026-12-13T10:00:00Z",
  "publicationVersion": 3,
  "publicUrl": "https://example.com/menu/cafe-slug"
}
```

### 15.4 قرارداد پاسخ عمومی

```json
{
  "cafe": {
    "slug": "cafe-slug",
    "name": "کافه نمونه",
    "brandColor": "#547a68"
  },
  "publication": {
    "version": 3,
    "publishedAt": "2026-12-13T10:00:00Z"
  },
  "settings": {
    "theme": "minimal",
    "showPrices": true,
    "showUnavailable": false
  },
  "categories": [
    { "id": "category-uuid", "name": "بار گرم", "sortOrder": 1 }
  ],
  "items": [
    {
      "id": "catalog-item-uuid",
      "name": "لاته",
      "categoryId": "category-uuid",
      "description": "اسپرسو با شیر",
      "price": 125000,
      "available": true,
      "companions": [
        { "id": "companion-uuid", "name": "کوکی", "price": 35000 }
      ]
    }
  ]
}
```

قواعد قرارداد:
- `price` قیمت پایه محصول است؛ اقلام همراه اجباری در `companions` جداگانه ارسال می‌شوند و UI مبلغ نهایی را با جمع آن‌ها نمایش می‌دهد. سرور باید مبلغ‌ها را از داده قطعی محاسبه کند.
- فقط محصولات فعال و منتشرشده در snapshot قرار بگیرند. محصول غیرفعال مدیریتی هرگز با `showUnavailable=true` نمایش داده نمی‌شود.
- `available=false` فقط برای محصول فعال اما موقتاً ناموجود است.
- ترتیب دسته‌ها و محصولات باید پایدار باشد.
- تصویر محصول در صورت وجود با URL عمومی امن و پایدار ارسال شود؛ مسیر فایل خصوصی یا URL امضاشده کوتاه‌عمر مناسب منوی QR نیست.
- پاسخ عمومی نباید اطلاعات تأمین‌کننده، بهای تمام‌شده، مواد رسپی، کارکنان، مشتریان، داده‌های انبار یا تنظیمات داخلی را افشا کند.
- endpoint عمومی باید cache کنترل‌شده داشته باشد و بعد از انتشار/لغو انتشار cache invalidation انجام شود.
- slug نامعتبر، کافه غیرفعال یا منوی منتشرنشده پاسخ 404 بدهد؛ پیش‌نویس نباید از API عمومی قابل خواندن باشد.

### 15.5 QR و URL عمومی

- URL پایدار به شکل `/menu/{slug}` باشد.
- QR فقط همین URL را encode کند؛ خود QR نباید JSON منو یا اطلاعات محرمانه داشته باشد.
- QR با رنگ مشکی یا brand color ساخته شود و کنتراست کافی با پس‌زمینه سفید داشته باشد.
- در صورت تغییر قیمت/نام محصول، QR ثابت می‌ماند؛ محتوای صفحه از publication جدید دریافت می‌شود.
- خروجی PNG حداقل وضوح 300×300 و حاشیه امن QR داشته باشد.
- تولید QR می‌تواند سمت کلاینت انجام شود، اما URL باید به endpoint عمومی واقعی اشاره کند.

### 15.6 وضعیت فعلی فرانت‌اند و محدودیت اتصال

فرانت‌اند مسیر عمومی `/menu/{slug}`، پیش‌نمایش واکنش‌گرا، جست‌وجو و دسته‌بندی، QR و تنظیمات محلی را آماده می‌کند. تا زمان پیاده‌سازی endpointهای بالا، وضعیت انتشار فقط در همان مرورگر قابل نگهداری است و نباید به‌عنوان انتشار واقعی بین دستگاه‌ها تلقی شود. با آماده‌شدن API، تنظیمات محلی باید با GET/PATCH همگام و دکمه انتشار/لغو انتشار به POSTهای فوق متصل شود.


---

## 16. ورود اکسل و کتابخانه رسپی — پیاده‌شده

مسیرهای واقعی (بدون پیشوند `/api/v1` و روی `/cafe/{slug}/`) در `apps/cafes/urls.py` ثبت شده‌اند:

| متد | مسیر واقعی | کاربرد |
|---|---|---|
| GET/POST | `/cafe/{slug}/menu/recipes/imports/` | فهرست کارهای ورود و بارگذاری فایل (`file`) با ستون‌های «نام محصول»، «نام ماده اولیه»، «مقدار مصرف» و ستون‌های اختیاری خروجی/بازده و واحد خروجی |
| GET | `/cafe/{slug}/menu/recipes/imports/{job_id}/` | وضعیت پردازش |
| GET | `/cafe/{slug}/menu/recipes/imports/{job_id}/rows/` | ردیف‌های استخراج‌شده (`?status=`) |
| PATCH | `/cafe/{slug}/menu/recipes/imports/{job_id}/rows/{row_id}/` | اصلاح ردیف یا نادیده‌گرفتن آن (`is_ignored`) |
| POST | `/cafe/{slug}/menu/recipes/imports/{job_id}/validate/` | اعتبارسنجی مجدد |
| POST | `/cafe/{slug}/menu/recipes/imports/{job_id}/commit/` | ورود تأییدشده |
| GET | `/cafe/{slug}/menu/recipes/library/` | کتابخانه رسپی محصولات غیربایگانی با مواد، مقدار، بهای واحد و جمع هزینه (`?q=`/`?search=` و `?incomplete=true`) |

همهٔ این مسیرها فقط برای مدیر کافه‌اند به‌جز کتابخانه که برای همهٔ اعضای فعال کافه خواندنی است. وضعیت ردیف‌ها `valid`، `needs_review`، `duplicate` یا `ignored` است؛ رسپی ناقص یا مبهم با وضعیت نیازمند بازبینی وارد می‌شود و commit تا رفع ردیف‌های باز مسدود می‌ماند؛ سیستم مواد یا مقدار مصرف گمشده را حدس نمی‌زند. تکراری هم‌مقدار `duplicate` و با مقدار متفاوت `needs_review` می‌شود. خروجی/بازده دسته‌ای اگر در فایل موجود باشد نگهداری می‌شود؛ اما فرم ساده ثبت محصول فعلی کاربر را مجبور به ورود خروجی رسپی نمی‌کند.

---

## 17. موارد نقص/ناسازگاری کشف‌شده در کد فعلی

1. **ماژول عملیاتی مدیر کافه هنوز در بک‌اند وجود ندارد:** APIهای dashboard, menu, recipe, inventory, purchase, invoice, shift, expenses, digital menu و reports پیاده‌سازی نشده‌اند.
2. **ناهماهنگی نقش‌ها:** مدل فعلی `CafeEmployee.Role` نقش‌های `manager, cashier, employee` دارد؛ فرانت‌اند نقش `accountant` هم دارد. باید مدل، serializer، permission و migration هم‌زمان اصلاح شوند.
3. **ساخت حساب کارمند ناقص است:** endpoint فعلی کاربر موجود را به کافه وصل می‌کند؛ invitation/activation لازم است. رمز ثابت/خام نباید صادر شود.
4. **حذف عضو:** endpoint فعلی Membership را hard-delete می‌کند؛ پیشنهاد: غیرفعال‌سازی و حفظ audit.
5. **قیمت مواد اولیه:** ورودی API خرید باید مقدار + واحد + مبلغ کل باشد؛ بهای هر واحد فقط خروجی سرور است.
6. **شناسه canonical:** اتصال رسپی به موجودی با نام متنی کافی نیست؛ هر component باید inventory/catalog ID داشته باشد.
7. **اقلام همراه اجباری:** باید رابطه مستقل از optional modifier باشد؛ قیمت آن خارج از ضریب سود محصول اضافه شود و مصرف آن در checkout ثبت گردد.
8. **قفل فاکتور و Snapshot:** API فروش باید snapshot نسخه رسپی و قیمت زمان فروش را ذخیره کند.
9. **رسید خرید و میانگین موزون:** افزایش موجودی، ثبت receipt، محاسبه average cost و movement باید یک تراکنش واحد باشند.
10. **عدم پشتیبانی PUT:** کلاینت و مستندات فقط PATCH برای ویرایش جزئی استفاده کنند.
11. **مدل دسترسی فعلی:** همه writeهای `CafeAccessMixin` فقط به نقش manager اجازه داده می‌شود؛ نقش‌های accountant/cashier باید permissionهای دقیق endpoint به endpoint داشته باشند.
12. **صفحه‌بندی و فیلترها:** همه فهرست‌ها باید pagination، جست‌وجو و sort پایدار داشته باشند؛ لیست مواد با query خالی باید همه موارد مجاز را نشان دهد.

---

## 18. ترتیب پیشنهادی پیاده‌سازی بک‌اند

### فاز 1 — ضروری برای اتصال اولیه فرانت‌اند
1. نسخه‌بندی API و permission/tenant mixin مشترک
2. نقش‌های manager/accountant/cashier و staff invitation
3. catalog items + categories + menu items
4. inventory items + units + purchase receipts + weighted average cost
5. recipe drafts/versions + validation/publish + companion relation
6. قراردادهای OpenAPI و تست tenant isolation

### فاز 2 — عملیات روزانه
7. invoices + line items + payments + checkout transaction
8. shifts + closeout
9. dashboard + reports
10. expenses + accounting
11. tables و digital menu publication

### فاز 3 — تکمیلی
12. Excel import workflow
13. audit logs و notifications
14. public menu/QR و customer autocomplete
15. اتصال به marketplace و سفارش تأمین‌کننده در صورت تأیید جریان تجاری

---

## 19. معیار پذیرش نهایی

- کاربر عضو کافه A با تغییر slug به کافه B دسترسی نگیرد.
- حسابدار و صندوق‌دار نتوانند APIهای خارج از نقش خود را فراخوانی کنند.
- ثبت خرید یک ماده همان موجودی canonical را افزایش دهد و ماده تکراری نسازد.
- قیمت رسپی از مقدار مصرف × میانگین موزون خرید با تبدیل واحد معتبر محاسبه شود.
- تغییر رسپی جدید فاکتورهای قدیمی را تغییر ندهد.
- اقلام همراه اجباری در هر فروش به‌درستی به تعداد محصول محاسبه و مصرف شوند و قیمتشان خارج از ضریب سود بماند.
- checkout تکراری به‌علت Retry/دوبار کلیک، فروش یا مصرف تکراری نسازد.
- فاکتور pending فروش قطعی و مصرف قطعی ایجاد نکند.
- ابطال/مرجوعی سند معکوس مالی و انباری داشته باشد.
- بستن شیفت از روی پرداخت‌های واقعی سرور محاسبه شود.
- همه مسیرهای ویرایش با PATCH کار کنند و PUT پشتیبانی نشود.
- برای هر endpoint تست موفقیت، validation، عدم احراز هویت، نقش غیرمجاز و tenant isolation وجود داشته باشد.
