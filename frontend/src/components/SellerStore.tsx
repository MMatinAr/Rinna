import { useEffect, useState } from "react";
import { ArrowRight, Heart, MapPin, Package, Star, Store, Truck } from "lucide-react";
import Navbar from "./Navbar";
import Footer from "./Footer";
import { fetchPublicBusiness, fetchPublicBusinesses, fetchPublicProducts, type ApiBusiness, type ApiProduct } from "../services/wholesaleApi";

const FAVORITES_KEY = "rinna-favorite-sellers";
const money = (value:number) => Math.round(value).toLocaleString("fa-IR")+" تومان";

export default function SellerStore(){
  const id=decodeURIComponent(window.location.pathname.split("/").filter(Boolean).pop()||"");
  const isFavorites=id==="favorites";
  const [business,setBusiness]=useState<ApiBusiness|null>(null);
  const [allBusinesses,setAllBusinesses]=useState<ApiBusiness[]>([]);
  const [products,setProducts]=useState<ApiProduct[]>([]);
  const [loading,setLoading]=useState(true);
  const [favoriteIds,setFavoriteIds]=useState<string[]>(()=>{try{const value=JSON.parse(localStorage.getItem(FAVORITES_KEY)||"[]");return Array.isArray(value)?value.map(String):[];}catch{return [];}});
  const [city,setCity]=useState(()=>localStorage.getItem("rinna-selected-city")||"تهران");
  useEffect(()=>{const syncCity=(event:Event)=>setCity((event as CustomEvent<string>).detail||localStorage.getItem("rinna-selected-city")||"تهران");const syncStorage=(event:StorageEvent)=>{if(event.key===FAVORITES_KEY){try{const value=JSON.parse(event.newValue||"[]");setFavoriteIds(Array.isArray(value)?value.map(String):[]);}catch{/* ignore */}}};window.addEventListener("rinna-city-updated",syncCity);window.addEventListener("storage",syncStorage);return()=>{window.removeEventListener("rinna-city-updated",syncCity);window.removeEventListener("storage",syncStorage);};},[]);
  useEffect(()=>{let active=true;(async()=>{
    if(isFavorites){
      setLoading(true);
      try{const rows=await fetchPublicBusinesses();if(active)setAllBusinesses(rows);}
      catch{if(active)setAllBusinesses([]);}
      finally{if(active)setLoading(false);}
      return;
    }
    setLoading(true);
    try{
      const [seller,productRows]=await Promise.all([fetchPublicBusiness(id),fetchPublicProducts({business:id})]);
      if(!active)return;
      setBusiness(seller);setProducts(productRows.filter(product=>product.active));
    }catch{if(active)setBusiness(null);}
    finally{if(active)setLoading(false);}
  })();return()=>{active=false;};},[id,isFavorites]);
  const sellerReviews=business?.reviews||[];
  const average=business?.rating_average??0;
  const favorite=business?favoriteIds.includes(String(business.id)):false;
  const toggleFavorite=()=>{if(!business)return;const key=String(business.id);const next=favorite?favoriteIds.filter(item=>item!==key):[...favoriteIds,key];setFavoriteIds(next);localStorage.setItem(FAVORITES_KEY,JSON.stringify(next));};
  const canServe=!!business&&(city==="تمام شهرها"||!business.service_cities?.length||business.service_cities.includes(city));
  const favoriteBusinesses=allBusinesses.filter(item=>favoriteIds.includes(String(item.id)));

  if(isFavorites)return <><Navbar/><main className="seller-store-page" dir="rtl"><div className="seller-store-container"><a className="seller-store-back" href="/marketplace"><ArrowRight size={16}/> بازگشت به بازار</a><section className="seller-store-products"><header><div><span>دسترسی سریع</span><h2>فروشنده‌های موردعلاقه من</h2></div><small>{favoriteIds.length.toLocaleString("fa-IR")} فروشنده</small></header>{loading?<p className="seller-store-empty">در حال دریافت اطلاعات فروشنده‌ها…</p>:favoriteBusinesses.length?<div className="seller-store-favorites">{favoriteBusinesses.map(item=><a href={"/sellers/"+item.id} key={item.id}><span className="seller-store-avatar"><Store size={20}/></span><span><b>{item.name}</b><small>{item.type==="corporate"?"شرکتی":"محلی"} · {item.city}</small></span><ArrowRight size={15}/></a>)}</div>:<p className="seller-store-empty">{favoriteIds.length?"فروشنده‌های ذخیره‌شده در حال حاضر در بازار فعال نیستند.":"هنوز فروشنده‌ای به علاقه‌مندی‌ها اضافه نکرده‌ای. از صفحه هر فروشنده می‌توانی آن را ذخیره کنی."}</p>}</section></div></main><Footer/></>;
  if(loading)return <><Navbar/><main className="seller-store-page" dir="rtl"><div className="seller-store-container"><a className="seller-store-back" href="/marketplace"><ArrowRight size={16}/> بازگشت به بازار</a><p className="seller-store-empty">در حال دریافت اطلاعات فروشنده…</p></div></main><Footer/></>;
  if(!business)return <><Navbar/><main className="seller-store-page" dir="rtl"><div className="seller-store-container"><h1>فروشنده پیدا نشد</h1><p className="seller-store-empty">ممکن است این فروشنده هنوز تأیید نشده یا غیرفعال باشد.</p><a href="/marketplace">بازگشت به بازار</a></div></main><Footer/></>;
  return <><Navbar/><main className="seller-store-page" dir="rtl"><div className="seller-store-container">
    <a className="seller-store-back" href="/marketplace"><ArrowRight size={16}/> بازگشت به بازار</a>
    <section className="seller-store-hero"><div className="seller-store-avatar"><Store size={30}/></div><div className="seller-store-main"><span className="seller-store-type">{business.type==="corporate"?"تولیدکننده و پخش‌کننده شرکتی":"فروشنده محلی"}</span><h1>{business.name}</h1><p>{business.description||"اطلاعاتی برای این فروشنده ثبت نشده است."}</p><div className="seller-store-meta"><span><MapPin size={14}/>{business.city}</span><span><Star size={14}/>{business.rating_count?Number(average).toFixed(1)+" از ۵":"بدون امتیاز"} · {business.rating_count.toLocaleString("fa-IR")} نظر</span><span><Truck size={14}/>{business.delivery_mode==="network"?"شبکه پخش اختصاصی":business.delivery_mode==="courier"?"ارسال با پیک":"تحویل توسط فروشنده"}</span></div></div><button className={favorite?"seller-store-favorite active":"seller-store-favorite"} onClick={toggleFavorite}><Heart size={17} fill={favorite?"currentColor":"none"}/>{favorite?"در فروشنده‌های موردعلاقه":"افزودن به علاقه‌مندی‌ها"}</button></section>
    <section className="seller-store-products"><header><div><span>کاتالوگ فروشگاه</span><h2>محصولات {business.name}</h2></div><small>{products.length.toLocaleString("fa-IR")} محصول</small></header>{!canServe&&<p className="seller-store-notice">این فروشنده در شهر انتخابی شما ({city}) ارسال مستقیم ندارد. در حالت «تمام شهرها» امکان مشاهده کاتالوگ وجود دارد؛ پوشش ارسال هنگام ثبت سفارش بررسی می‌شود.</p>}{products.length?<div className="seller-store-grid">{products.map(product=><a className="seller-store-product" href={"/products/"+encodeURIComponent(String(product.id))} key={product.id}><div className="seller-store-product-image">{product.image_url?<img src={product.image_url} alt={product.name}/>:<Package size={30}/>}</div><span>{product.category}</span><h3>{product.name}</h3><small>{product.unit} · حداقل سفارش {product.moq.toLocaleString("fa-IR")}</small><strong>{money(product.base_price)} <small>برای هر واحد</small></strong><b className="seller-store-open">مشاهده محصول <ArrowRight size={14}/></b></a>)}</div>:<p className="seller-store-empty">این فروشنده هنوز محصول فعالی ثبت نکرده است.</p>}</section>
    <section className="seller-store-reviews"><header><div><span>تجربه خریداران</span><h2>امتیاز و نظرات</h2></div><strong><Star size={18}/>{business.rating_count?Number(average).toFixed(1):"—"} <small>از ۵ · {business.rating_count.toLocaleString("fa-IR")} نظر</small></strong></header><p className="seller-store-review-hint">ثبت نظر و امتیاز فقط پس از خرید امکان‌پذیر است و از بخش سفارش‌های من انجام می‌شود.</p>{sellerReviews.length?sellerReviews.map(review=><article className="seller-store-review" key={review.id}><div><b>خریدار تأییدشده</b><span>{"★".repeat(review.rating)}{"☆".repeat(5-review.rating)}</span></div><p>{review.comment}</p><small>{new Date(review.created_at).toLocaleDateString("fa-IR")}</small></article>):<p className="seller-store-empty">هنوز نظری برای این فروشنده ثبت نشده است.</p>}</section>
  </div></main><Footer/></>;
}
