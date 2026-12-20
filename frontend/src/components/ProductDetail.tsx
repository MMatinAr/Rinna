import { ArrowRight, Check, Heart, MapPin, Package, ShieldCheck, ShoppingCart, Star, Truck } from "lucide-react";
import { useEffect, useState } from "react";
import Navbar from "./Navbar";
import Footer from "./Footer";
import { addWholesaleCartItem, fetchPublicBusiness, fetchPublicProduct, isWholesaleLoggedIn, type ApiBusiness, type ApiProduct } from "../services/wholesaleApi";
import { notifyError, notifySuccess } from "../utils/alerts";

const money=(value:number)=>Math.round(value).toLocaleString("fa-IR")+" تومان";
const FAVORITES_KEY="rinna-favorite-sellers";

export default function ProductDetail() {
  const key=decodeURIComponent(window.location.pathname.split("/").filter(Boolean).pop()||"");
  const [product,setProduct]=useState<ApiProduct|null>(null);
  const [seller,setSeller]=useState<ApiBusiness|null>(null);
  const [loading,setLoading]=useState(true);
  const [quantity,setQuantity]=useState(1);
  const [busy,setBusy]=useState(false);
  const [toast,setToast]=useState("");
  const [favoriteIds,setFavoriteIds]=useState<string[]>(()=>{try{const value=JSON.parse(localStorage.getItem(FAVORITES_KEY)||"[]");return Array.isArray(value)?value.map(String):[];}catch{return [];}});
  const [city,setCity]=useState(()=>localStorage.getItem("rinna-selected-city")||"تهران");
  useEffect(()=>{const syncCity=(event:Event)=>setCity((event as CustomEvent<string>).detail||localStorage.getItem("rinna-selected-city")||"تهران");window.addEventListener("rinna-city-updated",syncCity);window.addEventListener("storage",syncCity);return()=>{window.removeEventListener("rinna-city-updated",syncCity);window.removeEventListener("storage",syncCity);};},[]);
  useEffect(()=>{let active=true;(async()=>{
    setLoading(true);setProduct(null);setSeller(null);
    if(!/^\d+$/.test(key)){setLoading(false);return;}
    try{
      const item=await fetchPublicProduct(key);
      if(!active)return;
      setProduct(item);
      setQuantity(Math.max(1,item.moq||1));
      try{const business=await fetchPublicBusiness(item.business);if(active)setSeller(business);}catch{if(active)setSeller(null);}
    }catch{if(active)setProduct(null);}
    finally{if(active)setLoading(false);}
  })();return()=>{active=false;};},[key]);
  const isFavorite=!!seller&&favoriteIds.includes(String(seller.id));
  const toggleFavorite=()=>{if(!seller)return;const sellerId=String(seller.id);const next=isFavorite?favoriteIds.filter(id=>id!==sellerId):[...favoriteIds,sellerId];setFavoriteIds(next);localStorage.setItem(FAVORITES_KEY,JSON.stringify(next));};
  const tiers=product?.price_tiers||[];
  const unitPrice=(qty:number)=>{
    if(!product)return 0;
    const matching=tiers.filter(tier=>qty>=tier.min).sort((a,b)=>b.min-a.min);
    return matching[0]?.price??product.base_price;
  };
  const price=unitPrice(quantity);
  const serviceCities=seller?.service_cities?.length?seller.service_cities:product?.business_service_cities||[];
  const deliveryMode=seller?.delivery_mode||product?.business_delivery_mode||"self";
  const canServe=!serviceCities.length||city==="تمام شهرها"||serviceCities.includes(city);
  const inStock=!!product&&product.stock>0;
  const ratingCount=seller?.rating_count||0;
  const ratingAverage=seller?.rating_average??0;
  const changeQuantity=(value:number)=>{
    const min=Math.max(1,product?.moq||1);
    const max=product&&product.stock>0?product.stock:Number.MAX_SAFE_INTEGER;
    setQuantity(Math.min(max,Math.max(min,Math.round(value)||min)));
  };
  const addToCart=async()=>{
    if(!product||busy)return;
    if(!canServe){void notifyError("ارسال به این شهر انجام نمی‌شود","این فروشنده در شهر انتخابی شما خدمات ارسال ندارد.");return;}
    if(!inStock){void notifyError("محصول موجود نیست","موجودی این محصول در حال حاضر صفر است.");return;}
    if(!isWholesaleLoggedIn()){void notifyError("ورود به حساب لازم است","برای افزودن کالا به سبد خرید ابتدا وارد حساب کاربری شوید.");return;}
    setBusy(true);
    try{
      await addWholesaleCartItem(product.id,quantity);
      void notifySuccess("محصول به سبد خرید اضافه شد");
      setToast("محصول به سبد خرید اضافه شد");
    }catch(error){void notifyError("افزودن به سبد خرید ناموفق بود",error instanceof Error?error.message:"");}
    finally{setBusy(false);}
  };
  return <><Navbar/><main className="product-detail-page" dir="rtl"><div className="product-detail-container">
    <a className="product-detail-back" href="/marketplace"><ArrowRight size={17}/> بازگشت به بازار عمده</a>
    {loading?<div className="product-detail-not-found"><Package size={42}/><h1>در حال دریافت اطلاعات محصول…</h1></div>:product?<><div className="product-detail-layout">
      <div className="product-detail-gallery"><div className="product-detail-media">{product.image_url?<img src={product.image_url} alt={product.name}/>:<div className="product-detail-no-image"><Package size={48}/><span>تصویر محصول در دسترس نیست</span></div>}</div></div>
      <section className="product-detail-info"><span className="eyebrow">بازار تأمین RINNA</span><span className="product-detail-category">{product.category}</span><h1>{product.name}</h1><p className="product-detail-pack">{product.unit} · کد کالا: {product.sku||"ثبت نشده"}</p><strong className="product-detail-price">{money(price)} <small>برای هر {product.unit}</small></strong>{product.description&&<p className="product-detail-description">{product.description}</p>}
        <div className="product-detail-seller"><div className="product-detail-seller-icon"><Package size={19}/></div><div><a href={"/sellers/"+product.business}>{product.business_name} <ArrowRight size={13}/></a><small>{product.business_type==="corporate"?"تولیدکننده با شبکه پخش اختصاصی":"فروشنده محلی"} · {product.business_city}</small><small className="product-detail-rating"><Star size={13}/>{ratingCount?Number(ratingAverage).toFixed(1):"بدون امتیاز"} · {ratingCount.toLocaleString("fa-IR")} نظر</small></div><button type="button" onClick={toggleFavorite} aria-label="افزودن فروشنده به علاقه‌مندی‌ها"><Heart size={18} fill={isFavorite?"currentColor":"none"}/></button></div>
        <div className="product-detail-facts"><div><ShieldCheck/><span>قیمت ثبت‌شده توسط فروشنده</span></div><div><Truck/><span>{deliveryMode==="network"?"ارسال با شبکه پخش اختصاصی فروشنده":deliveryMode==="courier"?"ارسال با پیک":"تحویل توسط خود فروشنده"}</span></div><div><MapPin/><span>{canServe?("قابل سفارش در "+(city==="تمام شهرها"?"شهرهای تحت پوشش":city)):("در شهر انتخابی شما ("+city+") ارسال ندارد")}</span></div><div><Package/><span>واحد فروش: {product.unit} · حداقل سفارش: {product.moq.toLocaleString("fa-IR")} · موجودی: {product.stock.toLocaleString("fa-IR")}</span></div></div>
        {tiers.length>0&&<section className="product-detail-tiers"><h3>قیمت پلکانی خرید عمده</h3>{tiers.slice().sort((a,b)=>a.min-b.min).map((tier,index)=><div key={index}><span>از {tier.min.toLocaleString("fa-IR")} واحد</span><b>{money(tier.price)}</b></div>)}</section>}
        <div className="product-detail-buy"><label>تعداد سفارش<input type="number" min={Math.max(1,product.moq)} max={product.stock>0?product.stock:undefined} value={quantity} onChange={event=>changeQuantity(Number(event.target.value)||1)}/></label><button type="button" className="product-detail-cta" disabled={!canServe||!inStock||busy} onClick={()=>void addToCart()}><ShoppingCart size={17}/> {inStock?"افزودن به سبد خرید":"ناموجود"}</button></div>
        {!inStock&&<p className="product-detail-note">این محصول در حال حاضر موجود نیست و امکان افزودن آن به سبد خرید وجود ندارد.</p>}
        {product.stock>0&&product.stock<product.moq&&<p className="product-detail-note">موجودی فعلی کمتر از حداقل سفارش است؛ برای سفارش با فروشنده هماهنگ شوید.</p>}
        {!canServe&&<p className="product-detail-note">این فروشنده در شهر انتخابی شما خدمات ندارد. شهر را از نوار بالای بازار تغییر بده یا «تمام شهرها» را انتخاب کن.</p>}
        {toast&&<div className="product-detail-toast"><Check size={15}/>{toast}<a href="/cart">مشاهده سبد خرید</a></div>}
      </section></div>
      <section className="product-detail-lower"><div><span className="eyebrow">جزئیات کالا</span><h2>مشخصات و شرایط تأمین</h2><p>{product.description||"اطلاعات تکمیلی این محصول توسط فروشنده در حال تکمیل است."}</p><div className="product-detail-spec"><span>دسته‌بندی</span><b>{product.category}</b><span>کد کالا</span><b>{product.sku||"ثبت نشده"}</b><span>واحد فروش</span><b>{product.unit}</b><span>حداقل سفارش</span><b>{product.moq.toLocaleString("fa-IR")} واحد</b><span>موجودی</span><b>{product.stock.toLocaleString("fa-IR")} واحد</b><span>هزینه ارسال</span><b>{product.shipping_cost>0?money(product.shipping_cost):"رایگان"}</b><span>ارسال رایگان از</span><b>{product.free_shipping_from>0?money(product.free_shipping_from):"تعریف نشده"}</b><span>مدت تحویل</span><b>حدود {product.delivery_days.toLocaleString("fa-IR")} روز کاری</b><span>اعتبار قیمت</span><b>{product.valid_until?new Date(product.valid_until).toLocaleDateString("fa-IR"):"اعتبار قیمت نیازمند تأیید فروشنده است"}</b></div></div><aside><h3>شرایط ارسال</h3><p>{product.business_type==="corporate"?"پس از ثبت سفارش، پخش‌کننده متناسب با نشانی تحویل به‌صورت خودکار اختصاص داده می‌شود. اطلاعات پخش‌کننده در رسید سفارش نمایش داده خواهد شد.":"این فروشنده سفارش را در محدوده‌های اعلام‌شده با روش ارسال خودش یا پیک تحویل می‌دهد."}</p><a href={"/sellers/"+product.business}>مشاهده فروشگاه فروشنده <ArrowRight size={14}/></a></aside></section>
    </>:<div className="product-detail-not-found"><Package size={42}/><h1>محصول پیدا نشد</h1><p>ممکن است محصول غیرفعال یا حذف شده باشد.</p><a href="/marketplace">بازگشت به بازار</a></div>}
  </div></main><Footer/></>;
}
