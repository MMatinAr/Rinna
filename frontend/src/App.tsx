import { useEffect } from "react";
import Navbar from "./components/Navbar";
import Hero from "./components/Hero";
import Marketplace from "./components/Marketplace";
import InstantCost from "./components/InstantCost";
import Management from "./components/Management";
import HowItWorks from "./components/HowItWorks";
import Suppliers from "./components/Suppliers";
import FAQ from "./components/FAQ";
import ContactCTA from "./components/ContactCTA";
import Footer from "./components/Footer";
import ManufacturerDashboard from "./components/ManufacturerDashboard";
import DistributorDashboard from "./components/DistributorDashboard";
import AdminDashboard from "./components/AdminDashboard";
import AdminAuthPage from "./components/AdminAuthPage";
import BusinessDashboard from "./components/BusinessDashboard";
import CafeWorkspace from "./components/CafeWorkspace";
import CafePortal from "./components/CafePortal";
import PublicCafeMenu from "./components/PublicCafeMenu";
import InvitationLanding from "./components/InvitationLanding";
import ProductDetail from "./components/ProductDetail";
import WholesaleMarketplace from "./components/WholesaleMarketplace";
import SellerStore from "./components/SellerStore";
import CoffeeMarket from "./components/CoffeeMarket";
import RoasteryDashboard from "./components/RoasteryDashboard";

import OtpVerificationPage from "./components/OtpVerificationPage";
import BusinessRegisterPage from "./components/BusinessRegisterPage";
import { AccountPage, ContactPage, InfoPage, NotFoundPage } from "./components/SitePages";

function RoasteryLoginRedirect() {
  useEffect(() => { window.location.replace("/login?next=%2Froastery"); }, []);
  return null;
}

export default function App() {
  const path = window.location.pathname.replace(/\/+$/, "") || "/";

  // ترنزیشن پرده‌ای: در لود، پرده با رونمایی نرم کنار می‌رود
  useEffect(() => {
    const root = document.documentElement;
    // بازگشت با دکمه Back مرورگر (کش bfcache): اگر پرده روی صفحه مانده، فوراً آزاد می‌شود
    const onShow = (event: PageTransitionEvent) => {
      root.classList.remove("rinna-curtain-snap", "rinna-curtain-sweep");
      if (event.persisted && root.classList.contains("rinna-curtain-reveal")) {
        root.classList.add("rinna-curtain-idle");
      }
    };
    window.addEventListener("pageshow", onShow);
    if (!root.classList.contains("rinna-curtain-hold")) return () => window.removeEventListener("pageshow", onShow);
    requestAnimationFrame(() => requestAnimationFrame(() => {
      root.classList.remove("rinna-curtain-hold");
      root.classList.add("rinna-curtain-reveal");
    }));
    const t = window.setTimeout(() => root.classList.add("rinna-curtain-idle"), 1500);
    return () => { window.clearTimeout(t); window.removeEventListener("pageshow", onShow); };
  }, []);

  // پرده فقط برای ورود به بازار قهوه (و بازگشت به لندینگ) — بقیه جابه‌جایی‌ها بدون پرده
  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const anchor = (event.target as HTMLElement | null)?.closest?.("a");
      if (!anchor || anchor.target || anchor.hasAttribute("download")) return;
      const href = anchor.getAttribute("href") || "";
      if (!href || href.startsWith("#")) return;
      if (/^[a-z][a-z0-9+.-]*:/i.test(href) && !href.startsWith(window.location.origin)) return;
      const target = href.split("#")[0];
      const here = window.location.pathname.replace(/\/+$/, "") || "/";
      if (!target || target === here) return;
      const curtainTarget = target === "/" || target.startsWith("/coffeeMarket");
      if (!curtainTarget) return;
      event.preventDefault();
      const root = document.documentElement;
      if (root.classList.contains("rinna-curtain-snap") || root.classList.contains("rinna-curtain-sweep")) return;
      root.classList.remove("rinna-curtain-reveal", "rinna-curtain-idle");
      root.classList.add("rinna-curtain-snap");
      window.requestAnimationFrame(() => window.requestAnimationFrame(() => {
        root.classList.remove("rinna-curtain-snap");
        root.classList.add("rinna-curtain-sweep");
      }));
      window.setTimeout(() => { window.location.href = href; }, 640);
    };
    document.addEventListener("click", onClick);
    return () => document.removeEventListener("click", onClick);
  }, []);

  if (path === "/coffeeMarket" || path.startsWith("/coffeeMarket/")) return <CoffeeMarket />;
  if (path === "/verify-otp") return <OtpVerificationPage />;
  if (path === "/roastery/login") return <RoasteryLoginRedirect />;
  if (path === "/roastery" || path.startsWith("/roastery/")) return <RoasteryDashboard />;
  if (path === "/admin/auth") return <AdminAuthPage />;
  if (path === "/admin" || path.startsWith("/admin/")) return <AdminDashboard />;
  if (path.startsWith("/menu-preview/")) return <PublicCafeMenu previewMode />;
  if (path.startsWith("/menu/")) return <PublicCafeMenu />;
  if (path === "/cafe" || path.startsWith("/cafe/")) return <CafeWorkspace />;
  if (path.startsWith("/invite/")) return <InvitationLanding />;
  if (path.startsWith("/business/")) return <BusinessDashboard />;
  if (path === "/manufacturer" || path.startsWith("/manufacturer/")) return <ManufacturerDashboard />;
  if (path === "/distributor" || path.startsWith("/distributor/")) return <DistributorDashboard />;
  if (path.startsWith("/products/")) return <ProductDetail />;
  if (path.startsWith("/sellers/")) return <SellerStore />;
  const pathSegments = path.split("/").filter(Boolean);
  const reservedCafeRouteRoots = ["admin","cafe","menu","menu-preview","invite","business","business-register","manufacturer","distributor","products","sellers","marketplace","coffeeMarket","roastery","verify-otp","cart","checkout","orders","login","register","contact","about","privacy","terms","support"];
  if (pathSegments.length === 2 && !reservedCafeRouteRoots.includes(pathSegments[0])) return <CafePortal />;
  if (["/marketplace", "/cart", "/checkout", "/orders"].includes(path) || path.startsWith("/orders/")) return <WholesaleMarketplace />;
  if (path === "/business-register") return <BusinessRegisterPage />;
  if (path === "/login") return <AccountPage mode="login" />;
  if (path === "/register") return <AccountPage mode="register" />;
  if (path === "/contact") return <ContactPage />;
  if (path === "/about") return <InfoPage page="about" />;
  if (path === "/privacy") return <InfoPage page="privacy" />;
  if (path === "/terms") return <InfoPage page="terms" />;
  if (path === "/support") return <InfoPage page="support" />;
  if (path !== "/") return <NotFoundPage />;

  return <>
    <Navbar />
    <main>
      <Hero />
      <Marketplace />
      <InstantCost />
      <Management />
      <HowItWorks />
      <Suppliers />
      <FAQ />
      <ContactCTA />
    </main>
    <Footer />
  </>;
}
