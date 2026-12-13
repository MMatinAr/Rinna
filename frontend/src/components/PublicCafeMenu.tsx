import { useEffect, useMemo, useState } from "react";
import { AlertCircle, ArrowRight, Coffee, LoaderCircle, Search, Store } from "lucide-react";
import type { CafeMenuItem } from "../data/cafeCatalog";
import "./PublicCafeMenu.css";

type MenuSettings = { theme: "minimal" | "classic" | "modern"; showPrices: boolean; showUnavailable: boolean; published: boolean };
type PublicMenuPayload = {
  cafe: { name: string; brandColor?: string };
  settings?: Partial<MenuSettings>;
  categories?: { id: string; name: string; sortOrder?: number }[];
  items: { id: string; name: string; categoryId?: string; category?: string; description?: string; price: number; available?: boolean; companions?: { id: string; name: string; price: number }[] }[];
};
const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(/\/$/, "");
const money = (value: number) => new Intl.NumberFormat("fa-IR").format(Math.round(value)) + " تومان";

function localMenu(slug: string): PublicMenuPayload | null {
  try {
    const prefix = `rinna-cafe:${slug}:`;
    const settings = JSON.parse(localStorage.getItem(prefix + "digital-menu-settings") || "null") as MenuSettings | null;
    if (!settings?.published) return null;
    const items = JSON.parse(localStorage.getItem(prefix + "rinna-cafe-menu-v2") || "[]") as CafeMenuItem[];
    const name = localStorage.getItem(prefix + "rinna-cafe-name") || slug;
    const brandColor = localStorage.getItem(prefix + "rinna-cafe-brand") || "#547a68";
    return {
      cafe: { name, brandColor },
      settings,
      items: items.map(item => ({
        id: item.id, name: item.name, category: item.category, description: item.description,
        price: Number(item.price || 0) + (item.addons || []).reduce((sum, addon) => sum + Number(addon.price || 0), 0),
        available: item.active,
        companions: (item.addons || []).map(addon => ({ id: addon.id, name: addon.name, price: addon.price }))
      }))
    };
  } catch { return null; }
}

export default function PublicCafeMenu() {
  const slug = decodeURIComponent(window.location.pathname.split("/").filter(Boolean)[1] || "");
  const [payload, setPayload] = useState<PublicMenuPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [query, setQuery] = useState("");
  const [activeCategory, setActiveCategory] = useState("all");

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      try {
        const response = await fetch(`${API_BASE}/public/cafes/${encodeURIComponent(slug)}/menu/`, { headers: { Accept: "application/json" } });
        if (!response.ok) throw new Error("PUBLIC_MENU_UNAVAILABLE");
        const data = await response.json() as PublicMenuPayload;
        if (!data?.cafe?.name || !Array.isArray(data.items)) throw new Error("INVALID_PUBLIC_MENU");
        if (!cancelled) { setPayload(data); setFailed(false); }
      } catch {
        const local = localMenu(slug);
        if (!cancelled) { setPayload(local); setFailed(!local); }
      } finally { if (!cancelled) setLoading(false); }
    };
    if (slug) void load(); else { setFailed(true); setLoading(false); }
    return () => { cancelled = true; };
  }, [slug]);

  const categories = useMemo(() => {
    if (!payload) return [];
    const fromApi = payload.categories || [];
    const fromItems = [...new Set(payload.items.map(item => item.category).filter((value): value is string => Boolean(value)))].map((name, index) => ({ id: name, name, sortOrder: index }));
    return (fromApi.length ? fromApi : fromItems).slice().sort((a,b) => (a.sortOrder ?? 0) - (b.sortOrder ?? 0));
  }, [payload]);
  const visibleItems = useMemo(() => {
    if (!payload) return [];
    return payload.items.filter(item => (payload.settings?.showUnavailable || item.available !== false) &&
      (activeCategory === "all" || (item.categoryId || item.category) === activeCategory) &&
      (item.name + " " + (item.description || "")).toLocaleLowerCase("fa-IR").includes(query.trim().toLocaleLowerCase("fa-IR")));
  }, [payload, activeCategory, query]);
  const accent = payload?.cafe.brandColor || "#547a68";
  const theme = payload?.settings?.theme || "minimal";

  if (loading) return <main className="public-menu-shell" dir="rtl"><div className="public-menu-loading"><LoaderCircle className="public-menu-spin" size={28}/><span>در حال دریافت منوی کافه…</span></div></main>;
  if (failed || !payload) return <main className="public-menu-shell" dir="rtl"><div className="public-menu-unavailable"><span><Store size={25}/></span><h1>منو در دسترس نیست</h1><p>این کافه هنوز منوی دیجیتال خود را منتشر نکرده یا سرویس منوی عمومی در دسترس نیست.</p><a href="/">بازگشت به RINNA</a></div></main>;

  return <main className="public-menu-shell" dir="rtl" style={{ "--public-accent": accent } as React.CSSProperties}>
    <div className={`public-menu-page theme-${theme}`}>
      <header className="public-menu-header">
        <span className="public-menu-logo">{payload.cafe.name.slice(0,1)}</span>
        <div><span className="public-menu-eyebrow">DIGITAL MENU</span><h1>{payload.cafe.name}</h1><p>منوی دیجیتال</p></div>
        <span className="public-menu-live"><i/> منوی آنلاین</span>
      </header>
      <div className="public-menu-search"><Search size={17}/><input value={query} onChange={event => setQuery(event.target.value)} placeholder="جست‌وجو در منو…" aria-label="جست‌وجو در منو"/></div>
      <nav className="public-menu-categories" aria-label="دسته‌بندی منو">
        <button className={activeCategory === "all" ? "active" : ""} onClick={() => setActiveCategory("all")}>همه</button>
        {categories.map(category => <button key={category.id} className={activeCategory === category.id ? "active" : ""} onClick={() => setActiveCategory(category.id)}>{category.name}</button>)}
      </nav>
      <section className="public-menu-items">
        {visibleItems.map(item => {
          const price = item.price + (item.companions || []).reduce((sum, companion) => sum + Number(companion.price || 0), 0);
          return <article className="public-menu-item" key={item.id}>
            <div className="public-menu-item-mark"><Coffee size={18}/></div>
            <div className="public-menu-item-copy"><h2>{item.name}</h2>{item.description && <p>{item.description}</p>}{item.companions?.length ? <small>همراه با {item.companions.map(companion => companion.name).join("، ")}</small> : null}</div>
            {payload.settings?.showPrices !== false && <strong>{money(price)}</strong>}
            {item.available === false && <span className="public-menu-soldout">ناموجود</span>}
          </article>;
        })}
        {!visibleItems.length && <div className="public-menu-empty"><AlertCircle size={22}/><b>موردی پیدا نشد</b><span>عبارت جست‌وجو یا دسته‌بندی را تغییر دهید.</span></div>}
      </section>
      <footer className="public-menu-footer"><span>ارائه‌شده با</span><b>RINNA</b></footer>
    </div>
    {failed === false && !window.location.search.includes("preview") && <span className="public-menu-powered">RINNA · منوی دیجیتال</span>}
  </main>;
}
