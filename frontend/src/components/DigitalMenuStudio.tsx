import { useEffect, useState, type CSSProperties } from "react";
import { cafeApiFetch, cafeApiGetAll } from "../services/cafeApiClient";
import { Check, CheckCircle2, ChevronDown, ChevronLeft, ClipboardList, Download, Eye, Palette, Settings, Sparkles, Utensils } from "lucide-react";

type SettingsState = {
  theme: "minimal" | "classic" | "modern" | "editorial";
  appearance: "light" | "dark" | "system";
  showImages: boolean;
  showPrices: boolean;
  showUnavailable: boolean;
  published: boolean;
  qrColor: "brand" | "black" | "custom";
  customQrColor: string;
  qrBackground: "transparent" | "black" | "white" | "brand" | "custom";
  customQrBackground: string;
  complementaryColor: string;
  qrMode: "single" | "per_table";
  orderingEnabled: boolean;
  requireTableNumber: boolean;
};
type RemoteTable = { id:number; name:string; table_number:string; qr_url:string; is_active:boolean };
type Option = { label: string; value: string };
const qrColorLuminance = (hex:string) => {
  if (!/^#[0-9a-fA-F]{6}$/.test(hex)) return 1;
  const channels=[1,3,5].map(index=>parseInt(hex.slice(index,index+2),16)/255).map(value=>value<=0.04045?value/12.92:Math.pow((value+0.055)/1.055,2));
  return 0.2126*channels[0]+0.7152*channels[1]+0.0722*channels[2];
};
const qrContrast = (a:string, b:string) => {
  const la = qrColorLuminance(a), lb = qrColorLuminance(b);
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
};
const qrEffectiveBackground = (next: SettingsState, brandColor: string) =>
  next.qrBackground === "black" ? "#171717"
    : next.qrBackground === "brand" ? (brandColor || "#ffffff")
    : next.qrBackground === "custom" ? next.customQrBackground
    : "#ffffff";
const qrColorReadable = (hex:string, background: string) => /^#[0-9a-fA-F]{6}$/.test(hex) && qrContrast(hex, background) >= 3;

function StudioSelect({ value, options, onChange }: { value: string; options: Option[]; onChange: (value: string) => void }) {
  const [open, setOpen] = useState(false);
  const selected = options.find(option => option.value === value);
  return <div className="cw-select cw-digital-select">
    <button type="button" className={`cw-select-trigger ${open ? "is-open" : ""}`} onClick={() => setOpen(current => !current)} aria-expanded={open}>
      <span>{selected?.label || "انتخاب کنید"}</span><ChevronDown size={16}/>
    </button>
    {open && <><button className="cw-click-away" aria-label="بستن فهرست" onClick={() => setOpen(false)}/><div className="cw-select-menu">
      {options.map(option => <button type="button" key={option.value} className={`cw-select-option ${option.value === value ? "selected" : ""}`} onClick={() => { onChange(option.value); setOpen(false); }}>
        <span><b>{option.label}</b></span>{option.value === value && <Check size={16}/>}
      </button>)}
    </div></>}
  </div>;
}

export default function DigitalMenuStudio({ brandColor, cafeName, cafeSlug, storageKey, toast, onManageMenu, onManageTables }: {
  brandColor: string; cafeName: string; cafeSlug: string; storageKey: string;
  toast: (message: string) => void; onManageMenu: () => void; onManageTables: () => void;
}) {
  const defaults: SettingsState = { theme:"minimal", appearance:"light", showImages:false, showPrices:true, showUnavailable:false, published:false, qrColor:"brand", customQrColor:"#202020", qrBackground:"white", customQrBackground:"#ffffff", complementaryColor:"#c9a66b", qrMode:"single", orderingEnabled:false, requireTableNumber:true };
  const [settings, setSettings] = useState<SettingsState>(() => {
    try { return { ...defaults, ...JSON.parse(localStorage.getItem(storageKey) || "{}") }; }
    catch { return defaults; }
  });
  const [showQrSettings, setShowQrSettings] = useState(false);
  const [qrColorDraft, setQrColorDraft] = useState(settings.customQrColor);
  const [serverSynced, setServerSynced] = useState(false);
  const [saving, setSaving] = useState(false);
  const [remoteTables, setRemoteTables] = useState<RemoteTable[]>([]);
  const [tablesLoaded, setTablesLoaded] = useState(false);
  const [tableQrImages, setTableQrImages] = useState<Record<number,string>>({});
  const [tableQrRefresh, setTableQrRefresh] = useState(0);
  const [menuQrImageUrl, setMenuQrImageUrl] = useState("");
  const publicUrl = `${window.location.origin}/menu/${encodeURIComponent(cafeSlug)}`;
  const previewUrl = `${window.location.origin}/menu-preview/${encodeURIComponent(cafeSlug)}`;
  const qrUrl = menuQrImageUrl;
  const update = (patch: Partial<SettingsState>) => { setSettings(current => ({ ...current, ...patch })); setServerSynced(false); };
  useEffect(() => {
    let active = true;
    const loadServerSettings = async () => {
      try {
        const response = await cafeApiFetch(`/cafe/${encodeURIComponent(cafeSlug)}/digital-menu/settings/`, { credentials:"include", headers:{Accept:"application/json"} });
        if (!response.ok) return;
        const data = await response.json();
        if (!active) return;
        setSettings(current => ({
          ...current,
          theme:data.theme || current.theme,
          appearance:data.appearance || current.appearance,
          showImages:typeof data.show_images === "boolean" ? data.show_images : current.showImages,
          showPrices:typeof data.show_prices === "boolean" ? data.show_prices : current.showPrices,
          showUnavailable:typeof data.show_unavailable === "boolean" ? data.show_unavailable : current.showUnavailable,
          published:typeof data.is_published === "boolean" ? data.is_published : current.published,
          orderingEnabled:typeof data.ordering_enabled === "boolean" ? data.ordering_enabled : current.orderingEnabled,
          qrMode:data.qr_mode || current.qrMode,
          requireTableNumber:typeof data.require_table_number === "boolean" ? data.require_table_number : current.requireTableNumber,
          qrColor:data.qr_color_mode || current.qrColor,
          customQrColor:data.qr_custom_color || current.customQrColor,
          qrBackground:data.qr_background_mode || current.qrBackground,
          customQrBackground:data.qr_custom_background || current.customQrBackground,
          complementaryColor:data.complementary_color || current.complementaryColor
        }));
        setServerSynced(true);
      } catch { /* Keep the browser draft when the backend is not connected. */ }
    };
    void loadServerSettings();
    return () => { active = false; };
  }, [cafeSlug]);
  useEffect(() => {
    let active = true;
    const loadTables = async () => {
      try {
        const rows = await cafeApiGetAll<RemoteTable>(`/cafe/${encodeURIComponent(cafeSlug)}/tables/`);
        if (active) setRemoteTables(rows.filter(table => table.is_active));
      } catch {
        if (active) setRemoteTables([]);
      } finally { if (active) setTablesLoaded(true); }
    };
    void loadTables();
    return () => { active = false; };
  }, [cafeSlug]);
  useEffect(() => {
    let active = true;
    const objectUrls: string[] = [];
    const loadQrImages = async () => {
      const pairs = await Promise.all(remoteTables.map(async table => {
        try {
          const response = await cafeApiFetch(`/cafe/${encodeURIComponent(cafeSlug)}/tables/${table.id}/qr/`, { credentials:"include" });
          if (!response.ok) return null;
          const blob = await response.blob();
          const objectUrl = URL.createObjectURL(blob);
          objectUrls.push(objectUrl);
          return [table.id, objectUrl] as const;
        } catch { return null; }
      }));
      if (active) setTableQrImages(Object.fromEntries(pairs.filter((pair): pair is readonly [number,string] => Boolean(pair))));
      else objectUrls.forEach(url => URL.revokeObjectURL(url));
    };
    if (remoteTables.length) void loadQrImages();
    else setTableQrImages({});
    return () => { active = false; objectUrls.forEach(url => URL.revokeObjectURL(url)); };
  }, [remoteTables, cafeSlug, tableQrRefresh]);
  useEffect(() => { setQrColorDraft(settings.customQrColor); }, [settings.customQrColor]);
  useEffect(() => {
    let active=true; let objectUrl="";
    const loadMenuQr=async()=>{
      try {
        const response=await cafeApiFetch(`/cafe/${encodeURIComponent(cafeSlug)}/digital-menu/qr/`,{credentials:"include"});
        if(!response.ok) throw new Error("QR_UNAVAILABLE");
        const blob=await response.blob(); objectUrl=URL.createObjectURL(blob);
        if(active) setMenuQrImageUrl(objectUrl);
      } catch { if(active) setMenuQrImageUrl(""); }
    };
    void loadMenuQr();
    return()=>{active=false;if(objectUrl)URL.revokeObjectURL(objectUrl);};
  },[cafeSlug,settings.qrColor,settings.customQrColor,settings.qrBackground,settings.customQrBackground,brandColor,tableQrRefresh]);
  useEffect(() => { localStorage.setItem(storageKey, JSON.stringify(settings)); }, [settings, storageKey]);
  const copyLink = async (url: string) => {
    try { await navigator.clipboard.writeText(url); toast("لینک کپی شد."); }
    catch { toast("کپی خودکار ممکن نیست؛ لینک را دستی انتخاب و کپی کنید."); }
  };
  const persistSettings = async (next: SettingsState) => {
    if(!/^#[0-9a-fA-F]{6}$/.test(next.complementaryColor)){toast("کد رنگ مکمل معتبر نیست.");return;}
    if(next.qrBackground==="custom"&&!/^#[0-9a-fA-F]{6}$/.test(next.customQrBackground)){toast("کد رنگ پس‌زمینه QR معتبر نیست.");return;}
    if(next.qrColor==="custom"&&!qrColorReadable(next.customQrColor, qrEffectiveBackground(next, brandColor))){toast("رنگ QR با پس‌زمینه انتخاب‌شده کنتراست کافی ندارد؛ رنگ دیگری انتخاب کنید.");return;}
    setSaving(true);
    try {
      const response = await cafeApiFetch(`/cafe/${encodeURIComponent(cafeSlug)}/digital-menu/settings/`, {
        method:"PATCH", credentials:"include", headers:{"Content-Type":"application/json","Accept":"application/json"},
        body:JSON.stringify({
          theme:next.theme, appearance:next.appearance, show_images:next.showImages,
          show_prices:next.showPrices, show_unavailable:next.showUnavailable,
          is_published:next.published, ordering_enabled:next.orderingEnabled,
          qr_mode:next.qrMode, require_table_number:next.requireTableNumber,
          qr_color_mode:next.qrColor, qr_custom_color:next.customQrColor,
          qr_background_mode:next.qrBackground, qr_custom_background:next.customQrBackground,
          complementary_color:next.complementaryColor
        })
      });
      if (!response.ok) throw new Error("SETTINGS_SYNC_FAILED");
      setServerSynced(true); setTableQrRefresh(value => value + 1); toast("تنظیمات در سرور ذخیره شد.");
    } catch {
      setServerSynced(false); toast("تنظیمات در مرورگر ذخیره شد؛ برای همگام‌سازی سرور، اتصال حساب بک‌اند لازم است.");
    } finally { setSaving(false); }
  };
  const togglePublish = async () => {
    const next = { ...settings, published: !settings.published };
    setSettings(next);
    await persistSettings(next);
  };
  const saveQrColor = () => {
    if (settings.qrColor === "custom" && !/^#[0-9a-fA-F]{6}$/.test(qrColorDraft)) { toast("کد رنگ معتبر نیست."); return; }
    // اعتبارسنجی قالب پس‌زمینه پیش از کنتراست؛ وگرنه پس‌زمینه نامعتبر پیام کنتراست می‌دهد.
    if (settings.qrBackground === "custom" && !/^#[0-9a-fA-F]{6}$/.test(settings.customQrBackground)) { toast("کد رنگ پس‌زمینه معتبر نیست."); return; }
    if (settings.qrColor === "custom" && !qrColorReadable(qrColorDraft, qrEffectiveBackground(settings, brandColor))) { toast("رنگ QR با پس‌زمینه انتخاب‌شده کنتراست کافی ندارد؛ رنگ دیگری انتخاب کنید."); return; }
    const next = { ...settings, customQrColor: qrColorDraft };
    setSettings(next);
    setServerSynced(false);
    setShowQrSettings(false);
    void persistSettings(next);
  };

  return <section className="cw-page cw-digital-studio">
    <div className="cw-page-heading"><div><span className="cw-eyebrow">DIGITAL MENU STUDIO</span><h1>استودیوی منوی دیجیتال</h1><p>ظاهر منو، تجربه مهمان، انتشار و سفارش‌گیری را از یک محل کنترل کن.</p></div><div className="cw-digital-heading-actions"><span className={`cw-status ${settings.published ? "active" : "inactive"}`}>{settings.published ? "انتشار فعال" : "پیش‌نویس"}</span><button className="cw-button cw-button-soft" onClick={() => window.open(previewUrl,"_blank","noopener,noreferrer")}><Eye size={16}/> پیش‌نمایش مستقل</button></div></div>
    <div className="cw-demo-banner"><Sparkles size={16}/> پیش‌نمایش همیشه در دسترس است و به وضعیت انتشار وابسته نیست. انتشار عمومی و سفارش واقعی به همگام‌سازی بک‌اند نیاز دارند.</div>
    <div className="cw-digital-studio-grid">
      <div className="cw-panel cw-digital-main-settings">
        <div className="cw-digital-settings-heading"><div><h2>هویت بصری منو</h2><p>چهار قالب با ساختار و تجربه متفاوت.</p></div><span className="cw-color-dot" style={{ background: brandColor }}/></div>
        <div className="cw-digital-option-grid">
          {([
            { id:"minimal", name:"مینیمال", desc:"تایپوگرافی آرام، فضای خالی و فهرست خلوت" },
            { id:"classic", name:"کلاسیک", desc:"کاغذی، قاب‌دار، رسمی و الهام از منوهای سنتی" },
            { id:"modern", name:"مدرن", desc:"رنگ‌های جسور، کارت‌های برجسته و شبکه پویا" },
            { id:"editorial", name:"مجله‌ای", desc:"عنوان بزرگ، تصویر شاخص و چیدمان نامتقارن" }
          ] as const).map(option => <button type="button" key={option.id} className={`cw-digital-option cw-digital-style-option ${option.id} ${settings.theme === option.id ? "selected" : ""}`} onClick={() => update({ theme: option.id })}>
            <span className="cw-digital-style-swatch" style={{"--preview-brand":brandColor,"--preview-complement":settings.complementaryColor} as CSSProperties}><i/><i/><i/></span><b>{option.name}</b><small>{option.desc}</small>
          </button>)}
        </div>
        <div className="cw-digital-settings-heading cw-digital-subheading"><div><h2>رنگ‌های قالب</h2><p>رنگ اصلی از هویت کافه گرفته می‌شود؛ رنگ مکمل را خودت انتخاب کن.</p></div></div>
        <div className="cw-digital-palette-controls">
          <label><span>رنگ اصلی کافه</span><div className="cw-digital-color-chip"><i style={{background:brandColor}}/><b>{brandColor}</b></div></label>
          <label><span>رنگ مکمل منو</span><div className="cw-digital-color-control"><input type="color" value={settings.complementaryColor} onChange={event=>update({complementaryColor:event.target.value})}/><input className="cw-input" value={settings.complementaryColor} onChange={event=>update({complementaryColor:event.target.value})} dir="ltr" maxLength={7}/></div></label>
        </div>
        <div className="cw-digital-settings-heading cw-digital-subheading"><div><h2>رفتار و نمایش</h2><p>گزینه‌های نمای منوی مهمان</p></div></div>
        <div className="cw-setting-row"><span>حالت رنگ</span><StudioSelect value={settings.appearance} options={[{label:"روشن",value:"light"},{label:"تاریک",value:"dark"},{label:"هماهنگ با دستگاه مهمان",value:"system"}]} onChange={value => update({appearance:value as SettingsState["appearance"]})}/></div>
        <label className="cw-setting-row"><span><b>منوی عکس‌دار</b><small>برای محصولات جایگاه عکس نمایش داده شود.</small></span><input type="checkbox" checked={settings.showImages} onChange={event => update({showImages:event.target.checked})}/></label>
        <label className="cw-setting-row"><span><b>نمایش قیمت‌ها</b><small>قیمت محصولات در منوی عمومی دیده شود.</small></span><input type="checkbox" checked={settings.showPrices} onChange={event => update({showPrices:event.target.checked})}/></label>
        <label className="cw-setting-row"><span><b>نمایش محصولات ناموجود</b><small>محصولات غیرفعال با برچسب ناموجود نمایش داده شوند.</small></span><input type="checkbox" checked={settings.showUnavailable} onChange={event => update({showUnavailable:event.target.checked})}/></label>
        <div className="cw-digital-photo-link"><div><b>مدیریت عکس و قیمت محصولات</b><small>عکس، قیمت و انتشار را از فرم اصلی محصول مدیریت کن؛ منوی دیجیتال نسخه جداگانه‌ای از عکس نگهداری نمی‌کند.</small></div><button className="cw-button cw-button-soft" onClick={onManageMenu}><Utensils size={15}/> مدیریت منو</button></div>
      </div>
      <div className="cw-panel cw-digital-publish-panel">
        <div className={`cw-digital-qr-frame ${settings.qrBackground==="transparent"?"is-transparent":""}`}><img src={qrUrl} alt="QR code for cafe digital menu"/>{!qrUrl&&<span>QR پس از اتصال به سرور نمایش داده می‌شود</span>}</div>
        <h2>QR عمومی منو</h2><p>{cafeName} · این کد به منوی عمومی کافه می‌رود؛ رنگ آن مستقل از قالب منو است.</p>
        <div className="cw-digital-link-box" dir="ltr"><span>{publicUrl}</span><button className="cw-icon-button" onClick={() => copyLink(publicUrl)} aria-label="کپی لینک"><ClipboardList size={16}/></button></div>
        <div className="cw-inline-actions"><a className="cw-button cw-button-soft" href={qrUrl||undefined} aria-disabled={!qrUrl} download="rinna-menu-qr.png"><Download size={15}/> دریافت PNG</a><button className="cw-button cw-button-soft" onClick={() => setShowQrSettings(true)}><Palette size={15}/> رنگ QR</button></div>
        <div className="cw-digital-preview-link"><div><b>پیش‌نمایش منو</b><small>در تب جداگانه؛ حتی قبل از انتشار عمومی</small></div><button className="cw-text-button" onClick={() => window.open(previewUrl,"_blank","noopener,noreferrer")}>باز کردن پیش‌نمایش <ChevronLeft size={15}/></button></div>
        <button className={`cw-button ${settings.published ? "cw-button-soft" : "cw-button-primary"} cw-digital-publish-button`} disabled={saving} onClick={togglePublish}>{saving ? "در حال ذخیره…" : settings.published ? <><CheckCircle2 size={16}/> لغو انتشار منو</> : <><Check size={16}/> انتشار منو</>}</button>
        <button className="cw-button cw-button-soft cw-digital-save-button" disabled={saving} onClick={() => void persistSettings(settings)}><Check size={15}/> {saving ? "در حال ذخیره…" : "ذخیره تنظیمات در سرور"}</button>
        <div className="cw-digital-inline-note">{serverSynced ? "تنظیمات با سرور همگام شده است." : "اگر اتصال سرور برقرار نباشد، تنظیمات در همین مرورگر باقی می‌ماند."}</div>
      </div>
    </div>
    <div className="cw-panel cw-digital-order-settings">
      <div className="cw-digital-settings-heading"><div><h2>سفارش‌گیری از میز</h2><p>فعال‌سازی سفارش، مسیر QR و شماره میز را کنترل کن.</p></div><label className="cw-setting-row"><span><b>فعال‌سازی سفارش آنلاین</b><small>با خاموش بودن، منو فقط نمایشی است.</small></span><input type="checkbox" checked={settings.orderingEnabled} onChange={event => update({orderingEnabled:event.target.checked})}/></label></div>
      <div className="cw-setting-row"><span>روش QR</span><StudioSelect value={settings.qrMode} options={[{label:"یک QR عمومی برای کافه",value:"single"},{label:"QR اختصاصی برای هر میز",value:"per_table"}]} onChange={value => update({qrMode:value as SettingsState["qrMode"]})}/></div>
      {settings.qrMode === "single" ? <label className="cw-setting-row"><span><b>دریافت شماره میز هنگام سفارش</b><small>شماره میز توسط سرور اعتبارسنجی می‌شود.</small></span><input type="checkbox" checked={settings.requireTableNumber} onChange={event => update({requireTableNumber:event.target.checked})}/></label> : <div className="cw-digital-table-qr-section"><div className="cw-digital-table-status"><div><b>{new Intl.NumberFormat("fa-IR").format(remoteTables.length)} میز فعال متصل به سرور</b><small>{tablesLoaded ? "QR هر میز با توکن واقعی بک‌اند ساخته شده است." : "در حال دریافت فهرست میزها…"}</small></div><button className="cw-button cw-button-soft" onClick={onManageTables}><Settings size={15}/> مدیریت میزها</button></div>{remoteTables.length ? <div className="cw-digital-table-qr-grid">{remoteTables.map(table=>{const imageUrl=tableQrImages[table.id];return <article key={table.id}>{imageUrl?<img src={imageUrl} alt={`QR میز ${table.table_number}`}/>:<span className="cw-digital-table-qr-loading">QR</span>}<b>{table.name || `میز ${table.table_number}`}</b>{imageUrl?<a href={imageUrl} download={`rinna-table-${table.table_number}.png`}>دریافت QR میز</a>:<small>در انتظار دریافت QR امن از سرور</small>}</article>;})}</div> : <div className="cw-digital-inline-note">{tablesLoaded ? "فهرست میزهای سرور خالی است یا دسترسی به حساب بک‌اند برقرار نیست. برای ساخت QR امن، ابتدا میزها را در بک‌اند تعریف کنید." : "برای ساخت QRهای اختصاصی، فهرست میزهای فعال از سرور دریافت می‌شود."}</div>}</div>}
      {settings.orderingEnabled && <div className="cw-digital-inline-note">سفارش جدید ابتدا به صندوق می‌رود و در وضعیت «در انتظار تأیید» باقی می‌ماند. پس از تأیید صندوق‌دار، فاکتور در انتظار پرداخت ساخته می‌شود؛ سفارش به‌تنهایی فروش قطعی نیست.</div>}
    </div>
    {showQrSettings && <div className="cw-modal-backdrop" onMouseDown={() => setShowQrSettings(false)}><div className="cw-modal cw-small-modal" onMouseDown={event => event.stopPropagation()}><div className="cw-modal-head"><div><span className="cw-eyebrow">QR COLOR PICKER</span><h2>انتخاب رنگ QR Code</h2><p>رنگ QR مستقل از ظاهر منو است.</p></div><button className="cw-icon-button" onClick={() => setShowQrSettings(false)}>×</button></div>
      <div className="cw-theme-options"><button className={settings.qrColor === "brand" ? "selected" : ""} onClick={() => update({qrColor:"brand"})}><span className="cw-color-dot" style={{background:brandColor}}/><b>رنگ سازمانی</b></button><button className={settings.qrColor === "black" ? "selected" : ""} onClick={() => update({qrColor:"black"})}><span className="cw-color-dot" style={{background:"#171717"}}/><b>مشکی</b></button><button className={settings.qrColor === "custom" ? "selected" : ""} onClick={() => update({qrColor:"custom"})}><span className="cw-color-dot" style={{background:qrColorDraft}}/><b>رنگ دلخواه</b></button></div>
      {settings.qrColor === "custom" && <div className="cw-digital-color-control"><input type="color" value={qrColorDraft} onChange={event => setQrColorDraft(event.target.value)} aria-label="انتخاب رنگ QR"/><input className="cw-input" value={qrColorDraft} onChange={event => setQrColorDraft(event.target.value)} aria-label="کد رنگ QR"/></div>}
      <h3 className="cw-digital-modal-label">پس‌زمینه QR</h3>
      <div className="cw-theme-options cw-qr-background-options">
        {([{value:"transparent",label:"شفاف",color:"linear-gradient(45deg,#ddd 25%,transparent 25%,transparent 75%,#ddd 75%),linear-gradient(45deg,#ddd 25%,#fff 25%,#fff 75%,#ddd 75%)"},{value:"black",label:"مشکی",color:"#171717"},{value:"white",label:"سفید",color:"#fff"},{value:"brand",label:"رنگ سازمانی",color:brandColor},{value:"custom",label:"رنگ دلخواه",color:settings.customQrBackground}] as const).map(option=><button type="button" key={option.value} className={settings.qrBackground===option.value?"selected":""} onClick={()=>update({qrBackground:option.value})}><span className="cw-color-dot" style={{background:option.color}}/><b>{option.label}</b></button>)}
      </div>
      {settings.qrBackground==="custom"&&<div className="cw-digital-color-control"><input type="color" value={settings.customQrBackground} onChange={event=>update({customQrBackground:event.target.value})}/><input className="cw-input" value={settings.customQrBackground} onChange={event=>update({customQrBackground:event.target.value})} dir="ltr" maxLength={7}/></div>}
      <div className="cw-digital-inline-note">برای اسکن مطمئن، سرور کنتراست رنگ QR و پس‌زمینه را کنترل می‌کند و در صورت نیاز رنگ خوانا انتخاب می‌کند.</div><div className="cw-modal-actions"><button className="cw-button cw-button-soft" onClick={() => setShowQrSettings(false)}>بستن</button><button className="cw-button cw-button-primary" onClick={saveQrColor}>ذخیره رنگ</button></div>
    </div></div>}
  </section>;
}
