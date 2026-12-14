import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { AlertCircle, ArrowRight, Coffee, LoaderCircle, Minus, Plus, Search, ShoppingBag, Store, X } from "lucide-react";
import type { CafeMenuItem } from "../data/cafeCatalog";
import "./PublicCafeMenu.css";

type MenuSettings = {
  theme:"minimal"|"classic"|"modern"|"editorial";
  appearance:"light"|"dark"|"system";
  showPrices:boolean; showUnavailable:boolean; published:boolean;
  orderingEnabled?:boolean; qrMode?:"single"|"per_table";
};
type PublicMenuItem = {
  id:string; name:string; categoryId?:string; category?:string; description?:string;
  price:number; available?:boolean; imageUrl?:string;
  companions?:{id:string;name:string;price:number}[];
};
type PublicMenuPayload = {
  cafe:{slug?:string;name:string;brandColor?:string};
  settings?:Partial<MenuSettings>;
  categories?:{id:string;name:string;sortOrder?:number}[];
  items:PublicMenuItem[];
};
const API_BASE=(import.meta.env.VITE_API_BASE_URL||"/api/v1").replace(/\/$/,"");
const money=(value:number)=>new Intl.NumberFormat("fa-IR").format(Math.round(value))+" تومان";

function localMenu(slug:string):PublicMenuPayload|null {
  try {
    const prefix=`rinna-cafe:${slug}:`;
    const settings=JSON.parse(localStorage.getItem(prefix+"digital-menu-settings")||"null") as MenuSettings|null;
    if(!settings?.published)return null;
    const items=JSON.parse(localStorage.getItem(prefix+"rinna-cafe-menu-v2")||"[]") as CafeMenuItem[];
    const name=localStorage.getItem(prefix+"rinna-cafe-name")||slug;
    const brandColor=localStorage.getItem(prefix+"rinna-cafe-brand")||"#547a68";
    return {cafe:{slug,name,brandColor},settings,items:items.map(item=>({
      id:item.id,name:item.name,category:item.category,description:item.description,
      price:Number(item.price||0),available:item.active,imageUrl:item.imageUrl,
      companions:(item.addons||[]).map(addon=>({id:addon.id,name:addon.name,price:addon.price}))
    }))};
  } catch {return null;}
}

export default function PublicCafeMenu() {
  const slug=decodeURIComponent(window.location.pathname.split("/").filter(Boolean)[1]||"");
  const tableToken=new URLSearchParams(window.location.search).get("tableToken")||"";
  const [payload,setPayload]=useState<PublicMenuPayload|null>(null);
  const [loading,setLoading]=useState(true);
  const [failed,setFailed]=useState(false);
  const [query,setQuery]=useState("");
  const [activeCategory,setActiveCategory]=useState("all");
  const [cart,setCart]=useState<Record<string,number>>({});
  const [tableNumber,setTableNumber]=useState("");
  const [submitting,setSubmitting]=useState(false);
  const [notice,setNotice]=useState("");
  const [cartOpen,setCartOpen]=useState(false);

  useEffect(()=>{
    let cancelled=false;
    const load=async()=>{
      setLoading(true);
      try {
        const response=await fetch(`${API_BASE}/public/cafes/${encodeURIComponent(slug)}/menu/`,{headers:{Accept:"application/json"}});
        if(!response.ok)throw new Error("PUBLIC_MENU_UNAVAILABLE");
        const data=await response.json() as PublicMenuPayload;
        if(!data?.cafe?.name||!Array.isArray(data.items))throw new Error("INVALID_PUBLIC_MENU");
        if(!cancelled){setPayload(data);setFailed(false);}
      } catch {
        const local=localMenu(slug);
        if(!cancelled){setPayload(local);setFailed(!local);}
      } finally {if(!cancelled)setLoading(false);}
    };
    if(slug)void load();else{setFailed(true);setLoading(false);}
    return()=>{cancelled=true;};
  },[slug]);

  const categories=useMemo(()=>{
    if(!payload)return[];
    const apiCategories=payload.categories||[];
    const inferred=[...new Set(payload.items.map(item=>item.category).filter((value):value is string=>Boolean(value)))].map((name,index)=>({id:name,name,sortOrder:index}));
    return(apiCategories.length?apiCategories:inferred).slice().sort((a,b)=>(a.sortOrder??0)-(b.sortOrder??0));
  },[payload]);
  const visibleItems=useMemo(()=>{
    if(!payload)return[];
    return payload.items.filter(item=>(payload.settings?.showUnavailable||item.available!==false)&&
      (activeCategory==="all"||(item.categoryId||item.category)===activeCategory)&&
      (item.name+" "+(item.description||"")).toLocaleLowerCase("fa-IR").includes(query.trim().toLocaleLowerCase("fa-IR")));
  },[payload,activeCategory,query]);
  const orderEnabled=Boolean(payload?.settings?.orderingEnabled);
  const qrMode=payload?.settings?.qrMode||"single";
  const cartItems=payload?.items.filter(item=>(cart[item.id]||0)>0)||[];
  const total=cartItems.reduce((sum,item)=>sum+(item.price+(item.companions||[]).reduce((n,c)=>n+Number(c.price||0),0))*(cart[item.id]||0),0);
  const accent=payload?.cafe.brandColor||"#547a68";
  const theme=payload?.settings?.theme||"minimal";
  const appearance=payload?.settings?.appearance||"light";
  const changeQuantity=(id:string,delta:number)=>setCart(current=>({...current,[id]:Math.max(0,(current[id]||0)+delta)}));
  const submitOrder=async()=>{
    if(!payload||!cartItems.length||submitting)return;
    if(qrMode==="per_table"&&!tableToken){setNotice("QR میز شناسایی نشد. لطفاً QR مخصوص میز را دوباره اسکن کنید.");return;}
    if(qrMode==="single"&&!tableNumber.trim()){setNotice("شماره میز را وارد کنید.");return;}
    setSubmitting(true);setNotice("");
    try{
      const response=await fetch(`${API_BASE}/public/cafes/${encodeURIComponent(slug)}/orders/`,{
        method:"POST",headers:{"Content-Type":"application/json",Accept:"application/json"},
        body:JSON.stringify({tableToken:qrMode==="per_table"?tableToken:undefined,tableNumber:qrMode==="single"?tableNumber.trim():undefined,items:cartItems.map(item=>({itemId:item.id,quantity:cart[item.id]}))})
      });
      const result=await response.json().catch(()=>({}));
      if(!response.ok)throw new Error(result?.detail||"ثبت سفارش در حال حاضر امکان‌پذیر نیست.");
      setCart({});setCartOpen(false);setNotice(result?.message||"سفارش شما ثبت شد.");
    }catch(error){setNotice(error instanceof Error?error.message:"ارتباط با سرویس سفارش‌گیری برقرار نشد.");}
    finally{setSubmitting(false);}
  };

  if(loading)return <main className="public-menu-shell" dir="rtl"><div className="public-menu-loading"><LoaderCircle className="public-menu-spin" size={28}/><span>در حال دریافت منوی کافه…</span></div></main>;
  if(failed||!payload)return <main className="public-menu-shell" dir="rtl"><div className="public-menu-unavailable"><span><Store size={25}/></span><h1>منو در دسترس نیست</h1><p>این کافه هنوز منوی دیجیتال خود را منتشر نکرده یا سرویس منوی عمومی در دسترس نیست.</p><a href="/">بازگشت به RINNA</a></div></main>;

  return <main className={`public-menu-shell appearance-${appearance}`} dir="rtl" style={{"--public-accent":accent} as CSSProperties}>
    <div className={`public-menu-page theme-${theme}`}>
      <header className="public-menu-header">
        <span className="public-menu-logo">{payload.cafe.name.slice(0,1)}</span>
        <div><span className="public-menu-eyebrow">DIGITAL MENU</span><h1>{payload.cafe.name}</h1><p>منوی دیجیتال</p></div>
        <span className="public-menu-live"><i/> منوی آنلاین</span>
      </header>
      {orderEnabled&&<div className="public-menu-order-intro">{qrMode==="per_table"?(tableToken?"سفارش برای میز شما ثبت خواهد شد.":"برای سفارش، QR اختصاصی میز را اسکن کنید."):"پس از انتخاب محصولات، شماره میز را وارد کنید."}</div>}
      <div className="public-menu-search"><Search size={17}/><input value={query} onChange={event=>setQuery(event.target.value)} placeholder="جست‌وجو در منو…" aria-label="جست‌وجو در منو"/></div>
      <nav className="public-menu-categories" aria-label="دسته‌بندی منو">
        <button className={activeCategory==="all"?"active":""} onClick={()=>setActiveCategory("all")}>همه</button>
        {categories.map(category=><button key={category.id} className={activeCategory===category.id?"active":""} onClick={()=>setActiveCategory(category.id)}>{category.name}</button>)}
      </nav>
      <section className="public-menu-items">
        {visibleItems.map(item=>{
          const price=item.price+(item.companions||[]).reduce((sum,companion)=>sum+Number(companion.price||0),0);
          return <article className="public-menu-item" key={item.id}>
            {item.imageUrl?<img className="public-menu-item-image" src={item.imageUrl} alt={item.name} loading="lazy"/>:<div className="public-menu-item-mark"><Coffee size={18}/></div>}
            <div className="public-menu-item-copy"><h2>{item.name}</h2>{item.description&&<p>{item.description}</p>}{item.companions?.length?<small>همراه با {item.companions.map(companion=>companion.name).join("، ")}</small>:null}</div>
            <div className="public-menu-item-actions">{payload.settings?.showPrices!==false&&<strong>{money(price)}</strong>}{item.available===false&&<span className="public-menu-soldout">ناموجود</span>}{orderEnabled&&item.available!==false&&<div className="public-menu-quantity"><button aria-label={`کاهش ${item.name}`} onClick={()=>changeQuantity(item.id,-1)}><Minus size={13}/></button><span>{cart[item.id]||0}</span><button aria-label={`افزودن ${item.name}`} onClick={()=>changeQuantity(item.id,1)}><Plus size={13}/></button></div>}</div>
          </article>;
        })}
        {!visibleItems.length&&<div className="public-menu-empty"><AlertCircle size={22}/><b>موردی پیدا نشد</b><span>عبارت جست‌وجو یا دسته‌بندی را تغییر دهید.</span></div>}
      </section>
      <footer className="public-menu-footer"><span>ارائه‌شده با</span><b>RINNA</b></footer>
    </div>
    {orderEnabled&&<button className="public-menu-cart-button" onClick={()=>setCartOpen(true)}><ShoppingBag size={18}/> مشاهده سبد سفارش <b>{money(total)}</b><span>{Object.values(cart).reduce((a,b)=>a+b,0)}</span></button>}
    {notice&&<div className="public-menu-notice" role="status">{notice}<button onClick={()=>setNotice("")} aria-label="بستن پیام"><X size={15}/></button></div>}
    {cartOpen&&<div className="public-menu-cart-backdrop" onMouseDown={()=>setCartOpen(false)}><section className="public-menu-cart" onMouseDown={event=>event.stopPropagation()}>
      <header><div><span className="public-menu-eyebrow">YOUR ORDER</span><h2>سبد سفارش</h2></div><button onClick={()=>setCartOpen(false)} aria-label="بستن"><X/></button></header>
      {cartItems.length?cartItems.map(item=><div className="public-menu-cart-row" key={item.id}><span><b>{item.name}</b><small>{money(item.price)} × {cart[item.id]}</small></span><div><button onClick={()=>changeQuantity(item.id,-1)} aria-label="کاهش"><Minus size={14}/></button><b>{cart[item.id]}</b><button onClick={()=>changeQuantity(item.id,1)} aria-label="افزایش"><Plus size={14}/></button></div></div>):<p className="public-menu-empty">سبد سفارش خالی است.</p>}
      {qrMode==="single"&&<label className="public-menu-table-field">شماره میز<input inputMode="numeric" value={tableNumber} onChange={event=>setTableNumber(event.target.value)} placeholder="مثلاً ۱۲"/></label>}
      {qrMode==="per_table"&&<div className="public-menu-order-intro">{tableToken?"میز از طریق QR شناسایی شده است.":"QR میز معتبر نیست."}</div>}
      <div className="public-menu-cart-total"><span>مبلغ کل</span><b>{money(total)}</b></div>
      <button className="public-menu-submit" disabled={!cartItems.length||submitting||(qrMode==="per_table"&&!tableToken)} onClick={submitOrder}>{submitting?"در حال ثبت سفارش…":"ثبت سفارش"}</button>
      <small className="public-menu-cart-disclaimer">ثبت نهایی سفارش و مبلغ آن توسط سرور کافه اعتبارسنجی می‌شود.</small>
    </section></div>}
    <span className="public-menu-powered">RINNA · منوی دیجیتال</span>
  </main>;
}
