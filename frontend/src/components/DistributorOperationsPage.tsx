import { useEffect, useMemo, useState } from "react";
import { Activity, ArrowLeft, ArrowUpDown, Boxes, Check, ChevronDown, CircleAlert, Clock3, Package, Plus, RefreshCw, Search, Truck, Wallet, X } from "lucide-react";
import { cafeApiFetch } from "../services/cafeApiClient";
import "./DistributorOperationsPage.css";

type CatalogItem={id:number;name:string;sku:string;kind:string;category:string;base_unit:string};
type Product={id:number;catalog_item:number;catalog_item_detail:CatalogItem;sku:string;package_label:string;base_quantity:string|number;price:string|number;stock_quantity:string|number;reserved_quantity:string|number;available_quantity:string|number;minimum_order_quantity:string|number;low_stock_threshold:string|number};
type Order={id:number;order_number:string;cafe_name:string;status:string;total:string|number;created_at:string;items:Array<{product_name:string;quantity:string|number;line_total:string|number}>;events:Array<{from_status:string;to_status:string;actor_name:string;note:string;created_at:string}>};
type Distributor={id:number;name:string;city:string;status:string};
type Modal={type:"product"|"stock"|"price";product?:Product}|null;
const money=(n:number)=>new Intl.NumberFormat("fa-IR").format(Math.round(n))+" تومان";
const states:Record<string,string>={pending:"در انتظار تأیید",accepted:"تأییدشده",processing:"در حال آماده‌سازی",shipped:"ارسال‌شده",delivered:"تحویل‌شده",cancelled:"لغوشده"};
const next:Record<string,string>={pending:"accepted",accepted:"processing",processing:"shipped",shipped:"delivered"};
const transitions:Record<string,string>={accepted:"تأیید سفارش",processing:"شروع آماده‌سازی",shipped:"ثبت ارسال",delivered:"تأیید تحویل",cancelled:"لغو سفارش"};

export default function DistributorOperationsPage(){
 const [profile,setProfile]=useState<Distributor|null>(null),[products,setProducts]=useState<Product[]>([]),[orders,setOrders]=useState<Order[]>([]),[catalog,setCatalog]=useState<CatalogItem[]>([]);
 const [tab,setTab]=useState<"catalog"|"orders">("catalog"),[search,setSearch]=useState(""),[loading,setLoading]=useState(true),[error,setError]=useState(""),[busy,setBusy]=useState<number|null>(null),[modal,setModal]=useState<Modal>(null);
 const [form,setForm]=useState({catalog_item:"",sku:"",package_label:"",base_quantity:"1",price:"",stock_quantity:"0",minimum_order_quantity:"1",low_stock_threshold:"0",delta:"",note:""});
 const load=async()=>{setLoading(true);setError("");try{
   const [pr,lr,or,cr]=await Promise.all([cafeApiFetch("/commerce/distributor/me/"),cafeApiFetch("/commerce/distributor/products/"),cafeApiFetch("/commerce/distributor/orders/"),cafeApiFetch("/commerce/catalog/")]);
   if([pr,lr,or,cr].some(r=>!r.ok)){const failed=[pr,lr,or,cr].find(r=>!r.ok)!;throw new Error(failed.status===401?"نشست ورود معتبر نیست؛ دوباره وارد پنل شرکت پخش شوید.":failed.status===403?"این حساب به پنل عملیاتی شرکت پخش دسترسی ندارد.":"دریافت اطلاعات شرکت پخش ناموفق بود.");}
   const [p,l,o,c]=await Promise.all([pr.json(),lr.json(),or.json(),cr.json()]);
   setProfile(p);setProducts(Array.isArray(l)?l:l.results||[]);setOrders(Array.isArray(o)?o:o.results||[]);setCatalog(Array.isArray(c)?c:c.results||[]);
 }catch(e){setError(e instanceof Error?e.message:"خطای ارتباط با سرور");}finally{setLoading(false);}};
 useEffect(()=>{void load();},[]);
 const visibleProducts=useMemo(()=>products.filter(p=>p.catalog_item_detail?.name.toLowerCase().includes(search.toLowerCase())||p.sku.toLowerCase().includes(search.toLowerCase())),[products,search]);
 const activeOrders=orders.filter(o=>!["delivered","cancelled"].includes(o.status));
 const lowStock=products.filter(p=>Number(p.available_quantity)<=Number(p.low_stock_threshold));
 const openModal=(type:NonNullable<Modal>["type"],product?:Product)=>{setModal({type,product});setForm({catalog_item:String(product?.catalog_item||""),sku:product?.sku||"",package_label:product?.package_label||"",base_quantity:String(product?.base_quantity??"1"),price:String(product?.price??""),stock_quantity:String(product?.stock_quantity??"0"),minimum_order_quantity:String(product?.minimum_order_quantity??"1"),low_stock_threshold:String(product?.low_stock_threshold??"0"),delta:"",note:""});};
 const saveProduct=async()=>{const body={catalog_item:Number(form.catalog_item),sku:form.sku.trim(),package_label:form.package_label.trim(),base_quantity:form.base_quantity,price:form.price,stock_quantity:form.stock_quantity,minimum_order_quantity:form.minimum_order_quantity,low_stock_threshold:form.low_stock_threshold};
   const url=modal?.product?"/commerce/distributor/products/"+modal.product.id+"/":"/commerce/distributor/products/";
   const response=await cafeApiFetch(url,{method:modal?.product?"PATCH":"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
   if(!response.ok){const data=await response.json().catch(()=>({}));throw new Error(data.detail||"ذخیره کالا انجام نشد.");}
   setModal(null);await load();
 };
 const adjustStock=async()=>{if(!modal?.product)return;const response=await cafeApiFetch("/commerce/distributor/products/"+modal.product.id+"/adjust-stock/",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({delta:form.delta,note:form.note})});if(!response.ok){const data=await response.json().catch(()=>({}));throw new Error(data.delta||data.note||data.detail||"اصلاح موجودی ناموفق بود.");}setModal(null);await load();};
 const changeOrder=async(order:Order,status:string)=>{setBusy(order.id);try{const response=await cafeApiFetch("/commerce/distributor/orders/"+order.id+"/status/",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({status})});if(!response.ok){const data=await response.json().catch(()=>({}));throw new Error(data.detail||data.status||"تغییر وضعیت سفارش ناموفق بود.");}await load();}catch(e){setError(e instanceof Error?e.message:"خطا");}finally{setBusy(null);}};
 const runModalAction=async()=>{try{if(modal?.type==="stock")await adjustStock();else await saveProduct();}catch(e){setError(e instanceof Error?e.message:"ذخیره اطلاعات ناموفق بود.");}};
 return <main className="do-page" dir="rtl">
  <header className="do-header"><div><span className="do-eyebrow">DISTRIBUTOR OPERATIONS</span><h1>{profile?.name||"عملیات شرکت پخش"}</h1><p>{profile?.city||"مدیریت کاتالوگ، موجودی و سفارش‌های واقعی خریداران"}</p></div><button className="do-refresh" onClick={()=>void load()}><RefreshCw size={16}/>به‌روزرسانی</button></header>
  {error&&<div className="do-error"><CircleAlert size={18}/>{error}<button onClick={()=>setError("")}><X size={15}/></button></div>}
  {loading?<div className="do-skeleton"><i/><i/><i/></div>:<>
   <section className="do-stats"><article><span><Boxes size={18}/></span><small>کالاهای فعال</small><b>{products.length.toLocaleString("fa-IR")}</b></article><article><span><Truck size={18}/></span><small>سفارش‌های باز</small><b>{activeOrders.length.toLocaleString("fa-IR")}</b></article><article><span><CircleAlert size={18}/></span><small>کالاهای کم‌موجود</small><b>{lowStock.length.toLocaleString("fa-IR")}</b></article><article><span><Wallet size={18}/></span><small>فروش سفارش‌های باز</small><b>{money(activeOrders.reduce((n,o)=>n+Number(o.total),0))}</b></article></section>
   <div className="do-tabs"><button className={tab==="catalog"?"active":""} onClick={()=>setTab("catalog")}><Package size={17}/>کاتالوگ و موجودی</button><button className={tab==="orders"?"active":""} onClick={()=>setTab("orders")}><Truck size={17}/>سفارش‌های ورودی <b>{activeOrders.length}</b></button></div>
   {tab==="catalog"?<section className="do-panel"><div className="do-panel-head"><div><h2>کاتالوگ شرکت پخش</h2><p>قیمت، موجودی قابل فروش و حداقل مقدار سفارش را مدیریت کن.</p></div><button className="do-primary" onClick={()=>openModal("product")}><Plus size={17}/>افزودن کالا</button></div>
    <label className="do-search"><Search size={17}/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="جست‌وجوی کالا یا SKU"/></label>
    <div className="do-table-wrap"><table className="do-table"><thead><tr><th>کالا</th><th>قیمت فروش</th><th>موجودی</th><th>رزروشده</th><th>قابل فروش</th><th>عملیات</th></tr></thead><tbody>
     {visibleProducts.map(p=><tr key={p.id}><td><b>{p.catalog_item_detail?.name}</b><small>{p.sku} · {p.package_label||p.catalog_item_detail?.base_unit}</small></td><td>{money(Number(p.price))}<button className="do-link" onClick={()=>openModal("price",p)}>تاریخچه قیمت</button></td><td>{Number(p.stock_quantity).toLocaleString("fa-IR")}</td><td>{Number(p.reserved_quantity).toLocaleString("fa-IR")}</td><td><strong className={Number(p.available_quantity)<=Number(p.low_stock_threshold)?"is-low":""}>{Number(p.available_quantity).toLocaleString("fa-IR")}</strong></td><td><button className="do-outline" onClick={()=>openModal("stock",p)}>اصلاح موجودی</button><button className="do-outline" onClick={()=>openModal("product",p)}>ویرایش</button></td></tr>)}
     {!visibleProducts.length&&<tr><td colSpan={6} className="do-empty">کالایی برای نمایش وجود ندارد.</td></tr>}
    </tbody></table></div>
   </section>:<section className="do-panel"><div className="do-panel-head"><div><h2>سفارش‌های دریافتی</h2><p>هر تغییر وضعیت در تاریخچه سفارش ثبت می‌شود و موجودی نیز متناسب با آن به‌روزرسانی می‌شود.</p></div></div>
    <div className="do-orders">{orders.map(o=><article className="do-order" key={o.id}><div className="do-order-top"><div><b>{o.order_number}</b><span>{o.cafe_name}</span><small>{new Date(o.created_at).toLocaleString("fa-IR")}</small></div><div><strong>{money(Number(o.total))}</strong><span className={"do-status "+o.status}>{states[o.status]||o.status}</span></div></div>
     <div className="do-order-items">{o.items.map((it,i)=><span key={i}>{it.product_name} × {Number(it.quantity).toLocaleString("fa-IR")}</span>)}</div>
     <div className="do-timeline">{o.events?.map((ev,i)=><span key={i}><i/>{states[ev.to_status]||ev.to_status}</span>)}</div>
     <div className="do-order-actions">{next[o.status]&&<button className="do-primary" disabled={busy===o.id} onClick={()=>void changeOrder(o,next[o.status])}>{transitions[next[o.status]]}<ArrowLeft size={15}/></button>}{["pending","accepted","processing"].includes(o.status)&&<button className="do-danger" disabled={busy===o.id} onClick={()=>void changeOrder(o,"cancelled")}>لغو سفارش</button>}</div>
    </article>)}{!orders.length&&<div className="do-empty">هنوز سفارش جدیدی ثبت نشده است.</div>}</div>
   </section>}
  </>}
  {modal&&<div className="do-overlay" onMouseDown={e=>{if(e.target===e.currentTarget)setModal(null);}}><section className="do-modal"><header><div><span className="do-eyebrow">CATALOG CONTROL</span><h2>{modal.type==="stock"?"اصلاح موجودی":modal.type==="price"?"تاریخچه قیمت":"اطلاعات کالا"}</h2></div><button onClick={()=>setModal(null)}><X/></button></header>
   {modal.type==="price"?<div className="do-history">{modal.product?.id&&<PriceHistory productId={modal.product.id}/>}</div>:modal.type==="stock"?<>
    <p className="do-modal-hint">موجودی فعلی: {modal.product?.stock_quantity} · رزروشده: {modal.product?.reserved_quantity}</p><label>تغییر موجودی (+ ورود / − خروج)<input value={form.delta} onChange={e=>setForm({...form,delta:e.target.value})} placeholder="مثلاً 12 یا -3"/></label><label>علت اصلاح<input value={form.note} onChange={e=>setForm({...form,note:e.target.value})} placeholder="رسید خرید، ضایعات، اصلاح انبار…"/></label>
   </>:<>
    <label>آیتم کاتالوگ<select value={form.catalog_item} onChange={e=>setForm({...form,catalog_item:e.target.value})}><option value="">انتخاب محصول مرجع</option>{catalog.map(c=><option key={c.id} value={c.id}>{c.name} · {c.base_unit}</option>)}</select></label>
    <label>SKU<input value={form.sku} onChange={e=>setForm({...form,sku:e.target.value})}/></label><label>بسته‌بندی<input value={form.package_label} onChange={e=>setForm({...form,package_label:e.target.value})} placeholder="مثلاً بسته ۱ کیلوگرمی"/></label><label>مقدار در هر بسته (واحد پایه کاتالوگ)<input inputMode="decimal" value={form.base_quantity} onChange={e=>setForm({...form,base_quantity:e.target.value})}/></label>
    <div className="do-form-grid"><label>قیمت فروش<input inputMode="decimal" value={form.price} onChange={e=>setForm({...form,price:e.target.value})}/></label><label>موجودی اولیه<input inputMode="decimal" value={form.stock_quantity} onChange={e=>setForm({...form,stock_quantity:e.target.value})}/></label><label>حداقل سفارش<input inputMode="decimal" value={form.minimum_order_quantity} onChange={e=>setForm({...form,minimum_order_quantity:e.target.value})}/></label><label>آستانه هشدار<input inputMode="decimal" value={form.low_stock_threshold} onChange={e=>setForm({...form,low_stock_threshold:e.target.value})}/></label></div>
   </>}
   {modal.type!=="price"&&<footer><button className="do-outline" onClick={()=>setModal(null)}>انصراف</button><button className="do-primary" onClick={()=>void runModalAction()}><Check size={16}/>ذخیره تغییرات</button></footer>}
  </section></div>}
 </main>;
}

function PriceHistory({productId}:{productId:number}){
 const [rows,setRows]=useState<Array<{previous_price:string|number;new_price:string|number;effective_at:string;changed_by_name:string;note:string}>>([]);
 const [error,setError]=useState("");
 useEffect(()=>{void cafeApiFetch("/commerce/distributor/products/"+productId+"/price-history/").then(async r=>{if(!r.ok)throw new Error("تاریخچه قیمت دریافت نشد");setRows(await r.json());}).catch(e=>setError(e.message));},[productId]);
 if(error)return <p>{error}</p>;
 if(!rows.length)return <p>هنوز تغییری برای قیمت ثبت نشده است.</p>;
 return <div>{rows.map((r,i)=><p key={i}>{money(Number(r.previous_price))} ← {money(Number(r.new_price))} · {new Date(r.effective_at).toLocaleDateString("fa-IR")} · {r.changed_by_name}</p>)}</div>;
}
