import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { AlertCircle, ArrowDown, Coffee, LoaderCircle, Minus, Plus, Search, ShoppingBag, Store, X } from "lucide-react";
import "./PublicCafeMenu.css";
import { cafeApiFetch } from "../services/cafeApiClient";

type MenuSettings = {
  theme:"minimal"|"classic"|"modern"|"editorial";
  appearance:"light"|"dark"|"system";
  showImages:boolean; showPrices:boolean; showUnavailable:boolean; published:boolean;
  orderingEnabled:boolean; qrMode:"single"|"per_table"; requireTableNumber:boolean; complementaryColor:string;
};
type MenuAddon = { id:string; name:string; price:number; description?:string };
type PublicMenuItem = {
  id:string; name:string; categoryId?:string; category?:string; description?:string;
  price:number; available?:boolean; imageUrl?:string; addons:MenuAddon[];
};
type PublicMenuPayload = {
  cafe:{slug?:string;name:string;brandColor?:string;logo?:string};
  settings:MenuSettings;
  categories:{id:string;name:string;sortOrder?:number}[];
  items:PublicMenuItem[];
};
type CartLine = { key:string; item:PublicMenuItem; quantity:number; addonIds:string[] };
const API_BASE_RAW=import.meta.env.VITE_API_BASE_URL||"";
const API_BASE_NO_TRAILING=API_BASE_RAW.endsWith("/")?API_BASE_RAW.slice(0,-1):API_BASE_RAW;
const API_BASE=API_BASE_NO_TRAILING.endsWith("/api/v1")?API_BASE_NO_TRAILING.slice(0,-7):API_BASE_NO_TRAILING;
const money=(value:number)=>new Intl.NumberFormat("fa-IR").format(Math.round(value))+" تومان";
const mediaUrl=(value?:string)=>!value?undefined:(value.startsWith("http://")||value.startsWith("https://"))?value:`${API_BASE}${value.startsWith("/")?value:"/"+value}`;
const asBool=(value:unknown,fallback:boolean)=>typeof value==="boolean"?value:fallback;

function localMenu(slug:string,allowDraft:boolean):PublicMenuPayload|null {
  try {
    const prefix=`rinna-cafe:${slug}:`;
    const settings=JSON.parse(localStorage.getItem(prefix+"digital-menu-settings")||"null");
    if(!settings||(!allowDraft&&!settings.published))return null;
    const items=JSON.parse(localStorage.getItem(prefix+"rinna-cafe-menu-v2")||"[]");
    const name=localStorage.getItem(prefix+"rinna-cafe-name")||slug;
    const brandColor=localStorage.getItem(prefix+"rinna-cafe-brand")||"#547a68";
    return {cafe:{slug,name,brandColor},settings:{
      theme:settings.theme||"minimal",appearance:settings.appearance||"light",
      showImages:asBool(settings.showImages,false),showPrices:asBool(settings.showPrices,true),
      showUnavailable:asBool(settings.showUnavailable,false),published:Boolean(settings.published),
      orderingEnabled:Boolean(settings.orderingEnabled),qrMode:settings.qrMode||"single",
      requireTableNumber:asBool(settings.requireTableNumber,true),complementaryColor:settings.complementaryColor||brandColor
    },categories:Array.from(new Set<string>(items.map((item:any)=>String(item.category||"")).filter((value:string)=>Boolean(value)))).map((name,index)=>({id:name,name,sortOrder:index})),
    items:items.map((item:any)=>({id:String(item.id),name:item.name,category:item.category,description:item.description||"",price:Number(item.price||0),available:Boolean(item.active),imageUrl:item.imageUrl,addons:(item.addons||[]).map((addon:any)=>({id:String(addon.id),name:addon.name,price:Number(addon.price||0)}))}))};
  } catch {return null;}
}

function mapApiMenu(data:any):PublicMenuPayload {
  const categories=(data.categories||[]).map((category:any)=>({id:String(category.id),name:category.name,sortOrder:Number(category.sort_order||0)}));
  const items:PublicMenuItem[]=[];
  for(const category of data.categories||[])for(const product of category.products||[])items.push({
    id:String(product.id),name:product.name,categoryId:String(category.id),category:category.name,
    description:product.description||"",price:Number(product.price||0),available:Boolean(product.is_orderable),
    imageUrl:mediaUrl(product.image),addons:(product.addons||[]).map((addon:any)=>({id:String(addon.id),name:addon.name,price:Number(addon.price||0),description:addon.description||""}))
  });
  for(const product of data.uncategorized_products||[])items.push({
    id:String(product.id),name:product.name,description:product.description||"",
    price:Number(product.price||0),available:Boolean(product.is_orderable),imageUrl:product.image||undefined,
    addons:(product.addons||[]).map((addon:any)=>({id:String(addon.id),name:addon.name,price:Number(addon.price||0),description:addon.description||""}))
  });
  const raw=data.settings||{};
  return {cafe:{slug:data.cafe?.slug,name:data.cafe?.name||"کافه",brandColor:data.cafe?.brand_color||"#547a68",logo:mediaUrl(data.cafe?.logo)},settings:{
    theme:raw.theme||"minimal",appearance:raw.appearance||"light",
    showImages:asBool(raw.show_images,false),showPrices:asBool(raw.show_prices,true),
    showUnavailable:asBool(raw.show_unavailable,false),published:asBool(raw.is_published,true),
    orderingEnabled:Boolean(raw.ordering_enabled),qrMode:raw.qr_mode||"single",
    requireTableNumber:asBool(raw.require_table_number,true),complementaryColor:raw.complementary_color||data.cafe?.brand_color||"#547a68"
  },categories,items};
}

export default function PublicCafeMenu({previewMode=false}:{previewMode?:boolean}) {
  const pathParts=window.location.pathname.split("/").filter(Boolean);
  const slug=decodeURIComponent(pathParts[1]||"");
  const tableToken=new URLSearchParams(window.location.search).get("tableToken")||"";
  const [payload,setPayload]=useState<PublicMenuPayload|null>(null);
  const [loading,setLoading]=useState(true);
  const [failed,setFailed]=useState(false);
  const [query,setQuery]=useState("");
  const [activeCategory,setActiveCategory]=useState("all");
  const [cart,setCart]=useState<Record<string,CartLine>>({});
  const [selectedAddons,setSelectedAddons]=useState<Record<string,string[]>>({});
  const [tableNumber,setTableNumber]=useState("");
  const [submitting,setSubmitting]=useState(false);
  const [notice,setNotice]=useState("");
  const [cartOpen,setCartOpen]=useState(false);
  const [lastOrderNumber,setLastOrderNumber]=useState("");

  useEffect(()=>{
    let cancelled=false;
    const load=async()=>{
      setLoading(true);
      if(previewMode){
        try{
          const response=await cafeApiFetch(`/cafe/${encodeURIComponent(slug)}/digital-menu/preview/`,{credentials:"include",headers:{Accept:"application/json"}});
          if(!response.ok)throw new Error("DRAFT_PREVIEW_UNAVAILABLE");
          const data=await response.json();
          if(!cancelled){setPayload(mapApiMenu(data));setFailed(false);}
        }catch{
          const local=localMenu(slug,true);
          if(!cancelled){setPayload(local);setFailed(!local);}
        }finally{if(!cancelled)setLoading(false);}
        return;
      }
      try{
        const response=await fetch(`${API_BASE}/cafe/${encodeURIComponent(slug)}/menu/`,{headers:{Accept:"application/json"}});
        if(!response.ok)throw new Error("PUBLIC_MENU_UNAVAILABLE");
        const data=await response.json();
        const mapped=mapApiMenu(data);
        if(!cancelled){setPayload(mapped);setFailed(false);}
      }catch{
        const local=localMenu(slug,false);
        if(!cancelled){setPayload(local);setFailed(!local);}
      }finally{if(!cancelled)setLoading(false);}
    };
    if(slug)void load();else{setFailed(true);setLoading(false);}
    return()=>{cancelled=true;};
  },[slug,previewMode]);

  const categories=useMemo(()=>payload?.categories.slice().sort((a,b)=>(a.sortOrder??0)-(b.sortOrder??0))||[],[payload]);
  const visibleItems=useMemo(()=>payload?.items.filter(item=>
    (payload.settings.showUnavailable||item.available!==false)&&
    (activeCategory==="all"||(item.categoryId||item.category)===activeCategory)&&
    (item.name+" "+(item.description||"")).toLocaleLowerCase("fa-IR").includes(query.trim().toLocaleLowerCase("fa-IR"))
  )||[],[payload,activeCategory,query]);
  const orderEnabled=Boolean(payload?.settings.orderingEnabled)&&!previewMode;
  const cartItems=Object.values(cart);
  const total=cartItems.reduce((sum,line)=>sum+(line.item.price+line.item.addons.filter(addon=>line.addonIds.includes(addon.id)).reduce((n,addon)=>n+addon.price,0))*line.quantity,0);
  const accent=payload?.cafe.brandColor||"#547a68";
  const theme=payload?.settings.theme||"minimal";
  const appearance=payload?.settings.appearance||"light";
  const showImages=Boolean(payload?.settings.showImages);
  const addToCart=(item:PublicMenuItem)=>{
    const addonIds=(selectedAddons[item.id]||[]).slice().sort();
    const key=`${item.id}::${addonIds.join(",")}`;
    setCart(current=>({...current,[key]:{key,item,addonIds,quantity:(current[key]?.quantity||0)+1}}));
  };
  const changeQuantity=(key:string,delta:number)=>setCart(current=>{
    const line=current[key];if(!line)return current;
    const quantity=line.quantity+delta;
    if(quantity<=0){const next={...current};delete next[key];return next;}
    return {...current,[key]:{...line,quantity}};
  });
  const toggleAddon=(item:PublicMenuItem,addonId:string)=>{
    setSelectedAddons(current=>({...current,[item.id]:(current[item.id]||[]).includes(addonId)?(current[item.id]||[]).filter(id=>id!==addonId):[...(current[item.id]||[]),addonId]}));
  };

  useEffect(()=>{
    const elements=Array.from(document.querySelectorAll<HTMLElement>(".public-menu-reveal"));
    if(!elements.length)return;
    if(!("IntersectionObserver" in window)){elements.forEach(element=>element.classList.add("is-visible"));return;}
    const observer=new IntersectionObserver(entries=>entries.forEach(entry=>{
      if(entry.isIntersecting){entry.target.classList.add("is-visible");observer.unobserve(entry.target);}
    }),{threshold:0.12,rootMargin:"0px 0px -35px 0px"});
    elements.forEach(element=>observer.observe(element));
    return()=>observer.disconnect();
  },[visibleItems.length,theme,activeCategory]);

  const submitOrder=async()=>{
    if(!payload||!cartItems.length||submitting)return;
    if(payload.settings.qrMode==="per_table"&&!tableToken){setNotice("QR میز شناسایی نشد؛ QR مخصوص میز را دوباره اسکن کنید.");return;}
    if(payload.settings.qrMode==="single"&&payload.settings.requireTableNumber&&!tableNumber.trim()){setNotice("شماره میز را وارد کنید.");return;}
    setSubmitting(true);setNotice("");
    try{
      const response=await fetch(`${API_BASE}/cafe/${encodeURIComponent(slug)}/public-orders/`,{
        method:"POST",headers:{"Content-Type":"application/json","Accept":"application/json"},
        body:JSON.stringify({
          table_number:payload.settings.qrMode==="single"&&payload.settings.requireTableNumber?tableNumber.trim():undefined,
          table_token:payload.settings.qrMode==="per_table"?tableToken:undefined,
          items:cartItems.map(line=>({cafe_product:Number(line.item.id),quantity:line.quantity,addon_ids:line.addonIds.map(Number)}))
        })
      });
      const result=await response.json().catch(()=>({}));
      if(!response.ok){
        const detail=typeof result?.detail==="string"?result.detail:Object.values(result||{}).flat().join(" ");
        throw new Error(detail||"ثبت سفارش در حال حاضر امکان‌پذیر نیست.");
      }
      setLastOrderNumber(result.order_number||"");
      setCart({});setCartOpen(false);setNotice(`سفارش ${result.order_number||""} ارسال شد و در انتظار تأیید صندوق‌دار است.`);
    }catch(error){setNotice(error instanceof Error?error.message:"ارتباط با سرویس سفارش‌گیری برقرار نشد.");}
    finally{setSubmitting(false);}
  };

  if(loading)return <main className="public-menu-shell" dir="rtl"><div className="public-menu-loading"><LoaderCircle className="public-menu-spin" size={28}/><span>در حال دریافت منوی کافه…</span></div></main>;
  if(failed||!payload)return <main className="public-menu-shell" dir="rtl"><div className="public-menu-unavailable"><span><Store size={25}/></span><h1>{previewMode?"پیش‌نمایش آماده نیست":"منو در دسترس نیست"}</h1><p>{previewMode?"برای دیدن پیش‌نمایش، ابتدا محصولات و تنظیمات منو را در همین حساب ذخیره کنید.":"این کافه هنوز منوی دیجیتال خود را منتشر نکرده یا سرویس منوی عمومی در دسترس نیست."}</p><a href="/">بازگشت به RINNA</a></div></main>;

  return <main className={`public-menu-shell appearance-${appearance} ${previewMode?"is-preview":""}`} dir="rtl" style={{"--public-accent":accent,"--public-complement":payload.settings.complementaryColor||accent} as CSSProperties}>
    <div className={`public-menu-page theme-${theme} ${showImages?"has-images":"text-only"}`}>
      {previewMode&&<div className="public-menu-preview-ribbon"><span>PREVIEW MODE</span><b>این صفحه فقط پیش‌نمایش است و عمومی نیست.</b></div>}
      <header className="public-menu-header public-menu-reveal">
        <span className="public-menu-logo">{payload.cafe.logo?<img src={payload.cafe.logo} alt=""/>:payload.cafe.name.slice(0,1)}</span>
        <div><span className="public-menu-eyebrow">RINNA · DIGITAL MENU</span><h1>{payload.cafe.name}</h1><p>منوی امروز</p></div>
        <span className="public-menu-live"><i/> {previewMode?"پیش‌نمایش":"منوی آنلاین"}</span>
      </header>
      {theme==="editorial"&&<section className="public-menu-editorial-intro public-menu-reveal"><span>THE MENU</span><h2>طعم‌هایی برای<br/>لحظه‌های ماندگار.</h2><p>با دقت انتخاب شده، تازه آماده شده.</p><ArrowDown size={20}/></section>}
      {orderEnabled&&<div className="public-menu-order-intro public-menu-reveal">{payload.settings.qrMode==="per_table"?(tableToken?"سفارش برای میز شما ثبت خواهد شد.":"برای سفارش، QR اختصاصی میز را اسکن کنید."):"پس از انتخاب محصولات، شماره میز را وارد کنید."}</div>}
      <div className="public-menu-search public-menu-reveal"><Search size={17}/><input value={query} onChange={event=>setQuery(event.target.value)} placeholder="جست‌وجو در منو…" aria-label="جست‌وجو در منو"/></div>
      <nav className="public-menu-categories public-menu-reveal" aria-label="دسته‌بندی منو">
        <button className={activeCategory==="all"?"active":""} onClick={()=>setActiveCategory("all")}>همه</button>
        {categories.map(category=><button key={category.id} className={activeCategory===category.id?"active":""} onClick={()=>setActiveCategory(category.id)}>{category.name}</button>)}
      </nav>
      <section className="public-menu-items">
        {visibleItems.map((item,index)=>{
          const selected=(selectedAddons[item.id]||[]);
          const chosenPrice=item.price+item.addons.filter(addon=>selected.includes(addon.id)).reduce((sum,addon)=>sum+addon.price,0);
          const cartCount=cartItems.filter(line=>line.item.id===item.id).reduce((sum,line)=>sum+line.quantity,0);
          return <article className={`public-menu-item public-menu-reveal ${item.available===false?"is-unavailable":""}`} key={item.id} style={{"--reveal-index":index%8} as CSSProperties}>
            {showImages&&(item.imageUrl?<img className="public-menu-item-image" src={item.imageUrl} alt={item.name} loading="lazy"/>:<div className="public-menu-item-image public-menu-item-placeholder"><Coffee size={24}/><small>تصویر محصول</small></div>)}
            <div className="public-menu-item-copy"><span className="public-menu-item-category">{item.category||"پیشنهاد کافه"}</span><h2>{item.name}</h2>{item.description&&<p>{item.description}</p>}{item.available===false&&<small className="public-menu-soldout">فعلاً ناموجود</small>}
              {orderEnabled&&item.addons.length>0&&<details className="public-menu-addons"><summary>افزودنی‌ها و انتخاب‌ها</summary><div>{item.addons.map(addon=><label key={addon.id}><input type="checkbox" checked={selected.includes(addon.id)} onChange={()=>toggleAddon(item,addon.id)}/><span>{addon.name}</span><b>{money(addon.price)}</b></label>)}</div></details>}
            </div>
            <div className="public-menu-item-actions">{payload.settings.showPrices&&<strong>{money(chosenPrice)}</strong>}{orderEnabled&&item.available!==false&&<button className="public-menu-add-button" onClick={()=>addToCart(item)}><Plus size={15}/><span>افزودن</span>{cartCount>0&&<i>{cartCount}</i>}</button>}</div>
          </article>;
        })}
        {!visibleItems.length&&<div className="public-menu-empty"><AlertCircle size={22}/><b>موردی پیدا نشد</b><span>عبارت جست‌وجو یا دسته‌بندی را تغییر دهید.</span></div>}
      </section>
      <footer className="public-menu-footer"><span>Curated with</span><b>RINNA</b></footer>
    </div>
    {orderEnabled&&<button className="public-menu-cart-button" onClick={()=>setCartOpen(true)}><ShoppingBag size={18}/> مشاهده سبد سفارش <b>{money(total)}</b><span>{cartItems.reduce((sum,line)=>sum+line.quantity,0)}</span></button>}
    {notice&&<div className="public-menu-notice" role="status">{notice}{lastOrderNumber&&<small>کد پیگیری: {lastOrderNumber}</small>}<button onClick={()=>setNotice("")} aria-label="بستن پیام"><X size={15}/></button></div>}
    {cartOpen&&<div className="public-menu-cart-backdrop" onMouseDown={()=>setCartOpen(false)}><section className="public-menu-cart" onMouseDown={event=>event.stopPropagation()}>
      <header><div><span className="public-menu-eyebrow">YOUR ORDER</span><h2>سبد سفارش</h2></div><button onClick={()=>setCartOpen(false)} aria-label="بستن"><X/></button></header>
      {cartItems.length?cartItems.map(line=><div className="public-menu-cart-row" key={line.key}><span><b>{line.item.name}</b><small>{line.item.addons.filter(addon=>line.addonIds.includes(addon.id)).map(addon=>addon.name).join("، ")||"بدون افزودنی"}</small><small>{money(line.item.price+line.item.addons.filter(addon=>line.addonIds.includes(addon.id)).reduce((sum,addon)=>sum+addon.price,0))}</small></span><div><button onClick={()=>changeQuantity(line.key,-1)} aria-label="کاهش"><Minus size={14}/></button><b>{line.quantity}</b><button onClick={()=>changeQuantity(line.key,1)} aria-label="افزایش"><Plus size={14}/></button></div></div>):<p className="public-menu-empty">سبد سفارش خالی است.</p>}
      {payload.settings.qrMode==="single"&&payload.settings.requireTableNumber&&<label className="public-menu-table-field">شماره میز<input inputMode="numeric" value={tableNumber} onChange={event=>setTableNumber(event.target.value)} placeholder="مثلاً ۱۲"/></label>}
      {payload.settings.qrMode==="per_table"&&<div className="public-menu-order-intro">{tableToken?"میز از طریق QR شناسایی شده است.":"QR میز معتبر نیست."}</div>}
      <div className="public-menu-cart-total"><span>مبلغ کل</span><b>{money(total)}</b></div>
      <button className="public-menu-submit" disabled={!cartItems.length||submitting||(payload.settings.qrMode==="per_table"&&!tableToken)} onClick={submitOrder}>{submitting?"در حال ثبت سفارش…":"ارسال سفارش برای تأیید صندوق"}</button>
      <small className="public-menu-cart-disclaimer">مبلغ و موجودی نهایی در سرور کافه اعتبارسنجی می‌شود. سفارش تا تأیید صندوق‌دار قطعی نیست.</small>
    </section></div>}
    <span className="public-menu-powered">RINNA · منوی دیجیتال</span>
  </main>;
}
