import { useEffect, useRef, useState } from "react";
import { ArrowLeft, Building2, ChevronDown, ClipboardList, Heart, LogOut, Menu, ShoppingBag, Store, UserRound, X } from "lucide-react";
import { useAppDispatch, useAppSelector } from "../store/hooks";
import { setMobileMenuOpen } from "../store/uiSlice";
import { readAccountProfile, type AccountProfile } from "../services/accountSync";
import { fetchMyPartnershipRequests, panelHrefFor, PARTNERSHIP_REQUESTS_EVENT, type PartnershipRequest } from "../services/businessApplications";
import { getBackendAuthSession } from "../services/cafeApiClient";
import { clearCoffeeAuthSession } from "../services/coffeeMarketIdentity";
import { getCoffeeWishlist } from "../services/coffeeMarketCart";

const links = [
  ["بازار تأمین", "marketplace"],
  ["مدیریت کسب‌وکار", "management"],
  ["شبکه تأمین", "suppliers"],
  ["نحوه همکاری", "how-it-works"],
  ["سؤالات متداول", "faq"],
] as const;

const sectionHref = (id: string) => window.location.pathname === "/" ? `#${id}` : `/#${id}`;

export default function Navbar({ variant = "default" }: { variant?: "default" | "coffee" } = {}) {
  const dispatch = useAppDispatch();
  const open = useAppSelector((s) => s.ui.mobileMenuOpen);
  const [scrolled, setScrolled] = useState(false);
  const [profile, setProfile] = useState<AccountProfile | null>(() => readAccountProfile());
  // سینک وضعیت کسب‌وکار از سرور: پس از تأیید ادمین، دکمه «ثبت‌نام کسب‌وکار» به «ورود به پنل» تبدیل می‌شود
  const [application, setApplication] = useState<PartnershipRequest | null>(null);
  const loadApplication = () => {
    if (!getBackendAuthSession()) { setApplication(null); return; }
    void fetchMyPartnershipRequests().then(list => {
      const approved = list.find(row => row.status === "approved");
      setApplication(approved || list.find(row => row.status === "pending") || null);
    }).catch(() => { /* وضعیت نامشخص: دکمه پیش‌فرض نمایش داده می‌شود */ });
  };
  const logout = () => { clearCoffeeAuthSession(); setProfile(null); setApplication(null); window.location.href = "/"; };
  const [panelMenuOpen, setPanelMenuOpen] = useState(false);
  const userRef = useRef<HTMLDivElement>(null);
  const hoverCloseTimer = useRef<number | undefined>(undefined);
  const openPanelMenu = () => { window.clearTimeout(hoverCloseTimer.current); setPanelMenuOpen(true); };
  const schedulePanelMenuClose = () => { window.clearTimeout(hoverCloseTimer.current); hoverCloseTimer.current = window.setTimeout(() => setPanelMenuOpen(false), 220); };
  useEffect(() => {
    const onDocClick = (event: MouseEvent) => { if (userRef.current && !userRef.current.contains(event.target as Node)) setPanelMenuOpen(false); };
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") setPanelMenuOpen(false); };
    const onAuthChange = () => {
      setProfile(readAccountProfile());
      loadApplication();
    };
    document.addEventListener("click", onDocClick);
    document.addEventListener("keydown", onKey);
    window.addEventListener("rinna:coffee-auth-updated", onAuthChange);
    window.addEventListener("rinna:account-updated", onAuthChange);
    window.addEventListener(PARTNERSHIP_REQUESTS_EVENT, onAuthChange);
    window.addEventListener("storage", onAuthChange);
    onAuthChange();
    return () => { document.removeEventListener("click", onDocClick); document.removeEventListener("keydown", onKey); window.removeEventListener("rinna:coffee-auth-updated", onAuthChange); window.removeEventListener("rinna:account-updated", onAuthChange); window.removeEventListener(PARTNERSHIP_REQUESTS_EVENT, onAuthChange); window.removeEventListener("storage", onAuthChange); };
  }, []);
  // سینک منوی حساب: به‌جای فهرست پنل‌های کاری، مسیرهای واقعی این کاربر در کافی‌مارکت نمایش داده می‌شود
  const [wishlistCount, setWishlistCount] = useState(getCoffeeWishlist().length);
  useEffect(() => {
    const update = () => setWishlistCount(getCoffeeWishlist().length);
    window.addEventListener("rinna:coffee-wishlist-updated", update);
    window.addEventListener("storage", update);
    return () => { window.removeEventListener("rinna:coffee-wishlist-updated", update); window.removeEventListener("storage", update); };
  }, []);
  const accountLinks = [
    { icon: UserRound, title: "پنل حساب من", description: "نمای کلی حساب، آمار و وضعیت کسب‌وکار", href: "/coffeeMarket/profile" },
    { icon: ShoppingBag, title: "سبد خرید", description: "قهوه‌های آماده ثبت سفارش", href: "/coffeeMarket/cart" },
    { icon: ClipboardList, title: "سفارش‌های من", description: "پیگیری سفارش‌های همین حساب", href: "/coffeeMarket/orders" },
    { icon: Heart, title: "علاقه‌مندی‌ها", description: wishlistCount > 0 ? wishlistCount.toLocaleString("fa-IR") + " قهوه ذخیره‌شده" : "قهوه‌های ذخیره‌شده تو", href: "/coffeeMarket/wishlist" },
    { icon: Store, title: "بازار قهوه", description: "خرید مستقیم از رُستری‌های تخصصی", href: "/coffeeMarket" }
  ] as const;
  const approvedApplication = application?.status === "approved" ? application : null;
  const pendingApplication = !approvedApplication && application?.status === "pending" ? application : null;
  const userInitial = ((profile?.fullName || profile?.username || "R").trim().charAt(0));

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const closeMenu = () => dispatch(setMobileMenuOpen(false));

  return (
    <header className={`navbar${variant === "coffee" ? " navbar-coffee" : ""} ${scrolled ? "navbar-scrolled" : ""}`}>
      <div className="container nav-inner">
        <a className="brand" href="/" aria-label="صفحه اصلی RINNA" onClick={closeMenu}>
          <img className="brand-logo" src="/rinna-logo-primary.svg" alt="RINNA" />
        </a>

        <nav className={`nav-links ${open ? "nav-open" : ""}`} aria-label="ناوبری اصلی">
          {links.map(([label, id]) => (
            <a key={id} href={sectionHref(id)} onClick={closeMenu}>{label}</a>
          ))}
          <a className="mobile-only nav-mobile-login" href={profile ? "/coffeeMarket/orders" : "/login"} onClick={closeMenu}>{profile ? "حساب کاربری من" : "ورود به حساب کاربری"}</a>
        </nav>

        <div className="nav-actions">
          {profile ? (<>
            {approvedApplication && panelHrefFor(approvedApplication)
              ? <a className="nav-biz-btn is-panel" href={panelHrefFor(approvedApplication)}><Building2 size={15} /> ورود به پنل</a>
              : pendingApplication?.status === "pending"
                ? <a className="nav-biz-btn is-pending" href="/business-register"><Building2 size={15} /> درخواست در حال بررسی</a>
                : <a className="nav-biz-btn" href="/business-register"><Building2 size={15} /> ثبت‌نام کسب‌وکار</a>}
            <div className={"nav-user" + (panelMenuOpen ? " is-open" : "")} ref={userRef}>
              <button type="button" className="nav-user-chip" aria-expanded={panelMenuOpen} onClick={() => { window.clearTimeout(hoverCloseTimer.current); setPanelMenuOpen(v => !v); }}>
                {/* چیپ بازطراحی‌شده: بدون باکس، فقط پروفایل و اسم */}
                <span className="nav-user-avatar">{userInitial}</span>
                <span className="nav-user-name">{profile.fullName || profile.username}</span>
                <ChevronDown size={14} className="nav-user-caret" />
              </button>
              {panelMenuOpen && (
                <div className="nav-user-menu" role="menu">
                  {/* هدر ساده: فقط پروفایل و نام، بدون هیچ باکسی */}
                  <div className="nav-user-id">
                    <span className="nav-user-avatar is-large">{userInitial}</span>
                    <b>{profile.fullName || profile.username}</b>
                  </div>
                  <div className="nav-user-menu-label">حساب کاربری من</div>
                  {accountLinks.map((panel, index) => {
                    const Icon = panel.icon;
                    return <a key={panel.href} href={panel.href} className="nav-user-panel" role="menuitem" style={{ animationDelay: (0.1 + index * 0.06) + "s" }}>
                      <span className="nav-user-panel-icon"><Icon size={17} /></span>
                      <div><b>{panel.title}</b><small>{panel.description}</small></div>
                      <ArrowLeft size={15} />
                    </a>;
                  })}
                  <button type="button" className="nav-user-logout" role="menuitem" onClick={logout}><LogOut size={15} /> خروج از حساب</button>
                </div>
              )}
            </div>
          </>) : (
            <a className="login-link" href="/login"><UserRound size={16} /> ورود به حساب</a>
          )}
        </div>

        <button className="icon-button menu-toggle" type="button" onClick={() => dispatch(setMobileMenuOpen(!open))} aria-label={open ? "بستن منو" : "باز کردن منو"} aria-expanded={open}>
          {open ? <X /> : <Menu />}
        </button>
      </div>
    </header>
  );
}
