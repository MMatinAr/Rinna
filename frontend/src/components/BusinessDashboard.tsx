import { useCallback, useEffect, useState } from "react";
import { Activity, Boxes, Building2, ClipboardList, MapPin, Package, Truck, Wallet } from "lucide-react";
import { notifyError, notifySuccess, confirmAction } from "../utils/alerts";
import {
  attachMyDistributor,
  createMyProduct,
  deleteMyProduct,
  fetchMyBusinesses,
  fetchMyDistributors,
  fetchMyOrders,
  fetchMyProducts,
  fetchPublicDistributors,
  isWholesaleLoggedIn,
  removeMyDistributor,
  setMyOrderStatus,
  updateMyBusiness,
  updateMyProduct,
  type ApiBusiness,
  type ApiBusinessDistributor,
  type ApiBusinessInput,
  type ApiDistributor,
  type ApiOrder,
  type ApiProduct,
  type ApiProductInput
} from "../services/wholesaleApi";

type Section = "overview" | "products" | "orders" | "network" | "profile";
type ProductDraft = { name: string; sku: string; category: string; unit: string; description: string; base_price: string; moq: string; stock: string; shipping_cost: string; free_shipping_from: string; delivery_days: string; valid_until: string; tiers: string };
const emptyProductDraft: ProductDraft = { name: "", sku: "", category: "", unit: "", description: "", base_price: "", moq: "1", stock: "0", shipping_cost: "0", free_shipping_from: "0", delivery_days: "2", valid_until: "", tiers: "" };
const labels: Record<Section,string> = { overview:"نمای کلی", products:"محصولات", orders:"سفارش‌ها", network:"شبکه توزیع", profile:"اطلاعات کسب‌وکار" };
const fa = (n:number) => new Intl.NumberFormat("fa-IR").format(n);
const money = (n:number) => fa(Math.round(n)) + " تومان";
const statusLabel:Record<string,string> = { pending:"در انتظار تأیید", accepted:"تأیید شده", processing:"در حال آماده‌سازی", shipped:"ارسال شده", delivered:"تحویل شده", cancelled:"لغو شده" };
const businessStatusLabel:Record<string,string> = { pending:"در انتظار بررسی", approved:"تأییدشده", rejected:"ردشده", suspended:"تعلیق‌شده" };
const toEnglishDigits = (value:string) => value.replace(/[۰-۹]/g, d => String("۰۱۲۳۴۵۶۷۸۹".indexOf(d))).replace(/[٠-٩]/g, d => String("٠١٢٣٤٥٦٧٨٩".indexOf(d)));
const toNumber = (value:string, fallback = 0) => { const n = Number(toEnglishDigits(value).replace(/[\s٬,،]/g, "")); return Number.isFinite(n) ? n : fallback; };
const splitList = (value:string) => value.split(/[،,\n]/).map(v => v.trim()).filter(Boolean);
const parseTiers = (value:string) => splitList(value).map(row => { const parts = row.split(/[:=]/); const min = Math.round(toNumber(parts[0] || "0")), price = Math.round(toNumber(parts[1] || "0")); return { min, price }; }).filter(row => row.min > 0 && row.price > 0);
const tiersText = (product:ApiProduct) => (product.price_tiers || []).map(t => `${t.min}:${t.price}`).join("، ");

export default function BusinessDashboard() {
  const rawId = window.location.pathname.split("/").filter(Boolean)[1] || "";
  const businessId = Number(rawId);
  const [loggedIn] = useState(isWholesaleLoggedIn);
  const [business,setBusiness] = useState<ApiBusiness|null>(null);
  const [products,setProducts] = useState<ApiProduct[]>([]);
  const [orders,setOrders] = useState<ApiOrder[]>([]);
  const [distributors,setDistributors] = useState<ApiBusinessDistributor[]>([]);
  const [availableDistributors,setAvailableDistributors] = useState<ApiDistributor[]>([]);
  const [section,setSection] = useState<Section>("overview");
  const [loading,setLoading] = useState(true);
  const [error,setError] = useState("");
  const [busy,setBusy] = useState(false);
  const [productDraft,setProductDraft] = useState<ProductDraft>(emptyProductDraft);
  const [editingProductId,setEditingProductId] = useState<number|null>(null);
  const [showProductForm,setShowProductForm] = useState(false);
  const [productImage,setProductImage] = useState<File | null>(null);
  const [productImagePreview,setProductImagePreview] = useState("");
  const [profileDraft,setProfileDraft] = useState<Record<string,string>>({});
  const [distributorDraft,setDistributorDraft] = useState({ distributor: "", estimated_days: "2" });

  const load = useCallback(async()=>{
    if(!isWholesaleLoggedIn()){setLoading(false);return;}
    if(!Number.isFinite(businessId)||businessId<=0){setError("شناسه کسب‌وکار معتبر نیست.");setLoading(false);return;}
    setLoading(true);setError("");
    try{
      const owned = await fetchMyBusinesses();
      const current = owned.find(item => item.id === businessId) || null;
      if(!current){setBusiness(null);setError("این کسب‌وکار پیدا نشد یا به حساب شما متصل نیست.");return;}
      setBusiness(current);
      setProfileDraft({
        name: current.name, type: current.type, city: current.city,
        service_cities: (current.service_cities || []).join("، "), areas: (current.areas || []).join("، "),
        description: current.description || "", delivery_mode: current.delivery_mode,
        phone: current.phone || "", owner_name: current.owner_name || "", contact_email: current.contact_email || "",
        registration_number: current.registration_number || "", national_id: current.national_id || "",
        address: current.address || "", website: current.website || ""
      });
      const [productRows, orderRows, linkRows, allDistributors] = await Promise.all([
        fetchMyProducts(businessId), fetchMyOrders(businessId), fetchMyDistributors(businessId), fetchPublicDistributors()
      ]);
      setProducts(productRows);setOrders(orderRows);setDistributors(linkRows);setAvailableDistributors(allDistributors);
    }catch(err){setError(err instanceof Error ? err.message : "دریافت اطلاعات کسب‌وکار ناموفق بود.");}
    finally{setLoading(false);}
  },[businessId]);
  useEffect(()=>{void load();},[load]);

  if(!loggedIn) return <main className="business-workspace" dir="rtl"><section className="business-workspace-empty"><Building2 size={30}/><h1>ورود به حساب لازم است</h1><p>پنل کسب‌وکار به حساب کاربری مدیر آن متصل است.</p><a href="/login">ورود به حساب</a></section></main>;
  if(loading) return <main className="business-workspace" dir="rtl"><section className="business-workspace-empty"><Activity size={30}/><h1>در حال دریافت اطلاعات کسب‌وکار…</h1></section></main>;
  if(!business) return <main className="business-workspace" dir="rtl"><section className="business-workspace-empty"><Building2 size={30}/><h1>کسب‌وکار پیدا نشد</h1><p>{error||"شناسه این فضای کاری به حساب شما متصل نیست."}</p><a href="/">بازگشت به RINNA</a></section></main>;

  const activeProducts = products.filter(item => item.active).length;
  const stats=[{label:"محصولات فعال",value:activeProducts,icon:Package},{label:"سفارش‌های ثبت‌شده",value:orders.length,icon:ClipboardList},{label:"پخش‌کننده‌های متصل",value:distributors.filter(d=>d.is_active).length,icon:Truck}];

  const startNewProduct = () => { setEditingProductId(null); setProductDraft(emptyProductDraft); setProductImage(null); setProductImagePreview(""); setShowProductForm(true); };
  const startEditProduct = (product:ApiProduct) => {
    setEditingProductId(product.id);
    setProductDraft({
      name: product.name, sku: product.sku || "", category: product.category, unit: product.unit,
      description: product.description || "",
      base_price: String(product.base_price), moq: String(product.moq), stock: String(product.stock),
      shipping_cost: String(product.shipping_cost), free_shipping_from: String(product.free_shipping_from),
      delivery_days: String(product.delivery_days), valid_until: product.valid_until || "", tiers: tiersText(product)
    });
    setProductImage(null);
    setProductImagePreview(product.image_url || "");
    setShowProductForm(true);
  };
  const saveProduct = async (event:React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if(!productDraft.name.trim() || !productDraft.category.trim() || !productDraft.unit.trim() || toNumber(productDraft.base_price) <= 0){
      void notifyError("اطلاعات محصول ناقص است","نام، دسته‌بندی، واحد فروش و قیمت پایه را وارد کنید.");return;
    }
    const tiers = parseTiers(productDraft.tiers);
    const input: ApiProductInput = {
      business: businessId, name: productDraft.name.trim(), sku: productDraft.sku.trim(), category: productDraft.category.trim(), unit: productDraft.unit.trim(),
      description: productDraft.description.trim(),
      base_price: Math.round(toNumber(productDraft.base_price)), moq: Math.max(1, Math.round(toNumber(productDraft.moq, 1))), stock: Math.max(0, Math.round(toNumber(productDraft.stock))),
      shipping_cost: Math.max(0, Math.round(toNumber(productDraft.shipping_cost))), free_shipping_from: Math.max(0, Math.round(toNumber(productDraft.free_shipping_from))),
      delivery_days: Math.max(1, Math.round(toNumber(productDraft.delivery_days, 1))), price_tiers: tiers,
      valid_until: productDraft.valid_until || null
    };
    if (productImage) input.image = productImage;
    setBusy(true);
    try{
      if(editingProductId) await updateMyProduct(editingProductId, input);
      else await createMyProduct(input);
      setShowProductForm(false);setEditingProductId(null);setProductDraft(emptyProductDraft);setProductImage(null);setProductImagePreview("");
      await load();void notifySuccess(editingProductId ? "محصول ویرایش شد" : "محصول جدید ثبت شد");
    }catch(err){void notifyError("ذخیره محصول ناموفق بود", err instanceof Error ? err.message : "");}
    finally{setBusy(false);}
  };
  const toggleProduct = async (product:ApiProduct) => {
    if(product.active && !await confirmAction({title:"غیرفعال‌کردن محصول؟",text:"محصول «"+product.name+"» از بازار پنهان می‌شود و سفارش جدیدی برای آن ثبت نخواهد شد.",confirmText:"بله، غیرفعال کن",danger:true}))return;
    setBusy(true);
    try{await updateMyProduct(product.id,{active:!product.active});await load();void notifySuccess(product.active?"محصول غیرفعال شد":"محصول دوباره فعال شد");}
    catch(err){void notifyError("تغییر وضعیت محصول ناموفق بود", err instanceof Error ? err.message : "");}
    finally{setBusy(false);}
  };
  const removeProduct = async (product:ApiProduct) => {
    if(!await confirmAction({title:"حذف محصول؟",text:"محصول «"+product.name+"» از کاتالوگ شما غیرفعال می‌شود.",confirmText:"بله، حذف کن",danger:true}))return;
    setBusy(true);
    try{await deleteMyProduct(product.id);await load();void notifySuccess("محصول حذف شد");}
    catch(err){void notifyError("حذف محصول ناموفق بود", err instanceof Error ? err.message : "");}
    finally{setBusy(false);}
  };
  const changeOrderStatus = async (order:ApiOrder, status:string) => {
    if(status==="cancelled" && !await confirmAction({title:"لغو سفارش؟",text:"سفارش "+order.order_number+" لغو می‌شود و موجودی کالاها برمی‌گردد. ادامه می‌دهی؟",confirmText:"بله، لغو کن",danger:true}))return;
    setBusy(true);
    try{await setMyOrderStatus(order.id, status);await load();void notifySuccess("وضعیت سفارش ذخیره شد");}
    catch(err){void notifyError("تغییر وضعیت سفارش ناموفق بود", err instanceof Error ? err.message : "");}
    finally{setBusy(false);}
  };
  const saveProfile = async (event:React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if(!profileDraft.name?.trim() || !profileDraft.city?.trim()){
      void notifyError("اطلاعات کسب‌وکار ناقص است","نام کسب‌وکار و شهر را وارد کنید.");return;
    }
    const input: ApiBusinessInput = {
      name: profileDraft.name.trim(), type: profileDraft.type as "corporate"|"local", city: profileDraft.city.trim(),
      service_cities: splitList(profileDraft.service_cities || ""), areas: splitList(profileDraft.areas || ""),
      description: (profileDraft.description || "").trim(), delivery_mode: profileDraft.delivery_mode as "network"|"self"|"courier",
      phone: (profileDraft.phone || "").trim(), owner_name: (profileDraft.owner_name || "").trim(), contact_email: (profileDraft.contact_email || "").trim(),
      registration_number: (profileDraft.registration_number || "").trim(), national_id: (profileDraft.national_id || "").trim(),
      address: (profileDraft.address || "").trim(), website: (profileDraft.website || "").trim()
    };
    setBusy(true);
    try{await updateMyBusiness(businessId, input);await load();void notifySuccess("اطلاعات کسب‌وکار ذخیره شد");}
    catch(err){void notifyError("ذخیره اطلاعات کسب‌وکار ناموفق بود", err instanceof Error ? err.message : "");}
    finally{setBusy(false);}
  };
  const addDistributor = async (event:React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if(!distributorDraft.distributor){void notifyError("شرکت پخش انتخاب نشده","یکی از شرکت‌های پخش فعال را انتخاب کنید.");return;}
    setBusy(true);
    try{await attachMyDistributor(businessId, Number(distributorDraft.distributor), Math.max(1, Math.round(toNumber(distributorDraft.estimated_days, 2))));setDistributorDraft({distributor:"",estimated_days:"2"});await load();void notifySuccess("شرکت پخش به شبکه متصل شد");}
    catch(err){void notifyError("اتصال شرکت پخش ناموفق بود", err instanceof Error ? err.message : "");}
    finally{setBusy(false);}
  };
  const removeDistributor = async (link:ApiBusinessDistributor) => {
    if(!await confirmAction({title:"حذف شرکت پخش از شبکه؟",text:"«"+link.distributor_name+"» از شبکه توزیع این کسب‌وکار حذف می‌شود.",confirmText:"بله، حذف کن",danger:true}))return;
    setBusy(true);
    try{await removeMyDistributor(link.id);await load();void notifySuccess("شرکت پخش از شبکه حذف شد");}
    catch(err){void notifyError("حذف شرکت پخش ناموفق بود", err instanceof Error ? err.message : "");}
    finally{setBusy(false);}
  };
  const linkedIds = new Set(distributors.map(link => link.distributor));
  const selectableDistributors = availableDistributors.filter(item => !linkedIds.has(item.id));

  return <div className="business-workspace" dir="rtl">
    <aside className="business-workspace-sidebar">
      <a className="business-workspace-brand" href="/"><span>R</span><b>RINNA <small>BUSINESS PORTAL</small></b></a>
      <div className="business-workspace-company"><span><Building2 size={20}/></span><div><b>{business.name}</b><small>{business.type==="corporate"?"حساب شرکتی / کارخانه":"فروشنده محلی"}</small></div></div>
      <nav>{(Object.keys(labels) as Section[]).map(key=><button key={key} className={section===key?"active":""} onClick={()=>setSection(key)}>{key==="overview"?<Activity size={17}/>:key==="products"?<Package size={17}/>:key==="orders"?<ClipboardList size={17}/>:key==="network"?<Truck size={17}/>:<Building2 size={17}/>}<span>{labels[key]}</span></button>)}</nav>
      <a className="business-workspace-home" href="/">بازگشت به وب‌سایت</a>
    </aside>
    <main className="business-workspace-main">
      <header><div><small>RINNA / BUSINESS WORKSPACE</small><h1>{labels[section]}</h1><p>{business.name} · {business.city}</p></div><span className="business-workspace-status">{business.active ? (business.status==="approved" ? "فعال" : businessStatusLabel[business.status]||business.status) : "غیرفعال"}</span></header>
      {business.status!=="approved" && <div className="business-workspace-warning">وضعیت این کسب‌وکار «{businessStatusLabel[business.status]||business.status}» است؛ تا تأیید مدیر، محصولات آن در بازار عمده نمایش داده نمی‌شود.</div>}
      {business.status==="approved" && !business.active && <div className="business-workspace-warning">این کسب‌وکار توسط مدیر غیرفعال شده است و فعلاً در بازار عمده دیده نمی‌شود.</div>}
      {section==="overview"&&<>
        <section className="business-workspace-stats">{stats.map(item=><article key={item.label}><item.icon size={19}/><small>{item.label}</small><b>{fa(item.value)}</b></article>)}</section>
        <section className="business-workspace-card"><h2>خلاصه کسب‌وکار</h2><div className="business-workspace-details"><span>نام کسب‌وکار</span><b>{business.name}</b><span>نوع حساب</span><b>{business.type==="corporate"?"شرکتی":"محلی"}</b><span>شهر اصلی</span><b>{business.city}</b><span>شماره تماس</span><b>{business.phone||"ثبت نشده"}</b><span>وضعیت حساب</span><b>{business.active?"فعال":"غیرفعال"}</b><span>امتیاز خریداران</span><b>{business.rating_count ? `${Number(business.rating_average).toLocaleString("fa-IR")} از ۵ · ${fa(business.rating_count)} نظر` : "هنوز امتیازی ثبت نشده"}</b><span>فروشنده‌های موردعلاقه</span><b>{business.reviews?.[0]?.comment || "—"}</b></div></section>
      </>}
      {section==="products"&&<section className="business-workspace-card">
        <div style={{display:"flex",justifyContent:"space-between",alignItems:"center",gap:10,marginBottom:10}}><h2 style={{margin:0}}>کاتالوگ محصولات</h2><button className="admin-export-btn" onClick={startNewProduct}>ثبت محصول جدید</button></div>
        {products.length?products.map(item=><div className="business-workspace-row" key={item.id}><span><b>{item.name}{!item.active?" (غیرفعال)":""}</b><small>{item.category} · {item.unit} · حداقل {fa(item.moq)} · موجودی {fa(item.stock)}</small></span><span style={{display:"flex",alignItems:"center",gap:8,flexWrap:"wrap"}}><strong>{money(item.base_price)}</strong><button className="admin-row-action" disabled={busy} onClick={()=>startEditProduct(item)}>ویرایش</button><button className="admin-row-action" disabled={busy} onClick={()=>void toggleProduct(item)}>{item.active?"غیرفعال‌سازی":"فعال‌سازی"}</button><button className="admin-row-action danger" disabled={busy} onClick={()=>void removeProduct(item)}>حذف</button></span></div>):<p>هنوز محصولی برای این کسب‌وکار ثبت نشده است.</p>}
        {showProductForm&&<form style={{marginTop:16}} onSubmit={saveProduct}>
          <div className="admin-panel-head"><div><h3>{editingProductId?"ویرایش محصول":"ثبت محصول جدید"}</h3><p>قیمت به تومان و موجودی بر حسب واحد فروش است.</p></div></div>
          <div className="admin-business-grid">
            <label>نام محصول *<input value={productDraft.name} onChange={e=>setProductDraft(v=>({...v,name:e.target.value}))} required/></label>
            <label>کد کالا<input value={productDraft.sku} onChange={e=>setProductDraft(v=>({...v,sku:e.target.value}))}/></label>
            <label>دسته‌بندی *<input value={productDraft.category} onChange={e=>setProductDraft(v=>({...v,category:e.target.value}))} required/></label>
            <label>واحد فروش *<input value={productDraft.unit} onChange={e=>setProductDraft(v=>({...v,unit:e.target.value}))} placeholder="مثلاً بسته ۱ کیلوگرمی" required/></label>
            <label>قیمت پایه (تومان) *<input inputMode="numeric" value={productDraft.base_price} onChange={e=>setProductDraft(v=>({...v,base_price:e.target.value}))} required/></label>
            <label>حداقل سفارش<input inputMode="numeric" value={productDraft.moq} onChange={e=>setProductDraft(v=>({...v,moq:e.target.value}))}/></label>
            <label>موجودی<input inputMode="numeric" value={productDraft.stock} onChange={e=>setProductDraft(v=>({...v,stock:e.target.value}))}/></label>
            <label>هزینه ارسال (تومان)<input inputMode="numeric" value={productDraft.shipping_cost} onChange={e=>setProductDraft(v=>({...v,shipping_cost:e.target.value}))}/></label>
            <label>ارسال رایگان از مبلغ (تومان)<input inputMode="numeric" value={productDraft.free_shipping_from} onChange={e=>setProductDraft(v=>({...v,free_shipping_from:e.target.value}))}/></label>
            <label>مدت تحویل (روز)<input inputMode="numeric" value={productDraft.delivery_days} onChange={e=>setProductDraft(v=>({...v,delivery_days:e.target.value}))}/></label>
            <label>قیمت پلکانی<input value={productDraft.tiers} onChange={e=>setProductDraft(v=>({...v,tiers:e.target.value}))} placeholder="مثلاً 10:95000، 25:92000"/></label>
            <label>اعتبار قیمت تا<input type="date" value={productDraft.valid_until} onChange={e=>setProductDraft(v=>({...v,valid_until:e.target.value}))}/></label>
            <label className="wide">تصویر محصول<input type="file" accept="image/*" onChange={e=>{const file=e.target.files?.[0]||null;setProductImage(file);if(!file){setProductImagePreview(editingProductId?(products.find(p=>p.id===editingProductId)?.image_url||""):"");return;}const reader=new FileReader();reader.onload=()=>setProductImagePreview(typeof reader.result==="string"?reader.result:"");reader.readAsDataURL(file);}}/>{productImagePreview&&<img className="admin-product-image" src={productImagePreview} alt="پیش‌نمایش تصویر محصول"/>}</label>
            <label className="wide">توضیحات<textarea rows={3} value={productDraft.description} onChange={e=>setProductDraft(v=>({...v,description:e.target.value}))}/></label>
          </div>
          <div className="admin-business-actions"><button className="admin-export-btn" type="submit" disabled={busy}>{editingProductId?"ذخیره تغییرات":"ثبت محصول"}</button><button type="button" className="admin-row-action" onClick={()=>{setShowProductForm(false);setEditingProductId(null);}}>بستن فرم</button></div>
        </form>}
      </section>}
      {section==="orders"&&<section className="business-workspace-card">
        <h2>سفارش‌ها</h2>
        {orders.length?orders.map(order=><div className="business-workspace-row" key={order.id}>
          <span><b>سفارش {order.order_number}</b><small>{order.buyer_name} · {order.buyer_phone} · {order.city}{order.area?" · "+order.area:""}</small><small>{order.items.map(item=>`${item.product_name} × ${fa(item.quantity)} ${item.unit}`).join("، ")}</small><small>{order.address}{order.distributor_name?` · پخش‌کننده: ${order.distributor_name}`:""}</small></span>
          <span style={{display:"flex",alignItems:"center",gap:8,flexWrap:"wrap"}}>
            <strong>{money(order.total)}</strong>
            <span className={order.status==="cancelled"?"admin-pill-muted":"admin-pill-ok"}>{statusLabel[order.status]||order.status}</span>
            {order.status==="pending"&&<><button className="admin-row-action" disabled={busy} onClick={()=>void changeOrderStatus(order,"accepted")}>تأیید سفارش</button><button className="admin-row-action danger" disabled={busy} onClick={()=>void changeOrderStatus(order,"cancelled")}>لغو</button></>}
            {order.status==="accepted"&&<><button className="admin-row-action" disabled={busy} onClick={()=>void changeOrderStatus(order,"processing")}>شروع آماده‌سازی</button><button className="admin-row-action danger" disabled={busy} onClick={()=>void changeOrderStatus(order,"cancelled")}>لغو</button></>}
            {order.status==="processing"&&<button className="admin-row-action" disabled={busy} onClick={()=>void changeOrderStatus(order,"shipped")}>ارسال شد</button>}
            {order.status==="shipped"&&<button className="admin-row-action" disabled={busy} onClick={()=>void changeOrderStatus(order,"delivered")}>تحویل شد</button>}
          </span>
        </div>):<p>هنوز سفارشی برای این کسب‌وکار ثبت نشده است.</p>}
      </section>}
      {section==="network"&&<section className="business-workspace-card">
        <h2>شبکه توزیع</h2>
        {distributors.length?distributors.map(link=><div className="business-workspace-row" key={link.id}><span><b>{link.distributor_name}</b><small>{link.distributor_city} · {link.distributor_phone||"بدون شماره تماس"} · تحویل حدود {fa(link.estimated_days)} روز</small></span><span style={{display:"flex",alignItems:"center",gap:8}}><strong>{link.is_active&&link.distributor_status==="active"?"فعال":"غیرفعال"}</strong><button className="admin-row-action danger" disabled={busy} onClick={()=>void removeDistributor(link)}>حذف</button></span></div>):<p>هنوز شرکت پخشی به شبکه این کسب‌وکار متصل نشده است. برای روش ارسال «شبکه پخش»، حداقل یک شرکت پخش فعال وصل کنید.</p>}
        <form onSubmit={addDistributor} style={{marginTop:14}}>
          <div className="admin-business-grid">
            <label>شرکت پخش فعال<select value={distributorDraft.distributor} onChange={e=>setDistributorDraft(v=>({...v,distributor:e.target.value}))}><option value="">انتخاب کنید</option>{selectableDistributors.map(item=><option key={item.id} value={item.id}>{item.name} · {item.city}</option>)}</select></label>
            <label>مدت تخمینی تحویل (روز)<input inputMode="numeric" value={distributorDraft.estimated_days} onChange={e=>setDistributorDraft(v=>({...v,estimated_days:e.target.value}))}/></label>
          </div>
          <div className="admin-business-actions"><button className="admin-export-btn" type="submit" disabled={busy||!selectableDistributors.length}>اتصال شرکت پخش</button>{!selectableDistributors.length&&<small>شرکت پخش فعال دیگری برای اتصال موجود نیست.</small>}</div>
        </form>
      </section>}
      {section==="profile"&&<section className="business-workspace-card">
        <h2>اطلاعات کسب‌وکار</h2>
        <form onSubmit={saveProfile}>
          <div className="admin-business-grid">
            <label>نام کسب‌وکار *<input value={profileDraft.name||""} onChange={e=>setProfileDraft(v=>({...v,name:e.target.value}))} required/></label>
            <label>نوع کسب‌وکار<select value={profileDraft.type||"local"} onChange={e=>setProfileDraft(v=>({...v,type:e.target.value}))}><option value="corporate">شرکتی / کارخانه</option><option value="local">فروشنده محلی</option></select></label>
            <label>شهر اصلی *<input value={profileDraft.city||""} onChange={e=>setProfileDraft(v=>({...v,city:e.target.value}))} required/></label>
            <label>روش تحویل<select value={profileDraft.delivery_mode||"self"} onChange={e=>setProfileDraft(v=>({...v,delivery_mode:e.target.value}))}><option value="self">ارسال توسط خود فروشنده</option><option value="courier">ارسال با پیک</option><option value="network">شبکه پخش اختصاصی</option></select></label>
            <label>شهرهای تحت پوشش<input value={profileDraft.service_cities||""} onChange={e=>setProfileDraft(v=>({...v,service_cities:e.target.value}))} placeholder="تهران، کرج"/></label>
            <label>مناطق<input value={profileDraft.areas||""} onChange={e=>setProfileDraft(v=>({...v,areas:e.target.value}))} placeholder="غرب تهران، مرکز تهران"/></label>
            <label>نام مدیر<input value={profileDraft.owner_name||""} onChange={e=>setProfileDraft(v=>({...v,owner_name:e.target.value}))}/></label>
            <label>شماره تماس<input value={profileDraft.phone||""} onChange={e=>setProfileDraft(v=>({...v,phone:e.target.value}))}/></label>
            <label>ایمیل<input type="email" value={profileDraft.contact_email||""} onChange={e=>setProfileDraft(v=>({...v,contact_email:e.target.value}))}/></label>
            <label>شماره ثبت<input value={profileDraft.registration_number||""} onChange={e=>setProfileDraft(v=>({...v,registration_number:e.target.value}))}/></label>
            <label>شناسه ملی<input value={profileDraft.national_id||""} onChange={e=>setProfileDraft(v=>({...v,national_id:e.target.value}))}/></label>
            <label>وب‌سایت<input value={profileDraft.website||""} onChange={e=>setProfileDraft(v=>({...v,website:e.target.value}))}/></label>
            <label className="wide">نشانی<input value={profileDraft.address||""} onChange={e=>setProfileDraft(v=>({...v,address:e.target.value}))}/></label>
            <label className="wide">توضیحات<textarea rows={3} value={profileDraft.description||""} onChange={e=>setProfileDraft(v=>({...v,description:e.target.value}))}/></label>
          </div>
          <div className="admin-business-actions"><button className="admin-export-btn" type="submit" disabled={busy}>ذخیره اطلاعات کسب‌وکار</button></div>
        </form>
      </section>}
    </main>
  </div>;
}
