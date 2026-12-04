import { ArrowLeft, ArrowRight, ShoppingCart, RotateCcw, Search, Coffee, Milk, Beef, Croissant, Package, UtensilsCrossed, Wheat, Building2, MapPin, Store } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { useAppDispatch, useAppSelector } from "../store/hooks";
import { setActiveCategory, setSearch } from "../store/uiSlice";
import { useGetProductsQuery } from "../services/cafeApi";
import { demoProducts } from "../data/demo";
import LocationExperience from "./LocationExperience";
import { readDemoNetwork, type DemoNetwork } from "../data/demoNetwork";

type SortMode = "recommended" | "price-asc" | "price-desc" | "name";

const sortOptions: { value: SortMode; label: string }[] = [
  { value: "recommended", label: "پیشنهادی" },
  { value: "price-asc", label: "ارزان‌ترین" },
  { value: "price-desc", label: "گران‌ترین" },
  { value: "name", label: "نام محصول" },
];

const formatGroupedPrice = (value: string) => {
  const digits = value.replace(/[^0-9۰-۹٠-٩]/g, "");
  return digits.replace(/\B(?=(?:[0-9۰-۹٠-٩]{3})+(?![0-9۰-۹٠-٩]))/g, ",");
};

const handlePriceInputChange = (
  event: React.ChangeEvent<HTMLInputElement>,
  setValue: (value: string) => void,
) => {
  const input = event.currentTarget;
  const raw = input.value;
  const caret = input.selectionStart ?? raw.length;
  const digitsBeforeCaret = raw.slice(0, caret).replace(/[^0-9۰-۹٠-٩]/g, "").length;
  const formatted = formatGroupedPrice(raw);
  setValue(formatted);

  requestAnimationFrame(() => {
    const nextCaret = digitsBeforeCaret === 0
      ? 0
      : [...formatted].reduce((position, char, index) => (
          /[0-9۰-۹٠-٩]/.test(char) && [...formatted.slice(0, index + 1)].filter(item => /[0-9۰-۹٠-٩]/.test(item)).length === digitsBeforeCaret
            ? index + 1
            : position
        ), formatted.length);
    input.setSelectionRange(nextCaret, nextCaret);
  });
};

export default function Marketplace({ fullPage = false }: { fullPage?: boolean } = {}) {
  const dispatch = useAppDispatch();
  const { activeCategory, search } = useAppSelector((s) => s.ui);
  const [catalog, setCatalog] = useState<DemoNetwork>(readDemoNetwork);
  const [sortMode, setSortMode] = useState<SortMode>("recommended");
  const featuredSellers = useMemo(() => catalog.sellers.filter(seller => seller.active).slice(0, 4), [catalog.sellers]);
  const categoryIcons = [Coffee, Milk, Beef, Croissant, Package, UtensilsCrossed, Wheat];
  const categoryIconFor = (category: string) => {
    const normalized = category.toLocaleLowerCase("fa");
    if (normalized.includes("قهوه")) return Coffee;
    if (normalized.includes("لبنی")) return Milk;
    if (normalized.includes("پروتئ")) return Beef;
    if (normalized.includes("نان") || normalized.includes("شیرین")) return Croissant;
    if (normalized.includes("بسته")) return Package;
    if (normalized.includes("تجهیز")) return UtensilsCrossed;
    return categoryIcons[Math.abs(category.split("").reduce((sum, char) => sum + char.charCodeAt(0), 0)) % categoryIcons.length];
  };

  useEffect(() => {
    const sync = (event?: Event) => setCatalog((event as CustomEvent<DemoNetwork> | undefined)?.detail || readDemoNetwork());
    window.addEventListener("rinna-demo-network-updated", sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener("rinna-demo-network-updated", sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  const { data } = useGetProductsQuery(undefined, { skip: !fullPage });
  const allProducts = useMemo(() => {
    const activeCatalog = catalog.products.filter(product => product.active).map(product => {
      const mainImage = product.images?.find(image => image.id === product.primaryImageId) || product.images?.[0];
      return {
        id: product.id,
        slug: product.slug || product.id,
        name: product.name,
        supplier_name: catalog.sellers.find(seller => seller.id === product.sellerId)?.name || "تأمین‌کننده",
        category: product.category,
        image_url: mainImage?.dataUrl || "",
        price: product.basePrice,
        unit: product.pack,
      };
    });
    return data?.length ? data : (activeCatalog.length ? activeCatalog : demoProducts);
  }, [catalog, data]);
  const PRICE_MIN = 10_000;
  const PRICE_MAX = 100_000_000;
  const PRICE_STEP = 10_000;
  const [minPrice, setMinPrice] = useState(PRICE_MIN);
  const [maxPrice, setMaxPrice] = useState(PRICE_MAX);
  const [minPriceInput, setMinPriceInput] = useState(formatGroupedPrice(String(PRICE_MIN)));
  const [maxPriceInput, setMaxPriceInput] = useState(formatGroupedPrice(String(PRICE_MAX)));
  const selectedMinPrice = minPrice;
  const selectedMaxPrice = maxPrice;

  // Keep a strict gap between the two ends so the range handles never collapse.
  const parsePriceInput = (value: string, fallback: number) => {
    const normalized = value
      .replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
      .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)))
      .replace(/[\s٬,،]/g, "");
    const parsed = Number(normalized);
    return Number.isFinite(parsed) && normalized !== "" ? parsed : fallback;
  };

  const commitMinPrice = () => {
    const parsed = parsePriceInput(minPriceInput, selectedMinPrice);
    const next = Math.min(selectedMaxPrice - PRICE_STEP, Math.max(PRICE_MIN, parsed));
    setMinPrice(next);
    setMinPriceInput(formatGroupedPrice(String(next)));
  };

  const commitMaxPrice = () => {
    const parsed = parsePriceInput(maxPriceInput, selectedMaxPrice);
    const next = Math.max(selectedMinPrice + PRICE_STEP, Math.min(PRICE_MAX, parsed));
    setMaxPrice(next);
    setMaxPriceInput(formatGroupedPrice(String(next)));
  };

  const changeMinPrice = (value: number) => {
    const next = Math.min(selectedMaxPrice - PRICE_STEP, Math.max(PRICE_MIN, value));
    setMinPrice(next);
    setMinPriceInput(formatGroupedPrice(String(next)));
  };

  const changeMaxPrice = (value: number) => {
    const next = Math.max(selectedMinPrice + PRICE_STEP, Math.min(PRICE_MAX, value));
    setMaxPrice(next);
    setMaxPriceInput(formatGroupedPrice(String(next)));
  };

  const categories = useMemo(
    () => ["همه", ...Array.from(new Set(allProducts.map(product => product.category).filter(Boolean))).sort((a, b) => a.localeCompare(b, "fa"))],
    [allProducts],
  );

  useEffect(() => {
    if (!categories.includes(activeCategory)) dispatch(setActiveCategory("همه"));
  }, [categories, activeCategory, dispatch]);

  const products = useMemo(() => {
    const normalizedSearch = search.trim().toLocaleLowerCase("fa");
    const filtered = allProducts.filter(product => {
      const matchesCategory = activeCategory === "همه" || product.category === activeCategory;
      const matchesSearch = !normalizedSearch || product.name.toLocaleLowerCase("fa").includes(normalizedSearch) || product.category.toLocaleLowerCase("fa").includes(normalizedSearch) || product.supplier_name.toLocaleLowerCase("fa").includes(normalizedSearch);
      const price = Number(product.price);
      const matchesPrice = price >= selectedMinPrice && price <= selectedMaxPrice;
      return matchesCategory && matchesSearch && matchesPrice;
    });
    if (sortMode === "price-asc") return [...filtered].sort((a, b) => a.price - b.price);
    if (sortMode === "price-desc") return [...filtered].sort((a, b) => b.price - a.price);
    if (sortMode === "name") return [...filtered].sort((a, b) => a.name.localeCompare(b.name, "fa"));
    return filtered;
  }, [allProducts, activeCategory, search, selectedMinPrice, selectedMaxPrice, sortMode]);

  const hasFilters = activeCategory !== "همه" || search.trim() !== "" || selectedMinPrice > PRICE_MIN || selectedMaxPrice < PRICE_MAX || sortMode !== "recommended";
  const resetFilters = () => {
    dispatch(setActiveCategory("همه"));
    dispatch(setSearch(""));
    setMinPrice(PRICE_MIN);
    setMaxPrice(PRICE_MAX);
    setMinPriceInput(formatGroupedPrice(String(PRICE_MIN)));
    setMaxPriceInput(formatGroupedPrice(String(PRICE_MAX)));
    setSortMode("recommended");
  };

  const [pageIndex, setPageIndex] = useState(0);
  const [pageSize, setPageSize] = useState(3);
  const touchStartX = useRef<number | null>(null);
  const pageCount = Math.max(1, Math.ceil(products.length / pageSize));
  const visibleProducts = fullPage ? products : products.slice(pageIndex * pageSize, pageIndex * pageSize + pageSize);

  useEffect(() => {
    const updatePageSize = () => setPageSize(window.matchMedia("(max-width: 720px)").matches ? 2 : 3);
    updatePageSize();
    window.addEventListener("resize", updatePageSize);
    return () => window.removeEventListener("resize", updatePageSize);
  }, []);

  useEffect(() => { setPageIndex(0); }, [activeCategory, search, selectedMinPrice, selectedMaxPrice, sortMode]);
  useEffect(() => { if (pageIndex >= pageCount) setPageIndex(0); }, [pageCount, pageIndex]);

  const goToPage = (nextPage: number) => setPageIndex((nextPage + pageCount) % pageCount);
  const handleTouchStart = (event: React.TouchEvent<HTMLDivElement>) => { touchStartX.current = event.touches[0]?.clientX ?? null; };
  const handleTouchEnd = (event: React.TouchEvent<HTMLDivElement>) => {
    if (touchStartX.current === null) return;
    const delta = (event.changedTouches[0]?.clientX ?? touchStartX.current) - touchStartX.current;
    if (Math.abs(delta) > 45) goToPage(pageIndex + (delta > 0 ? 1 : -1));
    touchStartX.current = null;
  };

  return (
    <section className="section marketplace" id="marketplace">
      <div className="container">
        <div className="section-heading split-heading">
          <div>
            <span className="eyebrow">بازار تأمین RINNA</span>
            <h2>نیاز کسب‌وکارت را<br />هوشمندانه تأمین کن.</h2>
          </div>
          <div className="heading-side">
            <div className="market-location-row"><span className="market-location-label">بازار نزدیک به شما</span><LocationExperience /></div>
            <p>محصولات و تأمین‌کنندگان را بررسی کن، قیمت‌ها را مقایسه کن و متناسب با نیاز مجموعه‌ات سفارش بده.</p>
            <a className="text-link" href={fullPage ? "/" : "/marketplace"}>{fullPage ? "بازگشت به صفحه اصلی" : "مشاهده همه محصولات"} <ArrowLeft size={16} /></a>
          </div>
        </div>

        {!fullPage && <div className="market-discovery">
          <div className="market-home-search" role="search">
            <Search size={20} aria-hidden="true" />
            <input type="search" value={search} onChange={event => dispatch(setSearch(event.target.value))} placeholder="نام محصول، برند یا تأمین‌کننده را جست‌وجو کن..." aria-label="جست‌وجو در بازار تأمین" />
            {search && <button type="button" onClick={() => dispatch(setSearch(""))} aria-label="پاک کردن جست‌وجو">×</button>}
            <a href="/marketplace">جست‌وجوی بازار <ArrowLeft size={16} /></a>
          </div>
          <div className="market-category-heading"><div><span>شروع سریع</span><strong>دسته‌بندی‌های بازار</strong></div><a href="/marketplace">همه دسته‌ها <ArrowLeft size={15} /></a></div>
          <div className="market-category-tiles">
            {["همه", ...categories.filter(category => category !== "همه").slice(0, 7)].map(category => {
              const CategoryIcon = category === "همه" ? ShoppingCart : categoryIconFor(category);
              const count = category === "همه" ? allProducts.length : allProducts.filter(product => product.category === category).length;
              return <button type="button" key={category} className={activeCategory === category ? "market-category-tile active" : "market-category-tile"} onClick={() => dispatch(setActiveCategory(category))} aria-pressed={activeCategory === category}><span className="market-category-icon"><CategoryIcon size={22} /></span><strong>{category}</strong><small>{count.toLocaleString("fa-IR")} محصول</small></button>;
            })}
          </div>
        </div>}

        {fullPage && <div className="market-filter-panel" aria-label="فیلتر محصولات">
          <div className="market-filter-top">
            <label className="market-search-control">
              <Search size={17} aria-hidden="true" />
              <input type="search" value={search} onChange={event => dispatch(setSearch(event.target.value))} placeholder="دنبال چه محصولی می‌گردی؟" aria-label="جست‌وجوی محصولات" />
              {search && <button type="button" className="market-search-clear" onClick={() => dispatch(setSearch(""))} aria-label="پاک کردن جست‌وجو">×</button>}
            </label>
            <div className="market-filter-group category-list" aria-label="دسته‌بندی محصولات">
              {categories.map(category => (
                <button key={category} className={activeCategory === category ? "chip active" : "chip"} onClick={() => dispatch(setActiveCategory(category))} aria-pressed={activeCategory === category}>{category}</button>
              ))}
            </div>
          </div>
          <div className="market-filter-bottom">
            <div className="market-price-filter" aria-label="محدوده قیمت">
              <div className="market-price-heading"><span>محدوده قیمت</span><strong>تومان</strong></div>
              <div className="market-price-inputs">
                <label><span>از</span><input type="text" inputMode="numeric" dir="ltr" minLength={1} value={minPriceInput} onChange={event => handlePriceInputChange(event, setMinPriceInput)} onBlur={commitMinPrice} onKeyDown={event => { if (event.key === "Enter") { event.preventDefault(); commitMinPrice(); event.currentTarget.blur(); } }} aria-label="حداقل قیمت به تومان" /></label>
                <label><span>تا</span><input type="text" inputMode="numeric" dir="ltr" minLength={1} value={maxPriceInput} onChange={event => handlePriceInputChange(event, setMaxPriceInput)} onBlur={commitMaxPrice} onKeyDown={event => { if (event.key === "Enter") { event.preventDefault(); commitMaxPrice(); event.currentTarget.blur(); } }} aria-label="حداکثر قیمت به تومان" /></label>
              </div>
              <div className="market-range-wrap" style={{"--range-start": ((selectedMinPrice-PRICE_MIN)/(PRICE_MAX-PRICE_MIN))*100+"%", "--range-end": ((selectedMaxPrice-PRICE_MIN)/(PRICE_MAX-PRICE_MIN))*100+"%"} as React.CSSProperties}>
                <input aria-label="حداقل قیمت" type="range" min={PRICE_MIN} max={PRICE_MAX} step={1} value={selectedMinPrice} onChange={event => changeMinPrice(Number(event.target.value))} />
                <input aria-label="حداکثر قیمت" type="range" min={PRICE_MIN} max={PRICE_MAX} step={1} value={selectedMaxPrice} onChange={event => changeMaxPrice(Number(event.target.value))} />
              </div>
              <div className="market-price-limits"><span>۱۰ هزار</span><span>۱۰۰ میلیون</span></div>
            </div>
            <div className="market-sort-block">
              <span className="sort-caption">مرتب‌سازی</span>
              <div className="market-filter-group sort-list" aria-label="مرتب‌سازی محصولات">
                {sortOptions.map(option => (
                  <button key={option.value} type="button" className={sortMode === option.value ? "sort-chip active" : "sort-chip"} onClick={() => setSortMode(option.value)} aria-pressed={sortMode === option.value}>{option.label}</button>
                ))}
              </div>
            </div>
            <button className="filter-reset" type="button" onClick={resetFilters} disabled={!hasFilters} aria-label="حذف فیلترها"><RotateCcw size={15} /> پاک‌کردن فیلترها</button>
          </div>
        </div>}

        <div className="market-products-heading">
          <div><span>منتخب بازار</span><h3>{fullPage ? "محصولات قابل تأمین" : "برای تأمین بعدی کسب‌وکارت"}</h3><p>قیمت و مشخصات بسته‌بندی را ببین و برای بررسی جزئیات وارد صفحه محصول شو.</p></div>
          <div className="market-products-meta"><strong>{products.length.toLocaleString("fa-IR")}</strong><span>محصول</span></div>
        </div>
        <div className="product-carousel" onTouchStart={handleTouchStart} onTouchEnd={handleTouchEnd} aria-roledescription="اسلایدر محصولات">
          {products.length > 0 ? (
            <div className="product-grid" aria-live="polite">
              {visibleProducts.map(product => (
                <a className="product-card market-product-card" key={product.id} href={"/products/"+("slug" in product && product.slug ? product.slug : product.id)} aria-label={"مشاهده جزئیات و شرایط تأمین "+product.name}>
                  <div className="product-image market-product-image">{product.image_url ? <img src={product.image_url} alt={product.name} loading="lazy" /> : <div className="product-image-placeholder" aria-hidden="true"><Package size={28} /></div>}<span className="product-category">{product.category}</span><span className="market-wholesale-flag">بازار عمده</span></div>
                  <div className="product-info market-product-info">
                    <div className="market-product-title"><h3>{product.name}</h3><small><Store size={12} /> {product.supplier_name}</small></div>
                    <span className="availability"><i /> آماده سفارش</span>
                  </div>
                  <div className="market-product-purchase">
                    <div className="market-product-price"><small>قیمت پایه</small><strong>{product.price.toLocaleString("fa-IR")}</strong><span>تومان / {product.unit}</span></div>
                    <span className="market-product-details">مشاهده مشخصات و شرایط خرید <ArrowLeft size={15} /></span>
                  </div>
                </a>
              ))}
            </div>
          ) : (
            <div className="product-empty"><strong>محصولی با این مشخصات پیدا نشد.</strong><span>عبارت جست‌وجو یا محدوده قیمت را تغییر بده، یا همه فیلترها را پاک کن.</span><button type="button" className="text-link" onClick={resetFilters}>نمایش همه محصولات <ArrowLeft size={15} /></button></div>
          )}
          {!fullPage && pageCount > 1 && (
            <div className="carousel-controls" dir="ltr">
              <button className="carousel-arrow" type="button" onClick={() => goToPage(pageIndex - 1)} aria-label="اسلاید قبلی"><ArrowLeft size={17} /></button>
              <div className="carousel-dots" aria-label="انتخاب صفحه محصولات">{Array.from({ length: pageCount }, (_, index) => <button key={index} type="button" className={index === pageIndex ? "carousel-dot active" : "carousel-dot"} onClick={() => goToPage(index)} aria-label={`رفتن به اسلاید ${index + 1}`} aria-current={index === pageIndex ? "true" : undefined} />)}</div>
              <span className="carousel-count">{pageIndex + 1} / {pageCount}</span>
              <button className="carousel-arrow" type="button" onClick={() => goToPage(pageIndex + 1)} aria-label="اسلاید بعدی"><ArrowRight size={17} /></button>
            </div>
          )}
        </div>
        {featuredSellers.length > 0 && <section className="market-sellers" aria-label="تأمین‌کنندگان بازار">
          <div className="market-sellers-heading"><div><span>شبکه تأمین RINNA</span><h3>تأمین‌کنندگان فعال</h3><p>محصولات را از کسب‌وکارهایی پیدا کن که در شبکه ریننا فعالیت می‌کنند.</p></div><a href="/marketplace">مشاهده بازار <ArrowLeft size={15} /></a></div>
          <div className="market-seller-list">{featuredSellers.map(seller => <article className="market-seller-card" key={seller.id}><span className="market-seller-avatar"><Building2 size={21} /></span><div className="market-seller-copy"><strong>{seller.name}</strong><small><MapPin size={12} /> {seller.city} <span>·</span> {seller.type === "corporate" ? "تولیدکننده و توزیع‌کننده" : "تأمین‌کننده محلی"}</small><p>{seller.description || "تأمین‌کننده عضو شبکه RINNA"}</p></div><span className="market-seller-arrow"><ArrowLeft size={16} /></span></article>)}</div>
        </section>}
        <div className="market-results-note"><span>{products.length.toLocaleString("fa-IR")} محصول در بازار</span>{hasFilters && <span>نتایج بر اساس گزینه‌های انتخاب‌شده</span>}<span>جزئیات موجودی، قیمت نهایی و شرایط ارسال در صفحه هر محصول قابل بررسی است.</span></div>
      </div>
    </section>
  );
}
