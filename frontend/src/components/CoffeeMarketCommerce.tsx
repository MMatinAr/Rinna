import { useCallback, useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, Coffee, Heart, KeyRound, Minus, Plus, ShoppingBag, Trash2, Truck, UserRound } from "lucide-react";
import Footer from "./Footer";
import { clearCoffeeCart, getCoffeeCart, getCoffeeOrders, removeCoffeeCartItem, updateCoffeeCartQuantity, type CoffeeCartItem, type CoffeeOrder } from "../services/coffeeMarketCart";
import { cancelBackendOrder, createOrder, currentCoffeeCartScope, fetchOrder, fetchOrders, fetchShippingMethods, mapBackendOrder, removeCartItem, updateCartItem, useServerCart, type BackendOrder, type BackendShippingMethod } from "../services/coffeeMarketServerCart";
import { clearCoffeeAuthSession, getCoffeeAuthSession, loginCoffeeAccount, registerCoffeeBuyer, saveCoffeeAuthSession, type CoffeeAccountRole, type CoffeeAuthSession } from "../services/coffeeMarketIdentity";
import { fetchAccountProfile, fetchCustomerProfile, updateAccountProfile, updateCustomerProfile, type CustomerProfile } from "../services/customerProfileApi";
import { beginAuthVerification } from "../services/authVerification";
import "./CoffeeMarket.css";

const money = (value: number) => new Intl.NumberFormat("fa-IR").format(value) + " تومان";
const errorMessage = (error: unknown, fallback: string) => error instanceof Error && error.message ? error.message : fallback;
const normalizeDigits = (value: string) => value
  .replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
  .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));

function MarketHeader() {
  const session = getCoffeeAuthSession();
  return <header className="cm-header"><a className="cm-brand" href="/coffeeMarket"><span className="cm-brand-mark"><Coffee size={22}/></span><span><b>RINNA</b><small>COFFEE MARKET</small></span></a><nav><a href="/coffeeMarket">خرید قهوه</a><a href="/coffeeMarket/roasteries">رُستری‌ها</a><a href="/coffeeMarket/articles">مجله قهوه</a></nav><div className="cm-header-actions"><a className="cm-orders-header-link" href="/coffeeMarket/orders">سفارش‌ها</a><a className="cm-wishlist-header-link" href="/coffeeMarket/wishlist"><Heart size={16}/> علاقه‌مندی‌ها</a><a className="cm-account-header-link" href={session ? "/coffeeMarket/profile" : "/coffeeMarket/account"}>{session ? <><UserRound size={15}/>{session.fullName}</> : <><KeyRound size={15}/> ورود / ثبت‌نام</>}</a>{session && <button className="cm-logout-header" type="button" onClick={() => { clearCoffeeAuthSession(); window.location.href = "/coffeeMarket"; }}>خروج</button>}</div></header>;
}
function CommerceShell({ children }: { children: ReactNode }) {
  return <><MarketHeader /><main className="cm-commerce" dir="rtl">{children}</main><Footer /></>;
}
function EmptyCart() {
  return <div className="cm-commerce-empty"><ShoppingBag size={42} /><h2>سبد خریدت هنوز خالیه.</h2><p>از بین قهوه‌های رُستری‌های تخصصی انتخاب کن و به سبدت اضافه کن.</p><a className="cm-primary" href="/coffeeMarket">رفتن به بازار قهوه <ArrowLeft size={16} /></a></div>;
}
function OrderSummary({ items, shipping = 0 }: { items: CoffeeCartItem[]; shipping?: number }) {
  const subtotal = items.reduce((sum, item) => sum + item.price * item.quantity, 0);
  return <aside className="cm-order-summary"><h2>خلاصه سفارش</h2><div className="cm-summary-line"><span>جمع کالاها</span><b>{money(subtotal)}</b></div><div className="cm-summary-line"><span>هزینه ارسال</span><b>{shipping === 0 ? "پس از انتخاب روش ارسال" : money(shipping)}</b></div><div className="cm-summary-total"><span>جمع اقلام (بدون هزینه ارسال)</span><strong>{money(subtotal + shipping)}</strong></div><small>هزینه ارسال هر رُستری پس از انتخاب روش ارسال در مرحله ثبت سفارش به جمع اضافه می‌شود.</small></aside>;
}
export function CoffeeCartPage() {
  const [session] = useState<CoffeeAuthSession | null>(() => getCoffeeAuthSession());
  const [localItems, setLocalItems] = useState(getCoffeeCart);
  const server = useServerCart(Boolean(session));
  const items = session ? server.items : localItems;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const refreshLocal = () => setLocalItems(getCoffeeCart());

  useEffect(() => {
    if (session) return;
    const update = () => setLocalItems(getCoffeeCart());
    window.addEventListener("rinna:coffee-cart-updated", update);
    return () => window.removeEventListener("rinna:coffee-cart-updated", update);
  }, [session]);

  const subtotal = useMemo(() => items.reduce((sum, item) => sum + item.price * item.quantity, 0), [items]);

  const changeQuantity = async (item: CoffeeCartItem, next: number) => {
    if (next < 1) return;
    setError("");
    if (session) {
      const scope = currentCoffeeCartScope();
      if (!item.backendItemId || !scope) return;
      setBusy(true);
      try { await updateCartItem(scope, item.backendItemId, next); await server.refresh(); }
      catch (err) { setError(errorMessage(err, "تغییر تعداد در سبد خرید ناموفق بود.")); }
      finally { setBusy(false); }
    } else {
      updateCoffeeCartQuantity(item.productId, next);
      refreshLocal();
    }
  };
  const removeItem = async (item: CoffeeCartItem) => {
    setError("");
    if (session) {
      const scope = currentCoffeeCartScope();
      if (!item.backendItemId || !scope) return;
      setBusy(true);
      try { await removeCartItem(scope, item.backendItemId); await server.refresh(); }
      catch (err) { setError(errorMessage(err, "حذف از سبد خرید ناموفق بود.")); }
      finally { setBusy(false); }
    } else {
      removeCoffeeCartItem(item.productId);
      refreshLocal();
    }
  };
  const clearAll = async () => {
    setError("");
    if (session) {
      const scope = currentCoffeeCartScope();
      if (!scope || !items.length) return;
      setBusy(true);
      try {
        await Promise.all(items.map(item => item.backendItemId ? removeCartItem(scope, item.backendItemId) : Promise.resolve()));
        await server.refresh();
      } catch (err) { setError(errorMessage(err, "خالی کردن سبد خرید ناموفق بود.")); }
      finally { setBusy(false); }
    } else {
      clearCoffeeCart();
      refreshLocal();
    }
  };

  if (session && server.loading && !items.length) return <CommerceShell><div className="cm-commerce-empty"><ShoppingBag size={42} /><h2>در حال دریافت سبد خرید…</h2></div></CommerceShell>;
  if (!items.length) return <CommerceShell><EmptyCart /></CommerceShell>;
  return <CommerceShell>
    <a className="cm-back" href="/coffeeMarket"><ArrowRight size={16} /> ادامه خرید</a>
    <div className="cm-commerce-title"><span className="cm-kicker">YOUR SELECTION</span><h1>سبد خرید</h1><p>{items.length.toLocaleString("fa-IR")} نوع قهوه در سبد خرید توست.</p></div>
    {(error || server.error) && <p className="cm-form-error">{error || server.error}</p>}
    <div className="cm-cart-layout">
      <section className="cm-cart-items">
        {items.map(item => <article className="cm-cart-item" key={item.backendItemId ?? item.productId}>
          <div className="cm-cart-item-art"><Coffee size={28} /></div>
          <div className="cm-cart-item-info">
            {item.slug ? <a href={"/coffeeMarket/products/" + item.slug}>{item.name}</a> : <b>{item.name}</b>}
            <small>{item.roastery} · {item.weightLabel}</small>
            <strong>{money(item.price)}</strong>
          </div>
          <div className="cm-quantity-control">
            <button aria-label="کم کردن تعداد" onClick={() => void changeQuantity(item, item.quantity - 1)} disabled={busy || item.quantity <= 1}><Minus size={14} /></button>
            <span>{item.quantity.toLocaleString("fa-IR")}</span>
            <button aria-label="زیاد کردن تعداد" onClick={() => void changeQuantity(item, item.quantity + 1)} disabled={busy}><Plus size={14} /></button>
          </div>
          <div className="cm-cart-item-total">
            <b>{money(item.price * item.quantity)}</b>
            <button aria-label={"حذف " + item.name} onClick={() => void removeItem(item)} disabled={busy}><Trash2 size={16} /> حذف</button>
          </div>
        </article>)}
        <button className="cm-clear-cart" onClick={() => void clearAll()} disabled={busy}>خالی کردن سبد خرید</button>
      </section>
      <div className="cm-cart-aside">
        <OrderSummary items={items} />
        <a className="cm-primary cm-checkout-link" href="/coffeeMarket/checkout">ادامه و ثبت سفارش <ArrowLeft size={16} /></a>
        <p className="cm-safe-note"><Truck size={15} /> هزینه ارسال بر اساس روش ارسال هر رُستری در مرحله ثبت سفارش محاسبه می‌شود.</p>
      </div>
    </div>
    <div className="cm-cart-mobile-total"><span>جمع سبد خرید</span><b>{money(subtotal)}</b></div>
  </CommerceShell>;
}

type CheckoutForm = { fullName: string; phone: string; province: string; city: string; address: string; postalCode: string; note: string };
const initialForm: CheckoutForm = { fullName: "", phone: "", province: "", city: "", address: "", postalCode: "", note: "" };

export function CoffeeAccountPage({ next = "/coffeeMarket/checkout" }: { next?: string }) {
  const accountParams = new URLSearchParams(window.location.search);
  const [mode, setMode] = useState<"login" | "register">(accountParams.get("mode") === "login" ? "login" : "register");
  const [role, setRole] = useState<CoffeeAccountRole>(accountParams.get("role") === "cafe-owner" ? "cafe-owner" : "buyer");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const existing = getCoffeeAuthSession();
  const safeNext = next.startsWith("/coffeeMarket") ? next : "/coffeeMarket/checkout";
  useEffect(() => { if (existing) window.location.replace(safeNext); }, []);
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setMessage("");
    setBusy(true);
    try {
      let session: CoffeeAuthSession;
      if (mode === "login") session = await loginCoffeeAccount({ role, username, password });
      else if (role === "buyer") session = await registerCoffeeBuyer({ username, password, fullName, phone });
      else throw new Error("برای صاحب کافه، ابتدا درخواست همکاری ثبت کن یا با حساب تأییدشده کافه وارد شو.");
      if (session) {
        beginAuthVerification({ destination: "coffee-market", coffeeSession: session, returnTo: safeNext });
        window.location.href = "/verify-otp";
      }
    } catch (error) {
      setMessage(errorMessage(error, "ورود یا ثبت‌نام انجام نشد."));
    } finally {
      setBusy(false);
    }
  };
  return <CommerceShell>
    <div className="cm-account-wrap">
      <a className="cm-back" href="/coffeeMarket/cart"><ArrowRight size={16} /> بازگشت به سبد خرید</a>
      <div className="cm-account-card">
        <div className="cm-account-brand"><span><KeyRound size={22} /></span><small>RINNA COFFEE MARKET</small></div>
        <span className="cm-kicker">{mode === "register" ? "CREATE YOUR ACCOUNT" : "WELCOME BACK"}</span>
        <h1>{mode === "register" ? "قبل از سفارش، حساب خودت را بساز." : "به حساب RINNA وارد شو."}</h1>
        <p>برای ثبت و پیگیری سفارش، ابتدا نقش و حساب کاربری‌ات را مشخص کن.</p>
        <div className="cm-account-roles">
          <button type="button" className={role === "buyer" ? "active" : ""} onClick={() => { setRole("buyer"); setMessage(""); }}><UserRound size={19} /><b>خریدار</b><small>خرید شخصی و پیگیری سفارش‌ها</small></button>
          <button type="button" className={role === "cafe-owner" ? "active" : ""} onClick={() => { setRole("cafe-owner"); setMessage(""); }}><Coffee size={19} /><b>صاحب کافه</b><small>ثبت خرید در انبار و حسابداری کافه</small></button>
        </div>
        {mode === "register" && role === "cafe-owner"
          ? <div className="cm-cafe-register-note">
            <b>برای صاحب کافه</b>
            <p>حساب صاحب کافه از مسیر همکاری کافه‌ها ساخته و پس از بررسی مدیر RINNA فعال می‌شود. اگر قبلاً دسترسی گرفته‌ای، وارد حساب شو.</p>
            <a className="cm-primary" href="/contact?role=cafe">ثبت درخواست همکاری کافه <ArrowLeft size={16} /></a>
            <button type="button" className="cm-account-mode-link" onClick={() => setMode("login")}>حساب کافه دارم؛ ورود</button>
          </div>
          : <form className="cm-account-form" onSubmit={submit} noValidate>
            {mode === "register" && <>
              <label>نام و نام خانوادگی<input value={fullName} onChange={e => setFullName(e.target.value)} autoComplete="name" placeholder="نام کامل" /></label>
              <label>شماره موبایل<input value={phone} onChange={e => setPhone(e.target.value)} inputMode="tel" autoComplete="tel" placeholder="09xxxxxxxxx" /></label>
            </>}
            <label>نام کاربری<input dir="ltr" value={username} onChange={e => setUsername(e.target.value)} autoComplete="username" placeholder="username" /></label>
            <label>رمز عبور<input dir="ltr" type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete={mode === "login" ? "current-password" : "new-password"} placeholder={mode === "register" ? "حداقل ۸ کاراکتر" : "رمز عبور"} /></label>
            <button className="cm-primary cm-account-submit" type="submit" disabled={busy}>{busy ? "در حال بررسی…" : mode === "register" ? "ساخت حساب و ادامه" : "ورود و ادامه"} <ArrowLeft size={16} /></button>
            {message && <p className="cm-form-error">{message}</p>}
          </form>}
        <div className="cm-account-switch">{mode === "register" ? "قبلاً حساب داری؟" : "حساب کاربری نداری؟"} <button type="button" onClick={() => { setMode(mode === "register" ? "login" : "register"); setMessage(""); }}>{mode === "register" ? "ورود با نام کاربری و رمز" : "ساخت حساب خریدار"}</button></div>
        <small className="cm-account-demo-note">حساب کاربری در سرور RINNA ثبت و ورود با نام کاربری و رمز عبور تأیید می‌شود.</small>
      </div>
    </div>
  </CommerceShell>;
}

type AccountForm = { username: string; firstName: string; lastName: string; email: string; phone: string };
type DeliveryForm = { province: string; city: string; postalCode: string; address: string; birthDate: string; description: string; latitude: string; longitude: string };
const emptyAccountForm: AccountForm = { username: "", firstName: "", lastName: "", email: "", phone: "" };
const emptyDeliveryForm: DeliveryForm = { province: "", city: "", postalCode: "", address: "", birthDate: "", description: "", latitude: "", longitude: "" };

export function CoffeeProfilePage() {
  const [session] = useState<CoffeeAuthSession | null>(() => getCoffeeAuthSession());
  const [account, setAccount] = useState<AccountForm>(emptyAccountForm);
  const [delivery, setDelivery] = useState<DeliveryForm>(emptyDeliveryForm);
  const [loading, setLoading] = useState(true);
  const [accountLoaded, setAccountLoaded] = useState(false);
  const [deliveryLoaded, setDeliveryLoaded] = useState(false);
  const [accountError, setAccountError] = useState("");
  const [deliveryError, setDeliveryError] = useState("");
  const [accountSaved, setAccountSaved] = useState("");
  const [deliverySaved, setDeliverySaved] = useState("");
  const [accountBusy, setAccountBusy] = useState(false);
  const [deliveryBusy, setDeliveryBusy] = useState(false);

  const applyProfile = (profile: CustomerProfile) => {
    setDelivery({
      province: profile.province || "",
      city: profile.city || "",
      postalCode: profile.postal_code || "",
      address: profile.default_address || "",
      birthDate: profile.birth_date || "",
      description: profile.description || "",
      latitude: profile.latitude ?? "",
      longitude: profile.longitude ?? "",
    });
  };

  const load = useCallback(async () => {
    if (!session) return;
    setLoading(true);
    setAccountError("");
    setDeliveryError("");
    setAccountSaved("");
    setDeliverySaved("");
    const [accountResult, profileResult] = await Promise.allSettled([
      fetchAccountProfile(),
      fetchCustomerProfile(),
    ]);
    if (accountResult.status === "fulfilled") {
      const user = accountResult.value;
      setAccount({
        username: user.username || session.username,
        firstName: user.first_name || "",
        lastName: user.last_name || "",
        email: user.email || "",
        phone: user.phone || "",
      });
      setAccountLoaded(true);
    } else {
      setAccountLoaded(false);
      setAccountError(errorMessage(accountResult.reason, "دریافت اطلاعات حساب کاربری ناموفق بود."));
    }
    if (profileResult.status === "fulfilled") {
      applyProfile(profileResult.value);
      setDeliveryLoaded(true);
    } else {
      setDeliveryLoaded(false);
      setDeliveryError(errorMessage(profileResult.reason, "دریافت پروفایل مشتری ناموفق بود."));
    }
    setLoading(false);
  }, [session?.accountId]);

  useEffect(() => { void load(); }, [load]);

  const saveAccount = async (event: FormEvent) => {
    event.preventDefault();
    setAccountError("");
    setAccountSaved("");
    if (!accountLoaded) return;
    const phoneDigits = normalizeDigits(account.phone).replace(/[\s-]/g, "");
    const email = account.email.trim();
    if (phoneDigits && !/^09\d{9}$/.test(phoneDigits)) {
      setAccountError("شماره موبایل باید ۱۱ رقم و با ۰۹ شروع شود.");
      return;
    }
    if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setAccountError("قالب رایانامه درست نیست.");
      return;
    }
    setAccountBusy(true);
    try {
      const updated = await updateAccountProfile({
        first_name: account.firstName.trim(),
        last_name: account.lastName.trim(),
        email,
        phone: phoneDigits,
      });
      const fullName = `${updated.first_name || ""} ${updated.last_name || ""}`.trim();
      setAccount({
        username: updated.username || account.username,
        firstName: updated.first_name || "",
        lastName: updated.last_name || "",
        email: updated.email || "",
        phone: updated.phone || "",
      });
      const current = getCoffeeAuthSession();
      if (current) {
        saveCoffeeAuthSession({
          ...current,
          username: updated.username || current.username,
          fullName: fullName || current.fullName || updated.username,
          phone: updated.phone || undefined,
        });
      }
      setAccountSaved("اطلاعات حساب ذخیره شد.");
    } catch (error) {
      setAccountError(errorMessage(error, "ذخیره اطلاعات حساب کاربری ناموفق بود."));
    } finally {
      setAccountBusy(false);
    }
  };

  const saveDelivery = async (event: FormEvent) => {
    event.preventDefault();
    setDeliveryError("");
    setDeliverySaved("");
    if (!deliveryLoaded) return;
    const postal = normalizeDigits(delivery.postalCode).replace(/[\s-]/g, "");
    const lat = normalizeDigits(delivery.latitude).trim().replace(/[٫,]/g, ".");
    const lng = normalizeDigits(delivery.longitude).trim().replace(/[٫,]/g, ".");
    const issues: string[] = [];
    if (postal && !/^\d{10}$/.test(postal)) issues.push("کد پستی باید ۱۰ رقم باشد");
    if (delivery.birthDate && (!/^\d{4}-\d{2}-\d{2}$/.test(delivery.birthDate) || Number.isNaN(new Date(delivery.birthDate + "T00:00:00").getTime()))) {
      issues.push("تاریخ تولد معتبر نیست");
    }
    if (Boolean(lat) !== Boolean(lng)) issues.push("عرض و طول جغرافیایی باید با هم وارد شوند");
    const coordPattern = /^-?\d{1,3}(\.\d{1,6})?$/;
    if (lat && lng) {
      if (!coordPattern.test(lat) || Number(lat) < -90 || Number(lat) > 90) issues.push("عرض جغرافیایی باید بین ۹۰- تا ۹۰ با حداکثر ۶ رقم اعشار باشد");
      if (!coordPattern.test(lng) || Number(lng) < -180 || Number(lng) > 180) issues.push("طول جغرافیایی باید بین ۱۸۰- تا ۱۸۰ با حداکثر ۶ رقم اعشار باشد");
    }
    if (issues.length) {
      setDeliveryError("لطفاً این موارد را بررسی کن: " + issues.join("، ") + ".");
      return;
    }
    setDeliveryBusy(true);
    try {
      const updated = await updateCustomerProfile({
        province: delivery.province.trim(),
        city: delivery.city.trim(),
        postal_code: postal,
        default_address: delivery.address.trim(),
        description: delivery.description.trim(),
        birth_date: delivery.birthDate || null,
        latitude: lat || null,
        longitude: lng || null,
      });
      applyProfile(updated);
      setDeliverySaved("نشانی و اطلاعات تحویل ذخیره شد.");
    } catch (error) {
      setDeliveryError(errorMessage(error, "ذخیره پروفایل مشتری ناموفق بود."));
    } finally {
      setDeliveryBusy(false);
    }
  };

  if (!session) return <CoffeeAccountPage next="/coffeeMarket/profile" />;
  if (loading) return <CommerceShell><div className="cm-commerce-empty"><UserRound size={42} /><h2>در حال دریافت پروفایل…</h2></div></CommerceShell>;
  return <CommerceShell>
    <a className="cm-back" href="/coffeeMarket"><ArrowRight size={16} /> بازگشت به بازار قهوه</a>
    <div className="cm-commerce-title"><span className="cm-kicker">MY PROFILE</span><h1>پروفایل من</h1><p>{session.role === "cafe-owner" ? "اطلاعات حساب و نشانی پیش‌فرض کافه را کامل کن." : "اطلاعات حساب و نشانی پیش‌فرضت را برای خرید سریع‌تر کامل کن."}</p></div>
    <div className="cm-profile-layout">
      <form className="cm-checkout-form" onSubmit={saveAccount} noValidate>
        <section>
          <h2>مشخصات حساب</h2>
          <div className="cm-checkout-fields">
            <label>نام کاربری<input dir="ltr" value={account.username} readOnly autoComplete="username" /></label>
            <label>شماره موبایل<input inputMode="tel" value={account.phone} onChange={e => setAccount(current => ({ ...current, phone: e.target.value }))} autoComplete="tel" placeholder="09xxxxxxxxx" /></label>
            <label>نام<input value={account.firstName} onChange={e => setAccount(current => ({ ...current, firstName: e.target.value }))} autoComplete="given-name" placeholder="نام" /></label>
            <label>نام خانوادگی<input value={account.lastName} onChange={e => setAccount(current => ({ ...current, lastName: e.target.value }))} autoComplete="family-name" placeholder="نام خانوادگی" /></label>
            <label className="cm-field-wide">رایانامه<input dir="ltr" type="email" value={account.email} onChange={e => setAccount(current => ({ ...current, email: e.target.value }))} autoComplete="email" placeholder="name@example.com" /></label>
          </div>
          {accountError && <p className="cm-form-error">{accountError}</p>}
          {accountSaved && <p className="cm-form-success">{accountSaved}</p>}
          {!accountLoaded
            ? <button className="cm-profile-retry" type="button" onClick={() => void load()}>تلاش دوباره برای دریافت حساب</button>
            : <button className="cm-primary cm-profile-submit" type="submit" disabled={accountBusy}>{accountBusy ? "در حال ذخیره…" : "ذخیره مشخصات حساب"}</button>}
        </section>
      </form>
      <form className="cm-checkout-form" onSubmit={saveDelivery} noValidate>
        <section>
          <h2>نشانی و اطلاعات تحویل</h2>
          <div className="cm-checkout-fields">
            <label>استان<input value={delivery.province} onChange={e => setDelivery(current => ({ ...current, province: e.target.value }))} autoComplete="address-level1" placeholder="استان" /></label>
            <label>شهر<input value={delivery.city} onChange={e => setDelivery(current => ({ ...current, city: e.target.value }))} autoComplete="address-level2" placeholder="شهر" /></label>
            <label className="cm-field-wide">نشانی پیش‌فرض<textarea rows={3} value={delivery.address} onChange={e => setDelivery(current => ({ ...current, address: e.target.value }))} autoComplete="street-address" placeholder="خیابان، کوچه، پلاک، واحد" /></label>
            <label>کد پستی<input inputMode="numeric" value={delivery.postalCode} onChange={e => setDelivery(current => ({ ...current, postalCode: e.target.value }))} autoComplete="postal-code" placeholder="کد پستی ۱۰ رقمی" /></label>
            <label>تاریخ تولد<input type="date" dir="ltr" value={delivery.birthDate} onChange={e => setDelivery(current => ({ ...current, birthDate: e.target.value }))} autoComplete="bday" /></label>
            <label>عرض جغرافیایی<input dir="ltr" inputMode="decimal" value={delivery.latitude} onChange={e => setDelivery(current => ({ ...current, latitude: e.target.value }))} placeholder="مثلاً 35.689200" /></label>
            <label>طول جغرافیایی<input dir="ltr" inputMode="decimal" value={delivery.longitude} onChange={e => setDelivery(current => ({ ...current, longitude: e.target.value }))} placeholder="مثلاً 51.389000" /></label>
            <label className="cm-field-wide">توضیحات پروفایل<textarea rows={2} value={delivery.description} onChange={e => setDelivery(current => ({ ...current, description: e.target.value }))} placeholder="توضیحات دلخواه (اختیاری)" /></label>
          </div>
          <small className="cm-profile-hint">عرض و طول جغرافیایی اختیاری‌اند؛ اگر وارد می‌کنی باید هر دو با هم باشند. نشانی ذخیره‌شده هنگام ثبت سفارش به‌طور خودکار پر می‌شود.</small>
          {deliveryError && <p className="cm-form-error">{deliveryError}</p>}
          {deliverySaved && <p className="cm-form-success">{deliverySaved}</p>}
          {!deliveryLoaded
            ? <button className="cm-profile-retry" type="button" onClick={() => void load()}>تلاش دوباره برای دریافت پروفایل</button>
            : <button className="cm-primary cm-profile-submit" type="submit" disabled={deliveryBusy}>{deliveryBusy ? "در حال ذخیره…" : "ذخیره نشانی و اطلاعات تحویل"}</button>}
        </section>
      </form>
    </div>
  </CommerceShell>;
}

export function CoffeeCheckoutPage() {
  const [session] = useState<CoffeeAuthSession | null>(() => getCoffeeAuthSession());
  const [scope] = useState(() => currentCoffeeCartScope());
  const server = useServerCart(Boolean(session && scope));
  const [form, setForm] = useState<CheckoutForm>(() => {
    const current = getCoffeeAuthSession();
    return { ...initialForm, fullName: current?.fullName || "", phone: current?.phone || "" };
  });
  const [methodsByRoastery, setMethodsByRoastery] = useState<Record<string, BackendShippingMethod[]>>({});
  const [selectedMethods, setSelectedMethods] = useState<Record<string, number>>({});
  const [methodsLoading, setMethodsLoading] = useState(false);
  const [paymentMethod, setPaymentMethod] = useState<"cash-on-delivery" | "online">("cash-on-delivery");
  const [errors, setErrors] = useState<string[]>([]);
  const [submitError, setSubmitError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!session) return;
    let active = true;
    (async () => {
      const [accountResult, profileResult] = await Promise.allSettled([fetchAccountProfile(), fetchCustomerProfile()]);
      if (!active) return;
      const account = accountResult.status === "fulfilled" ? accountResult.value : null;
      const profile = profileResult.status === "fulfilled" ? profileResult.value : null;
      if (!account && !profile) return;
      setForm(current => {
        const next = { ...current };
        const fullName = account ? `${account.first_name || ""} ${account.last_name || ""}`.trim() : "";
        if (fullName && (!next.fullName.trim() || next.fullName === session?.fullName)) next.fullName = fullName;
        if (!next.phone.trim() && account?.phone) next.phone = account.phone;
        if (!next.province.trim() && profile?.province) next.province = profile.province;
        if (!next.city.trim() && profile?.city) next.city = profile.city;
        if (!next.address.trim() && profile?.default_address) next.address = profile.default_address;
        if (!next.postalCode.trim() && profile?.postal_code) next.postalCode = profile.postal_code;
        return next;
      });
    })();
    return () => { active = false; };
  }, [session?.accountId]);

  useEffect(() => {
    if (!session || !server.carts.length) return;
    let active = true;
    (async () => {
      setMethodsLoading(true);
      const next: Record<string, BackendShippingMethod[]> = {};
      for (const cart of server.carts) {
        const roasteryId = String(cart.roastery.id);
        try { next[roasteryId] = await fetchShippingMethods(roasteryId); }
        catch { next[roasteryId] = []; }
      }
      if (!active) return;
      setMethodsByRoastery(next);
      setSelectedMethods(current => {
        const merged = { ...current };
        for (const [roasteryId, methods] of Object.entries(next)) {
          if (!merged[roasteryId] && methods.length) merged[roasteryId] = methods[0].id;
        }
        return merged;
      });
      setMethodsLoading(false);
    })();
    return () => { active = false; };
  }, [session, server.carts]);

  const update = (key: keyof CheckoutForm, value: string) => setForm(current => ({ ...current, [key]: value }));
  const methodFor = (roasteryId: string) =>
    (methodsByRoastery[roasteryId] || []).find(method => method.id === selectedMethods[roasteryId]);
  const deliveryRequired = server.carts.some(cart => {
    const method = methodFor(String(cart.roastery.id));
    return !method || method.method_type !== "pickup";
  });

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setErrors([]);
    setSubmitError("");
    if (!session || !scope) return;
    const missing: string[] = [];
    const phoneDigits = normalizeDigits(form.phone).replace(/[\s-]/g, "");
    const postalDigits = normalizeDigits(form.postalCode).replace(/[\s-]/g, "");
    if (!form.fullName.trim()) missing.push("نام و نام خانوادگی");
    if (!/^09\d{9}$/.test(phoneDigits)) missing.push("شماره موبایل معتبر");
    if (deliveryRequired) {
      if (!form.province.trim()) missing.push("استان");
      if (!form.city.trim()) missing.push("شهر");
      if (!form.address.trim()) missing.push("آدرس");
    }
    if (postalDigits && !/^\d{10}$/.test(postalDigits)) missing.push("کد پستی ۱۰ رقمی");
    const withoutMethod = server.carts.filter(cart => !selectedMethods[String(cart.roastery.id)]);
    if (withoutMethod.length) missing.push("روش ارسال برای " + withoutMethod.map(cart => cart.roastery.name).join("، "));
    if (missing.length) { setErrors(missing); return; }

    setBusy(true);
    try {
      const created: BackendOrder[] = [];
      for (const cart of server.carts) {
        const methodId = selectedMethods[String(cart.roastery.id)];
        if (!methodId) continue;
        created.push(await createOrder(scope, {
          cart: cart.id,
          shipping_method: methodId,
          recipient_name: form.fullName.trim(),
          recipient_phone: phoneDigits,
          province: form.province.trim(),
          city: form.city.trim(),
          postal_code: postalDigits,
          delivery_address: form.address.trim(),
          notes: form.note.trim(),
          payment_method: paymentMethod
        }));
      }
      if (!created.length) { setSubmitError("سبد خریدی برای ثبت سفارش پیدا نشد."); return; }
      window.dispatchEvent(new CustomEvent("rinna:coffee-cart-updated"));
      window.location.href = created.length === 1 ? "/coffeeMarket/orders/" + created[0].id : "/coffeeMarket/orders";
    } catch (error) {
      setSubmitError(errorMessage(error, "ثبت سفارش در سرور ناموفق بود."));
      await server.refresh();
    } finally {
      setBusy(false);
    }
  };

  if (!session) return <CoffeeAccountPage next="/coffeeMarket/checkout" />;
  const items = server.items;
  if (server.loading && !items.length) return <CommerceShell><div className="cm-commerce-empty"><ShoppingBag size={42} /><h2>در حال دریافت سبد خرید…</h2></div></CommerceShell>;
  if (!items.length) return <CommerceShell><EmptyCart /></CommerceShell>;
  const cafeConnected = scope?.kind === "cafe" && session.role === "cafe-owner";
  return <CommerceShell>
    <a className="cm-back" href="/coffeeMarket/cart"><ArrowRight size={16} /> بازگشت به سبد خرید</a>
    <div className="cm-checkout-progress" aria-label="مراحل ثبت سفارش"><span className="done"><i>۱</i> سبد خرید</span><b /><span className="active"><i>۲</i> اطلاعات تحویل</span><b /><span><i>۳</i> تأیید سفارش</span></div>
    <div className="cm-commerce-title"><span className="cm-kicker">CHECKOUT</span><h1>ثبت سفارش</h1><p>{cafeConnected ? "این خرید در سفارش‌های تأمین کافه " + (session.cafeName || "") + " ثبت می‌شود." : "اطلاعات تحویل را وارد کن تا سفارش در سرور RINNA ثبت شود."}</p></div>
    <div className="cm-checkout-layout">
      <form className="cm-checkout-form" onSubmit={submit} noValidate>
        <section>
          <h2>اطلاعات خریدار و تحویل</h2>
          {!deliveryRequired && <p className="cm-pickup-note"><CheckCircle2 size={17} /> روش تحویل حضوری انتخاب شده؛ وارد کردن نشانی لازم نیست و سفارش در محل رُستری تحویل داده می‌شود.</p>}
          <div className="cm-checkout-fields">
            <label>نام و نام خانوادگی *<input value={form.fullName} onChange={e => update("fullName", e.target.value)} autoComplete="name" placeholder="نام تحویل‌گیرنده" /></label>
            <label>شماره موبایل *<input inputMode="tel" value={form.phone} onChange={e => update("phone", e.target.value)} autoComplete="tel" placeholder="09xxxxxxxxx" /></label>
            <label>استان {deliveryRequired ? "*" : "(اختیاری)"}<input value={form.province} onChange={e => update("province", e.target.value)} autoComplete="address-level1" placeholder="استان محل تحویل" /></label>
            <label>شهر {deliveryRequired ? "*" : "(اختیاری)"}<input value={form.city} onChange={e => update("city", e.target.value)} autoComplete="address-level2" placeholder="شهر محل تحویل" /></label>
            <label className="cm-field-wide">آدرس کامل {deliveryRequired ? "*" : "(اختیاری)"}<textarea rows={3} value={form.address} onChange={e => update("address", e.target.value)} autoComplete="street-address" placeholder="خیابان، کوچه، پلاک، واحد" /></label>
            <label>کد پستی<input inputMode="numeric" value={form.postalCode} onChange={e => update("postalCode", e.target.value)} autoComplete="postal-code" placeholder="کد پستی ۱۰ رقمی" /></label>
            <label className="cm-field-wide">توضیحات سفارش (اختیاری)<textarea rows={2} value={form.note} onChange={e => update("note", e.target.value)} placeholder="توضیحات تکمیلی برای تحویل" /></label>
          </div>
          {errors.length > 0 && <p className="cm-form-error">لطفاً این موارد را بررسی کن: {errors.join("، ")}</p>}
          {submitError && <p className="cm-form-error">{submitError}</p>}
        </section>
        <section>
          <h2>روش ارسال و هزینه</h2>
          {methodsLoading && <p>در حال دریافت روش‌های ارسال…</p>}
          {server.carts.map(cart => {
            const roasteryId = String(cart.roastery.id);
            const methods = methodsByRoastery[roasteryId] || [];
            return <div key={cart.id} className="cm-shipping-group">
              <b>{cart.roastery.name}</b>
              {methods.length
                ? methods.map(method => <label key={method.id} className="cm-shipping-option">
                  <input type="radio" name={"shipping-" + cart.id} checked={selectedMethods[roasteryId] === method.id} onChange={() => setSelectedMethods(current => ({ ...current, [roasteryId]: method.id }))} />
                  <span>{method.name}{method.method_type === "pickup" ? " (تحویل حضوری)" : ""} — {method.method_type === "pickup" ? "بدون هزینه" : money(Number(method.shipping_cost))}{method.estimated_delivery ? " · " + method.estimated_delivery : ""}</span>
                </label>)
                : !methodsLoading && <p className="cm-form-error">برای این رُستری هنوز روش ارسال فعالی ثبت نشده؛ برای ادامه، اقلام این رُستری را از سبد حذف کن.</p>}
            </div>;
          })}
        </section>
        <section className="cm-payment-note">
          <h2>روش پرداخت</h2>
          <div className="cm-payment-options">
            <label>
              <input type="radio" name="payment-method" checked={paymentMethod === "cash-on-delivery"} onChange={() => setPaymentMethod("cash-on-delivery")} />
              <span><b>پرداخت در محل</b><small>مبلغ سفارش هنگام تحویل یا مراجعه حضوری به رُستری پرداخت می‌شود.</small></span>
            </label>
            <label>
              <input type="radio" name="payment-method" checked={paymentMethod === "online"} onChange={() => setPaymentMethod("online")} />
              <span><b>پرداخت آنلاین</b><small>روش پرداخت آنلاین روی سفارش ثبت می‌شود؛ درگاه بانکی هنوز متصل نیست و هماهنگی پرداخت با رُستری انجام می‌شود.</small></span>
            </label>
          </div>
        </section>
        <button className="cm-primary cm-place-order" type="submit" disabled={busy || methodsLoading}>{busy ? "در حال ثبت سفارش…" : "ثبت سفارش"} <ArrowLeft size={16} /></button>
      </form>
      <div>
        <OrderSummary items={items} />
        <div className="cm-checkout-items"><b>اقلام سفارش</b>{items.map(item => <div key={item.backendItemId ?? item.productId}><span>{item.name} × {item.quantity.toLocaleString("fa-IR")}</span><strong>{money(item.price * item.quantity)}</strong></div>)}</div>
      </div>
    </div>
  </CommerceShell>;
}

function statusLabel(status: CoffeeOrder["status"]) {
  return ({ registered: "ثبت‌شده · در انتظار بررسی", processing: "در حال آماده‌سازی", shipped: "ارسال‌شده", delivered: "تحویل‌شده", cancelled: "لغوشده" })[status] || status;
}
function paymentStatusLabel(status?: string) {
  return ({ unpaid: "پرداخت‌نشده", paid: "پرداخت‌شده", refunded: "بازپرداخت‌شده" } as Record<string, string>)[status || ""] || status || "";
}
function paymentMethodLabel(method?: string) {
  return method === "online" ? "پرداخت آنلاین" : "پرداخت در محل";
}

export function CoffeeOrderPage({ id }: { id: string }) {
  const [session] = useState<CoffeeAuthSession | null>(() => getCoffeeAuthSession());
  const [order, setOrder] = useState<CoffeeOrder | null>(null);
  const [loading, setLoading] = useState(Boolean(session));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const isServerId = /^\d+$/.test(id);

  const load = useCallback(async () => {
    if (!session) return;
    const activeScope = currentCoffeeCartScope();
    if (!activeScope) return;
    setLoading(true);
    try {
      if (isServerId) {
        setOrder(mapBackendOrder(await fetchOrder(activeScope, id)));
      } else {
        setOrder(getCoffeeOrders().find(row => row.id === id) || null);
      }
      setError("");
    } catch (err) {
      setError(errorMessage(err, "دریافت سفارش از سرور ناموفق بود."));
      setOrder(null);
    } finally {
      setLoading(false);
    }
  }, [id, isServerId, session?.accountId, session?.role, session?.cafeSlug]);

  useEffect(() => { void load(); }, [load]);

  const cancel = async () => {
    if (!order || !isServerId) return;
    if (!window.confirm("سفارش لغو شود؟ این کار قابل بازگشت نیست.")) return;
    const activeScope = currentCoffeeCartScope();
    if (!activeScope) return;
    setBusy(true);
    setError("");
    try {
      setOrder(mapBackendOrder(await cancelBackendOrder(activeScope, order.id)));
    } catch (err) {
      setError(errorMessage(err, "لغو سفارش ناموفق بود."));
    } finally {
      setBusy(false);
    }
  };

  if (!session) return <CoffeeAccountPage next={"/coffeeMarket/orders/" + id} />;
  if (loading) return <CommerceShell><div className="cm-commerce-empty"><ShoppingBag size={42} /><h2>در حال دریافت سفارش…</h2></div></CommerceShell>;
  if (error) return <CommerceShell><div className="cm-commerce-empty"><h2>دریافت سفارش ممکن نشد.</h2><p>{error}</p><a className="cm-primary" href="/coffeeMarket/orders">بازگشت به سفارش‌ها</a></div></CommerceShell>;
  if (!order) return <CommerceShell><div className="cm-commerce-empty"><h2>سفارشی با این شناسه پیدا نشد.</h2><a className="cm-primary" href="/coffeeMarket/orders">مشاهده سفارش‌ها <ArrowLeft size={16} /></a></div></CommerceShell>;
  if (order.accountId && !order.server && order.accountId !== session.accountId) return <CommerceShell><div className="cm-commerce-empty"><h2>این سفارش متعلق به حساب شما نیست.</h2><a className="cm-primary" href="/coffeeMarket/orders">بازگشت به سفارش‌ها</a></div></CommerceShell>;
  return <CommerceShell>
    <div className="cm-order-success">
      <CheckCircle2 size={48} />
      <span className="cm-kicker">ORDER REGISTERED</span>
      <h1>سفارشت ثبت شد.</h1>
      <p>{order.server
        ? (order.accountRole === "cafe-owner"
          ? "سفارش در سفارش‌های تأمین کافه ثبت شد و وضعیت آن از همین صفحه پیگیری می‌شود."
          : order.paymentMethod === "online"
            ? "سفارش در سرور RINNA ثبت شد. روش پرداخت آنلاین ثبت شده ولی درگاه بانکی هنوز متصل نیست؛ هماهنگی پرداخت با رُستری انجام می‌شود."
            : "سفارش در سرور RINNA ثبت شد و وضعیت آن از همین صفحه پیگیری می‌شود. مبلغ سفارش هنگام تحویل پرداخت می‌شود.")
        : "این سفارش در مرورگر ذخیره شده است و در سرور ثبت نشده؛ برای ثبت واقعی، سبد خرید را دوباره از حساب کاربری ثبت کن."}</p>
      <div className="cm-order-number">شماره سفارش <b>{order.orderNumber || order.id}</b></div>
      <div className="cm-order-status"><span>وضعیت فعلی</span><b>{statusLabel(order.status)}</b></div>
      {order.server && order.paymentStatus && <div className="cm-order-status"><span>وضعیت پرداخت</span><b>{paymentStatusLabel(order.paymentStatus)}</b></div>}
      {order.paymentMethod && <div className="cm-order-status"><span>روش پرداخت</span><b>{paymentMethodLabel(order.paymentMethod)}</b></div>}
      <div className="cm-order-detail">
        <h2>جزئیات سفارش</h2>
        {order.items.map(item => <div key={item.productId}><span>{item.name} · {item.weightLabel} × {item.quantity.toLocaleString("fa-IR")}</span><b>{money(item.price * item.quantity)}</b></div>)}
        <div><span>جمع کالاها</span><b>{money(order.subtotal)}</b></div>
        {(order.shipping > 0 || order.shippingMethodType === "pickup") && <div><span>{order.shippingMethodType === "pickup" ? "تحویل حضوری" : "هزینه ارسال"}{order.shippingMethodName ? " (" + order.shippingMethodName + ")" : ""}</span><b>{order.shipping > 0 ? money(order.shipping) : "رایگان"}</b></div>}
        <div><span>جمع سفارش</span><b>{money(order.total)}</b></div>
        <p>تحویل‌گیرنده: {order.customer.fullName} · {order.customer.phone}</p>
        {order.shippingMethodType === "pickup"
          ? <p>تحویل حضوری{order.shippingMethodName ? " · " + order.shippingMethodName : ""}{[order.province, order.customer.city].filter(Boolean).length ? " · " + [order.province, order.customer.city].filter(Boolean).join("، ") : ""}</p>
          : <p>نشانی: {[order.province, order.customer.city, order.customer.address].filter(Boolean).join("، ")}{order.customer.postalCode ? " · کد پستی " + order.customer.postalCode : ""}</p>}
        {order.customer.note && <p>توضیحات: {order.customer.note}</p>}
      </div>
      {error && <p className="cm-form-error">{error}</p>}
      <div className="cm-order-actions">
        <a className="cm-primary" href="/coffeeMarket/orders">پیگیری سفارش‌ها <ArrowLeft size={16} /></a>
        {order.server && order.status === "registered" && <button className="cm-secondary" type="button" onClick={() => void cancel()} disabled={busy}>{busy ? "در حال لغو…" : "لغو سفارش"}</button>}
        <a className="cm-secondary" href="/coffeeMarket">بازگشت به بازار</a>
      </div>
    </div>
  </CommerceShell>;
}

export function CoffeeOrdersPage() {
  const [session] = useState<CoffeeAuthSession | null>(() => getCoffeeAuthSession());
  const [orders, setOrders] = useState<CoffeeOrder[]>([]);
  const [loading, setLoading] = useState(Boolean(session));
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (!session) return;
    const activeScope = currentCoffeeCartScope();
    if (!activeScope) return;
    setLoading(true);
    try {
      const rows = await fetchOrders(activeScope);
      setOrders(rows.map(mapBackendOrder));
      setError("");
    } catch (err) {
      setError(errorMessage(err, "دریافت سفارش‌ها از سرور ناموفق بود."));
    } finally {
      setLoading(false);
    }
  }, [session?.accountId, session?.role, session?.cafeSlug]);

  useEffect(() => { void load(); }, [load]);

  if (!session) return <CoffeeAccountPage next="/coffeeMarket/orders" />;
  const cafeConnected = session.role === "cafe-owner" && Boolean(session.cafeSlug);
  return <CommerceShell>
    <div className="cm-commerce-title"><span className="cm-kicker">ORDER HISTORY</span><h1>سفارش‌های من</h1><p>{cafeConnected ? "خریدهای ثبت‌شده برای " + (session.cafeName || "کافه") + " و سفارش‌های این حساب." : "سفارش‌های ثبت‌شده در حساب کاربری تو در سرور RINNA."}</p></div>
    {error && <p className="cm-form-error">{error}</p>}
    {loading
      ? <div className="cm-commerce-empty"><ShoppingBag size={42} /><h2>در حال دریافت سفارش‌ها…</h2></div>
      : orders.length
        ? <div className="cm-orders-list">{orders.map(order => <a href={"/coffeeMarket/orders/" + order.id} key={order.id}>
          <div><b>{order.orderNumber || order.id}</b><small>{new Date(order.createdAt).toLocaleDateString("fa-IR")}</small></div>
          <span>{order.items.reduce((sum, item) => sum + item.quantity, 0).toLocaleString("fa-IR")} عدد · {money(order.total)}{order.server && order.paymentStatus ? " · " + paymentStatusLabel(order.paymentStatus) : ""}</span>
          <strong>{statusLabel(order.status)}</strong>
          <ArrowLeft size={17} />
        </a>)}</div>
        : <div className="cm-commerce-empty"><ShoppingBag size={42} /><h2>هنوز سفارشی ثبت نکردی.</h2><p>وقتی سفارشی ثبت کنی، وضعیت و جزئیاتش را از همین بخش می‌توانی پیگیری کنی.</p><a className="cm-primary" href="/coffeeMarket">رفتن به بازار قهوه <ArrowLeft size={16} /></a></div>}
  </CommerceShell>;
}
