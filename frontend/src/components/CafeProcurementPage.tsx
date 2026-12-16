import { useEffect, useMemo, useState } from "react";
import { ArrowDownUp, CheckCircle2, CircleAlert, Clock3, Package, Plus, Search, ShoppingCart, Truck, X } from "lucide-react";
import { cafeApiFetch } from "../services/cafeApiClient";
import "./CafeProcurementPage.css";

type CatalogRow = {
  id:number; distributor_id:number; distributor_name:string; catalog_item_id:number;
  name:string; category:string; unit:string; package_label:string; sku:string;
  price:string|number; available_quantity:string|number; minimum_order_quantity:string|number; city:string;
};
type OrderRow = {
  id:number; order_number:string; distributor_name:string; status:string;
  subtotal:string|number; shipping_fee:string|number; total:string|number;
  created_at:string; purchase_receipt?:number|null; received_at?:string|null; requested_delivery_date?:string|null; items:Array<{product_name:string;quantity:string|number;unit_price:string|number;line_total:string|number}>;
};
type CartLine = { product:CatalogRow; quantity:number };

const money=(value:number)=>new Intl.NumberFormat("fa-IR").format(Math.round(value))+" تومان";
const statusLabels:Record<string,string>={pending:"در انتظار تأیید",accepted:"تأییدشده",processing:"در حال آماده‌سازی",shipped:"ارسال‌شده",delivered:"تحویل‌شده",cancelled:"لغوشده"};

export default function CafeProcurementPage({cafeSlug,onToast}:{cafeSlug:string;onToast:(message:string)=>void}) {
  const [catalog,setCatalog]=useState<CatalogRow[]>([]);
  const [orders,setOrders]=useState<OrderRow[]>([]);
  const [cart,setCart]=useState<CartLine[]>([]);
  const [query,setQuery]=useState("");
  const [supplier,setSupplier]=useState("all");
  const [loading,setLoading]=useState(true);
  const [ordersLoading,setOrdersLoading]=useState(true);
  const [submitting,setSubmitting]=useState(false);
  const [error,setError]=useState("");
  const [address,setAddress]=useState("");
  const [notes,setNotes]=useState("");
  const [showCart,setShowCart]=useState(false);

  const endpoint=`/cafe/${encodeURIComponent(cafeSlug)}/procurement`;
  const loadCatalog=async(signal?:AbortSignal)=>{
    setLoading(true);setError("");
    try{
      const response=await cafeApiFetch(endpoint+"/catalog/"+(query.trim()?"?search="+encodeURIComponent(query.trim()):""),{signal});
      if(!response.ok)throw new Error(response.status===401?"برای مشاهده تأمین‌کنندگان ابتدا وارد حساب کافه شوید.":"دریافت فهرست تأمین‌کنندگان ناموفق بود.");
      const data=await response.json();setCatalog(Array.isArray(data)?data:Array.isArray(data.results)?data.results:[]);
    }catch(e){if(!signal?.aborted){setError(e instanceof Error?e.message:"خطای نامشخص");setCatalog([]);}}
    finally{if(!signal?.aborted)setLoading(false);}
  };
  const loadOrders=async()=>{
    setOrdersLoading(true);
    try{
      const response=await cafeApiFetch(endpoint+"/orders/");
      if(!response.ok)throw new Error("دریافت سفارش‌های خرید ناموفق بود.");
      const data=await response.json();setOrders(Array.isArray(data)?data:[]);
    }catch{setOrders([]);}
    finally{setOrdersLoading(false);}
  };
  useEffect(()=>{const controller=new AbortController();const timer=window.setTimeout(()=>void loadCatalog(controller.signal),180);return()=>{window.clearTimeout(timer);controller.abort();};},[cafeSlug,query]);
  useEffect(()=>{void loadOrders();},[cafeSlug]);

  const distributors=useMemo(()=>Array.from(new Map(catalog.map(row=>[row.distributor_id,{id:row.distributor_id,name:row.distributor_name,city:row.city}])).values()),[catalog]);
  const filtered=catalog.filter(row=>supplier==="all"||String(row.distributor_id)===supplier);
  const cartDistributor=cart[0]?.product.distributor_id;
  const subtotal=cart.reduce((sum,line)=>sum+Number(line.product.price)*line.quantity,0);
  const add=(product:CatalogRow)=>{
    if(Number(product.available_quantity)<Number(product.minimum_order_quantity)){onToast("موجودی کمتر از حداقل مقدار سفارش این کالا است.");return;}
    if(cartDistributor&&cartDistributor!==product.distributor_id){onToast("برای هر سفارش باید محصولات یک شرکت پخش را جداگانه ثبت کنید.");return;}
    setCart(current=>{const found=current.find(line=>line.product.id===product.id);if(found)return current.map(line=>line.product.id===product.id?{...line,quantity:line.quantity+1}:line);return [...current,{product,quantity:Math.max(1,Number(product.minimum_order_quantity)||1)}];});
    setShowCart(true);
  };
  const updateQuantity=(id:number,value:number)=>{
    const row=cart.find(line=>line.product.id===id);if(!row)return;
    const min=Number(row.product.minimum_order_quantity)||1;
    setCart(current=>current.map(line=>line.product.id===id?{...line,quantity:Math.max(min,Math.min(Number(row.product.available_quantity)||0,value||min))}:line));
  };
  const receiveOrder=async(order:OrderRow)=>{
    try{
      const response=await cafeApiFetch(endpoint+"/orders/"+order.id+"/receive/",{method:"POST"});
      const data=await response.json().catch(()=>({}));
      if(!response.ok)throw new Error(data.mapping||data.unit||data.status||data.detail||"ثبت ورود کالا به انبار ناموفق بود.");
      onToast("کالاها وارد انبار شدند و رسید خرید و سند مالی ثبت شد.");
      await loadOrders();
    }catch(e){onToast(e instanceof Error?e.message:"ثبت دریافت کالا ناموفق بود.");}
  };
  const submit=async()=>{
    if(!cart.length||!cartDistributor)return;
    setSubmitting(true);
    try{
      const response=await cafeApiFetch(endpoint+"/orders/",{method:"POST",headers:{"Content-Type":"application/json","Idempotency-Key":`proc-${Date.now()}-${Math.random().toString(36).slice(2)}`},body:JSON.stringify({distributor_id:cartDistributor,items:cart.map(line=>({product_id:line.product.id,quantity:line.quantity})),delivery_address:address,notes,shipping_fee:"0"})});
      const data=await response.json().catch(()=>({}));
      if(!response.ok)throw new Error(data.detail||data.items||"ثبت سفارش انجام نشد؛ موجودی و قیمت را دوباره بررسی کنید.");
      setCart([]);setAddress("");setNotes("");setShowCart(false);onToast("سفارش خرید با موفقیت ثبت شد.");await loadOrders();
    }catch(e){onToast(e instanceof Error?e.message:"ثبت سفارش ناموفق بود.");}
    finally{setSubmitting(false);}
  };

  return <main className="cp-page" dir="rtl">
    <header className="cp-header">
      <div><span className="cp-eyebrow">RINNA PROCUREMENT</span><h1>خرید و تأمین کالا</h1><p>قیمت و موجودی تأمین‌کنندگان را مقایسه کن و سفارش خرید را مستقیم ثبت کن.</p></div>
      <button className="cp-cart-button" onClick={()=>setShowCart(true)}><ShoppingCart size={18}/>سبد خرید<span>{cart.reduce((n,line)=>n+line.quantity,0)}</span></button>
    </header>
    <section className="cp-toolbar">
      <label className="cp-search"><Search size={18}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="جست‌وجوی کالا، کد یا تأمین‌کننده"/></label>
      <label className="cp-filter"><span>تأمین‌کننده</span><select value={supplier} onChange={e=>setSupplier(e.target.value)}><option value="all">همه شرکت‌ها</option>{distributors.map(item=><option key={item.id} value={item.id}>{item.name}{item.city?" · "+item.city:""}</option>)}</select></label>
      <div className="cp-result-count">{filtered.length.toLocaleString("fa-IR")} کالا</div>
    </section>
    {error&&<div className="cp-error"><CircleAlert size={18}/><span>{error}</span><button onClick={()=>void loadCatalog()}>تلاش مجدد</button></div>}
    {loading?<div className="cp-loading"><span/><span/><span/></div>:filtered.length===0?<div className="cp-empty"><Package size={28}/><b>کالایی پیدا نشد</b><span>عبارت جست‌وجو یا فیلتر تأمین‌کننده را تغییر بده.</span></div>:
      <section className="cp-grid">{filtered.map(row=><article className="cp-product" key={row.id}>
        <div className="cp-product-top"><span className="cp-category">{row.category||"کالای تأمین"}</span><span className={Number(row.available_quantity)>0?"cp-stock":"cp-stock out"}>{Number(row.available_quantity)>0?"موجود":"ناموجود"}</span></div>
        <h3>{row.name}</h3><p className="cp-supplier">{row.distributor_name}{row.city?" · "+row.city:""}</p>
        <div className="cp-package">{row.package_label||row.unit||"واحد ثبت‌نشده"} <span>کد {row.sku}</span></div>
        <div className="cp-product-bottom"><div><b>{money(Number(row.price))}</b><small>حداقل سفارش {Number(row.minimum_order_quantity)} {row.unit}</small></div>
          <button disabled={Number(row.available_quantity)<Number(row.minimum_order_quantity)} onClick={()=>add(row)} aria-label={"افزودن "+row.name}><Plus size={18}/></button>
        </div>
      </article>)}</section>}
    <section className="cp-orders">
      <div className="cp-section-head"><div><span className="cp-eyebrow">PURCHASE HISTORY</span><h2>سفارش‌های خرید من</h2></div><button onClick={()=>void loadOrders()}><ArrowDownUp size={16}/>به‌روزرسانی</button></div>
      {ordersLoading?<p className="cp-muted">در حال دریافت سفارش‌ها…</p>:orders.length===0?<p className="cp-muted">هنوز سفارش خریدی ثبت نکرده‌ای.</p>:<div className="cp-order-list">{orders.map(order=><article className="cp-order" key={order.id}>
        <div className="cp-order-main"><b>{order.order_number}</b><span>{order.distributor_name}</span><small>{new Date(order.created_at).toLocaleDateString("fa-IR")}</small></div>
        <div className="cp-order-items">{order.items.map((item,i)=><span key={i}>{item.product_name} × {Number(item.quantity).toLocaleString("fa-IR")}</span>)}</div>
        <div className="cp-order-total"><b>{money(Number(order.total))}</b><span className={"cp-status "+order.status}>{statusLabels[order.status]||order.status}</span>{order.status==="delivered"&&!order.purchase_receipt&&<button className="cp-receive" onClick={()=>void receiveOrder(order)}>تأیید دریافت و ورود به انبار</button>}{order.purchase_receipt&&<small className="cp-received">رسید انبار #{order.purchase_receipt}</small>}</div>
      </article>)}</div>}
    </section>
    {showCart&&<div className="cp-overlay" onMouseDown={e=>{if(e.target===e.currentTarget)setShowCart(false);}}><aside className="cp-drawer">
      <div className="cp-drawer-head"><div><span className="cp-eyebrow">YOUR PURCHASE</span><h2>سبد خرید</h2></div><button onClick={()=>setShowCart(false)} aria-label="بستن"><X/></button></div>
      {!cart.length?<div className="cp-empty"><ShoppingCart size={28}/><b>سبد خرید خالی است</b><span>از فهرست کالاها محصول اضافه کن.</span></div>:<>
        <div className="cp-cart-supplier"><Truck size={17}/>{cart[0].product.distributor_name}<small>هر سفارش فقط از یک شرکت پخش</small></div>
        <div className="cp-cart-lines">{cart.map(line=><div className="cp-cart-line" key={line.product.id}><div><b>{line.product.name}</b><small>{money(Number(line.product.price))} · {line.product.package_label||line.product.unit}</small></div><div className="cp-qty"><button onClick={()=>updateQuantity(line.product.id,line.quantity-1)}>-</button><span>{line.quantity.toLocaleString("fa-IR")}</span><button onClick={()=>updateQuantity(line.product.id,line.quantity+1)}>+</button></div><b>{money(Number(line.product.price)*line.quantity)}</b></div>)}</div>
        <label className="cp-field">نشانی تحویل<input value={address} onChange={e=>setAddress(e.target.value)} placeholder="نشانی کامل کافه"/></label>
        <label className="cp-field">توضیحات سفارش<textarea value={notes} onChange={e=>setNotes(e.target.value)} rows={2} placeholder="زمان تحویل یا توضیح خاص…"/></label>
        <div className="cp-total"><span>جمع سفارش (بدون هزینه ارسال)</span><b>{money(subtotal)}</b></div>
        <button className="cp-submit" disabled={submitting||!cart.length} onClick={()=>void submit()}>{submitting?"در حال ثبت…":"ثبت سفارش خرید"}</button>
      </>}
    </aside></div>}
  </main>;
}
