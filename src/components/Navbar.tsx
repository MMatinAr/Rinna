import { useEffect, useState } from "react";
import { ArrowLeft, Menu, X } from "lucide-react";
import { useAppDispatch, useAppSelector } from "../store/hooks";
import { setMobileMenuOpen } from "../store/uiSlice";

const links = [
  ["بازار تأمین", "marketplace"],
  ["مدیریت کسب‌وکار", "management"],
  ["شبکه تأمین", "suppliers"],
  ["نحوه همکاری", "how-it-works"],
  ["سؤالات متداول", "faq"],
] as const;

const sectionHref = (id: string) => window.location.pathname === "/" ? `#${id}` : `/#${id}`;

export default function Navbar() {
  const dispatch = useAppDispatch();
  const open = useAppSelector((s) => s.ui.mobileMenuOpen);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const closeMenu = () => dispatch(setMobileMenuOpen(false));

  return (
    <header className={`navbar ${scrolled ? "navbar-scrolled" : ""}`}>
      <div className="container nav-inner">
        <a className="brand" href="/" aria-label="صفحه اصلی RINNA" onClick={closeMenu}>
          <img className="brand-logo" src="/logo.svg" alt="RINNA" />
        </a>

        <nav className={`nav-links ${open ? "nav-open" : ""}`} aria-label="ناوبری اصلی">
          {links.map(([label, id]) => (
            <a key={id} href={sectionHref(id)} onClick={closeMenu}>{label}</a>
          ))}
          <a href="/roastery/login" onClick={closeMenu}>همکاری رستری‌ها</a>
          <a className="mobile-only nav-mobile-login" href="/login" onClick={closeMenu}>ورود به حساب کاربری</a>
          <a className="mobile-only nav-mobile-cta" href={sectionHref("contact")} onClick={closeMenu}>شروع همکاری <ArrowLeft size={15}/></a>
        </nav>

        <div className="nav-actions">
          <a className="login-link" href="/roastery/login">همکاری رستری‌ها</a>
          <a className="login-link" href="/login">ورود</a>
          <a className="btn btn-small nav-primary-cta" href={sectionHref("contact")}>شروع همکاری <ArrowLeft size={15}/></a>
        </div>

        <button className="icon-button menu-toggle" type="button" onClick={() => dispatch(setMobileMenuOpen(!open))} aria-label={open ? "بستن منو" : "باز کردن منو"} aria-expanded={open}>
          {open ? <X /> : <Menu />}
        </button>
      </div>
    </header>
  );
}
