import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, ArrowRight, BookOpen, Check, ChevronDown, Coffee, Heart, MapPin, Search, ShoppingBag, SlidersHorizontal, Star, Store, Menu, X } from "lucide-react";
import CoffeeMarketGrowth, { CoffeeMarketGrowthLinks, CoffeeCompareButton, CoffeeReviews, CoffeePersonalizedShelf } from "./CoffeeMarketGrowth";
import { addCoffeeToCart, getCoffeeCart, getCoffeeWishlist, isCoffeeWishlisted, removeCoffeeWishlistItem, toggleCoffeeWishlist } from "../services/coffeeMarketCart";
import { useServerCart } from "../services/coffeeMarketServerCart";
import { syncCoffeeWishlistFromServer } from "../services/coffeeMarketServerWishlist";
import { notifyError } from "../utils/alerts";
import { CoffeeAccountPage, CoffeeCartPage, CoffeeCheckoutPage, CoffeeOrderPage, CoffeeOrdersPage, CoffeeProfilePage } from "./CoffeeMarketCommerce";
import { clearCoffeeAuthSession, getCoffeeAuthSession, needsCafeWorkspaceRepair, repairCoffeeCafeSession } from "../services/coffeeMarketIdentity";
import { useCoffeeCatalog, type CoffeeProduct, type CoffeeRoastery } from "../services/coffeeMarketCatalog";
import Navbar from "./Navbar";
import Footer from "./Footer";
import "./CoffeeMarket.css";

type CoffeeWeight = "1000g" | "750g" | "500g" | "250g" | "100g";
export type { CoffeeProduct };
type Roastery = CoffeeRoastery;
type Article = { slug: string; title: string; category: string; date: string; read: string; excerpt: string; body: string[] };

const demoRoasteries: Roastery[] = [
  { id: "north", slug: "north-roastery", name: "نُرث رُستری", city: "تهران", description: "رُستری تخصصی با تمرکز بر شفافیت خاستگاه، پروفایل‌های دقیق رُست و عرضه تازه‌برشت.", since: "۱۳۹۸", products: 12, rating: 4.9, specialties: ["اسپشیالتی", "تک‌خاستگاه", "رُست روشن"] },
  { id: "dawn", slug: "dawn-coffee", name: "دَون کافی", city: "اصفهان", description: "ترکیب‌سازی برای اسپرسو و قهوه‌های روزمره، با ثبات طعمی و کنترل کیفیت هر بچ.", since: "۱۴۰۰", products: 8, rating: 4.8, specialties: ["بلند اسپرسو", "رُست متوسط", "عمده"] },
  { id: "origin", slug: "origin-lab", name: "اُریجین لَب", city: "شیراز", description: "آزمایشگاه کوچک قهوه برای معرفی مزرعه‌ها، فرآوری‌ها و تجربه‌های تازه دم‌آوری.", since: "۱۴۰۱", products: 6, rating: 4.9, specialties: ["میکرولات", "تک‌خاستگاه", "فرآوری خاص"] }
];

const demoProducts: CoffeeProduct[] = [
  { id:"c1",slug:"house-espresso-70-30",name:"هاوس اسپرسو ۷۰/۳۰",kind:"blend",arabica:70,robusta:30,origin:"برزیل · هند",process:"شسته و طبیعی",roast:"متوسط رو به تیره",notes:["شکلات تلخ","فندق","کارامل"],weight:"۱ کیلوگرم",weightGrams:1000,price:890000,rating:4.9,reviews:38,roasteryId:"dawn",roastery:"دَون کافی",description:"بلندی متعادل برای اسپرسو؛ کرمای پایدار، شیرینی شکلاتی و تلخی کنترل‌شده. مناسب کافه‌هایی که خروجی ثابت در نوشیدنی‌های شیری می‌خواهند.",featured:true,stock:"in-stock" },
  { id:"c2",slug:"ethiopia-guji-natural",name:"اتیوپی گوجی نچرال",kind:"single-origin",arabica:100,robusta:0,origin:"اتیوپی · گوجی",process:"نچرال",roast:"روشن",notes:["یاس","بلوبری","مرکبات"],weight:"۲۵۰ گرم",weightGrams:250,price:640000,rating:4.8,reviews:24,roasteryId:"origin",roastery:"اُریجین لَب",description:"قهوه تک‌خاستگاه با رایحه گلی و میوه‌ای، اسیدیته شفاف و پایان‌مزه شیرین. مناسب V60 و دم‌آوری‌های فیلتری.",featured:true,stock:"in-stock" },
  { id:"c3",slug:"daily-espresso-80-20",name:"دیلی اسپرسو ۸۰/۲۰",kind:"blend",arabica:80,robusta:20,origin:"برزیل · ویتنام",process:"طبیعی و شسته",roast:"متوسط",notes:["کاکائو","بادام","شکر قهوه‌ای"],weight:"۱ کیلوگرم",weightGrams:1000,price:970000,rating:4.7,reviews:19,roasteryId:"north",roastery:"نُرث رُستری",description:"بلند روزانه با بدنه متوسط، شیرینی قابل‌توجه و کرمای خوب؛ انتخابی منعطف برای اسپرسو و نوشیدنی‌های بر پایه شیر.",stock:"in-stock" },
  { id:"c4",slug:"colombia-huila-washed",name:"کلمبیا اویلا واشد",kind:"single-origin",arabica:100,robusta:0,origin:"کلمبیا · اویلا",process:"شسته",roast:"روشن تا متوسط",notes:["سیب قرمز","کارامل","چای سیاه"],weight:"۲۵۰ گرم",weightGrams:250,price:720000,rating:4.9,reviews:31,roasteryId:"north",roastery:"نُرث رُستری",description:"تک‌خاستگاه شسته با شیرینی تمیز و اسیدیته متعادل؛ مناسب فیلتری و اسپرسوی روشن.",featured:true,stock:"preorder" },
  { id:"c5",slug:"classic-cafe-60-40",name:"کلاسیک کافه ۶۰/۴۰",kind:"blend",arabica:60,robusta:40,origin:"برزیل · هند",process:"طبیعی",roast:"تیره",notes:["گردو","کاکائو","ادویه"],weight:"۱ کیلوگرم",weightGrams:1000,price:790000,rating:4.6,reviews:14,roasteryId:"dawn",roastery:"دَون کافی",description:"بلند اقتصادی با بدنه قوی و تلخی بیشتر؛ برای کافه‌های پرتردد و نوشیدنی‌های ترکیبی.",stock:"in-stock" },
  { id:"c6",slug:"kenya-kirinyaga",name:"کنیا کیرینیاگا",kind:"single-origin",arabica:100,robusta:0,origin:"کنیا · کیرینیاگا",process:"شسته",roast:"روشن",notes:["انگورفرنگی","گریپ‌فروت","عسل"],weight:"۲۵۰ گرم",weightGrams:250,price:810000,rating:4.8,reviews:17,roasteryId:"origin",roastery:"اُریجین لَب",description:"قهوه‌ای زنده با اسیدیته درخشان و رایحه میوه‌ای؛ برای تجربه فصلی و منوی فیلتری.",stock:"in-stock" }
];

const articles: Article[] = [
  { slug:"blend-or-single-origin",title:"بلند یا تک‌خاستگاه؛ کدام برای کافه شما مناسب‌تر است؟",category:"راهنمای خرید",date:"۱۴۰۵/۰۹/۱۰",read:"۶ دقیقه",excerpt:"تفاوت این دو انتخاب فقط در ترکیب دانه‌ها نیست؛ هدف نوشیدنی، ثبات طعم و نوع مشتری هم مهم است.",body:["بلند از ترکیب دانه‌هایی با ویژگی‌های متفاوت ساخته می‌شود تا به پروفایل طعمی مشخص و تکرارپذیر برسد. تک‌خاستگاه اما شخصیت یک منطقه، مزرعه یا محموله را نشان می‌دهد.","برای منوی پرتردد و نوشیدنی‌های شیری، یک بلند خوش‌ساخت می‌تواند ثبات و بدنه مناسبی فراهم کند. برای منوی فیلتری یا پیشنهاد فصلی، تک‌خاستگاه فرصت روایت خاستگاه و تجربه طعمی متفاوت را می‌دهد.","بهترین انتخاب از تست در دستور واقعی کافه می‌آید: نسبت عصاره‌گیری، شیرینی، اسیدیته، هزینه هر شات و بازخورد مشتری را کنار هم بسنجید."] },
  { slug:"arabica-robusta-ratio",title:"درصد عربیکا و روبوستا چه چیزی درباره قهوه می‌گوید؟",category:"شناخت قهوه",date:"۱۴۰۵/۰۹/۰۶",read:"۴ دقیقه",excerpt:"نسبت ترکیب روی بدنه، کافئین، کرما و تجربه فنجان اثر می‌گذارد؛ اما تنها معیار کیفیت نیست.",body:["درصد عربیکا و روبوستا یکی از مشخصات مهم بلند است. عربیکا معمولاً تنوع عطری و اسیدیته بیشتری دارد و روبوستا می‌تواند بدنه، تلخی و کرمای بیشتری ایجاد کند.","این درصد به‌تنهایی کیفیت را تعیین نمی‌کند. خاستگاه، گونه، فرآوری، تازگی رُست و مهارت عصاره‌گیری هم در نتیجه فنجان نقش دارند.","هنگام خرید، نسبت را با نوع دستگاه، رسپی، نوشیدنی‌های منو و قیمت تمام‌شده کنار هم بررسی کنید."] },
  { slug:"fresh-roast-storage",title:"چطور تازگی قهوه رُست‌شده را حفظ کنیم؟",category:"نگهداری",date:"۱۴۰۵/۰۹/۰۲",read:"۵ دقیقه",excerpt:"از زمان استراحت بعد از رُست تا بسته‌بندی و نگهداری روزانه؛ چند نکته ساده برای حفظ عطر قهوه.",body:["قهوه پس از رُست به زمان کوتاهی برای خروج گاز نیاز دارد. زمان مناسب مصرف به درجه رُست، نوع دانه و روش دم‌آوری وابسته است.","قهوه را در بسته‌بندی مناسب، دور از نور، گرما، رطوبت و بوهای شدید نگهداری کنید. باز و بسته کردن مکرر ظرف، تماس با هوا را افزایش می‌دهد.","برای کافه، خرید در حجم متناسب با مصرف واقعی معمولاً بهتر از انبارکردن طولانی‌مدت است. تاریخ رُست و شماره بچ را هنگام تحویل ثبت کنید."] }
];

const money = (value:number) => new Intl.NumberFormat("fa-IR").format(value) + " تومان";
const readQuery = () => new URLSearchParams(window.location.search);
const readFilters = () => {
  const p = readQuery();
  const pathParts = window.location.pathname.split("/").filter(Boolean);
  const category = pathParts[0] === "coffeeMarket" && pathParts[1] === "categories" ? pathParts[2] : "";
  const pathKind = category === "blend" ? "blend" : category === "single-origin" ? "single-origin" : "all";
  const requestedWeight=p.get("weight") as CoffeeWeight|null;
  const validWeights:CoffeeWeight[]=["1000g","750g","500g","250g","100g"];
  return { q:p.get("q")||"", kind:p.get("kind")||pathKind, arabicaTarget:p.has("arabica")?Number(p.get("arabica")):null, weight:requestedWeight&&validWeights.includes(requestedWeight)?requestedWeight:null, sort:p.get("sort")||"featured" };
};
function upsertMeta(name:string,content:string,property=false) {
  const selector = property ? 'meta[property="' + name + '"]' : 'meta[name="' + name + '"]';
  let element = document.head.querySelector(selector) as HTMLMetaElement|null;
  if (!element) { element=document.createElement("meta"); if(property) element.setAttribute("property",name); else element.name=name; document.head.appendChild(element); }
  element.content=content;
}
function Seo({title,description,type="website",json}: {title:string;description:string;type?:string;json?:unknown}) {
  useEffect(() => {
    document.title=title;
    upsertMeta("description",description);
    upsertMeta("og:title",title,true);
    upsertMeta("og:description",description,true);
    upsertMeta("og:type",type,true);
    upsertMeta("twitter:card","summary");
    let canonical=document.head.querySelector('link[rel="canonical"]') as HTMLLinkElement|null;
    if(!canonical){canonical=document.createElement("link");canonical.rel="canonical";document.head.appendChild(canonical);}
    canonical.href=window.location.origin+window.location.pathname;
    let script=document.getElementById("rinna-coffee-jsonld") as HTMLScriptElement|null;
    if(!script){script=document.createElement("script");script.id="rinna-coffee-jsonld";script.type="application/ld+json";document.head.appendChild(script);}
    const segments=window.location.pathname.split("/").filter(Boolean);
    const breadcrumb={"@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"خانه","item":window.location.origin+"/"},...segments.map((segment,index)=>({"@type":"ListItem","position":index+2,"name":segment==="coffeeMarket"?"بازار قهوه":segment==="products"?"محصولات":segment==="roasteries"?"رُستری‌ها":segment==="articles"?"مجله قهوه":segment==="categories"?"دسته‌بندی":decodeURIComponent(segment).replace(/-/g," "),"item":window.location.origin+"/"+segments.slice(0,index+1).join("/")}))]};
    const pageSchema:Record<string,unknown>=json&&typeof json==="object"?{...(json as Record<string,unknown>)}:{"@type":"WebPage","name":title,"description":description};
    delete pageSchema["@context"];
    const structured={"@context":"https://schema.org","@graph":[pageSchema,breadcrumb]};
    script.textContent=JSON.stringify(structured);
    return () => { const node=document.getElementById("rinna-coffee-jsonld"); if(node) node.remove(); };
  },[title,description,type,json]);
  return null;
}
function Header({active="shop"}:{active?:string}) {
  const session=getCoffeeAuthSession();
  const [wishlistCount,setWishlistCount]=useState(getCoffeeWishlist().length);
  const [mobileOpen,setMobileOpen]=useState(false);
  useEffect(()=>{const update=()=>setWishlistCount(getCoffeeWishlist().length);window.addEventListener("rinna:coffee-wishlist-updated",update);void syncCoffeeWishlistFromServer();return()=>window.removeEventListener("rinna:coffee-wishlist-updated",update);},[]);
  useEffect(()=>{if(!mobileOpen)return;const previous=document.body.style.overflow;document.body.style.overflow="hidden";const onKey=(event:KeyboardEvent)=>{if(event.key==="Escape")setMobileOpen(false);};window.addEventListener("keydown",onKey);return()=>{document.body.style.overflow=previous;window.removeEventListener("keydown",onKey);};},[mobileOpen]);
  const close=()=>setMobileOpen(false);
  return <header className="cm-header"><a className="cm-brand" href="/coffeeMarket"><span className="cm-brand-mark"><Coffee size={22}/></span><span><b>RINNA</b><small>COFFEE MARKET</small></span></a><nav className="cm-desktop-nav"><a className={active==="shop"?"active":""} href="/coffeeMarket">خرید قهوه</a><a className={active==="roasteries"?"active":""} href="/coffeeMarket/roasteries">رُستری‌ها</a><a className={active==="articles"?"active":""} href="/coffeeMarket/articles">مجله قهوه</a><a href="/coffeeMarket/finder">قهوه‌یاب</a><a href="/coffeeMarket/wholesale">خرید عمده</a><a href="/roastery/login">همکاری با ما</a></nav><div className="cm-header-actions"><a className="cm-orders-header-link" href="/coffeeMarket/orders">سفارش‌ها</a><a className="cm-wishlist-header-link" href="/coffeeMarket/wishlist"><Heart size={16}/> علاقه‌مندی‌ها <b>{wishlistCount.toLocaleString("fa-IR")}</b></a><a className="cm-account-header-link" href={session?"/coffeeMarket/profile":"/coffeeMarket/account"}>{session?session.fullName:"ورود / ثبت‌نام"}</a>{session&&<button type="button" className="cm-logout-header" onClick={()=>{clearCoffeeAuthSession();window.location.reload();}}>خروج</button>}<a className="cm-header-home" href="/">وب‌سایت RINNA <ArrowLeft size={15}/></a><button type="button" className="cm-mobile-menu-trigger" aria-label={mobileOpen?"بستن منو":"باز کردن منو"} aria-expanded={mobileOpen} aria-controls="cm-mobile-navigation" onClick={()=>setMobileOpen(v=>!v)}>{mobileOpen?<X size={22}/>:<Menu size={22}/>}</button></div>{mobileOpen&&<><button type="button" className="cm-mobile-menu-backdrop" aria-label="بستن منو" onClick={close}/><nav id="cm-mobile-navigation" className="cm-mobile-menu" aria-label="ناوبری بازار قهوه"><div className="cm-mobile-menu-top"><b>منوی بازار قهوه</b><button type="button" aria-label="بستن منو" onClick={close}><X size={20}/></button></div><a href="/coffeeMarket" onClick={close}>خرید قهوه</a><a href="/coffeeMarket/finder" onClick={close}>قهوه‌یاب</a><a href="/coffeeMarket/for-you" onClick={close}>پیشنهادهای من</a><a href="/coffeeMarket/compare" onClick={close}>مقایسه محصولات</a><a href="/coffeeMarket/roasteries" onClick={close}>رُستری‌ها</a><a href="/coffeeMarket/wholesale" onClick={close}>خرید عمده</a><a href="/roastery/login" onClick={close}>همکاری با ما؛ ویژه رستری‌ها</a><a href="/coffeeMarket/subscriptions" onClick={close}>اشتراک ماهانه</a><a href="/coffeeMarket/club" onClick={close}>باشگاه مشتریان</a><a href="/coffeeMarket/studio" onClick={close}>پنل رُستری</a><a href="/coffeeMarket/articles" onClick={close}>مجله قهوه</a><a href="/coffeeMarket/orders" onClick={close}>سفارش‌های من</a><a href="/coffeeMarket/wishlist" onClick={close}>علاقه‌مندی‌ها</a><a href={session?"/coffeeMarket/profile":"/coffeeMarket/account"} onClick={close}>حساب کاربری</a></nav></>}</header>;
}
function WishlistButton({item}:{item:CoffeeProduct}) {
  const [saved,setSaved]=useState(()=>isCoffeeWishlisted(item.id));
  const [busy,setBusy]=useState(false);
  useEffect(()=>{const update=()=>setSaved(isCoffeeWishlisted(item.id));window.addEventListener("rinna:coffee-wishlist-updated",update);return()=>window.removeEventListener("rinna:coffee-wishlist-updated",update);},[item.id]);
  const toggle=()=>{
    if(busy)return;
    setBusy(true);
    toggleCoffeeWishlist({productId:item.id,slug:item.slug,name:item.name,weightGrams:item.weightGrams,weightLabel:item.weight,price:item.price,roastery:item.roastery,variantId:item.variantId,roasteryId:item.roasteryId})
      .then(next=>setSaved(next))
      .catch(error=>notifyError("علاقه‌مندی‌ها به‌روزرسانی نشد",error instanceof Error?error.message:""))
      .finally(()=>setBusy(false));
  };
  return <button type="button" className={`cm-wishlist-toggle${saved?" is-saved":""}`} disabled={busy} aria-label={saved?"حذف از علاقه‌مندی‌ها":"افزودن به علاقه‌مندی‌ها"} aria-pressed={saved} onClick={toggle}><Heart size={17} fill={saved?"currentColor":"none"}/></button>;
}
const roasterySlugFor=(id:string)=>{const match=demoRoasteries.find(r=>r.id===id);return match?match.slug:"";};
function ProductCard({item}:{item:CoffeeProduct}) {
  const [quantity,setQuantity]=useState(1);
  const [added,setAdded]=useState(false);
  return <article className="cm-product-card">
    <div className="cm-product-visual"><a className={"cm-product-art art-"+item.roasteryId} href={"/coffeeMarket/products/"+item.slug} aria-label={"مشاهده "+item.name}><span className="cm-art-stamp">RINNA / FRESH ROAST</span><Coffee size={52}/><span className="cm-art-weight">{item.weight}</span></a><WishlistButton item={item}/></div>
    <div className="cm-product-content"><div className="cm-card-meta"><span>{item.kind==="blend"?"بلند":"تک‌خاستگاه"}</span><span><Star size={13} fill="currentColor"/> {item.rating}</span></div><h3><a href={"/coffeeMarket/products/"+item.slug}>{item.name}</a></h3><p className="cm-origin">{item.origin}</p><div className="cm-composition"><span>عربیکا {item.arabica}%</span><span>روبوستا {item.robusta}%</span></div><div className="cm-composition-track"><i style={{width:item.arabica+"%"}}/></div><div className="cm-product-price-row"><strong>{money(item.price)}</strong><small>{item.weight}</small></div><div className="cm-product-actions"><div className="cm-card-qty"><button type="button" aria-label="کم کردن تعداد" disabled={quantity<=1} onClick={()=>setQuantity(value=>Math.max(1,value-1))}>−</button><span>{quantity.toLocaleString("fa-IR")}</span><button type="button" aria-label="زیاد کردن تعداد" onClick={()=>setQuantity(value=>value+1)}>＋</button></div><button type="button" className={`cm-card-add-btn${added?" is-added":""}`} onClick={()=>{addCoffeeToCart({productId:item.id,slug:item.slug,name:item.name,weightGrams:item.weightGrams,weightLabel:item.weight,price:item.price,roastery:item.roastery,variantId:item.variantId,roasteryId:item.roasteryId},quantity).then(()=>setAdded(true)).catch(error=>notifyError("افزودن به سبد ناموفق بود",error instanceof Error?error.message:""));}}><ShoppingBag size={16}/>{added?"به سبد اضافه شد":"افزودن به سبد"}</button></div><div className="cm-card-compare"><CoffeeCompareButton product={item}/></div><small className="cm-card-roastery">رُستری: <a href={"/coffeeMarket/roasteries/"+(item.roasterySlug||roasterySlugFor(item.roasteryId))}>{item.roastery}</a></small></div>
  </article>;
}
function CartBottomBar() {
  const session=getCoffeeAuthSession();
  const server=useServerCart(Boolean(session));
  const [localItems,setLocalItems]=useState(getCoffeeCart);
  useEffect(()=>{const update=()=>setLocalItems(getCoffeeCart());window.addEventListener("rinna:coffee-cart-updated",update);return()=>window.removeEventListener("rinna:coffee-cart-updated",update);},[]);
  const items=session?server.items:localItems;
  const count=items.reduce((sum,item)=>sum+item.quantity,0),total=items.reduce((sum,item)=>sum+item.price*item.quantity,0);
  return <a className="cm-floating-cart" href="/coffeeMarket/cart" dir="rtl" aria-label={count?"مشاهده سبد خرید؛ "+count.toLocaleString("fa-IR")+" قلم، جمع "+money(total):"مشاهده سبد خرید خالی"} title="مشاهده سبد خرید"><ShoppingBag size={25}/><span className="cm-floating-cart-count">{count.toLocaleString("fa-IR")}</span><span className="cm-floating-cart-total">{money(total)}</span></a>;
}
function WishlistPage() {
  const [items,setItems]=useState(getCoffeeWishlist);
  useEffect(()=>{const update=()=>setItems(getCoffeeWishlist());window.addEventListener("rinna:coffee-wishlist-updated",update);void syncCoffeeWishlistFromServer();return()=>window.removeEventListener("rinna:coffee-wishlist-updated",update);},[]);
  const remove=(productId:string)=>{removeCoffeeWishlistItem(productId).catch(error=>notifyError("حذف از علاقه‌مندی‌ها ناموفق بود",error instanceof Error?error.message:""));};
  return <><Seo title="علاقه‌مندی‌های قهوه | RINNA" description="قهوه‌هایی که برای خرید در بازار قهوه RINNA ذخیره کرده‌ای."/><Header/><main className="cm-subpage" dir="rtl"><div className="cm-subpage-hero"><span className="cm-kicker">YOUR WISHLIST</span><h1>قهوه‌هایی که<br/>چشم‌انتظارشان هستی.</h1><p>محصولات ذخیره‌شده برای بررسی و خرید بعدی.</p></div>{items.length?<div className="cm-products-grid cm-wishlist-grid">{items.map(item=><article className="cm-wishlist-card" key={item.productId}><a href={"/coffeeMarket/products/"+item.slug}><span className="cm-wishlist-card-art"><Coffee size={34}/></span><b>{item.name}</b><small>{item.roastery} · {item.weightLabel}</small><strong>{money(item.price)}</strong></a><div><button type="button" className="cm-secondary" onClick={()=>{addCoffeeToCart(item).catch(error=>notifyError("افزودن به سبد ناموفق بود",error instanceof Error?error.message:""));}}>افزودن به سبد</button><button type="button" className="cm-wishlist-remove" onClick={()=>remove(item.productId)}>حذف</button></div></article>)}</div>:<div className="cm-commerce-empty"><Heart size={38}/><h2>هنوز قهوه‌ای ذخیره نکردی.</h2><p>با لمس قلب روی کارت هر محصول، آن را به این فهرست اضافه کن.</p><a className="cm-primary" href="/coffeeMarket">کشف قهوه‌ها <ArrowLeft size={16}/></a></div>}</main><CartBottomBar/><Footer/></>;
}
function ArticleCard({item}:{item:Article}) {
  return <article className="cm-article-card"><div className="cm-article-art"><BookOpen size={27}/><span>RINNA JOURNAL</span></div><div><small>{item.category} · {item.read}</small><h3><a href={"/coffeeMarket/articles/"+item.slug}>{item.title}</a></h3><p>{item.excerpt}</p><a className="cm-text-link" href={"/coffeeMarket/articles/"+item.slug}>ادامه مطلب <ArrowLeft size={15}/></a></div></article>;
}
function SortMenu({value,onChange}:{value:string;onChange:(value:string)=>void}) {
  const [open,setOpen]=useState(false);
  const options=[{value:"featured",label:"منتخب RINNA"},{value:"rating",label:"بالاترین امتیاز"},{value:"price-asc",label:"ارزان به گران"},{value:"price-desc",label:"گران به ارزان"}];
  const selected=options.find(option=>option.value===value)||options[0];
  return <div className="cm-sort-menu"><button type="button" className="cm-sort-trigger" aria-expanded={open} onClick={()=>setOpen(!open)}>{selected.label}<ChevronDown size={14}/></button>{open&&<div className="cm-sort-options" role="menu">{options.map(option=><button type="button" role="menuitem" className={option.value===value?"active":""} key={option.value} onClick={()=>{onChange(option.value);setOpen(false);}}>{option.label}</button>)}</div>}</div>;
}
function ListingPage() {
  const { products, roasteries, source }=useCoffeeCatalog(demoProducts,demoRoasteries);
  const [filters,setFilters]=useState(readFilters);
  const [showFilters,setShowFilters]=useState(false);
  useEffect(()=>{const onPop=()=>setFilters(readFilters());window.addEventListener("popstate",onPop);return()=>window.removeEventListener("popstate",onPop);},[]);
  const update=(patch:Partial<ReturnType<typeof readFilters>>) => {
    const next={...filters,...patch};setFilters(next);
    const params=new URLSearchParams();
    if(next.q)params.set("q",next.q);if(next.kind!=="all")params.set("kind",next.kind);
    if(next.arabicaTarget!==null)params.set("arabica",String(next.arabicaTarget));
    if(next.weight)params.set("weight",next.weight);
    if(next.sort!=="featured")params.set("sort",next.sort);
    const query=params.toString();window.history.replaceState({}, "", window.location.pathname+(query?"?"+query:""));
  };
  const filtered=useMemo(()=>{
    const q=filters.q.trim().toLocaleLowerCase("fa");
    const result=products.filter(p=>(filters.kind==="all"||p.kind===filters.kind)&&(filters.arabicaTarget===null||Math.abs(p.arabica-filters.arabicaTarget)<=10)&&(filters.weight===null||p.weightGrams===Number(filters.weight.replace("g","")))&&(!q||[p.name,p.origin,p.roastery,...p.notes].join(" ").toLocaleLowerCase("fa").includes(q)));
    if(filters.sort==="price-asc")return result.sort((a,b)=>a.price-b.price);
    if(filters.sort==="price-desc")return result.sort((a,b)=>b.price-a.price);
    if(filters.sort==="rating")return result.sort((a,b)=>b.rating-a.rating);
    return result.sort((a,b)=>Number(!!b.featured)-Number(!!a.featured));
  },[filters,products]);
  const clear=()=>{if(window.location.pathname.startsWith("/coffeeMarket/categories/"))window.history.replaceState({}, "", "/coffeeMarket");update({q:"",kind:"all",arabicaTarget:null,weight:null,sort:"featured"});};
  return <><Seo title="خرید قهوه تازه‌برشت از رُستری‌های تخصصی | RINNA" description="خرید قهوه بلند و تک‌خاستگاه از رُستری‌های تخصصی؛ فیلتر بر اساس درصد عربیکا و روبوستا، خاستگاه، طعم و نوع قهوه." json={{"@context":"https://schema.org","@type":"CollectionPage","name":"بازار قهوه RINNA","description":"بازار تخصصی قهوه از رُستری‌ها","url":window.location.href}}/><Header/>
    <main className="cm-main" dir="rtl"><section className="cm-hero"><div className="cm-hero-copy"><span className="cm-kicker">THE ART OF BETTER COFFEE</span><h1>قهوه‌ات را<br/><em>دقیق‌تر</em> انتخاب کن.</h1><p>از بلندهای متعادل اسپرسو تا تک‌خاستگاه‌های فصل؛ مستقیماً از رُستری‌های تخصصی کشف و انتخاب کن.</p><div className="cm-hero-actions"><a href="#coffee-products" className="cm-primary">کشف قهوه‌ها <ArrowLeft size={17}/></a><a href="/coffeeMarket/roasteries" className="cm-secondary">آشنایی با رُستری‌ها</a></div><div className="cm-hero-proof"><span><Check size={14}/> فقط رُستری تخصصی</span><span><Check size={14}/> مشخصات ترکیب شفاف</span><span><Check size={14}/> انتخاب بر اساس سلیقه</span></div></div><div className="cm-hero-visual"><div className="cm-orbit cm-orbit-one"><i/></div><div className="cm-orbit cm-orbit-two"><i/></div><div className="cm-orbit cm-orbit-three"><i/></div><div className="cm-coffee-disc"><div className="cm-disc-inner"><span className="cm-hero-bean" aria-hidden="true"/><span>FRESHLY<br/>ROASTED</span></div></div><span className="cm-floating-note note-a">ORIGIN / BLEND</span><span className="cm-floating-note note-b">TRACE YOUR TASTE</span><div className="cm-hero-caption">از دانه تا فنجان، انتخاب با توست.</div></div></section>
      <section className="cm-intro-strip"><div><span>01 / CURATED ROASTERIES</span><b>رُستری‌های منتخب</b></div><div><span>02 / TRANSPARENT BLENDS</span><b>ترکیب دقیق و قابل مقایسه</b></div><div><span>03 / COFFEE KNOWLEDGE</span><b>راهنمای انتخاب و دم‌آوری</b></div></section>
      <section className="cm-discovery-band"><div className="cm-discovery-heading"><span className="cm-kicker">FIND YOUR NEXT CUP</span><h2>از کجا شروع کنیم؟</h2><p>چه برای اسپرسوی روزانه انتخاب می‌کنی، چه دنبال طعم تازه‌ای هستی؛ مسیر مناسب را پیدا کن.</p></div><div className="cm-discovery-cards"><a href="/coffeeMarket/categories/blend"><span className="cm-discovery-icon"><Coffee size={23}/></span><b>بلندهای متعادل</b><small>برای اسپرسو و نوشیدنی‌های شیری</small><em>مشاهده بلندها <ArrowLeft size={14}/></em></a><a href="/coffeeMarket/categories/single-origin"><span className="cm-discovery-icon"><BookOpen size={23}/></span><b>تک‌خاستگاه‌های خاص</b><small>کشف خاستگاه و تجربه‌های طعمی تازه</small><em>کشف تک‌خاستگاه <ArrowLeft size={14}/></em></a><a href="/coffeeMarket/finder"><span className="cm-discovery-icon"><Search size={23}/></span><b>هنوز مطمئن نیستی؟</b><small>با چند سؤال کوتاه قهوه مناسب را پیدا کن</small><em>شروع قهوه‌یاب <ArrowLeft size={14}/></em></a></div></section>
      <section className="cm-shop-section" id="coffee-products"><div className="cm-section-heading"><div><span className="cm-kicker">THE COFFEE SELECTION</span><h2>قهوه مناسب فنجان تو</h2><p>نوع قهوه و نسبت عربیکا را تنظیم کن تا انتخاب‌ها دقیق‌تر شوند.</p></div><button className="cm-filter-toggle" onClick={()=>setShowFilters(!showFilters)}><SlidersHorizontal size={17}/> فیلترها <ChevronDown size={15}/></button></div>
        <div className="cm-shop-layout"><aside className={showFilters?"cm-filters open":"cm-filters"}><div className="cm-filter-head"><b>فیلتر محصولات</b><button onClick={clear}>حذف فیلترها</button></div><label className="cm-search"><Search size={17}/><input aria-label="جست‌وجو در قهوه‌ها" value={filters.q} onChange={e=>update({q:e.target.value})} placeholder="نام قهوه، خاستگاه، رُستری..."/></label><div className="cm-filter-group"><b>نوع قهوه</b><label><input type="radio" name="coffee-kind" checked={filters.kind==="all"} onChange={()=>update({kind:"all"})}/> همه قهوه‌ها</label><label><input type="radio" name="coffee-kind" checked={filters.kind==="blend"} onChange={()=>update({kind:"blend"})}/> بلند (Blend)</label><label><input type="radio" name="coffee-kind" checked={filters.kind==="single-origin"} onChange={()=>update({kind:"single-origin"})}/> تک‌خاستگاه (Single Origin)</label></div>
          <div className="cm-filter-group"><b>وزن بسته</b><div className="cm-weight-options">{([{value:"1000g",label:"۱ کیلوگرم"},{value:"750g",label:"۷۵۰ گرم"},{value:"500g",label:"۵۰۰ گرم"},{value:"250g",label:"۲۵۰ گرم"},{value:"100g",label:"۱۰۰ گرم"}] as {value:CoffeeWeight;label:string}[]).map(option=>{const count=products.filter(p=>p.weightGrams===Number(option.value.replace("g",""))&&(filters.kind==="all"||p.kind===filters.kind)).length;return <button type="button" key={option.value} className={filters.weight===option.value?"active":""} disabled={count===0} aria-pressed={filters.weight===option.value} onClick={()=>update({weight:filters.weight===option.value?null:option.value})}><span>{option.label}</span><small>{count.toLocaleString("fa-IR")}</small></button>;})}</div><small>فقط وزن‌هایی که در کاتالوگ فعلی موجودند قابل انتخاب هستند.</small></div>
          <div className="cm-filter-group"><div className="cm-range-title"><b>ترکیب عربیکا / روبوستا</b><strong>{filters.arabicaTarget===null?"بدون محدودیت":filters.arabicaTarget+"٪ / "+(100-filters.arabicaTarget)+"٪"}</strong></div><input aria-label="درصد عربیکا؛ روبوستا به‌صورت مکمل" className="cm-range" type="range" min="0" max="100" step="10" value={filters.arabicaTarget===null?70:filters.arabicaTarget} onChange={e=>update({arabicaTarget:Number(e.target.value)})}/><div className="cm-range-labels"><span>۰٪ عربیکا</span><span>۱۰۰٪ عربیکا</span></div><div className="cm-composition-preview"><span>عربیکا <b>{filters.arabicaTarget===null?"همه":filters.arabicaTarget+"٪"}</b></span><span>روبوستا <b>{filters.arabicaTarget===null?"همه":(100-filters.arabicaTarget)+"٪"}</b></span></div><small>با جابه‌جایی نشانگر، نسبت روبوستا به‌صورت مکمل تنظیم می‌شود. نتایج با تلورانس ۱۰٪ بر اساس درصد واقعی ثبت‌شده هر محصول فیلتر می‌شوند.</small></div>
          <div className="cm-filter-group"><b>مرتب‌سازی</b><SortMenu value={filters.sort} onChange={value=>update({sort:value})}/></div></aside>
          <div className="cm-products-area"><div className="cm-results-bar"><span>{filtered.length.toLocaleString("fa-IR")} محصول پیدا شد</span><span>{source==="server"?"کاتالوگ متصل به سرور RINNA":source==="loading"?"در حال دریافت از سرور…":"کاتالوگ نمونه؛ هنوز محصولی در سرور منتشر نشده"}</span></div>{filtered.length?<div className="cm-products-grid">{filtered.map(p=><ProductCard key={p.id} item={p}/>)}</div>:<div className="cm-empty"><Coffee size={34}/><b>با این ترکیب قهوه‌ای پیدا نشد.</b><span>بازه عربیکا یا عبارت جست‌وجو را تغییر بده.</span><button onClick={clear}>پاک کردن فیلترها</button></div>}</div>
        </div>
      </section>
      <section className="cm-roastery-promo"><div><span className="cm-kicker">MEET THE ROASTERS</span><h2>پشت هر فنجان خوب،<br/>یک رُستری دقیق ایستاده.</h2><p>پروفایل رُست، تخصص و داستان هر رُستری را بشناس و انتخابت را آگاهانه‌تر کن.</p><a className="cm-primary" href="/coffeeMarket/roasteries">دیدن رُستری‌ها <ArrowLeft size={17}/></a></div><div className="cm-roastery-mini-list">{roasteries.map(r=><a href={"/coffeeMarket/roasteries/"+r.slug} key={r.id}><span className="cm-roastery-avatar"><Store size={20}/></span><span><b>{r.name}</b><small><MapPin size={12}/>{r.city} · {r.products} قهوه</small></span><ArrowLeft size={16}/></a>)}</div></section>
      <CoffeePersonalizedShelf products={products} money={money}/><CoffeeMarketGrowthLinks/><section className="cm-roastery-join"><div><span className="cm-kicker">BECOME A RINNA ROASTING PARTNER</span><h2>رستری هستی؟<br/>جای تو در RINNA خالیه.</h2><p>محصولاتت را به خریداران و کافه‌ها معرفی کن، کاتالوگت را مدیریت کن و سفارش‌های عمده را در یک فضای کاری دنبال کن.</p></div><div className="cm-roastery-join-actions"><a className="cm-primary" href="/contact?role=roastery">درخواست همکاری با RINNA <ArrowLeft size={17}/></a><a className="cm-secondary" href="/roastery/login">ورود مدیر رستری</a></div></section><section className="cm-journal-section"><div className="cm-section-heading"><div><span className="cm-kicker">RINNA COFFEE JOURNAL</span><h2>کمی بیشتر درباره قهوه</h2></div><a className="cm-text-link" href="/coffeeMarket/articles">همه مقاله‌ها <ArrowLeft size={16}/></a></div><div className="cm-articles-grid">{articles.slice(0,2).map(a=><ArticleCard key={a.slug} item={a}/>)}</div></section>
    </main><CartBottomBar/><Footer/></>;
}
function RoasteriesPage(){
 const { roasteries }=useCoffeeCatalog(demoProducts,demoRoasteries);
 return <><Seo title="رُستری‌های تخصصی قهوه | RINNA" description="رُستری‌های تخصصی عضو بازار قهوه RINNA را بشناسید؛ پروفایل، شهر، تخصص و قهوه‌های عرضه‌شده." json={{"@context":"https://schema.org","@type":"CollectionPage","name":"رُستری‌های قهوه RINNA"}}/><Header active="roasteries"/><main className="cm-subpage" dir="rtl"><div className="cm-subpage-hero"><span className="cm-kicker">OUR ROASTING PARTNERS</span><h1>آدم‌های پشت<br/>قهوه‌های خوب.</h1><p>این بازار به رُستری‌های تخصصی اختصاص دارد؛ هر پروفایل، پنجره‌ای به سبک رُست و انتخاب دانه‌هاست.</p></div><div className="cm-roasteries-grid">{roasteries.map(r=><article className="cm-roastery-card" key={r.id}><div className="cm-roastery-card-art"><Store size={34}/><span>R / ROASTERY</span></div><div className="cm-roastery-card-body"><div className="cm-card-meta"><span><MapPin size={13}/>{r.city}</span><span><Star size={13} fill="currentColor"/>{r.rating}</span></div><h2><a href={"/coffeeMarket/roasteries/"+r.slug}>{r.name}</a></h2><p>{r.description}</p><div className="cm-tag-row">{r.specialties.map(s=><span key={s}>{s}</span>)}</div><a className="cm-text-link" href={"/coffeeMarket/roasteries/"+r.slug}>مشاهده رُستری <ArrowLeft size={15}/></a></div></article>)}</div></main><Footer/></>;
}
function RoasteryDetail({slug}:{slug:string}){
 const { products, roasteries, source }=useCoffeeCatalog(demoProducts,demoRoasteries);
 const r=roasteries.find(x=>x.slug===slug);const items=products.filter(p=>r&&p.roasteryId===r.id);
 if(!r)return <NotFound/>;
 return <><Seo title={r.name+" | رُستری تخصصی در بازار قهوه RINNA"} description={r.description} json={{"@context":"https://schema.org","@type":"Organization","name":r.name,"address":{"@type":"PostalAddress","addressLocality":r.city}}}/><Header active="roasteries"/><main className="cm-subpage" dir="rtl"><a className="cm-back" href="/coffeeMarket/roasteries"><ArrowRight size={16}/> بازگشت به رُستری‌ها</a><section className="cm-roastery-profile"><div className="cm-profile-art"><Store size={54}/><span>ROASTERY PROFILE</span></div><div><span className="cm-kicker">SPECIALTY ROASTERY · {r.since}</span><h1>{r.name}</h1><p>{r.description}</p><div className="cm-profile-meta"><span><MapPin size={15}/>{r.city}</span><span><Star size={15}/>{r.rating} امتیاز</span><span><Coffee size={15}/>{items.length} محصول فعال{source==="demo"?" در کاتالوگ نمونه":""}</span></div><div className="cm-tag-row">{r.specialties.map(s=><span key={s}>{s}</span>)}</div></div></section><div className="cm-section-heading"><div><span className="cm-kicker">ROASTERY CATALOG</span><h2>قهوه‌های {r.name}</h2></div></div><div className="cm-products-grid">{items.map(p=><ProductCard key={p.id} item={p}/>)}</div></main><Footer/></>;
}
function AddToCartControl({product}:{product:CoffeeProduct}) {
  const [quantity,setQuantity]=useState(1);
  const [added,setAdded]=useState(false);
  return <div className="cm-add-cart-row"><div className="cm-quantity-control"><button type="button" aria-label="کم کردن تعداد" disabled={quantity<=1} onClick={()=>setQuantity(value=>Math.max(1,value-1))}><MinusIcon/></button><span>{quantity.toLocaleString("fa-IR")}</span><button type="button" aria-label="زیاد کردن تعداد" onClick={()=>setQuantity(value=>value+1)}><PlusIcon/></button></div><button type="button" className="cm-primary cm-add-cart-button" onClick={()=>{addCoffeeToCart({productId:product.id,slug:product.slug,name:product.name,weightGrams:product.weightGrams,weightLabel:product.weight,price:product.price,roastery:product.roastery,variantId:product.variantId,roasteryId:product.roasteryId},quantity).then(()=>setAdded(true)).catch(error=>notifyError("افزودن به سبد ناموفق بود",error instanceof Error?error.message:""));}}><ShoppingBag size={17}/>{added?"به سبد اضافه شد":"افزودن به سبد خرید"}</button><a className="cm-cart-shortcut" href="/coffeeMarket/cart">مشاهده سبد خرید <ArrowLeft size={14}/></a></div>;
}
function MinusIcon(){return <span aria-hidden="true">−</span>;}
function PlusIcon(){return <span aria-hidden="true">＋</span>;}
function ProductDetailPage({slug}:{slug:string}){
  const { products, roasteries, source, refresh }=useCoffeeCatalog(demoProducts,demoRoasteries);
  const p=products.find(x=>x.slug===slug);
  const [galleryView,setGalleryView]=useState<"pack"|"profile"|"origin">("pack");
  useEffect(()=>{if(!p)return;const history=JSON.parse(localStorage.getItem("rinna-coffee-recently-viewed-v1")||"[]") as string[];localStorage.setItem("rinna-coffee-recently-viewed-v1",JSON.stringify([p.id,...history.filter(id=>id!==p.id)].slice(0,12)));window.dispatchEvent(new CustomEvent("rinna:coffee-history-updated"));},[p?.id]);
  if(!p)return <NotFound/>;
  const r=roasteries.find(x=>x.id===p.roasteryId);
  const similar=products.filter(x=>x.id!==p.id).map(x=>({item:x,score:(x.kind===p.kind?2:0)+(x.roasteryId===p.roasteryId?2:0)+x.notes.filter(n=>p.notes.includes(n)).length*3+(x.roast===p.roast?1:0)})).sort((a,b)=>b.score-a.score).slice(0,3).map(x=>x.item);
  const brew=p.kind==="single-origin"||p.roast.includes("روشن")?"V60، کمکس یا دم‌آوری فیلتری":"اسپرسو و نوشیدنی‌های بر پایه شیر";
  const pricePer100=Math.round(p.price/(p.weightGrams/100));
  return <><Seo title={p.name+" | خرید قهوه از "+p.roastery+" | RINNA"} description={p.description} type="product" json={{"@context":"https://schema.org","@type":"Product","name":p.name,"description":p.description,"brand":{"@type":"Brand","name":p.roastery},"offers":{"@type":"Offer","priceCurrency":"IRR","price":p.price*10,"availability":p.stock==="in-stock"?"https://schema.org/InStock":"https://schema.org/PreOrder","url":window.location.href}}}/><Header/><main className="cm-subpage cm-product-page" dir="rtl">
    <a className="cm-back" href="/coffeeMarket"><ArrowRight size={16}/> بازگشت به بازار قهوه</a>
    <div className="cm-product-detail">
      <section className="cm-detail-gallery" aria-label="نمایش محصول">
        <div className={"cm-detail-art cm-detail-art-large art-"+p.roasteryId+" view-"+galleryView}>
          <span>RINNA / FRESH ROAST</span>
          {galleryView==="pack"?<><div className="cm-detail-pack"><small>{p.roastery}</small><Coffee size={62}/><b>{p.name}</b><em>{p.weight}</em></div><b className="cm-detail-art-caption">بسته‌بندی نمایشی · تصویر واقعی محصول هنوز ثبت نشده</b></>:galleryView==="profile"?<div className="cm-detail-art-info"><span>ROAST PROFILE</span><strong>{p.roast}</strong><small>{p.kind==="blend"?"ترکیب اختصاصی":"تک‌خاستگاه"}</small><div className="cm-composition-track"><i style={{width:p.arabica+"%"}}/></div><b>عربیکا {p.arabica}% · روبوستا {p.robusta}%</b></div>:<div className="cm-detail-art-info"><span>ORIGIN & PROCESS</span><strong>{p.origin}</strong><small>فرآوری {p.process}</small><b>{p.notes.join(" · ")}</b></div>}
        </div>
        <div className="cm-detail-gallery-tabs" role="group" aria-label="نمای محصول">
          <button type="button" className={galleryView==="pack"?"active":""} aria-pressed={galleryView==="pack"} onClick={()=>setGalleryView("pack")}>نمای بسته</button>
          <button type="button" className={galleryView==="profile"?"active":""} aria-pressed={galleryView==="profile"} onClick={()=>setGalleryView("profile")}>پروفایل قهوه</button>
          <button type="button" className={galleryView==="origin"?"active":""} aria-pressed={galleryView==="origin"} onClick={()=>setGalleryView("origin")}>خاستگاه و طعم</button>
        </div>
        <div className="cm-detail-facts">
          <div><small>خاستگاه</small><b>{p.origin}</b></div><div><small>فرآوری</small><b>{p.process}</b></div><div><small>درجه رُست</small><b>{p.roast}</b></div><div><small>وزن بسته</small><b>{p.weight}</b></div>
        </div>
      </section>
      <section className="cm-detail-info">
        <div className="cm-card-meta"><span>{p.kind==="blend"?"بلند (Blend)":"تک‌خاستگاه (Single Origin)"}</span><span><Star size={14} fill="currentColor"/>{p.rating} · {p.reviews.toLocaleString("fa-IR")} نظر نمونه</span></div>
        <h1>{p.name}</h1><p className="cm-origin">{p.origin} · فرآوری {p.process} · رُست {p.roast}</p>
        <p>{p.description}</p>
        <div className="cm-detail-price-card"><div><strong>{money(p.price)}</strong><small>برای بسته‌ی {p.weight}</small></div><div className="cm-detail-unit-price"><small>قیمت معادل هر ۱۰۰ گرم</small><b>{money(pricePer100)}</b></div><WishlistButton item={p}/></div>
        <div className="cm-detail-stock-row"><span className={p.stock==="in-stock"?"is-available":"is-preorder"}><i/>{p.stock==="in-stock"?"آماده سفارش":"پیش‌سفارش"}</span><small>{p.stock==="in-stock"?"وضعیت نمونه؛ موجودی نهایی باید تأیید شود":"زمان تحویل پس از تأیید رُستری مشخص می‌شود"}</small></div>
        <div className="cm-detail-composition"><div><span>عربیکا</span><b>{p.arabica}%</b></div><div><span>روبوستا</span><b>{p.robusta}%</b></div><div className="cm-composition-track"><i style={{width:p.arabica+"%"}}/></div></div>
        <div className="cm-notes"><b>یادداشت‌های طعمی</b><div className="cm-tag-row">{p.notes.map(n=><span key={n}>{n}</span>)}</div></div>
        <div className="cm-brew-card"><span className="cm-kicker">BREWING SUGGESTION</span><b>پیشنهاد دم‌آوری</b><strong>{brew}</strong><small>راهنمای اولیه بر اساس نوع و درجه رُست محصول؛ دستور دقیق باید با اطلاعات بچ رُستری تنظیم شود.</small></div>
        <div className="cm-detail-roastery"><Store size={18}/><span>عرضه از <a href={"/coffeeMarket/roasteries/"+(r?.slug||"")}>{p.roastery}</a></span>{r&&<a href={"/coffeeMarket/roasteries/"+r.slug}>پروفایل رُستری <ArrowLeft size={14}/></a>}</div>
        <div className="cm-detail-purchase"><AddToCartControl product={p}/><p className="cm-demo-notice">{source==="server"?"قیمت و موجودی از کاتالوگ سرور خوانده می‌شود. سفارش کاربر واردشده در سرور ثبت می‌شود و پرداخت آنلاین هنوز فعال نیست.":"این محصول از کاتالوگ نمونه است؛ قیمت و موجودی واقعی نیست و سفارش آن در سرور ثبت نمی‌شود."}</p></div>
        <div className="cm-growth-detail-actions"><CoffeeCompareButton product={p}/><a href="/coffeeMarket/finder" className="cm-growth-link">پیدا کردن قهوه‌های مناسب سلیقه‌ات <ArrowLeft size={15}/></a></div>
      </section>
    </div>
    <section className="cm-similar-products"><div className="cm-section-heading"><div><span className="cm-kicker">MATCHED FOR YOUR CUP</span><h2>قهوه‌های مشابه برای کشف بیشتر</h2><p>بر اساس نوع، درجه رُست و یادداشت‌های طعمی این محصول.</p></div><a className="cm-text-link" href="/coffeeMarket">مشاهده همه محصولات <ArrowLeft size={15}/></a></div><div className="cm-products-grid">{similar.map(x=><ProductCard key={x.id} item={x}/>)}</div></section>
    <CoffeeReviews product={p} source={source} onReviewsChanged={()=>{void refresh();}}/>
  </main><CartBottomBar/><Footer/></>;
}

function ArticlesPage(){
 return <><Seo title="مجله قهوه RINNA | راهنمای خرید، شناخت و دم‌آوری" description="مقاله‌ها و راهنماهای تخصصی درباره انتخاب قهوه، بلند و تک‌خاستگاه، درصد عربیکا و روبوستا، رُست و نگهداری." json={{"@context":"https://schema.org","@type":"Blog","name":"مجله قهوه RINNA"}}/><Header active="articles"/><main className="cm-subpage" dir="rtl"><div className="cm-subpage-hero"><span className="cm-kicker">RINNA COFFEE JOURNAL</span><h1>قهوه را<br/>بیشتر بشناس.</h1><p>راهنماهای کاربردی برای انتخاب دانه، شناخت ترکیب‌ها و بهتر کردن فنجان روزانه.</p></div><div className="cm-article-categories"><a href="/coffeeMarket/articles">همه مقاله‌ها</a><a href="/coffeeMarket/articles/categories/buying-guide">راهنمای خرید</a><a href="/coffeeMarket/articles/categories/coffee-knowledge">شناخت قهوه</a><a href="/coffeeMarket/articles/categories/storage">نگهداری</a></div><div className="cm-articles-grid cm-articles-all">{articles.map(a=><ArticleCard key={a.slug} item={a}/>)}</div></main><Footer/></>;
}
function ArticleCategory({slug}:{slug:string}) {
 const categoryMap:Record<string,string>={"buying-guide":"راهنمای خرید","coffee-knowledge":"شناخت قهوه","storage":"نگهداری"};
 const category=categoryMap[slug];if(!category)return <NotFound/>;
 const items=articles.filter(item=>item.category===category);
 return <><Seo title={category+" قهوه | مجله RINNA"} description="مقاله‌های تخصصی و راهنماهای کاربردی در مجله قهوه RINNA." json={{"@context":"https://schema.org","@type":"CollectionPage","name":category+" قهوه"}}/><Header active="articles"/><main className="cm-subpage" dir="rtl"><a className="cm-back" href="/coffeeMarket/articles"><ArrowRight size={16}/> بازگشت به مجله</a><div className="cm-subpage-hero"><span className="cm-kicker">RINNA COFFEE JOURNAL / CATEGORY</span><h1>{category}</h1><p>مجموعه مقاله‌های مرتبط با {category} قهوه.</p></div><div className="cm-articles-grid cm-articles-all">{items.map(a=><ArticleCard key={a.slug} item={a}/>)}</div></main><Footer/></>;
}
function ArticleDetail({slug}:{slug:string}){
 const a=articles.find(x=>x.slug===slug);if(!a)return <NotFound/>;
 return <><Seo title={a.title+" | مجله قهوه RINNA"} description={a.excerpt} type="article" json={{"@context":"https://schema.org","@type":"Article","headline":a.title,"description":a.excerpt,"datePublished":"2026-12-01","author":{"@type":"Organization","name":"RINNA Coffee Journal"}}}/><Header active="articles"/><main className="cm-article-detail" dir="rtl"><a className="cm-back" href="/coffeeMarket/articles"><ArrowRight size={16}/> بازگشت به مجله</a><article><span className="cm-kicker">{a.category} · {a.date} · {a.read}</span><h1>{a.title}</h1><p className="cm-article-lead">{a.excerpt}</p><div className="cm-article-cover"><BookOpen size={56}/><span>RINNA COFFEE JOURNAL</span></div>{a.body.map((paragraph,i)=><p key={i}>{paragraph}</p>)}<a className="cm-primary" href="/coffeeMarket">مشاهده قهوه‌ها <ArrowLeft size={16}/></a></article></main><Footer/></>;
}
function NotFound(){return <><Header/><main className="cm-not-found" dir="rtl"><Coffee size={42}/><h1>این صفحه پیدا نشد.</h1><p>ممکن است نشانی تغییر کرده باشد.</p><a className="cm-primary" href="/coffeeMarket">بازگشت به بازار قهوه <ArrowLeft size={16}/></a></main><Footer/></>;}
export default function CoffeeMarket(){
 const [sessionReady,setSessionReady]=useState(()=>!needsCafeWorkspaceRepair());
 useEffect(()=>{
   if(sessionReady)return;
   let active=true;
   void repairCoffeeCafeSession().finally(()=>{if(active)setSessionReady(true);});
   return ()=>{active=false;};
 },[sessionReady]);
 const { products }=useCoffeeCatalog(demoProducts,demoRoasteries);
 if(!sessionReady)return <div className="cm-commerce-empty" dir="rtl"><ShoppingBag size={42}/><h2>در حال آماده‌سازی حساب کافه…</h2></div>;
 const path=decodeURIComponent(window.location.pathname.replace(/\/+$/,"")||"/coffeeMarket");
 if(path==="/coffeeMarket/for-you")return <><Header/><main className="cm-main" dir="rtl"><CoffeePersonalizedShelf products={products} money={money}/></main><Footer/></>;
 if(["/coffeeMarket/finder","/coffeeMarket/compare","/coffeeMarket/wholesale","/coffeeMarket/subscriptions","/coffeeMarket/studio","/coffeeMarket/club"].includes(path))return <><Header/><CoffeeMarketGrowth path={path} products={products} money={money}/><Footer/></>;
 if(path==="/coffeeMarket/account")return <CoffeeAccountPage next={new URLSearchParams(window.location.search).get("next")||"/coffeeMarket"}/>;
 if(path==="/coffeeMarket/profile")return <CoffeeProfilePage/>;
 if(path==="/coffeeMarket/cart")return <CoffeeCartPage/>;
 if(path==="/coffeeMarket/wishlist")return <WishlistPage/>;
 if(path==="/coffeeMarket/checkout")return <CoffeeCheckoutPage/>;
 if(path==="/coffeeMarket/orders")return <CoffeeOrdersPage/>;
 if(path.startsWith("/coffeeMarket/orders/"))return <CoffeeOrderPage id={path.split("/").pop()||""}/>;
 if(path==="/coffeeMarket"||path==="/coffeeMarket/search"||path.startsWith("/coffeeMarket/categories/"))return <ListingPage/>;
 if(path==="/coffeeMarket/roasteries")return <RoasteriesPage/>;
 if(path.startsWith("/coffeeMarket/roasteries/"))return <RoasteryDetail slug={path.split("/").pop()||""}/>;
 if(path.startsWith("/coffeeMarket/products/"))return <ProductDetailPage slug={path.split("/").pop()||""}/>;
 if(path==="/coffeeMarket/articles")return <ArticlesPage/>;
 if(path.startsWith("/coffeeMarket/articles/categories/"))return <ArticleCategory slug={path.split("/").pop()||""}/>;
 if(path.startsWith("/coffeeMarket/articles/"))return <ArticleDetail slug={path.split("/").pop()||""}/>;
 return <NotFound/>;
}
