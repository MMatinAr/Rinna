import { useEffect, useMemo, useState } from "react";
import { ArrowDownUp, CheckCircle2, CircleAlert, Clock3, Package, Plus, RotateCcw, Search, ShoppingCart, Truck, X } from "lucide-react";
import { cafeApiFetch, readApiError } from "../services/cafeApiClient";
import { confirmAction } from "../utils/alerts";
import "./CafeProcurementPage.css";

type CatalogRow = {
  id:number; distributor_id:number; distributor_name:string; catalog_item_id:number;
  name:string; category:string; unit:string; package_label:string; sku:string;
  price:string|number; available_quantity:string|number; minimum_order_quantity:string|number; city:string;
};
type OrderItemRow = {
  id:number; product_name:string; package_label?:string; sku?:string; quantity:string|number;
  unit_price:string|number; line_total:string|number; received_quantity?:string|number|null; rejected_quantity?:string|number;
};
type OrderRow = {
  id:number; order_number:string; distributor_name:string; status:string; payment_status?:string;
  subtotal:string|number; shipping_fee:string|number; total:string|number;
  created_at:string; purchase_receipt?:number|null; received_at?:string|null; requested_delivery_date?:string|null; items:OrderItemRow[];
};
type InvoiceRow = {
  id:number; invoice_number:string; order:number; order_number:string; payment_status:string;
  total:string|number; return_credit:string|number; net_total:string|number; paid_amount:string|number; balance:string|number;
};
type ReturnRow = {
  id:number; order:number; order_number:string; status:string; reason:string;
  requested_by_name?:string|null; requested_at:string; reviewed_by_name?:string|null; reviewed_at?:string|null; review_note?:string;
  items:Array<{id:number; order_item:number; product_name:string; package_label?:string; quantity:string|number; unit_price:string|number; line_total:string|number}>;
};
type CartLine = { product:CatalogRow; quantity:number };

const money=(value:number)=>new Intl.NumberFormat("fa-IR").format(Math.round(value))+" تومان";
const fa=(value:number)=>new Intl.NumberFormat("fa-IR",{maximumFractionDigits:3}).format(value);
const toEnglishDigits=(value:string)=>value.replace(/[۰-۹]/g,d=>String("۰۱۲۳۴۵۶۷۸۹".indexOf(d))).replace(/[٠-٩]/g,d=>String("٠١٢٣٤٥٦٧٨٩".indexOf(d)));
const statusLabels:Record<string,string>={pending:"در انتظار تأیید",accepted:"تأییدشده",processing:"در حال آماده‌سازی",shipped:"ارسال‌شده",delivered:"تحویل‌شده",cancelled:"لغوشده"};
const paymentStatusLabels:Record<string,string>={unpaid:"پرداخت‌نشده",partial:"پرداخت ناقص",paid:"پرداخت‌شده"};
const returnStatusLabels:Record<string,string>={pending:"در انتظار بررسی",approved:"تأییدشده",rejected:"ردشده"};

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
  const [invoices,setInvoices]=useState<InvoiceRow[]>([]);
  const [cancelBusy,setCancelBusy]=useState<number|null>(null);
  const [returnOrder,setReturnOrder]=useState<OrderRow|null>(null);
  const [returnQuantities,setReturnQuantities]=useState<Record<number,string>>({});
  const [returnReason,setReturnReason]=useState("");
  const [returnList,setReturnList]=useState<ReturnRow[]>([]);
  const [returnListLoading,setReturnListLoading]=useState(false);
  const [returnBusy,setReturnBusy]=useState(false);
  const [returnError,setReturnError]=useState("");

  const cafeBase=`/cafe/${encodeURIComponent(cafeSlug)}`;
  const endpoint=cafeBase+"/procurement";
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
      const [ordersResponse,invoicesResponse]=await Promise.all([
        cafeApiFetch(endpoint+"/orders/"),
        cafeApiFetch(endpoint+"/invoices/").catch(()=>null),
      ]);
      if(!ordersResponse.ok)throw new Error("دریافت سفارش‌های خرید ناموفق بود.");
      const data=await ordersResponse.json();setOrders(Array.isArray(data)?data:[]);
      if(invoicesResponse&&invoicesResponse.ok){const invoiceData=await invoicesResponse.json();setInvoices(Array.isArray(invoiceData)?invoiceData:[]);}
      else setInvoices([]);
    }catch{setOrders([]);setInvoices([]);}
    finally{setOrdersLoading(false);}
  };
  useEffect(()=>{const controller=new AbortController();const timer=window.setTimeout(()=>void loadCatalog(controller.signal),180);return()=>{window.clearTimeout(timer);controller.abort();};},[cafeSlug,query]);
  useEffect(()=>{void loadOrders();},[cafeSlug]);

  const distributors=useMemo(()=>Array.from(new Map(catalog.map(row=>[row.distributor_id,{id:row.distributor_id,name:row.distributor_name,city:row.city}])).values()),[catalog]);
  const invoiceByOrder=useMemo(()=>new Map(invoices.map(row=>[row.order,row])),[invoices]);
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
  const receivedQuantity=(item:OrderItemRow)=>item.received_quantity!==null&&item.received_quantity!==undefined?Number(item.received_quantity):Number(item.quantity);
  const requestedQuantity=(itemId:number)=>returnList.filter(row=>row.status==="pending"||row.status==="approved").flatMap(row=>row.items).filter(row=>row.order_item===itemId).reduce((sum,row)=>sum+Number(row.quantity),0);
  const returnableQuantity=(item:OrderItemRow)=>Math.max(receivedQuantity(item)-requestedQuantity(item.id),0);
  const loadReturnList=async(orderId:number)=>{
    setReturnListLoading(true);
    try{
      const response=await cafeApiFetch(cafeBase+`/supply-orders/distributor-${orderId}/returns/`);
      if(!response.ok)throw new Error(await readApiError(response,"دریافت درخواست‌های مرجوعی ناموفق بود."));
      const data=await response.json();setReturnList(Array.isArray(data)?data:[]);
    }catch(e){setReturnError(e instanceof Error?e.message:"دریافت درخواست‌های مرجوعی ناموفق بود.");setReturnList([]);}
    finally{setReturnListLoading(false);}
  };
  const openReturn=async(order:OrderRow)=>{
    setReturnOrder(order);setReturnReason("");setReturnError("");setReturnList([]);
    const initial:Record<number,string>={};for(const item of order.items)initial[item.id]="";
    setReturnQuantities(initial);
    await loadReturnList(order.id);
  };
  const submitReturn=async()=>{
    if(!returnOrder||returnBusy||returnListLoading)return;
    const lines=returnOrder.items.map(item=>({item,qty:Number(toEnglishDigits(returnQuantities[item.id]||"").replace(/[^0-9.]/g,""))})).filter(line=>Number.isFinite(line.qty)&&line.qty>0);
    if(!lines.length){setReturnError("مقدار مرجوعی حداقل یک کالا را وارد کن.");return;}
    for(const line of lines){
      const max=returnableQuantity(line.item);
      if(line.qty>max){setReturnError(`مقدار مرجوعی «${line.item.product_name}» از مقدار قابل مرجوع (${fa(max)}) بیشتر است.`);return;}
    }
    setReturnBusy(true);setReturnError("");
    try{
      const response=await cafeApiFetch(cafeBase+`/supply-orders/distributor-${returnOrder.id}/returns/`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({items:lines.map(line=>({order_item_id:line.item.id,quantity:line.qty})),reason:returnReason.trim()})});
      if(!response.ok)throw new Error(await readApiError(response,"ثبت درخواست مرجوعی ناموفق بود."));
      onToast("درخواست مرجوعی ثبت شد و پس از بررسی شرکت پخش اعمال می‌شود.");
      const initial:Record<number,string>={};for(const item of returnOrder.items)initial[item.id]="";
      setReturnQuantities(initial);setReturnReason("");
      await loadReturnList(returnOrder.id);
    }catch(e){setReturnError(e instanceof Error?e.message:"ثبت درخواست مرجوعی ناموفق بود.");}
    finally{setReturnBusy(false);}
  };
  const cancelOrder=async(order:OrderRow)=>{
    if(cancelBusy!==null)return;
    const confirmed=await confirmAction({title:"لغو سفارش خرید؟",text:`سفارش ${order.order_number} لغو می‌شود و رزرو کالاها آزاد خواهد شد.`,confirmText:"بله، لغو سفارش",danger:true});
    if(!confirmed)return;
    setCancelBusy(order.id);
    try{
      const response=await cafeApiFetch(endpoint+`/orders/${order.id}/cancel/`,{method:"POST"});
      if(!response.ok)throw new Error(await readApiError(response,"لغو سفارش ناموفق بود."));
      onToast("سفارش خرید لغو شد.");
      await loadOrders();
    }catch(e){onToast(e instanceof Error?e.message:"لغو سفارش ناموفق بود.");}
    finally{setCancelBusy(null);}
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
      {ordersLoading?<p className="cp-muted">در حال دریافت سفارش‌ها…</p>:orders.length===0?<p className="cp-muted">هنوز سفارش خریدی ثبت نکرده‌ای.</p>:<div className="cp-order-list">{orders.map(order=>{
        const invoice=invoiceByOrder.get(order.id);
        const paymentStatus=invoice?.payment_status||order.payment_status;
        const canCancel=["pending","accepted","processing"].includes(order.status);
        const canReturn=order.status==="delivered"&&(!!order.purchase_receipt||!!order.received_at);
        return <article className="cp-order" key={order.id}>
          <div className="cp-order-main"><b>{order.order_number}</b><span>{order.distributor_name}</span><small>{new Date(order.created_at).toLocaleDateString("fa-IR")}</small></div>
          <div className="cp-order-items">{order.items.map((item,i)=><span key={item.id||i}>{item.product_name} × {Number(item.quantity).toLocaleString("fa-IR")}</span>)}</div>
          <div className="cp-order-total">
            <b>{money(Number(order.total))}</b>
            <div className="cp-order-badges"><span className={"cp-status "+order.status}>{statusLabels[order.status]||order.status}</span>{paymentStatus&&<span className={"cp-pay "+paymentStatus}>{paymentStatusLabels[paymentStatus]||paymentStatus}</span>}</div>
            {invoice?<small className="cp-invoice">فاکتور {invoice.invoice_number} · مانده {money(Number(invoice.balance))}</small>:<small className="cp-invoice muted">صورت‌حساب صادر نشده</small>}
            {order.status==="delivered"&&!order.purchase_receipt&&<button className="cp-receive" onClick={()=>void receiveOrder(order)}>تأیید دریافت و ورود به انبار</button>}
            {order.purchase_receipt&&<small className="cp-received">رسید انبار #{order.purchase_receipt}</small>}
            {(canReturn||canCancel)&&<div className="cp-order-actions">
              {canReturn&&<button className="cp-return-button" onClick={()=>void openReturn(order)}><RotateCcw size={14}/>ثبت مرجوعی</button>}
              {canCancel&&<button className="cp-cancel" disabled={cancelBusy===order.id} onClick={()=>void cancelOrder(order)}>{cancelBusy===order.id?"در حال لغو…":"لغو سفارش"}</button>}
            </div>}
          </div>
        </article>;
      })}</div>}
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
    {returnOrder&&<div className="cp-overlay" onMouseDown={e=>{if(e.target===e.currentTarget&&!returnBusy)setReturnOrder(null);}}><aside className="cp-drawer cp-return-drawer" onMouseDown={e=>e.stopPropagation()}>
      <div className="cp-drawer-head"><div><span className="cp-eyebrow">RETURN REQUEST</span><h2>مرجوعی سفارش {returnOrder.order_number}</h2></div><button onClick={()=>{if(!returnBusy)setReturnOrder(null);}} aria-label="بستن"><X/></button></div>
      <div className="cp-cart-supplier"><Truck size={17}/>{returnOrder.distributor_name}<small>{statusLabels[returnOrder.status]||returnOrder.status}</small></div>
      {returnListLoading?<p className="cp-muted">در حال دریافت درخواست‌های مرجوعی…</p>:returnList.length>0&&<div className="cp-return-list">{returnList.map(row=><article className="cp-return-row" key={row.id}>
        <div className="cp-return-row-head"><b>درخواست #{row.id}</b><span className={"cp-pay "+row.status}>{returnStatusLabels[row.status]||row.status}</span></div>
        <small>{new Date(row.requested_at).toLocaleDateString("fa-IR")} · {row.requested_by_name||"—"}</small>
        <div className="cp-order-items">{row.items.map(item=><span key={item.id}>{item.product_name} × {Number(item.quantity).toLocaleString("fa-IR")}</span>)}</div>
        {row.reason&&<p className="cp-return-note">دلیل: {row.reason}</p>}
        {row.status!=="pending"&&<p className="cp-return-note">بررسی: {row.reviewed_by_name||"—"}{row.review_note?" · "+row.review_note:""}</p>}
      </article>)}</div>}
      <div className="cp-return-items">
        {returnOrder.items.map(item=>{
          const available=returnableQuantity(item);
          return <div className="cp-return-item" key={item.id}>
            <div><b>{item.product_name}</b><small>دریافت‌شده {fa(receivedQuantity(item))} {item.package_label||""} · قابل مرجوع {fa(available)}</small></div>
            <input value={returnQuantities[item.id]||""} onChange={e=>setReturnQuantities(current=>({...current,[item.id]:e.target.value}))} inputMode="decimal" dir="ltr" placeholder="۰" disabled={available<=0} aria-label={"مقدار مرجوعی "+item.product_name}/>
          </div>;
        })}
      </div>
      <label className="cp-field">دلیل مرجوعی<textarea value={returnReason} onChange={e=>setReturnReason(e.target.value)} rows={2} placeholder="مثلاً مغایرت یا آسیب‌دیدگی بسته…"/></label>
      {returnError&&<div className="cp-error"><CircleAlert size={18}/><span>{returnError}</span></div>}
      <button className="cp-submit" disabled={returnBusy||returnListLoading||returnOrder.items.every(item=>returnableQuantity(item)<=0)} onClick={()=>void submitReturn()}>{returnBusy?"در حال ثبت…":"ثبت درخواست مرجوعی"}</button>
    </aside></div>}
  </main>;
}
