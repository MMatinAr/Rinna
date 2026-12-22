import { useEffect, useMemo, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { ArrowLeft, Award, Bean, Check, Coffee, Crown, Gift, Plus, Scale, Settings2, ShieldCheck, ShoppingBag, Sparkles, Star, Store, Truck } from "lucide-react";
import { getCoffeeAuthSession } from "../services/coffeeMarketIdentity";
import { syncCoffeeWishlistFromServer } from "../services/coffeeMarketServerWishlist";
import { createCoffeeReview, fetchCoffeeReviews, updateCoffeeReview, type CoffeeProductReview } from "../services/coffeeMarketReviews";

export type GrowthCoffeeProduct = {
  id:string; slug:string; name:string; kind:"blend"|"single-origin"; arabica:number; robusta:number;
  origin:string; process:string; roast:string; notes:string[]; weight:string; weightGrams:number;
  price:number; rating:number; reviews:number; roasteryId:string; roastery:string;
  description:string; featured?:boolean; stock:"in-stock"|"preorder";
};
type Props = { path:string; products:GrowthCoffeeProduct[]; money:(value:number)=>string };
type Review = { id:string; productId:string; name:string; rating:number; text:string; createdAt:string };
const COMPARE_KEY="rinna-coffee-compare-v1";
const REVIEW_KEY="rinna-coffee-reviews-v1";
const SUBSCRIPTION_KEY="rinna-coffee-subscriptions-v1";
const readLocal=<T,>(key:string,fallback:T):T=>{try{const value=localStorage.getItem(key);return value?JSON.parse(value) as T:fallback;}catch{return fallback;}};
const saveLocal=(key:string,value:unknown)=>localStorage.setItem(key,JSON.stringify(value));
const demoReviews:Review[]=[
 {id:"r1",productId:"c1",name:"مریم · خریدار",rating:5,text:"برای اسپرسو و نوشیدنی شیری نتیجه‌ی قابل‌پیش‌بینی و کرمای خوبی داشت.",createdAt:"۱۴۰۵/۰۸/۲۸"},
 {id:"r2",productId:"c2",name:"آرمان · خریدار",rating:5,text:"رایحه‌ی میوه‌ای واضح و فنجان تمیز؛ برای V60 انتخاب جذابی بود.",createdAt:"۱۴۰۵/۰۸/۲۲"},
 {id:"r3",productId:"c3",name:"کافه‌دار · خریدار",rating:4,text:"برای مصرف روزانه‌ی کافه متعادل است و با شیر هم خوب جواب می‌دهد.",createdAt:"۱۴۰۵/۰۸/۱۷"}
];
const titleFor=(path:string)=>path==="/coffeeMarket/finder"?"قهوه‌ی مناسب سلیقه‌ات":path==="/coffeeMarket/compare"?"مقایسه‌ی قهوه‌ها":path==="/coffeeMarket/studio"?"استودیوی رُستری":path==="/coffeeMarket/wholesale"?"خرید عمده‌ی قهوه":path==="/coffeeMarket/subscriptions"?"اشتراک قهوه‌ی ماهانه":"باشگاه مشتریان RINNA";
function GrowthShell({eyebrow,title,description,children}:{eyebrow:string;title:string;description:string;children:ReactNode}){
 return <main className="cm-growth-page" dir="rtl"><div className="cm-growth-hero"><span className="cm-kicker">{eyebrow}</span><h1>{title}</h1><p>{description}</p></div>{children}</main>;
}
function ProductMini({item,money,selected,onToggle}:{item:GrowthCoffeeProduct;money:(n:number)=>string;selected?:boolean;onToggle?:()=>void}){
 return <article className="cm-growth-product"><div className="cm-growth-product-mark"><Bean size={25}/><small>{item.weight}</small></div><div className="cm-growth-product-info"><span>{item.kind==="blend"?"بلند":"تک‌خاستگاه"} · {item.roastery}</span><b><a href={"/coffeeMarket/products/"+item.slug}>{item.name}</a></b><small>{item.origin} · {item.notes.slice(0,2).join("، ")}</small><strong>{money(item.price)}</strong></div>{onToggle&&<button type="button" className={selected?"cm-compare-selected":"cm-compare-add"} onClick={onToggle} aria-pressed={!!selected}>{selected?<Check size={17}/>:<Plus size={17}/>}<span>{selected?"انتخاب شد":"مقایسه"}</span></button>}</article>;
}
export function CoffeeCompareButton({product}:{product:GrowthCoffeeProduct}){
 const [selected,setSelected]=useState(()=>readLocal<string[]>(COMPARE_KEY,[]).includes(product.id));
 return <button type="button" className={selected?"cm-compare-selected":"cm-compare-add"} aria-pressed={selected} onClick={()=>{const ids=readLocal<string[]>(COMPARE_KEY,[]);if(!selected&&ids.length>=4){window.alert("حداکثر چهار محصول را می‌توانی مقایسه کنی.");return;}const next=selected?ids.filter(id=>id!==product.id):[...ids,product.id];saveLocal(COMPARE_KEY,next);setSelected(!selected);window.dispatchEvent(new CustomEvent("rinna:coffee-compare-updated"));}}><Scale size={16}/>{selected?"در فهرست مقایسه":"مقایسه محصول"}</button>;
}
type ReviewSource = "server" | "demo" | "loading";
const reviewDate = (value: string) => {
 const date = new Date(value);
 if (Number.isNaN(date.getTime())) return value;
 return new Intl.DateTimeFormat("fa-IR", { dateStyle: "medium" }).format(date);
};
const reviewStatusLabel = (status: string) => status === "approved" ? "تأییدشده" : status === "rejected" ? "ردشده" : "در انتظار تأیید";
const reviewStars = (rating: number, size = 13) => Array.from({ length: 5 }, (_, i) => <Star key={i} size={size} fill={i < rating ? "currentColor" : "none"} />);

export function CoffeeReviews({product,source="demo",onReviewsChanged}:{product:GrowthCoffeeProduct;source?:ReviewSource;onReviewsChanged?:()=>void}){
 const [reviews,setReviews]=useState<Review[]>(()=>readLocal(REVIEW_KEY,demoReviews).filter(row=>row.productId===product.id));
 const [rating,setRating]=useState(5),[name,setName]=useState(""),[body,setBody]=useState(""),[message,setMessage]=useState("");
 const [serverReviews,setServerReviews]=useState<CoffeeProductReview[]>([]);
 const [loading,setLoading]=useState(false),[loadError,setLoadError]=useState("");
 const [formError,setFormError]=useState(""),[formNotice,setFormNotice]=useState("");
 const [submitting,setSubmitting]=useState(false),[editing,setEditing]=useState(false);
 const [session,setSession]=useState(()=>getCoffeeAuthSession());
 const serverMode=source==="server";

 useEffect(()=>{
  const sync=()=>setSession(getCoffeeAuthSession());
  window.addEventListener("rinna:coffee-auth-updated",sync);
  return ()=>window.removeEventListener("rinna:coffee-auth-updated",sync);
 },[]);

 useEffect(()=>{
  if(!serverMode)return;
  let active=true;
  setLoading(true);setLoadError("");
  fetchCoffeeReviews(product.id)
   .then(rows=>{if(active)setServerReviews(rows);})
   .catch(error=>{if(active)setLoadError(error instanceof Error?error.message:"دریافت نظرات این محصول ناموفق بود.");})
   .finally(()=>{if(active)setLoading(false);});
  return ()=>{active=false;};
 },[product.id,serverMode,session?.username]);

 useEffect(()=>{setEditing(false);setRating(5);setBody("");setFormError("");setFormNotice("");},[product.id]);

 const myReview=serverMode&&session?serverReviews.find(row=>row.author.toLowerCase()===session.username.toLowerCase()):undefined;

 const submit=(event:FormEvent)=>{event.preventDefault();if(name.trim().length<2||body.trim().length<12){setMessage("نام و نظر کامل‌تری وارد کن (حداقل ۱۲ نویسه برای متن نظر).");return;}const all=readLocal<Review[]>(REVIEW_KEY,demoReviews);const next=[{id:"local-"+Date.now(),productId:product.id,name:name.trim(),rating,text:body.trim(),createdAt:new Date().toLocaleDateString("fa-IR")},...all];saveLocal(REVIEW_KEY,next);setReviews(next.filter(row=>row.productId===product.id));setName("");setBody("");setMessage("نظر در همین مرورگر ثبت شد؛ انتشار عمومی پس از اتصال بک‌اند فعال می‌شود.");};

 const startEdit=(review:CoffeeProductReview)=>{setRating(review.rating);setBody(review.comment);setEditing(true);setFormError("");setFormNotice("");};
 const cancelEdit=()=>{setEditing(false);setRating(5);setBody("");setFormError("");};
 const submitServer=async(event:FormEvent)=>{
  event.preventDefault();
  setFormError("");setFormNotice("");
  if(!session){setFormError("برای ثبت نظر ابتدا با حساب خریدار وارد شو.");return;}
  if(!Number.isInteger(rating)||rating<1||rating>5){setFormError("امتیاز باید عددی بین ۱ تا ۵ باشد.");return;}
  setSubmitting(true);
  try{
   const payload={rating,comment:body.trim()};
   if(editing&&myReview){
    const updated=await updateCoffeeReview(product.id,myReview.id,payload);
    setServerReviews(rows=>rows.map(row=>row.id===updated.id?updated:row));
    setEditing(false);setBody("");setRating(5);
    setFormNotice("نظرت ویرایش شد و پس از تأیید رستری دوباره نمایش داده می‌شود.");
   }else{
    const created=await createCoffeeReview(product.id,payload);
    setServerReviews(rows=>[created,...rows.filter(row=>row.id!==created.id)]);
    setBody("");setRating(5);
    setFormNotice("نظرت ثبت شد و پس از تأیید رستری برای دیگران نمایش داده می‌شود.");
   }
   onReviewsChanged?.();
  }catch(error){
   setFormError(error instanceof Error?error.message:"ثبت نظر ناموفق بود.");
  }finally{
   setSubmitting(false);
  }
 };

 if(serverMode){
  const nextPath=typeof window!=="undefined"?window.location.pathname+window.location.search:"/coffeeMarket";
  const ownReview=myReview;
  return <section className="cm-growth-reviews">
   <div className="cm-growth-section-head"><div><span className="cm-kicker">COFFEE NOTES FROM PEOPLE</span><h2>تجربه‌ی خریداران</h2></div><span className="cm-growth-demo-label">ثبت با حساب خریدار</span></div>
   {loadError&&<p className="cm-review-error" role="alert">{loadError}</p>}
   {loading&&!serverReviews.length?<p className="cm-review-empty">در حال دریافت نظرات…</p>
    :serverReviews.length?<div className="cm-review-list">{serverReviews.map(row=><article key={row.id} className={ownReview?.id===row.id?"cm-review-own-card":""}>
     <div><b>{row.author}{ownReview?.id===row.id?" (نظر تو)":""}</b><span>{reviewStars(row.rating)}</span></div>
     <p>{row.comment||"بدون توضیح متنی"}</p>
     {row.reply&&<div className="cm-review-reply"><b>پاسخ رستری:</b> {row.reply}</div>}
     <small>{reviewDate(row.created_at)}{row.status!=="approved"&&<span className={"cm-review-status "+row.status}>{reviewStatusLabel(row.status)}</span>}</small>
    </article>)}</div>
    :<p className="cm-review-empty">هنوز نظر تأییدشده‌ای برای این محصول ثبت نشده؛ اولین تجربه را بنویس.</p>}

   {!session&&<div className="cm-review-login">
    <p>برای ثبت نظر ابتدا با حساب خریدار وارد شو. فقط خریدارانی که این محصول را تحویل گرفته‌اند می‌توانند نظر ثبت کنند.</p>
    <a className="cm-growth-primary" href={"/coffeeMarket/account?next="+encodeURIComponent(nextPath)}>ورود به حساب خریدار <ArrowLeft size={16}/></a>
   </div>}

   {session&&ownReview&&!editing&&<div className="cm-review-form">
    <h3>نظر تو برای این محصول ثبت شده است</h3>
    <p className="cm-review-hint">وضعیت فعلی: {reviewStatusLabel(ownReview.status)} · امتیاز {ownReview.rating.toLocaleString("fa-IR")} از ۵. برای هر محصول فقط یک نظر می‌شود ثبت کرد؛ اگر خواستی نظرت را عوض کنی ویرایشش کن.</p>
    <div className="cm-review-actions">
     <button type="button" className="cm-growth-primary" onClick={()=>startEdit(ownReview)}>ویرایش نظر</button>
    </div>
    {formNotice&&<small className="cm-growth-message" role="status">{formNotice}</small>}
    {formError&&<small className="cm-review-error" role="alert">{formError}</small>}
   </div>}

   {session&&(!ownReview||editing)&&<form className="cm-review-form" onSubmit={submitServer}>
    <h3>{editing?"ویرایش نظرت":"تجربه‌ات از این قهوه را بنویس"}</h3>
    <p className="cm-review-hint">فقط خریدارانی که این محصول را تحویل گرفته‌اند می‌توانند نظر ثبت کنند؛ هر خریدار یک نظر برای هر محصول دارد و نظر پس از تأیید رستری منتشر می‌شود.</p>
    <div className="cm-review-fields"><label>امتیاز<div className="cm-rating-picks">{[5,4,3,2,1].map(value=><button type="button" className={rating===value?"active":""} key={value} onClick={()=>setRating(value)}>{value} <Star size={12}/></button>)}</div></label></div>
    <label>نظر تو<textarea rows={3} value={body} onChange={e=>setBody(e.target.value)} placeholder="طعم، عطر، روش دم‌آوری یا تجربه خریدت را توضیح بده… (اختیاری)"/></label>
    <div className="cm-review-actions">
     <button className="cm-growth-primary" type="submit" disabled={submitting}>{submitting?"در حال ثبت…":editing?"ذخیره ویرایش":"ثبت نظر"} <ArrowLeft size={16}/></button>
     {editing&&<button type="button" className="cm-growth-text-button" disabled={submitting} onClick={cancelEdit}>انصراف از ویرایش</button>}
    </div>
    {formError&&<small className="cm-review-error" role="alert">{formError}</small>}
    {formNotice&&<small className="cm-growth-message" role="status">{formNotice}</small>}
   </form>}
  </section>;
 }

 return <section className="cm-growth-reviews"><div className="cm-growth-section-head"><div><span className="cm-kicker">COFFEE NOTES FROM PEOPLE</span><h2>تجربه‌ی خریداران</h2></div><span className="cm-growth-demo-label">نمونه و ثبت محلی</span></div><div className="cm-review-list">{reviews.map(row=><article key={row.id}><div><b>{row.name}</b><span>{Array.from({length:5},(_,i)=><Star key={i} size={13} fill={i<row.rating?"currentColor":"none"}/>)}</span></div><p>{row.text}</p><small>{row.createdAt}</small></article>)}{!reviews.length&&<p>هنوز نظری ثبت نشده؛ اولین تجربه را بنویس.</p>}</div><form className="cm-review-form" onSubmit={submit}><h3>تجربه‌ات از این قهوه را بنویس</h3><div className="cm-review-fields"><label>نام نمایشی<input value={name} onChange={e=>setName(e.target.value)} placeholder="مثلاً سارا"/></label><label>امتیاز<div className="cm-rating-picks">{[5,4,3,2,1].map(value=><button type="button" className={rating===value?"active":""} key={value} onClick={()=>setRating(value)}>{value} <Star size={12}/></button>)}</div></label></div><label>نظر تو<textarea rows={3} value={body} onChange={e=>setBody(e.target.value)} placeholder="طعم، عطر، روش دم‌آوری یا تجربه خریدت را توضیح بده…"/></label><button className="cm-growth-primary" type="submit">ثبت نظر <ArrowLeft size={16}/></button>{message&&<small className="cm-growth-message">{message}</small>}</form></section>;
}
function Finder({products,money}:{products:GrowthCoffeeProduct[];money:(n:number)=>string}){
 const [brew,setBrew]=useState("espresso"),[taste,setTaste]=useState("chocolate"),[intensity,setIntensity]=useState("balanced"),[budget,setBudget]=useState("any");
 const results=useMemo(()=>products.map(p=>{let score=0;if(brew==="espresso"&&p.kind==="blend")score+=3;if(brew==="filter"&&p.kind==="single-origin")score+=3;if(brew==="milk"&&p.kind==="blend"&&p.robusta>=20)score+=3;if(taste==="chocolate"&&p.notes.some(n=>/شکلات|کاکائو|کارامل|فندق|بادام/.test(n)))score+=3;if(taste==="fruity"&&p.notes.some(n=>/بلوبری|مرکبات|انگور|گریپ|سیب|یاس/.test(n)))score+=3;if(intensity==="strong"&&p.robusta>=25)score+=2;if(intensity==="light"&&p.roast.includes("روشن"))score+=2;if(intensity==="balanced"&&p.roast.includes("متوسط"))score+=2;if(budget==="under700"&&p.price<=700000)score+=2;if(budget==="under900"&&p.price<=900000)score+=2;return {p,score};}).sort((a,b)=>b.score-a.score).slice(0,3),[products,brew,taste,intensity,budget]);
 return <GrowthShell eyebrow="RINNA COFFEE FINDER" title="قهوه‌ای پیدا کن که به فنجانت بخورد." description="به چند سؤال کوتاه جواب بده؛ پیشنهادها بر اساس سبک دم‌آوری و سلیقه‌ی طعمی مرتب می‌شوند. این نسخه راهنمای اولیه است، نه تشخیص تخصصی یا داده‌ی قطعی از بچ رُست."><div className="cm-finder-layout"><section className="cm-growth-panel"><div className="cm-growth-question"><span>۰۱</span><div><b>معمولاً چطور قهوه دم می‌کنی؟</b><div className="cm-choice-grid"><button className={brew==="espresso"?"active":""} onClick={()=>setBrew("espresso")}>اسپرسو</button><button className={brew==="milk"?"active":""} onClick={()=>setBrew("milk")}>نوشیدنی با شیر</button><button className={brew==="filter"?"active":""} onClick={()=>setBrew("filter")}>دَم‌آوری فیلتری</button></div></div></div><div className="cm-growth-question"><span>۰۲</span><div><b>کدام خانواده‌ی طعمی را بیشتر دوست داری؟</b><div className="cm-choice-grid"><button className={taste==="chocolate"?"active":""} onClick={()=>setTaste("chocolate")}>شکلاتی و آجیلی</button><button className={taste==="fruity"?"active":""} onClick={()=>setTaste("fruity")}>میوه‌ای و گُلی</button></div></div></div><div className="cm-growth-question"><span>۰۳</span><div><b>شدت طعم دلخواهت چیست؟</b><div className="cm-choice-grid"><button className={intensity==="light"?"active":""} onClick={()=>setIntensity("light")}>ملایم و روشن</button><button className={intensity==="balanced"?"active":""} onClick={()=>setIntensity("balanced")}>متعادل</button><button className={intensity==="strong"?"active":""} onClick={()=>setIntensity("strong")}>قوی و پر‌بدنه</button></div></div></div><div className="cm-growth-question"><span>۰۴</span><div><b>حدود بودجه برای هر بسته؟</b><div className="cm-choice-grid"><button className={budget==="any"?"active":""} onClick={()=>setBudget("any")}>محدودیت ندارم</button><button className={budget==="under700"?"active":""} onClick={()=>setBudget("under700")}>تا ۷۰۰ هزار</button><button className={budget==="under900"?"active":""} onClick={()=>setBudget("under900")}>تا ۹۰۰ هزار</button></div></div></div></section><section className="cm-growth-results"><span className="cm-kicker">YOUR MATCHES</span><h2>این سه قهوه را امتحان کن</h2>{results.map(({p,score})=><div key={p.id} className="cm-finder-result"><ProductMini item={p} money={money}/><small>{score>5?"تطابق بالا":score>2?"تطابق خوب":"گزینه‌ای برای کشف سلیقه"} · امتیاز تطبیق {score}</small></div>)}<a className="cm-growth-link" href="/coffeeMarket">دیدن همه‌ی قهوه‌ها <ArrowLeft size={15}/></a></section></div></GrowthShell>;
}
function Compare({products,money}:{products:GrowthCoffeeProduct[];money:(n:number)=>string}){
 const [ids,setIds]=useState<string[]>(()=>readLocal(COMPARE_KEY,[]));
 const chosen=products.filter(p=>ids.includes(p.id));
 const toggle=(id:string)=>{if(!ids.includes(id)&&ids.length>=4){window.alert("حداکثر چهار محصول را می‌توانی مقایسه کنی.");return;}const next=ids.includes(id)?ids.filter(x=>x!==id):[...ids,id];setIds(next);saveLocal(COMPARE_KEY,next);};
 return <GrowthShell eyebrow="SIDE BY SIDE" title="قبل از خرید، دقیق مقایسه کن." description="تا چهار قهوه را کنار هم ببین؛ ترکیب، خاستگاه، فرآوری، رُست، وزن و قیمت را با هم بسنج."><div className="cm-growth-panel cm-compare-picker"><div className="cm-growth-section-head"><h2>انتخاب محصولات <small>({ids.length}/۴)</small></h2><button className="cm-growth-text-button" onClick={()=>{setIds([]);saveLocal(COMPARE_KEY,[]);}}>پاک کردن انتخاب‌ها</button></div><div className="cm-growth-product-grid">{products.map(p=><ProductMini key={p.id} item={p} money={money} selected={ids.includes(p.id)} onToggle={()=>toggle(p.id)}/>)}</div></div>{chosen.length>0?<div className="cm-compare-table-wrap"><table className="cm-compare-table"><tbody>{[{label:"محصول",value:(p:GrowthCoffeeProduct)=>p.name},{label:"رُستری",value:(p:GrowthCoffeeProduct)=>p.roastery},{label:"نوع",value:(p:GrowthCoffeeProduct)=>p.kind==="blend"?"بلند":"تک‌خاستگاه"},{label:"خاستگاه",value:(p:GrowthCoffeeProduct)=>p.origin},{label:"عربیکا / روبوستا",value:(p:GrowthCoffeeProduct)=>p.arabica+"٪ / "+p.robusta+"٪"},{label:"فرآوری",value:(p:GrowthCoffeeProduct)=>p.process},{label:"درجه رُست",value:(p:GrowthCoffeeProduct)=>p.roast},{label:"یادداشت طعمی",value:(p:GrowthCoffeeProduct)=>p.notes.join("، ")},{label:"وزن",value:(p:GrowthCoffeeProduct)=>p.weight},{label:"قیمت",value:(p:GrowthCoffeeProduct)=>money(p.price)},{label:"قیمت هر ۱۰۰ گرم",value:(p:GrowthCoffeeProduct)=>money(Math.round(p.price/(p.weightGrams/100))) }].map(row=><tr key={row.label}><th>{row.label}</th>{chosen.map(p=><td key={p.id}>{row.value(p)}</td>)}</tr>)}</tbody></table></div>:<div className="cm-growth-empty"><Scale size={32}/><b>برای شروع، حداقل یک محصول انتخاب کن.</b><p>مقایسه‌ی دو یا چند محصول تصمیم را راحت‌تر می‌کند.</p></div>}</GrowthShell>;
}
function Wholesale({products,money}:{products:GrowthCoffeeProduct[];money:(n:number)=>string}){
 const [quantities,setQuantities]=useState<Record<string,number>>({});const [city,setCity]=useState("");const [sent,setSent]=useState(false);
 const tiers=[{min:5,discount:5},{min:12,discount:8},{min:25,discount:12}];const minimumOrder=5;
 const count=Object.values(quantities).reduce((a,b)=>a+b,0);const subtotal=products.reduce((sum,p)=>sum+p.price*(quantities[p.id]||0),0);const tier=[...tiers].reverse().find(t=>count>=t.min);const total=Math.round(subtotal*(1-(tier?.discount||0)/100));
 return <GrowthShell eyebrow="FOR CAFÉS & PROFESSIONALS" title="تأمین قهوه‌ی کافه، شفاف و قابل برنامه‌ریزی." description="سبد عمده‌ی آزمایشی با تخفیف پلکانی؛ درخواست نهایی در این نسخه به فروشنده ارسال نمی‌شود و قیمت قطعی باید از پنل رُستری تأیید شود."><div className="cm-wholesale-layout"><section className="cm-growth-panel"><h2>قیمت پلکانی پیشنهادی</h2><div className="cm-tier-grid">{tiers.map(t=><div key={t.min}><b>{t.min.toLocaleString("fa-IR")} بسته به بالا</b><strong>{t.discount}٪</strong><small>تخفیف نمونه</small></div>)}</div><h2>انتخاب قهوه برای سفارش عمده</h2>{products.map(p=><div className="cm-wholesale-row" key={p.id}><div><b>{p.name}</b><small>{p.roastery} · {p.weight} · {money(p.price)}</small></div><div className="cm-qty-stepper"><button onClick={()=>setQuantities(v=>({...v,[p.id]:Math.max(0,(v[p.id]||0)-1)}))}>−</button><b>{(quantities[p.id]||0).toLocaleString("fa-IR")}</b><button onClick={()=>setQuantities(v=>({...v,[p.id]:(v[p.id]||0)+1}))}>＋</button></div></div>)}</section><aside className="cm-growth-panel cm-wholesale-summary"><span className="cm-kicker">ORDER ESTIMATE</span><h2>برآورد سفارش</h2><p>{count.toLocaleString("fa-IR")} بسته انتخاب‌شده</p><div><span>جمع اولیه</span><b>{money(subtotal)}</b></div><div><span>تخفیف پلکانی</span><b>{tier?tier.discount+"٪":"—"}</b></div><div className="total"><span>برآورد نهایی</span><strong>{money(total)}</strong></div><label className="cm-wholesale-city">شهر تحویل<input value={city} onChange={e=>setCity(e.target.value)} placeholder="مثلاً تهران"/></label><button className="cm-growth-primary" disabled={count<minimumOrder||!city.trim()} onClick={()=>{const rows=readLocal<any[]>("rinna-wholesale-quote-drafts-v1",[]);saveLocal("rinna-wholesale-quote-drafts-v1",[{id:"WQ-"+Date.now(),city:city.trim(),quantities,subtotal,total,createdAt:new Date().toISOString()},...rows]);setSent(true);}}>ثبت درخواست قیمت عمده <ArrowLeft size={16}/></button>{count>0&&count<minimumOrder&&<small className="cm-growth-message">حداقل سفارش عمده در این نمونه {minimumOrder.toLocaleString("fa-IR")} بسته است؛ برای فعال شدن درخواست، تعداد را افزایش بده.</small>}{sent&&<small className="cm-growth-message">پیش‌نویس درخواست با شهر تحویل ذخیره شد؛ برای ارسال واقعی باید API قیمت‌گذاری، حداقل سفارش و تأیید فروشنده متصل شود.</small>}<small>هزینه ارسال، مالیات و تخفیف نهایی در این برآورد لحاظ نشده است.</small></aside></div></GrowthShell>;
}
function Subscriptions({products,money}:{products:GrowthCoffeeProduct[];money:(n:number)=>string}){
 const [frequency,setFrequency]=useState("monthly"),[productId,setProductId]=useState(products[0]?.id||""),[quantity,setQuantity]=useState(1),[created,setCreated]=useState(false);
 const selected=products.find(p=>p.id===productId);
 return <GrowthShell eyebrow="COFFEE ON YOUR RHYTHM" title="قهوه‌ی تازه، درست وقتی لازم داری." description="برنامه‌ی تحویل تکرارشونده بساز؛ قبل از فعال‌سازی واقعی، موجودی، تاریخ ارسال، لغو و پرداخت باید از بک‌اند مدیریت شوند."><div className="cm-subscription-layout"><section className="cm-growth-panel"><div className="cm-subscription-icon"><Truck size={30}/></div><h2>اشتراک دلخواهت را بساز</h2><label>قهوه‌ی انتخابی<div className="cm-subscription-product-list">{products.map(p=><button type="button" key={p.id} className={productId===p.id?"active":""} onClick={()=>setProductId(p.id)}><span>{p.name}</span><b>{money(p.price)}</b></button>)}</div></label><label>زمان تحویل<div className="cm-choice-grid"><button className={frequency==="monthly"?"active":""} onClick={()=>setFrequency("monthly")}>ماهانه</button><button className={frequency==="two-weeks"?"active":""} onClick={()=>setFrequency("two-weeks")}>هر دو هفته</button></div></label><label>تعداد بسته در هر ارسال<div className="cm-qty-stepper"><button onClick={()=>setQuantity(v=>Math.max(1,v-1))}>−</button><b>{quantity.toLocaleString("fa-IR")}</b><button onClick={()=>setQuantity(v=>Math.min(10,v+1))}>＋</button></div></label><div className="cm-subscription-total"><span>مبلغ هر ارسال (برآورد)</span><b>{selected?money(selected.price*quantity):"—"}</b></div><button className="cm-growth-primary" onClick={()=>{const rows=readLocal<any[]>(SUBSCRIPTION_KEY,[]);saveLocal(SUBSCRIPTION_KEY,[{id:"SUB-"+Date.now(),productId,frequency,quantity,createdAt:new Date().toISOString(),status:"draft"},...rows]);setCreated(true);}}>ساخت پیش‌نویس اشتراک <ArrowLeft size={16}/></button>{created&&<p className="cm-growth-message">پیش‌نویس اشتراک در این مرورگر ذخیره شد؛ پرداخت دوره‌ای فعال نشده است.</p>}</section><aside className="cm-growth-panel cm-subscription-benefits"><h2>اشتراک خوب باید چه چیزهایی داشته باشد؟</h2>{["یادآوری پیش از هر برداشت وجه","تغییر، توقف یا لغو ساده و بدون تماس","انتخاب تاریخ و نشانی هر ارسال","قیمت شفاف و اطلاع‌رسانی تغییر قیمت","امکان جابه‌جایی رُستری یا محصول"].map(s=><p key={s}><Check size={17}/>{s}</p>)}</aside></div></GrowthShell>;
}
function RoasteryStudio({products,money}:{products:GrowthCoffeeProduct[];money:(n:number)=>string}){
 const profileDraft=readLocal<{name:string;description:string}>("rinna-roastery-profile-draft",{name:"رُستری نمونه",description:"معرفی کوتاه رُستری و فلسفه‌ی رُست شما"});const [tab,setTab]=useState("overview"),[name,setName]=useState(profileDraft.name),[description,setDescription]=useState(profileDraft.description),[saved,setSaved]=useState(false),[showProductForm,setShowProductForm]=useState(false),[draftName,setDraftName]=useState(""),[draftPrice,setDraftPrice]=useState(""),[draftWeight,setDraftWeight]=useState("250"),[draftSaved,setDraftSaved]=useState(false);
 return <GrowthShell eyebrow="ROASTERY PARTNER SPACE" title="خانه‌ی کسب‌وکار رُستری تو." description="پیش‌نمایش ساختار پنل فروشنده: کاتالوگ، سفارش‌ها، عملکرد و پروفایل. داده‌های این صفحه نمایشی‌اند و به هیچ رُستری واقعی متصل نیستند."><div className="cm-studio-layout"><aside className="cm-studio-nav">{[{id:"overview",label:"نمای کلی",icon:<Store/>},{id:"catalog",label:"کاتالوگ محصولات",icon:<Coffee/>},{id:"inventory",label:"موجودی و بچ‌ها",icon:<Bean/>},{id:"pricing",label:"قیمت‌گذاری عمده",icon:<Scale/>},{id:"orders",label:"سفارش‌ها",icon:<Truck/>},{id:"analytics",label:"گزارش عملکرد",icon:<Award/>},{id:"settlements",label:"تسویه‌حساب",icon:<Gift/>},{id:"profile",label:"پروفایل رُستری",icon:<Settings2/>}].map(x=><button key={x.id} className={tab===x.id?"active":""} onClick={()=>setTab(x.id)}>{x.icon}{x.label}</button>)}</aside><section className="cm-growth-panel cm-studio-content">{tab==="overview"&&<><h2>نمای کلی کسب‌وکار</h2><div className="cm-studio-kpis"><div><small>فروش این ماه</small><b>—</b><span>پس از اتصال سفارش‌ها</span></div><div><small>سفارش‌های باز</small><b>—</b><span>اطلاعات زنده موجود نیست</span></div><div><small>محصولات فعال</small><b>{products.length.toLocaleString("fa-IR")}</b><span>نمونه‌ی کاتالوگ فعلی</span></div></div><div className="cm-studio-notice"><ShieldCheck size={20}/> دسترسی به این پنل باید با نقش roastery و تأیید مدیر بازار کنترل شود؛ فعلاً این صفحه فقط نمونه‌ی رابط است.</div></>}{tab==="catalog"&&<><div className="cm-growth-section-head"><h2>کاتالوگ محصولات</h2><button className="cm-growth-primary" onClick={()=>{setShowProductForm(v=>!v);setDraftSaved(false);}}><Plus size={15}/> افزودن محصول</button></div>{showProductForm&&<form className="cm-studio-product-form" onSubmit={event=>{event.preventDefault();if(!draftName.trim()||Number(draftPrice)<=0)return;const drafts=readLocal<any[]>("rinna-roastery-product-drafts-v1",[]);saveLocal("rinna-roastery-product-drafts-v1",[{id:"DRAFT-"+Date.now(),name:draftName.trim(),price:Number(draftPrice),weightGrams:Number(draftWeight),status:"draft"},...drafts]);setDraftSaved(true);setDraftName("");setDraftPrice("");}}><label>نام محصول<input value={draftName} onChange={e=>setDraftName(e.target.value)} required placeholder="نام قهوه"/></label><div className="cm-review-fields"><label>قیمت پیشنهادی (تومان)<input inputMode="numeric" value={draftPrice} onChange={e=>setDraftPrice(e.target.value.replace(/[^0-9]/g,""))} required placeholder="مثلاً ۶۴۰۰۰۰"/></label><label>وزن بسته (گرم)<div className="cm-choice-grid">{["100","250","500","1000"].map(value=><button type="button" className={draftWeight===value?"active":""} key={value} onClick={()=>setDraftWeight(value)}>{value} گرم</button>)}</div></label></div><button className="cm-growth-primary" type="submit">ذخیره پیش‌نویس محصول <Check size={15}/></button>{draftSaved&&<small className="cm-growth-message">پیش‌نویس محلی ذخیره شد؛ برای انتشار باید اطلاعات کامل، تصویر، مشخصات بچ و تأیید مدیر ثبت شود.</small>}</form>}{products.map(p=><div className="cm-wholesale-row" key={p.id}><div><b>{p.name}</b><small>{p.weight} · {money(p.price)}</small></div><span className="cm-growth-demo-label">کاتالوگ نمونه</span></div>)}{readLocal<any[]>("rinna-roastery-product-drafts-v1",[]).map(p=><div className="cm-wholesale-row" key={p.id}><div><b>{p.name}</b><small>{p.weightGrams} گرم · {money(p.price)}</small></div><span className="cm-growth-demo-label">پیش‌نویس محلی</span></div>)}</>}{tab==="inventory"&&<><h2>موجودی و بچ‌های رُست</h2><div className="cm-studio-notice"><Bean size={20}/> موجودی باید به تفکیک محصول، وزن، شماره بچ، تاریخ رُست و تاریخ انقضا کنترل شود. این جدول هنوز به انبار واقعی متصل نیست.</div>{products.map(p=><div className="cm-wholesale-row" key={p.id}><div><b>{p.name}</b><small>بچ نمایشی · تاریخ رُست ثبت نشده</small></div><span className="cm-growth-demo-label">نیازمند اتصال انبار</span></div>)}</>}{tab==="pricing"&&<><h2>قیمت‌گذاری عمده</h2><div className="cm-tier-grid">{[{min:5,discount:5},{min:12,discount:8},{min:25,discount:12}].map(t=><div key={t.min}><b>از {t.min} بسته</b><strong>{t.discount}٪</strong><small>پیشنهاد اولیه، قابل ویرایش پس از اتصال بک‌اند</small></div>)}</div><div className="cm-studio-notice"><Scale size={20}/> قیمت پایه، حداقل سفارش و تخفیف هر مشتری باید از سمت سرور محاسبه و تأیید شود.</div></>}{tab==="analytics"&&<><h2>گزارش عملکرد</h2><div className="cm-studio-kpis"><div><small>نرخ تبدیل</small><b>—</b><span>پس از اتصال بازدید و سفارش</span></div><div><small>میانگین ارزش سفارش</small><b>—</b><span>داده‌ی فروش در دسترس نیست</span></div><div><small>محصول پرفروش</small><b>—</b><span>نیازمند داده‌ی واقعی</span></div></div></>}{tab==="settlements"&&<><h2>تسویه‌حساب و دریافتی‌ها</h2><div className="cm-growth-empty"><Gift size={28}/><b>هنوز تسویه‌ای به این پنل متصل نیست.</b><p>برای انتشار این بخش باید دفترکل مالی، کارمزد بازار، مالیات، مرجوعی و وضعیت پرداخت پیاده‌سازی شود.</p></div></>}{tab==="orders"&&<><h2>سفارش‌های رُستری</h2><div className="cm-growth-empty"><ShoppingBag size={28}/><b>هنوز سفارشی به پنل متصل نیست.</b><p>سفارش‌های واقعی باید با سهم فروشنده، وضعیت آماده‌سازی، ارسال و فاکتور نمایش داده شوند.</p></div></>}{tab==="profile"&&<><h2>پروفایل عمومی رُستری</h2><label>نام رُستری<input value={name} onChange={e=>setName(e.target.value)}/></label><label>معرفی<textarea rows={4} value={description} onChange={e=>setDescription(e.target.value)}/></label><button className="cm-growth-primary" onClick={()=>{saveLocal("rinna-roastery-profile-draft",{name,description});setSaved(true);}}>ذخیره پیش‌نویس <Check size={16}/></button>{saved&&<p className="cm-growth-message">پیش‌نویس در همین مرورگر ذخیره شد؛ هنوز برای عموم منتشر نشده است.</p>}<div className="cm-studio-profile-preview"><span className="cm-kicker">PUBLIC PROFILE PREVIEW</span><h3>{name||"نام رُستری"}</h3><p>{description||"معرفی رُستری در این بخش نمایش داده می‌شود."}</p><small>پیش‌نمایش محلی · هنوز عمومی نشده</small></div></>}</section></div></GrowthShell>;
}
function Loyalty({money}:{money:(n:number)=>string}){
 const [points,setPoints]=useState(()=>readLocal<number>("rinna-coffee-points-demo",120));const [claimed,setClaimed]=useState(false);
 const levels=[{name:"دانه",min:0,next:500,benefit:"دسترسی به پیشنهادهای هفتگی"},{name:"فنجان",min:500,next:1500,benefit:"ارسال رایگان در سفارش‌های منتخب"},{name:"طلایی",min:1500,next:3000,benefit:"پیشنهادهای اختصاصی و هدیه تولد"}];const level=[...levels].reverse().find(l=>points>=l.min)||levels[0];
 return <GrowthShell eyebrow="RINNA REWARDS" title="هر فنجان، یک قدم به مزایای بیشتر." description="باشگاه مشتریان با امتیاز، سطح وفاداری و پاداش؛ این نسخه فقط نمونه‌ی تجربه است و امتیاز قابل خرج واقعی نیست."><div className="cm-loyalty-card"><div className="cm-loyalty-top"><div><span className="cm-kicker">YOUR MEMBERSHIP</span><h2>باشگاه مشتریان RINNA</h2><p>سطح فعلی تو</p><b>{level.name}</b></div><div className="cm-loyalty-emblem"><Crown size={38}/><strong>{points.toLocaleString("fa-IR")}</strong><small>امتیاز آزمایشی</small></div></div><div className="cm-loyalty-progress"><div><span>پیشرفت تا سطح بعدی</span><b>{points.toLocaleString("fa-IR")} / {level.next.toLocaleString("fa-IR")}</b></div><i><span style={{width:Math.min(100,points/level.next*100)+"%"}}/></i></div><p className="cm-loyalty-benefit"><Gift size={18}/>{level.benefit}</p><button className="cm-growth-primary" onClick={()=>{const next=points+50;setPoints(next);saveLocal("rinna-coffee-points-demo",next);setClaimed(true);}}>نمایش دریافت ۵۰ امتیاز آزمایشی <Plus size={16}/></button>{claimed&&<small className="cm-growth-message">امتیاز نمایشی اضافه شد؛ در نسخه‌ی واقعی امتیاز فقط پس از رویداد معتبر مثل سفارش تحویل‌شده محاسبه می‌شود.</small>}</div><div className="cm-tier-grid cm-loyalty-levels">{levels.map(l=><div key={l.name}><Award size={21}/><b>{l.name}</b><small>از {l.min.toLocaleString("fa-IR")} امتیاز</small><p>{l.benefit}</p></div>)}</div></GrowthShell>;
}

export function CoffeePersonalizedShelf({products,money}:{products:GrowthCoffeeProduct[];money:(n:number)=>string}){
 const [history,setHistory]=useState<string[]>(()=>readLocal("rinna-coffee-recently-viewed-v1",[]));
 const [wish,setWish]=useState<string[]>(()=>readLocal<Array<{productId:string}>>("rinna-coffee-wishlist-v1",[]).map(x=>x.productId));
 useEffect(()=>{const refresh=()=>{setHistory(readLocal("rinna-coffee-recently-viewed-v1",[]));setWish(readLocal<Array<{productId:string}>>("rinna-coffee-wishlist-v1",[]).map(x=>x.productId));};window.addEventListener("rinna:coffee-wishlist-updated",refresh);window.addEventListener("rinna:coffee-history-updated",refresh);void syncCoffeeWishlistFromServer();return()=>{window.removeEventListener("rinna:coffee-wishlist-updated",refresh);window.removeEventListener("rinna:coffee-history-updated",refresh);};},[]);
 const signals=[...new Set([...wish,...history])];const anchors=products.filter(p=>signals.includes(p.id));const recommendations=products.filter(p=>!signals.includes(p.id)).map(p=>({p,score:anchors.reduce((sum,a)=>sum+(a.kind===p.kind?2:0)+p.notes.filter(n=>a.notes.includes(n)).length*2+(a.roasteryId===p.roasteryId?1:0),0)})).sort((a,b)=>b.score-a.score).slice(0,3).map(x=>x.p);
 const items=recommendations.length?recommendations:products.filter(p=>p.featured).slice(0,3);
 return <section className="cm-personalized-shelf" dir="rtl"><div className="cm-section-heading"><div><span className="cm-kicker">PICKED AROUND YOUR TASTE</span><h2>{signals.length?"شاید این قهوه‌ها هم به سلیقه‌ات بخورند":"برای شروع، این‌ها را کشف کن"}</h2><p>{signals.length?"بر اساس علاقه‌مندی‌ها و محصولاتی که اخیراً دیده‌ای.":"با دیدن و ذخیره کردن قهوه‌ها، پیشنهادها مرتبط‌تر می‌شوند."}</p></div><a className="cm-text-link" href="/coffeeMarket/finder">تنظیم سلیقه <ArrowLeft size={15}/></a></div><div className="cm-products-grid">{items.map(p=><ProductMini key={p.id} item={p} money={money}/>)}</div></section>;
}
export default function CoffeeMarketGrowth({path,products,money}:Props){
 if(path==="/coffeeMarket/finder")return <Finder products={products} money={money}/>;
 if(path==="/coffeeMarket/compare")return <Compare products={products} money={money}/>;
 if(path==="/coffeeMarket/wholesale")return <Wholesale products={products} money={money}/>;
 if(path==="/coffeeMarket/subscriptions")return <Subscriptions products={products} money={money}/>;
 if(path==="/coffeeMarket/studio")return <RoasteryStudio products={products} money={money}/>;
 if(path==="/coffeeMarket/club")return <Loyalty money={money}/>;
 return <Finder products={products} money={money}/>;
}
export function CoffeeMarketGrowthLinks(){return <section className="cm-growth-hub" dir="rtl"><div className="cm-growth-hub-heading"><span className="cm-kicker">MORE THAN A MARKETPLACE</span><h2>از انتخاب قهوه تا رشد کسب‌وکار</h2><p>ابزارهایی برای خریدارها، کافه‌ها و رُستری‌ها.</p></div><div className="cm-growth-hub-grid"><a href="/coffeeMarket/finder"><Sparkles/><b>قهوه‌یاب هوشمند</b><small>پیشنهاد بر اساس سلیقه</small><ArrowLeft/></a><a href="/coffeeMarket/compare"><Scale/><b>مقایسه‌ی قهوه‌ها</b><small>مشخصات کنار هم</small><ArrowLeft/></a><a href="/coffeeMarket/wholesale"><Store/><b>خرید عمده</b><small>قیمت پلکانی برای کافه‌ها</small><ArrowLeft/></a><a href="/coffeeMarket/subscriptions"><Truck/><b>اشتراک ماهانه</b><small>تحویل دوره‌ای</small><ArrowLeft/></a><a href="/coffeeMarket/studio"><Settings2/><b>پنل رُستری</b><small>مدیریت کسب‌وکار فروشنده</small><ArrowLeft/></a><a href="/coffeeMarket/club"><Crown/><b>باشگاه مشتریان</b><small>امتیاز و مزایا</small><ArrowLeft/></a></div></section>;}
