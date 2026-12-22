import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import {
  Activity, AlertTriangle, ArrowDownToLine, ArrowUpRight, BarChart3, Bell, Boxes, Building2,
  CalendarDays, CheckCircle2, ChevronLeft, CircleDollarSign, ClipboardList, Clock3, Database,
  Download, FileText, Globe2, Headphones, LayoutDashboard, LockKeyhole, LogOut, MapPin,
  Megaphone, Package, Search, Settings, ShieldCheck, ShoppingCart, Store, Truck, Users, Wallet,
  X, Zap
} from "lucide-react";
import { backendLogin, backendLogout, cafeApiFetch, cafeApiGetAll, clearBackendAuthSession, getBackendAuthSession } from "../services/cafeApiClient";
import {
  adminCreateBusiness, adminFetchBusinesses, adminFetchDistributors, adminFetchOrders,
  adminFetchProducts, adminFetchReviews, adminOrderAction, adminUpdateBusiness,
  adminUpdateDistributor, adminUpdateProduct,
  type ApiBusiness, type ApiBusinessInput, type ApiDistributor, type ApiOrder, type ApiPriceTier,
  type ApiProduct, type ApiProductInput, type ApiReview
} from "../services/wholesaleApi";
import { confirmAction, notifyError, notifyMessage, notifySuccess } from "../utils/alerts";
import CafeAdminRequests from "./CafeAdminRequests";
import RoasteryAdminRequests from "./RoasteryAdminRequests";
import UsersAdmin from "./UsersAdmin";
import BusinessApplicationsAdmin from "./BusinessApplicationsAdmin";
import { ONBOARDING_EVENT } from "../data/cafeOnboarding";

type ModuleItem = { id: string; label: string; group: string; icon: typeof LayoutDashboard; description: string };
const modules: ModuleItem[] = [
  {id:"overview",label:"نمای کلی",group:"مرکز فرماندهی",icon:LayoutDashboard,description:"سلامت کلی پلتفرم، شاخص‌ها و اتفاقات مهم"},
  {id:"users",label:"مدیریت کاربران",group:"مدیریت کاربران",icon:Users,description:"مشاهده، جست‌وجو و مدیریت حساب‌های کاربری"},
  {id:"business-applications",label:"درخواست‌های ثبت کسب‌وکار",group:"مدیریت کاربران",icon:ClipboardList,description:"درخواست‌های تکمیل هویت مدیر کافه یا رستری؛ فقط تأیید یا رد"},
  {id:"roles",label:"نقش‌ها و دسترسی‌ها",group:"مدیریت کاربران",icon:LockKeyhole,description:"مدیریت نقش‌ها، مجوزها و دسترسی کارکنان"},
  {id:"sessions",label:"نشست‌ها و ورودها",group:"مدیریت کاربران",icon:ShieldCheck,description:"نشست‌های فعال و رویدادهای ورود"},
  {id:"buyers",label:"خریداران سازمانی",group:"مدیریت کاربران",icon:Building2,description:"کافه‌ها، رستوران‌ها و حساب‌های تجاری"},
  {id:"sellers",label:"فروشندگان",group:"تجارت و تأمین",icon:Store,description:"مدیریت فروشندگان شرکتی و محلی"},
  {id:"cafe-requests",label:"درخواست همکاری کافه",group:"تجارت و تأمین",icon:Bell,description:"بررسی درخواست‌های کافه‌دارها و ساخت دستی حساب صاحب کافه"},
  {id:"roastery-requests",label:"درخواست همکاری رستری",group:"تجارت و تأمین",icon:Store,description:"بررسی درخواست‌های همکاری رستری‌ها"},
  {id:"business-onboarding",label:"ثبت کسب‌وکار و دعوت",group:"تجارت و تأمین",icon:Building2,description:"ثبت دستی مشخصات کسب‌وکار و اتصال آن به حساب مدیر"},
  {id:"seller-verify",label:"احراز هویت فروشندگان",group:"تجارت و تأمین",icon:ShieldCheck,description:"بررسی مدارک و تأیید حساب فروشنده"},
  {id:"seller-rating",label:"اعتبار و امتیاز فروشنده",group:"تجارت و تأمین",icon:Activity,description:"کیفیت، امتیازها، شکایت‌ها و عملکرد فروشندگان"},
  {id:"products",label:"کاتالوگ محصولات",group:"تجارت و تأمین",icon:Package,description:"مدیریت محصولات، دسته‌بندی و وضعیت انتشار"},
  {id:"categories",label:"دسته‌بندی‌ها",group:"تجارت و تأمین",icon:Boxes,description:"ساختار دسته‌بندی و ویژگی‌های کالا"},
  {id:"pricing",label:"قیمت‌گذاری",group:"تجارت و تأمین",icon:CircleDollarSign,description:"قیمت پایه، منطقه‌ای و پلکانی"},
  {id:"discounts",label:"تخفیف‌ها و کمپین‌ها",group:"تجارت و تأمین",icon:Megaphone,description:"تخفیف حجمی، کد تخفیف و کمپین‌های فروش"},
  {id:"stock",label:"موجودی و انبار",group:"تجارت و تأمین",icon:Boxes,description:"موجودی، رزرو کالا و هشدار کمبود"},
  {id:"orders",label:"سفارش‌ها",group:"سفارش و لجستیک",icon:ShoppingCart,description:"تمام سفارش‌ها، وضعیت‌ها و جزئیات خرید"},
  {id:"returns",label:"مرجوعی و لغو",group:"سفارش و لجستیک",icon:ArrowDownToLine,description:"درخواست‌های لغو، مرجوعی و اختلاف"},
  {id:"distributors",label:"شبکه پخش",group:"سفارش و لجستیک",icon:Truck,description:"مدیریت پخش‌کننده‌های وابسته به شرکت‌ها"},
  {id:"coverage",label:"محدوده‌های پوشش",group:"سفارش و لجستیک",icon:MapPin,description:"شهرها، مناطق و محدوده ارسال"},
  {id:"delivery",label:"عملیات تحویل",group:"سفارش و لجستیک",icon:CalendarDays,description:"تخصیص پخش‌کننده، زمان تخمینی و رهگیری"},
  {id:"shipping-fees",label:"هزینه‌های ارسال",group:"سفارش و لجستیک",icon:Wallet,description:"تعرفه‌ها، حداقل سفارش و ارسال رایگان"},
  {id:"payments",label:"پرداخت‌ها",group:"مالی",icon:Wallet,description:"تراکنش‌ها، پرداخت‌های موفق و ناموفق"},
  {id:"settlements",label:"تسویه با فروشندگان",group:"مالی",icon:CircleDollarSign,description:"مانده حساب و چرخه تسویه"},
  {id:"commissions",label:"کمیسیون پلتفرم",group:"مالی",icon:BarChart3,description:"قواعد کارمزد و سهم پلتفرم"},
  {id:"invoices",label:"فاکتورها",group:"مالی",icon:FileText,description:"فاکتور خرید و اسناد مالی"},
  {id:"refunds",label:"بازپرداخت‌ها",group:"مالی",icon:ArrowDownToLine,description:"مدیریت بازپرداخت و مغایرت مالی"},
  {id:"reviews",label:"نظرات و امتیازها",group:"اعتماد و محتوا",icon:Activity,description:"نظرات خریداران و گزارش محتوای نامناسب"},
  {id:"reports",label:"گزارش تخلف",group:"اعتماد و محتوا",icon:AlertTriangle,description:"گزارش کاربران، کالاها و فروشندگان"},
  {id:"support",label:"مرکز پشتیبانی",group:"اعتماد و محتوا",icon:Headphones,description:"تیکت‌ها، درخواست‌ها و پاسخ‌گویی"},
  {id:"tickets",label:"اختلافات سفارش",group:"اعتماد و محتوا",icon:ClipboardList,description:"رسیدگی به اختلاف خریدار و فروشنده"},
  {id:"notifications",label:"اعلان‌ها",group:"ارتباطات",icon:Bell,description:"اعلان‌های درون‌برنامه‌ای و پیام‌های سیستمی"},
  {id:"email-sms",label:"پیامک و ایمیل",group:"ارتباطات",icon:Megaphone,description:"قالب پیام‌ها و وضعیت ارسال"},
  {id:"broadcast",label:"ارسال همگانی",group:"ارتباطات",icon:Globe2,description:"اطلاع‌رسانی هدفمند به گروه‌های کاربری"},
  {id:"banners",label:"بنرها و ویترین",group:"رشد و بازاریابی",icon:Megaphone,description:"مدیریت بنرها، اسلایدرها و جایگاه‌های تبلیغاتی"},
  {id:"seo",label:"سئو و صفحات",group:"رشد و بازاریابی",icon:Globe2,description:"عنوان‌ها، توضیحات و صفحات قابل ایندکس"},
  {id:"analytics",label:"تحلیل رفتار",group:"رشد و بازاریابی",icon:BarChart3,description:"بازدید، جست‌وجو، قیف خرید و نرخ تبدیل"},
  {id:"search-analytics",label:"گزارش جست‌وجو",group:"رشد و بازاریابی",icon:Search,description:"عبارت‌های پرجست‌وجو و جست‌وجوهای بی‌نتیجه"},
  {id:"favorites",label:"علاقه‌مندی‌ها",group:"رشد و بازاریابی",icon:Activity,description:"فروشندگان و کالاهای ذخیره‌شده کاربران"},
  {id:"cities",label:"مدیریت شهرها",group:"مکان و منطقه",icon:MapPin,description:"فهرست شهرها و فعال‌سازی مناطق"},
  {id:"geolocation",label:"تنظیمات موقعیت مکانی",group:"مکان و منطقه",icon:MapPin,description:"دقت تشخیص موقعیت و پیشنهاد انتخاب شهر"},
  {id:"regions",label:"استان‌ها و مناطق",group:"مکان و منطقه",icon:Globe2,description:"ساختار جغرافیایی و محدوده‌های سرویس‌دهی"},
  {id:"integrations",label:"اتصال‌ها و API",group:"سیستم",icon:Zap,description:"وضعیت اتصال سرویس‌ها و وب‌هوک‌ها"},
  {id:"database",label:"داده و پشتیبان‌گیری",group:"سیستم",icon:Database,description:"خروجی داده، نسخه پشتیبان و سلامت ذخیره‌سازی"},
  {id:"audit",label:"گزارش فعالیت مدیران",group:"امنیت و نظارت",icon:ClipboardList,description:"ردیابی تغییرات و عملیات مدیریتی"},
  {id:"security",label:"امنیت",group:"امنیت و نظارت",icon:ShieldCheck,description:"سیاست‌های امنیتی و رخدادهای مشکوک"},
  {id:"fraud",label:"ضدتقلب",group:"امنیت و نظارت",icon:AlertTriangle,description:"الگوهای سفارش و رفتار غیرعادی"},
  {id:"system-health",label:"سلامت سیستم",group:"سیستم",icon:Activity,description:"خطاها، کارایی و وضعیت سرویس‌ها"},
  {id:"feature-flags",label:"قابلیت‌های آزمایشی",group:"سیستم",icon:Zap,description:"فعال‌سازی مرحله‌ای امکانات جدید"},
  {id:"maintenance",label:"حالت تعمیر و نگهداری",group:"سیستم",icon:Settings,description:"کنترل دسترسی عمومی هنگام انتشار نسخه"},
  {id:"config",label:"تنظیمات عمومی",group:"سیستم",icon:Settings,description:"تنظیمات پایه و اطلاعات پلتفرم"},
  {id:"tax",label:"مالیات و عوارض",group:"مالی",icon:FileText,description:"قواعد مالیاتی و نحوه نمایش در فاکتور"},
  {id:"exports",label:"خروجی و گزارش‌ساز",group:"گزارش‌ها",icon:Download,description:"خروجی CSV و JSON از داده‌های در دسترس"},
  {id:"sales-report",label:"گزارش فروش",group:"گزارش‌ها",icon:BarChart3,description:"فروش بر اساس شهر، فروشنده و دسته"},
  {id:"seller-report",label:"گزارش فروشندگان",group:"گزارش‌ها",icon:Store,description:"عملکرد و رشد فروشندگان"},
  {id:"customer-report",label:"گزارش مشتریان",group:"گزارش‌ها",icon:Users,description:"فعالیت و ارزش طول عمر مشتری"},
  {id:"activity",label:"رویدادهای پلتفرم",group:"گزارش‌ها",icon:Clock3,description:"تاریخچه رویدادهای ذخیره‌شده در مرورگر"},
  {id:"workflow",label:"اتوماسیون‌ها",group:"ابزارهای پیشرفته",icon:Zap,description:"قواعد خودکارسازی و گردش کار"},
  {id:"imports",label:"ورود گروهی اطلاعات",group:"ابزارهای پیشرفته",icon:ArrowDownToLine,description:"ورود گروهی کالاها و داده‌ها"},
  {id:"experiments",label:"آزمایش A/B",group:"ابزارهای پیشرفته",icon:Activity,description:"مقایسه نسخه‌های تجربه کاربری"},
  {id:"admin-team",label:"تیم مدیریت",group:"امنیت و نظارت",icon:Users,description:"مدیران، اپراتورها و مسئولیت‌ها"},
  {id:"help-center",label:"محتوای راهنما",group:"اعتماد و محتوا",icon:FileText,description:"مقالات راهنما و پرسش‌های متداول"}
];

const fa = (n:number) => new Intl.NumberFormat("fa-IR").format(n);
const toman = (n:number) => fa(Math.round(Number(n)||0))+" تومان";
const splitList = (value:string) => value.split(/[،,\n]/).map(v=>v.trim()).filter(Boolean);
const toEnglishDigits = (value:string) => value.replace(/[۰-۹]/g, d => String("۰۱۲۳۴۵۶۷۸۹".indexOf(d))).replace(/[٠-٩]/g, d => String("٠١٢٣٤٥٦٧٨٩".indexOf(d)));
const toNumber = (value:string, fallback = 0) => { const n = Number(toEnglishDigits(String(value)).replace(/[\s٬,،]/g, "")); return Number.isFinite(n) ? n : fallback; };
const faDate = (value?: string | null) => {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("fa-IR", { year:"numeric", month:"long", day:"numeric" }).format(date);
};
const faDateTime = (value?: string | null) => {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("fa-IR", { year:"numeric", month:"long", day:"numeric", hour:"2-digit", minute:"2-digit" }).format(date);
};
const businessStatusLabel:Record<string,string> = { pending:"در انتظار بررسی", approved:"تأییدشده", rejected:"ردشده", suspended:"تعلیق‌شده" };
const distributorStatusLabel:Record<string,string> = { active:"فعال", pending:"در انتظار تأیید", suspended:"تعلیق‌شده", rejected:"ردشده" };
const deliveryModeLabel:Record<string,string> = { network:"شبکه پخش", self:"ارسال توسط فروشنده", courier:"ارسال با پیک" };
const orderStatusLabel:Record<string,string> = { pending:"در انتظار تأیید فروشنده", accepted:"تأیید شده", processing:"در حال آماده‌سازی", shipped:"ارسال شده", delivered:"تحویل شده", cancelled:"لغو شده" };
const emptyBusinessDraft = {name:"",type:"corporate" as "corporate"|"local",ownerUsername:"",ownerName:"",phone:"",email:"",registrationNumber:"",nationalId:"",city:"تهران",serviceCities:"تهران",areas:"",address:"",website:"",description:"",deliveryMode:"network" as "network"|"self"|"courier"};
type BusinessDraft = typeof emptyBusinessDraft;
type Tone = "ok" | "muted" | "warn" | "danger";
type ProductDraft = { name:string; sku:string; category:string; unit:string; basePrice:string; moq:string; stock:string; shippingCost:string; freeShippingFrom:string; deliveryDays:string; validUntil:string; description:string; imageUrl:string; active:boolean; tiers:string };
const productDraftFrom = (product: ApiProduct): ProductDraft => ({
  name: product.name, sku: product.sku || "", category: product.category, unit: product.unit,
  basePrice: String(product.base_price), moq: String(product.moq), stock: String(product.stock),
  shippingCost: String(product.shipping_cost), freeShippingFrom: String(product.free_shipping_from),
  deliveryDays: String(product.delivery_days), validUntil: product.valid_until ? String(product.valid_until).slice(0,10) : "",
  description: product.description || "", imageUrl: product.image_url || "", active: Boolean(product.active),
  tiers: (product.price_tiers || []).map(tier => `${tier.min}:${tier.price}`).join("، ")
});
const businessDraftFrom = (business: ApiBusiness): BusinessDraft => ({
  name: business.name, type: business.type, ownerUsername: business.owner_username, ownerName: business.owner_name || "",
  phone: business.phone || "", email: business.contact_email || "", registrationNumber: business.registration_number || "",
  nationalId: business.national_id || "", city: business.city, serviceCities: (business.service_cities || []).join("، "),
  areas: (business.areas || []).join("، "), address: business.address || "", website: business.website || "",
  description: business.description || "", deliveryMode: business.delivery_mode
});
const parseTiersInput = (value: string): ApiPriceTier[] => {
  const tiers: ApiPriceTier[] = [];
  for (const row of splitList(value)) {
    const parts = row.split(/[:=]/);
    if (parts.length !== 2) throw new Error("قالب قیمت پلکانی درست نیست؛ هر مقدار را مثل ۱۰:۹۵۰۰۰ بنویس.");
    const min = Math.round(toNumber(parts[0]));
    const price = Math.round(toNumber(parts[1]));
    if (!(min >= 1) || !(price >= 1)) throw new Error("حداقل تعداد و قیمت هر پله باید عدد مثبت باشد.");
    tiers.push({ min, price });
  }
  return tiers.sort((a,b) => a.min - b.min);
};

type RowAction = { key:string; id:string|number; name:string; type:string; city:string; status:string; tone?:Tone; price?:string; actionLabel?:string; action?:()=>void; detail?:()=>void };
type DetailPanel =
  | { kind:"order"; id:number } | { kind:"business"; id:number } | { kind:"product"; id:number }
  | { kind:"distributor"; id:number } | { kind:"review"; id:number } | { kind:"buyer"; id:number }
  | { kind:"category"; name:string } | { kind:"coverage"; city:string };
type SectionView = {
  rows: RowAction[]; note?: string;
  chips?: { label:string; active:string; onChange:(value:string)=>void; options:Array<{value:string;label:string}> };
};

export default function AdminDashboard(){
  const [section,setSection]=useState("overview");
  const [query,setQuery]=useState("");
  const [notice,setNotice]=useState("");
  const [showAll,setShowAll]=useState(false);
  const [showBusinessForm,setShowBusinessForm]=useState(false);
  const [businessDraft,setBusinessDraft]=useState(emptyBusinessDraft);
  const [businesses,setBusinesses]=useState<ApiBusiness[]>([]);
  const [products,setProducts]=useState<ApiProduct[]>([]);
  const [orders,setOrders]=useState<ApiOrder[]>([]);
  const [reviews,setReviews]=useState<ApiReview[]>([]);
  const [distributors,setDistributors]=useState<ApiDistributor[]>([]);
  const [adminState,setAdminState]=useState<"checking"|"login"|"ready">("checking");
  const [loginForm,setLoginForm]=useState({username:"",password:""});
  const [loginError,setLoginError]=useState("");
  const [loginBusy,setLoginBusy]=useState(false);
  const [pendingCafeRequests,setPendingCafeRequests]=useState(0);
  const [pendingRoasteryRequests,setPendingRoasteryRequests]=useState(0);
  const [dataBusy,setDataBusy]=useState(false);
  const [panel,setPanel]=useState<DetailPanel|null>(null);
  const [editingBusiness,setEditingBusiness]=useState(false);
  const [businessEditDraft,setBusinessEditDraft]=useState<BusinessDraft|null>(null);
  const [editingProduct,setEditingProduct]=useState(false);
  const [productEditDraft,setProductEditDraft]=useState<ProductDraft|null>(null);
  const [orderStatusFilter,setOrderStatusFilter]=useState("all");
  const [reviewFilter,setReviewFilter]=useState<"all"|"low">("all");
  const [stockFilter,setStockFilter]=useState<"all"|"low">("all");
  const openPanel=(next:DetailPanel|null)=>{
    setPanel(next);setEditingBusiness(false);setBusinessEditDraft(null);setEditingProduct(false);setProductEditDraft(null);
  };
  useEffect(()=>{
    openPanel(null);setOrderStatusFilter("all");setReviewFilter("all");setStockFilter("all");
  },[section]);
  useEffect(()=>{
    if(!panel)return;
    const onKey=(event:KeyboardEvent)=>{if(event.key==="Escape"&&!dataBusy&&!editingBusiness&&!editingProduct)setPanel(null);};
    window.addEventListener("keydown",onKey);
    return ()=>window.removeEventListener("keydown",onKey);
  },[panel,dataBusy,editingBusiness,editingProduct]);

  const refreshPendingCounts=useCallback(async()=>{
    try{
      const [cafeRows,roasteryRows]=await Promise.all([
        cafeApiGetAll<{status:string}>("/admin/cafe-partnership-requests/"),
        cafeApiGetAll<{status:string}>("/admin/partnership-requests/")
      ]);
      setPendingCafeRequests(cafeRows.filter(x=>x.status==="pending").length);
      setPendingRoasteryRequests(roasteryRows.filter(x=>x.status==="pending").length);
    }catch{/* the counts refresh again once the admin session is valid */}
  },[]);
  const refreshData=useCallback(async()=>{
    setDataBusy(true);
    try{
      const [businessRows,productRows,orderRows,reviewRows,distributorRows]=await Promise.all([
        adminFetchBusinesses(),adminFetchProducts(),adminFetchOrders(),adminFetchReviews(),adminFetchDistributors()
      ]);
      setBusinesses(businessRows);setProducts(productRows);setOrders(orderRows);setReviews(reviewRows);setDistributors(distributorRows);
      return {businessRows,productRows,orderRows,reviewRows,distributorRows};
    }catch(error){void notifyError("دریافت اطلاعات مدیریت ناموفق بود",error instanceof Error?error.message:"");return null;}
    finally{setDataBusy(false);}
  },[]);
  useEffect(()=>{
    let active=true;
    (async()=>{
      if(!getBackendAuthSession()){if(active)setAdminState("login");return;}
      try{
        const response=await cafeApiFetch("/admin/cafe-partnership-requests/");
        if(!active)return;
        if(response.ok){setAdminState("ready");return;}
        if(response.status===401)clearBackendAuthSession();
        if(response.status===403)setLoginError("این حساب دسترسی مدیر ندارد.");
        setAdminState("login");
      }catch{if(active){setLoginError("ارتباط با سرور برقرار نشد.");setAdminState("login");}}
    })();
    return()=>{active=false;};
  },[]);
  useEffect(()=>{
    if(adminState!=="ready")return;
    void refreshPendingCounts();
    void refreshData();
    const sync=()=>{void refreshPendingCounts();void refreshData();};
    window.addEventListener(ONBOARDING_EVENT,sync);window.addEventListener("rinna-business-request-updated",sync);
    window.addEventListener("rinna-admin-requests-updated",sync);
    return()=>{window.removeEventListener(ONBOARDING_EVENT,sync);window.removeEventListener("rinna-business-request-updated",sync);window.removeEventListener("rinna-admin-requests-updated",sync);};
  },[adminState,refreshPendingCounts,refreshData]);
  const adminLogin=async(event:FormEvent)=>{
    event.preventDefault();
    if(!loginForm.username.trim()||!loginForm.password){setLoginError("نام کاربری و رمز عبور را وارد کن.");return;}
    setLoginBusy(true);setLoginError("");
    try{
      await backendLogin(loginForm.username,loginForm.password);
      const response=await cafeApiFetch("/admin/cafe-partnership-requests/");
      if(!response.ok){
        await backendLogout();
        setLoginError(response.status===403?"این حساب دسترسی مدیر ندارد.":"ورود مدیر ناموفق بود.");
        return;
      }
      setLoginForm({username:"",password:""});
      setAdminState("ready");
    }catch(error){await backendLogout();setLoginError(error instanceof Error?error.message:"ورود ناموفق بود.");}
    finally{setLoginBusy(false);}
  };
  const adminLogout=async()=>{await backendLogout();setAdminState("login");setSection("overview");};

  const activeSellers=businesses.filter(x=>x.active&&x.status==="approved").length;
  const activeProducts=products.filter(x=>x.active).length;
  const activeDistributors=distributors.filter(x=>x.status==="active").length;
  const totalSales=orders.filter(x=>x.status!=="cancelled").reduce((sum,x)=>sum+(Number(x.total)||0),0);
  const selected=modules.find(x=>x.id===section)||modules[0];
  const grouped=modules.reduce<Record<string,ModuleItem[]>>((acc,item)=>{(acc[item.group] ||= []).push(item);return acc;},{});
  const visibleModules=modules.filter(item=>item.label.includes(query.trim())||item.description.includes(query.trim())||item.group.includes(query.trim()));
  const announce=(s:string)=>{setNotice("");void notifyMessage(s);};
  const businessStatus=(b:ApiBusiness)=>!b.active?"غیرفعال":b.status==="approved"?"فعال":businessStatusLabel[b.status]||b.status;

  const saveBusiness=async()=>{
    if(!businessDraft.name.trim()||!businessDraft.phone.trim()||!businessDraft.city.trim()||!businessDraft.ownerUsername.trim()){announce("نام کسب‌وکار، نام کاربری مدیر، شماره تماس و شهر را وارد کن.");return;}
    const input:ApiBusinessInput&{owner_username:string}={
      owner_username:businessDraft.ownerUsername.trim(),name:businessDraft.name.trim(),type:businessDraft.type,status:"pending",
      city:businessDraft.city.trim(),service_cities:splitList(businessDraft.serviceCities),areas:splitList(businessDraft.areas),
      description:businessDraft.description.trim(),delivery_mode:businessDraft.type==="corporate"?"network":businessDraft.deliveryMode,
      phone:businessDraft.phone.trim(),owner_name:businessDraft.ownerName.trim(),contact_email:businessDraft.email.trim(),
      registration_number:businessDraft.registrationNumber.trim(),national_id:businessDraft.nationalId.trim(),
      address:businessDraft.address.trim(),website:businessDraft.website.trim()
    };
    setDataBusy(true);
    try{
      await adminCreateBusiness(input);
      setBusinessDraft(emptyBusinessDraft);setShowBusinessForm(false);
      await refreshData();void notifySuccess("کسب‌وکار ثبت شد","کسب‌وکار به حساب مدیر واردشده متصل شد و پس از تأیید در بازار نمایش داده می‌شود.");
    }catch(error){void notifyError("ثبت کسب‌وکار ناموفق بود",error instanceof Error?error.message:"");}
    finally{setDataBusy(false);}
  };
  const updateBusinessRecord=async(business:ApiBusiness,input:ApiBusinessInput,successText:string)=>{
    setDataBusy(true);
    try{await adminUpdateBusiness(business.id,input);await refreshData();announce(successText);}
    catch(error){void notifyError("تغییر وضعیت کسب‌وکار ناموفق بود",error instanceof Error?error.message:"");}
    finally{setDataBusy(false);}
  };
  const toggleSeller=async(business:ApiBusiness)=>{
    if(business.active&&!await confirmAction({title:"غیرفعال‌کردن فروشنده؟",text:"فروشگاه «"+business.name+"» از نمایش و دریافت سفارش جدید خارج می‌شود.",confirmText:"بله، غیرفعال کن",danger:true}))return;
    await updateBusinessRecord(business,{active:!business.active},business.active?"فروشنده غیرفعال شد.":"فروشنده دوباره فعال شد.");
  };
  const approveBusiness=async(business:ApiBusiness)=>{
    const extra=business.delivery_mode==="network"&&!business.distributor_ids.length?" برای ارسال با شبکه پخش، حداقل یک شرکت پخش فعال باید متصل باشد.":"";
    if(!await confirmAction({title:"تأیید کسب‌وکار؟",text:"«"+business.name+"» تأیید و در بازار عمده فعال می‌شود."+extra,confirmText:"بله، تأیید کن"}))return;
    await updateBusinessRecord(business,{status:"approved",active:true},"کسب‌وکار تأیید و فعال شد.");
  };
  const rejectBusiness=async(business:ApiBusiness)=>{
    if(!await confirmAction({title:"رد کسب‌وکار؟",text:"«"+business.name+"» رد می‌شود و در بازار عمده نمایش داده نمی‌شود.",confirmText:"بله، رد کن",danger:true}))return;
    await updateBusinessRecord(business,{status:"rejected",active:false},"کسب‌وکار رد شد.");
  };
  const suspendBusiness=async(business:ApiBusiness)=>{
    if(!await confirmAction({title:"تعلیق کسب‌وکار؟",text:"«"+business.name+"» تعلیق می‌شود و تا تأیید مجدد در بازار دیده نمی‌شود.",confirmText:"بله، تعلیق کن",danger:true}))return;
    await updateBusinessRecord(business,{status:"suspended",active:false},"کسب‌وکار تعلیق شد.");
  };
  const toggleProduct=async(product:ApiProduct)=>{
    if(product.active&&!await confirmAction({title:"غیرفعال‌کردن محصول؟",text:"محصول «"+product.name+"» از بازار پنهان می‌شود و سفارش جدیدی برای آن ثبت نخواهد شد.",confirmText:"بله، غیرفعال کن",danger:true}))return;
    setDataBusy(true);
    try{await adminUpdateProduct(product.id,{active:!product.active});await refreshData();announce(product.active?"محصول غیرفعال شد.":"محصول دوباره فعال شد.");}
    catch(error){void notifyError("تغییر وضعیت محصول ناموفق بود",error instanceof Error?error.message:"");}
    finally{setDataBusy(false);}
  };
  const toggleDistributor=async(distributor:ApiDistributor)=>{
    const isActive=distributor.status==="active";
    if(isActive&&!await confirmAction({title:"غیرفعال‌کردن پخش‌کننده؟",text:"«"+distributor.name+"» دیگر به‌عنوان پخش‌کننده فعال انتخاب نمی‌شود.",confirmText:"بله، غیرفعال کن",danger:true}))return;
    setDataBusy(true);
    try{await adminUpdateDistributor(distributor.id,{status:isActive?"suspended":"active"});await refreshData();announce(isActive?"پخش‌کننده غیرفعال شد.":"پخش‌کننده دوباره فعال شد.");}
    catch(error){void notifyError("تغییر وضعیت پخش‌کننده ناموفق بود",error instanceof Error?error.message:"");}
    finally{setDataBusy(false);}
  };
  const updateOrder=async(order:ApiOrder,action:"cancel"|"restore")=>{
    if(action==="cancel"&&!await confirmAction({title:"لغو سفارش؟",text:"سفارش "+(order.order_number||"#"+order.id)+" لغو می‌شود و موجودی کالاها برمی‌گردد.",confirmText:"بله، لغو سفارش",danger:true}))return;
    setDataBusy(true);
    try{await adminOrderAction(order.id,action);await refreshData();announce(action==="cancel"?"سفارش لغو شد.":"سفارش به انتظار تأیید برگشت.");}
    catch(error){void notifyError("تغییر وضعیت سفارش ناموفق بود",error instanceof Error?error.message:"");}
    finally{setDataBusy(false);}
  };
  const businessTone=(business:ApiBusiness):Tone=>business.active&&business.status==="approved"?"ok":business.status==="pending"?"warn":business.status==="approved"?"muted":"danger";
  const productTone=(product:ApiProduct):Tone=>product.active?"ok":"muted";
  const startEditBusiness=(business:ApiBusiness)=>{setBusinessEditDraft(businessDraftFrom(business));setEditingBusiness(true);};
  const saveBusinessEdit=async(business:ApiBusiness)=>{
    const draft=businessEditDraft;
    if(!draft)return;
    if(!draft.name.trim()||!draft.phone.trim()||!draft.city.trim()||!draft.ownerUsername.trim()){announce("نام کسب‌وکار، نام کاربری مدیر، شماره تماس و شهر را کامل کن.");return;}
    const input:ApiBusinessInput={
      owner_username:draft.ownerUsername.trim(),name:draft.name.trim(),type:draft.type,city:draft.city.trim(),
      service_cities:splitList(draft.serviceCities),areas:splitList(draft.areas),description:draft.description.trim(),
      delivery_mode:draft.type==="corporate"?"network":draft.deliveryMode,phone:draft.phone.trim(),owner_name:draft.ownerName.trim(),
      contact_email:draft.email.trim(),registration_number:draft.registrationNumber.trim(),national_id:draft.nationalId.trim(),
      address:draft.address.trim(),website:draft.website.trim()
    };
    setDataBusy(true);
    try{await adminUpdateBusiness(business.id,input);await refreshData();setEditingBusiness(false);setBusinessEditDraft(null);announce("اطلاعات کسب‌وکار ذخیره شد.");}
    catch(error){void notifyError("ویرایش کسب‌وکار ناموفق بود",error instanceof Error?error.message:"");}
    finally{setDataBusy(false);}
  };
  const startEditProduct=(product:ApiProduct)=>{setProductEditDraft(productDraftFrom(product));setEditingProduct(true);};
  const saveProductEdit=async(product:ApiProduct)=>{
    const draft=productEditDraft;
    if(!draft)return;
    if(!draft.name.trim()||!draft.category.trim()||!draft.unit.trim()){announce("نام، دسته‌بندی و واحد فروش محصول را کامل کن.");return;}
    let input:Partial<ApiProductInput>;
    try{
      const basePrice=Math.round(toNumber(draft.basePrice));
      if(!(basePrice>0))throw new Error("قیمت پایه باید بزرگ‌تر از صفر باشد.");
      const moq=Math.round(toNumber(draft.moq,1));
      const deliveryDays=Math.round(toNumber(draft.deliveryDays,2));
      input={
        name:draft.name.trim(),sku:draft.sku.trim(),category:draft.category.trim(),unit:draft.unit.trim(),
        description:draft.description.trim(),image_url:draft.imageUrl.trim(),base_price:basePrice,
        moq:Math.max(1,moq),stock:Math.max(0,Math.round(toNumber(draft.stock))),
        shipping_cost:Math.max(0,Math.round(toNumber(draft.shippingCost))),
        free_shipping_from:Math.max(0,Math.round(toNumber(draft.freeShippingFrom))),
        delivery_days:Math.max(1,deliveryDays),price_tiers:parseTiersInput(draft.tiers),
        valid_until:draft.validUntil||null,active:draft.active
      };
    }catch(error){void notifyError("اطلاعات محصول معتبر نیست",error instanceof Error?error.message:"");return;}
    setDataBusy(true);
    try{await adminUpdateProduct(product.id,input);await refreshData();setEditingProduct(false);setProductEditDraft(null);announce("محصول در سرور ذخیره شد.");}
    catch(error){void notifyError("ویرایش محصول ناموفق بود",error instanceof Error?error.message:"");}
    finally{setDataBusy(false);}
  };
  const exportData=(format:"json"|"csv",scope:"all"|"businesses"|"products"|"orders"|"reviews"|"distributors"="all")=>{
    const include=(key:typeof scope)=>scope==="all"||scope===key;
    const payload={
      exportedAt:new Date().toISOString(),
      ...(include("businesses")?{businesses}:{}),
      ...(include("products")?{products}:{}),
      ...(include("orders")?{orders}:{}),
      ...(include("reviews")?{reviews}:{}),
      ...(include("distributors")?{distributors}:{})
    };
    const csvRow=(cols:(string|number)[])=>cols.map(v=>`"${String(v??"").replace(/"/g,'""')}"`).join(",");
    const lines:string[]=[];
    if(include("businesses"))lines.push(...businesses.map(b=>csvRow(["کسب‌وکار",b.id,b.name,businessStatus(b),b.city,b.owner_username])));
    if(include("products"))lines.push(...products.map(p=>csvRow(["محصول",p.id,p.name,p.active?"فعال":"غیرفعال",p.business_city,p.base_price])));
    if(include("orders"))lines.push(...orders.map(o=>csvRow(["سفارش",o.order_number||"#"+o.id,o.buyer_name,o.status_label||orderStatusLabel[o.status]||o.status,o.city,o.total])));
    if(include("reviews"))lines.push(...reviews.map(r=>csvRow(["نظر",r.id,r.business_name||"",fa(r.rating)+" از ۵","",r.comment])));
    if(include("distributors"))lines.push(...distributors.map(d=>csvRow(["پخش‌کننده",d.id,d.name,distributorStatusLabel[d.status]||d.status,d.city,d.province])));
    if(scope==="all")lines.unshift(csvRow(["نوع","شناسه","عنوان","وضعیت","شهر","توضیح"]));
    const body=format==="json"?JSON.stringify(payload,null,2):"\uFEFF"+lines.join("\n");
    const blob=new Blob([body],{type:format==="json"?"application/json":"text/csv;charset=utf-8"});
    const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download=`rinna-admin-${scope==="all"?"export":scope}.${format}`;a.click();URL.revokeObjectURL(url);
    announce("خروجی اطلاعات آماده شد.");
  };

  const orderTotal=(order:ApiOrder)=>Number(order.total)||0;
  const orderCode=(order:ApiOrder)=>order.order_number||("#"+fa(order.id));
  const salesOfBusiness=(businessId:number)=>orders.filter(o=>o.business===businessId&&o.status!=="cancelled").reduce((sum,o)=>sum+orderTotal(o),0);
  const ordersOfBusiness=(businessId:number)=>orders.filter(o=>o.business===businessId).length;
  const buyerMap=new Map<number,{id:number;name:string;phone:string;city:string;orders:ApiOrder[];total:number;activeCount:number}>();
  orders.forEach(order=>{
    const entry=buyerMap.get(order.buyer)||{id:order.buyer,name:order.buyer_name||("خریدار "+fa(order.buyer)),phone:"",city:"",orders:[],total:0,activeCount:0};
    entry.orders.push(order);
    if(order.buyer_name)entry.name=order.buyer_name;
    if(order.buyer_phone)entry.phone=order.buyer_phone;
    if(order.city)entry.city=order.city;
    if(order.status!=="cancelled"){entry.total+=orderTotal(order);entry.activeCount+=1;}
    buyerMap.set(order.buyer,entry);
  });
  const buyerGroups=Array.from(buyerMap.values()).sort((a,b)=>b.total-a.total);
  const categoryMap=new Map<string,ApiProduct[]>();
  products.forEach(product=>{const key=(product.category||"").trim()||"بدون دسته‌بندی";categoryMap.set(key,[...(categoryMap.get(key)||[]),product]);});
  const categoryGroups=Array.from(categoryMap.entries()).map(([name,list])=>({name,products:list,active:list.filter(p=>p.active).length,stock:list.reduce((sum,p)=>sum+(Number(p.stock)||0),0),minPrice:list.reduce((min,p)=>Math.min(min,Number(p.base_price)||0),Number.POSITIVE_INFINITY),maxPrice:list.reduce((max,p)=>Math.max(max,Number(p.base_price)||0),0)})).sort((a,b)=>a.name.localeCompare(b.name,"fa"));
  const productCategory=new Map(products.map(p=>[p.id,(p.category||"").trim()||"بدون دسته‌بندی"]));
  const categorySalesMap=new Map<string,{category:string;total:number;orders:Set<number>;quantity:number}>();
  orders.filter(o=>o.status!=="cancelled").forEach(order=>order.items.forEach(item=>{
    const category=(item.product?productCategory.get(item.product):undefined)||"بدون دسته‌بندی";
    const entry=categorySalesMap.get(category)||{category,total:0,orders:new Set<number>(),quantity:0};
    entry.total+=Number(item.line_total)||0;entry.quantity+=Number(item.quantity)||0;entry.orders.add(order.id);
    categorySalesMap.set(category,entry);
  }));
  const salesByCategory=Array.from(categorySalesMap.values()).sort((a,b)=>b.total-a.total);
  const coverageMap=new Map<string,{city:string;province:string;businesses:ApiBusiness[];distributors:ApiDistributor[]}>();
  const addCoverage=(rawCity:string,province="")=>{const city=rawCity.trim();if(!city)return null;const existing=coverageMap.get(city);if(existing){if(!existing.province&&province)existing.province=province;return existing;}const created={city,province,businesses:[] as ApiBusiness[],distributors:[] as ApiDistributor[]};coverageMap.set(city,created);return created;};
  distributors.forEach(d=>{const entry=addCoverage(d.city,d.province||"");if(entry)entry.distributors.push(d);});
  businesses.forEach(b=>{const cities=new Set([b.city,...(b.service_cities||[])].map(c=>(c||"").trim()).filter(Boolean));cities.forEach(c=>{const entry=addCoverage(c);if(entry&&!entry.businesses.some(x=>x.id===b.id))entry.businesses.push(b);});});
  const coverageGroups=Array.from(coverageMap.values()).sort((a,b)=>(b.businesses.length+b.distributors.length)-(a.businesses.length+a.distributors.length));
  type ActivityEntry={key:string;title:string;kind:string;at:string;status:string;tone:Tone;detail:()=>void};
  const activityEntries:ActivityEntry[]=[
    ...orders.map(o=>({key:`order-${o.id}`,title:`سفارش ${o.order_number||"#"+fa(o.id)} · ${o.buyer_name||"خریدار"}`,kind:"سفارش",at:o.created_at,status:o.status_label||orderStatusLabel[o.status]||o.status,tone:(o.status==="cancelled"?"danger":"muted") as Tone,detail:()=>openPanel({kind:"order",id:o.id})})),
    ...businesses.map(b=>({key:`business-${b.id}`,title:`کسب‌وکار ${b.name}`,kind:"کسب‌وکار",at:b.created_at,status:businessStatus(b),tone:businessTone(b),detail:()=>openPanel({kind:"business",id:b.id})})),
    ...products.map(p=>({key:`product-${p.id}`,title:`محصول ${p.name}`,kind:"محصول",at:p.updated_at||p.created_at,status:p.active?"فعال":"غیرفعال",tone:productTone(p),detail:()=>openPanel({kind:"product",id:p.id})})),
    ...reviews.map(r=>({key:`review-${r.id}`,title:`نظر ${fa(r.rating)} از ۵ · ${r.business_name||"فروشنده"}`,kind:"نظر",at:r.created_at,status:"ثبت‌شده",tone:"ok" as Tone,detail:()=>openPanel({kind:"review",id:r.id})}))
  ].sort((a,b)=>new Date(b.at).getTime()-new Date(a.at).getTime()).slice(0,30);

  const buildSectionView=():SectionView|null=>{
    const productToggle=(product:ApiProduct)=>({actionLabel:product.active?"غیرفعال‌سازی":"فعال‌سازی",action:()=>void toggleProduct(product)});
    if(section==="sellers"){
      return {
        rows:businesses.map(b=>({key:`business-${b.id}`,id:b.id,name:b.name,type:`${b.type==="corporate"?"شرکتی":"محلی"}${b.products_count?` · ${fa(b.products_count)} محصول`:""}`,city:b.city,status:businessStatus(b),tone:businessTone(b),detail:()=>openPanel({kind:"business",id:b.id}),actionLabel:b.active?"غیرفعال‌سازی":"فعال‌سازی",action:()=>void toggleSeller(b)})),
        note:"برای دیدن اطلاعات کامل، امتیازها، نظرات و ویرایش مشخصات، «جزئیات» را بزن."
      };
    }
    if(section==="seller-verify"){
      const pending=businesses.filter(b=>b.status!=="approved").sort((a,b)=>(a.status==="pending"?-1:0)-(b.status==="pending"?-1:0));
      return {
        rows:pending.map(b=>({key:`business-${b.id}`,id:b.id,name:b.name,type:`${b.type==="corporate"?"شرکتی":"محلی"} · شناسه ملی: ${b.national_id?"ثبت‌شده":"ندارد"} · شماره ثبت: ${b.registration_number?"ثبت‌شده":"ندارد"}`,city:b.city,status:businessStatus(b),tone:businessTone(b),detail:()=>openPanel({kind:"business",id:b.id}),actionLabel:b.status==="pending"?"تأیید":"تأیید مجدد",action:()=>void approveBusiness(b)})),
        note:"احراز هویت بر اساس شناسه ملی و شماره ثبت واردشده نمایش داده می‌شود؛ بارگذاری مدارک در سرور وجود ندارد و تأیید یا رد از همین‌جا انجام می‌شود."
      };
    }
    if(section==="seller-rating"){
      return {
        rows:[...businesses].sort((a,b)=>(Number(b.rating_average)||0)-(Number(a.rating_average)||0)).map(b=>({key:`business-${b.id}`,id:b.id,name:b.name,type:b.rating_count?`امتیاز ${fa(Number(b.rating_average)||0)} از ۵ · ${fa(b.rating_count)} نظر`:"هنوز امتیازی ثبت نشده",city:b.city,status:businessStatus(b),tone:businessTone(b),detail:()=>openPanel({kind:"business",id:b.id}),actionLabel:b.active?"غیرفعال‌سازی":"فعال‌سازی",action:()=>void toggleSeller(b)})),
        note:"فهرست بر اساس میانگین امتیاز نظرات ثبت‌شده مرتب شده است؛ نظرات هر کسب‌وکار در پنجره جزئیات دیده می‌شود."
      };
    }
    if(section==="seller-report"){
      return {
        rows:[...businesses].sort((a,b)=>salesOfBusiness(b.id)-salesOfBusiness(a.id)).map(b=>({key:`business-${b.id}`,id:b.id,name:b.name,type:`${fa(ordersOfBusiness(b.id))} سفارش ثبت‌شده · ${fa(b.products_count)} محصول`,city:b.city,status:businessStatus(b),tone:businessTone(b),price:toman(salesOfBusiness(b.id)),detail:()=>openPanel({kind:"business",id:b.id})})),
        note:"مبلغ فروش از مجموع سفارش‌های غیرلغوشده هر کسب‌وکار محاسبه می‌شود."
      };
    }
    if(section==="sales-report"){
      return {
        rows:salesByCategory.map(entry=>({key:`sales-${entry.category}`,id:"—",name:entry.category,type:`${fa(entry.orders.size)} سفارش · ${fa(entry.quantity)} واحد فروش`,city:"—",status:"فروش ثبت‌شده",tone:"ok",price:toman(entry.total),detail:categoryGroups.some(group=>group.name===entry.category)?()=>openPanel({kind:"category",name:entry.category}):undefined})),
        note:"فروش هر دسته از جمع ردیف‌های سفارش‌های غیرلغوشده محاسبه شده است؛ با «جزئیات» محصولات همان دسته دیده می‌شوند."
      };
    }
    if(section==="customer-report"){
      return {
        rows:buyerGroups.map(g=>({key:`buyer-${g.id}`,id:g.id,name:g.name,type:`${fa(g.orders.length)} سفارش · میانگین هر سفارش ${toman(g.activeCount?g.total/g.activeCount:0)}`,city:g.city||"—",status:g.activeCount>0?"خریدار فعال":"بدون سفارش فعال",tone:g.activeCount>0?"ok":"muted",price:toman(g.total),detail:()=>openPanel({kind:"buyer",id:g.id})})),
        note:"ارزش خرید هر خریدار از مجموع سفارش‌های غیرلغوشده او محاسبه می‌شود."
      };
    }
    if(section==="buyers"){
      return {
        rows:buyerGroups.map(g=>({key:`buyer-${g.id}`,id:g.id,name:g.name,type:`${fa(g.orders.length)} سفارش · ${g.phone||"بدون شماره تماس"}`,city:g.city||"—",status:g.activeCount>0?"خریدار فعال":"بدون سفارش فعال",tone:g.activeCount>0?"ok":"muted",price:toman(g.total),detail:()=>openPanel({kind:"buyer",id:g.id})})),
        note:"خریداران از روی سفارش‌های ثبت‌شده گروه‌بندی شده‌اند؛ برای دیدن سفارش‌های هر خریدار «جزئیات» را بزن."
      };
    }
    if(section==="products"){
      return {
        rows:products.map(p=>({key:`product-${p.id}`,id:p.id,name:p.name,type:`${p.category} · ${p.business_name}`,city:`${p.business_name} · ${p.unit}`,status:p.active?"فعال":"غیرفعال",tone:productTone(p),price:toman(p.base_price),detail:()=>openPanel({kind:"product",id:p.id}),...productToggle(p)})),
        note:"از «جزئیات» می‌توانی قیمت، موجودی، پله‌های قیمتی و مشخصات محصول را ویرایش کنی."
      };
    }
    if(section==="categories"){
      return {
        rows:categoryGroups.map(group=>({key:`category-${group.name}`,id:"—",name:group.name,type:`${fa(group.products.length)} محصول · ${fa(group.active)} فعال`,city:`قیمت از ${toman(group.minPrice)} تا ${toman(group.maxPrice)}`,status:`موجودی کل ${fa(group.stock)}`,tone:"muted",detail:()=>openPanel({kind:"category",name:group.name})})),
        note:"دسته‌بندی‌ها از روی محصولات ساخته می‌شوند؛ برای دیدن محصولات هر دسته «جزئیات» را بزن."
      };
    }
    if(section==="pricing"){
      return {
        rows:products.map(p=>({key:`product-${p.id}`,id:p.id,name:p.name,type:`حداقل سفارش ${fa(p.moq)} ${p.unit}${p.price_tiers?.length?` · ${fa(p.price_tiers.length)} پله قیمتی`:""}`,city:`${p.business_name} · ${p.category}`,status:p.active?"فعال":"غیرفعال",tone:productTone(p),price:toman(p.base_price),detail:()=>openPanel({kind:"product",id:p.id}),...productToggle(p)})),
        note:"قیمت پایه و پله‌های قیمتی حجمی در پنجره جزئیات هر محصول قابل ویرایش است."
      };
    }
    if(section==="stock"){
      const stockLow=(p:ApiProduct)=>(Number(p.stock)||0)<Math.max(Number(p.moq)||1,1);
      return {
        rows:products.filter(p=>stockFilter==="all"||stockLow(p)).map(p=>({key:`product-${p.id}`,id:p.id,name:p.name,type:`موجودی ${fa(Number(p.stock)||0)} ${p.unit} · حداقل سفارش ${fa(p.moq)}`,city:p.business_name,status:(Number(p.stock)||0)<=0?"ناموجود":stockLow(p)?"کمبود":"موجود",tone:(Number(p.stock)||0)<=0?"danger":stockLow(p)?"warn":"ok",price:toman(p.base_price),detail:()=>openPanel({kind:"product",id:p.id}),...productToggle(p)})),
        chips:{label:"فیلتر موجودی",active:stockFilter,onChange:value=>setStockFilter(value==="low"?"low":"all"),options:[{value:"all",label:"همه محصولات"},{value:"low",label:"کمبود و ناموجود"}]},
        note:"محصولی که موجودی آن از حداقل سفارش کمتر باشد، کمبود علامت می‌خورد."
      };
    }
    if(section==="discounts"){
      return {
        rows:products.filter(p=>(p.price_tiers?.length||0)>0||Boolean(p.valid_until)).map(p=>({key:`product-${p.id}`,id:p.id,name:p.name,type:`${fa(p.price_tiers?.length||0)} پله قیمتی${p.valid_until?` · اعتبار قیمت تا ${faDate(p.valid_until)}`:""}`,city:p.business_name,status:p.active?"فعال":"غیرفعال",tone:productTone(p),price:toman(p.base_price),detail:()=>openPanel({kind:"product",id:p.id}),...productToggle(p)})),
        note:"قیمت‌های پلکانی حجمی و تاریخ اعتبار قیمت از سرور خوانده می‌شوند؛ سرویس کد تخفیف و کمپین در سرور پیاده‌سازی نشده است."
      };
    }
    if(section==="distributors"){
      return {
        rows:distributors.map(d=>({key:`distributor-${d.id}`,id:d.id,name:d.name,type:`${d.province||"—"} · ${d.owner_username||"بدون مدیر"}`,city:d.city,status:distributorStatusLabel[d.status]||d.status,tone:d.status==="active"?"ok":d.status==="pending"?"warn":"danger",detail:()=>openPanel({kind:"distributor",id:d.id}),actionLabel:d.status==="active"?"غیرفعال‌سازی":"فعال‌سازی",action:()=>void toggleDistributor(d)})),
        note:"برای دیدن فروشگاه‌های متصل به هر پخش‌کننده «جزئیات» را بزن."
      };
    }
    if(section==="coverage"){
      return {
        rows:coverageGroups.map(group=>({key:`coverage-${group.city}`,id:"—",name:group.city,type:`${fa(group.businesses.length)} کسب‌وکار · ${fa(group.distributors.length)} پخش‌کننده`,city:group.province||"—",status:group.distributors.length||group.businesses.length?"پوشش داده شده":"بدون پوشش",tone:"ok",detail:()=>openPanel({kind:"coverage",city:group.city})})),
        note:"پوشش از شهرهای فعالیت کسب‌وکارها و پخش‌کننده‌ها استخراج شده است."
      };
    }
    if(section==="delivery"){
      const deliveryOrders=orders.filter(o=>o.distributor_name||o.estimated_delivery||o.status==="shipped"||o.status==="delivered");
      return {
        rows:deliveryOrders.map(o=>({key:`order-${o.id}`,id:orderCode(o),name:o.buyer_name||"خریدار",type:`${o.distributor_name||"بدون پخش‌کننده"} · ${deliveryModeLabel[o.business_delivery_mode]||o.business_delivery_mode}`,city:`${o.city||"—"}${o.estimated_delivery?` · تحویل ${faDate(o.estimated_delivery)}`:""}`,status:o.status_label||orderStatusLabel[o.status]||o.status,tone:o.status==="delivered"?"ok":o.status==="cancelled"?"danger":"muted",price:toman(orderTotal(o)),detail:()=>openPanel({kind:"order",id:o.id})})),
        note:"سفارش‌هایی که پخش‌کننده، زمان تحویل یا وضعیت ارسال/تحویل دارند در این فهرست دیده می‌شوند."
      };
    }
    if(section==="shipping-fees"){
      return {
        rows:products.map(p=>({key:`product-${p.id}`,id:p.id,name:p.name,type:`هزینه ارسال ${toman(p.shipping_cost)}${Number(p.free_shipping_from)>0?` · ارسال رایگان از ${toman(p.free_shipping_from)}`:" · بدون آستانه ارسال رایگان"}`,city:`${p.business_name} · تحویل ${fa(p.delivery_days)} روز`,status:p.active?"فعال":"غیرفعال",tone:productTone(p),price:toman(p.shipping_cost),detail:()=>openPanel({kind:"product",id:p.id}),...productToggle(p)})),
        note:"هزینه ارسال، آستانه ارسال رایگان و مدت تحویل هر محصول از پنجره جزئیات آن قابل ویرایش است."
      };
    }
    if(section==="orders"||section==="returns"||section==="invoices"||section==="refunds"){
      const baseOrderRow=(o:ApiOrder,type:string,actionLabel?:string,action?:()=>void):RowAction=>({key:`order-${o.id}`,id:orderCode(o),name:o.buyer_name||"خریدار",type,city:o.city||"—",status:o.status_label||orderStatusLabel[o.status]||o.status,tone:o.status==="cancelled"?"danger":o.status==="delivered"?"ok":o.status==="pending"?"warn":"muted",price:toman(orderTotal(o)),detail:()=>openPanel({kind:"order",id:o.id}),actionLabel,action});
      if(section==="orders"){
        return {
          rows:orders.filter(o=>orderStatusFilter==="all"||o.status===orderStatusFilter).map(o=>baseOrderRow(o,o.business_name||"—",o.status==="cancelled"?"بازگردانی به انتظار":o.status==="delivered"?undefined:"لغو سفارش",o.status==="cancelled"?()=>void updateOrder(o,"restore"):o.status==="delivered"?undefined:()=>void updateOrder(o,"cancel"))),
          chips:{label:"وضعیت سفارش",active:orderStatusFilter,onChange:setOrderStatusFilter,options:[{value:"all",label:"همه"},...Object.keys(orderStatusLabel).map(value=>({value,label:orderStatusLabel[value]}))]},
          note:"برای دیدن اقلام، نشانی، مشخصات خریدار و پخش‌کننده، «جزئیات» هر سفارش را بزن."
        };
      }
      if(section==="returns"){
        const returnOrders=orders.filter(o=>o.status==="cancelled"||o.can_cancel);
        return {
          rows:returnOrders.map(o=>baseOrderRow(o,`${o.status==="cancelled"?"لغوشده":"قابل لغو"} · ${o.business_name||"—"}`,o.status==="cancelled"?"بازگردانی به انتظار":"لغو سفارش",o.status==="cancelled"?()=>void updateOrder(o,"restore"):()=>void updateOrder(o,"cancel"))),
          note:"سفارش‌های در انتظار یا تأییدشده تا پیش از آماده‌سازی قابل لغو هستند و سفارش‌های لغوشده قابل بازگردانی به انتظار تأییدند."
        };
      }
      if(section==="invoices"){
        return {
          rows:orders.filter(o=>o.status!=="cancelled").map(o=>baseOrderRow(o,`${o.business_name||"—"} · ${fa(o.items.length)} قلم کالا`)),
          note:"فاکتورها از سفارش‌های غیرلغوشده ساخته می‌شوند؛ جمع کالا، هزینه ارسال و مبلغ کل در پنجره جزئیات است."
        };
      }
      return {
        rows:orders.filter(o=>o.status==="cancelled").map(o=>baseOrderRow(o,`بازگشت وجه سفارش لغوشده · ${o.business_name||"—"}`,"بازگردانی به انتظار",()=>void updateOrder(o,"restore"))),
        note:"سرویس درگاه پرداخت و بازپرداخت در سرور وجود ندارد؛ این بخش سفارش‌های لغوشده و مبلغ کل آن‌ها را نشان می‌دهد."
      };
    }
    if(section==="reviews"){
      return {
        rows:reviews.filter(r=>reviewFilter==="all"||r.rating<=2).map(r=>({key:`review-${r.id}`,id:r.id,name:r.business_name||r.buyer_username||"فروشنده",type:(r.comment||"بدون متن").slice(0,80),city:`${fa(r.rating)} از ۵`,status:r.created_at?faDate(r.created_at):"ثبت‌شده",tone:r.rating<=2?"warn":"ok",detail:()=>openPanel({kind:"review",id:r.id})})),
        chips:{label:"فیلتر امتیاز",active:reviewFilter,onChange:value=>setReviewFilter(value==="low"?"low":"all"),options:[{value:"all",label:"همه نظرات"},{value:"low",label:"امتیاز ۱ و ۲"}]},
        note:"متن کامل نظر و اطلاعات سفارش مرتبط در پنجره جزئیات قابل مشاهده است."
      };
    }
    if(section==="reports"){
      return {
        rows:reviews.filter(r=>r.rating<=2).map(r=>({key:`review-${r.id}`,id:r.id,name:r.business_name||r.buyer_username||"فروشنده",type:(r.comment||"بدون متن").slice(0,80),city:`${fa(r.rating)} از ۵`,status:"نیازمند بررسی",tone:"danger",detail:()=>openPanel({kind:"review",id:r.id})})),
        note:"سرویس گزارش تخلف در سرور وجود ندارد؛ نظرات با امتیاز ۱ و ۲ به‌عنوان موارد نیازمند بررسی نمایش داده می‌شوند."
      };
    }
    if(section==="activity"){
      return {
        rows:activityEntries.map(entry=>({key:entry.key,id:"—",name:entry.title,type:entry.kind,city:faDateTime(entry.at),status:entry.status,tone:entry.tone,detail:entry.detail})),
        note:"۳۰ رویداد تازه از سفارش‌ها، کسب‌وکارها، محصولات و نظرات سرور نمایش داده می‌شود."
      };
    }
    return null;
  };
  const sectionView=buildSectionView();
  const rows=(sectionView?.rows||[]).filter((x)=>[x.id,x.name,x.type,x.city,x.status].join(" ").toLowerCase().includes(query.toLowerCase()));
  const quickStats=[{label:"فروشندگان فعال",value:activeSellers,icon:Store},{label:"محصولات فعال",value:activeProducts,icon:Package},{label:"پخش‌کننده‌های فعال",value:activeDistributors,icon:Truck},{label:"سفارش‌های ثبت‌شده",value:orders.length,icon:ShoppingCart},{label:"مجموع ارزش سفارش‌ها",value:toman(totalSales),icon:Wallet},{label:"نظرات ثبت‌شده",value:reviews.length,icon:Activity},{label:"درخواست‌های کافه در انتظار",value:pendingCafeRequests,icon:Bell},{label:"درخواست‌های رستری در انتظار",value:pendingRoasteryRequests,icon:Clock3}];
  const renderPanel=()=>{
    if(!panel)return null;
    const close=()=>openPanel(null);
    const canDismiss=()=>!dataBusy&&!editingBusiness&&!editingProduct;
    const shell=(title:string,subtitle:string,body:ReactNode)=>(
      <div className="admin-modal-backdrop" role="presentation" onClick={()=>{if(canDismiss())close();}}>
        <section className="admin-modal" role="dialog" aria-modal="true" aria-label={title} onClick={event=>event.stopPropagation()}>
          <header className="admin-modal-head"><div><h3>{title}</h3><p>{subtitle}</p></div><button className="admin-icon-btn" onClick={close} aria-label="بستن"><X size={16}/></button></header>
          <div className="admin-modal-body">{body}</div>
        </section>
      </div>
    );
    const missing=(label:string)=>shell(label,"مورد انتخابی دیگر در داده‌های سرور وجود ندارد",<p className="admin-section-note">فهرست را تازه‌سازی کن و دوباره تلاش کن.</p>);
    if(panel.kind==="order"){
      const order=orders.find(item=>item.id===panel.id);
      if(!order)return missing("سفارش پیدا نشد");
      const body=<>
        <div className="admin-detail-grid">
          <div><span>شماره سفارش</span><b dir="ltr">{orderCode(order)}</b></div>
          <div><span>وضعیت</span><b>{order.status_label||orderStatusLabel[order.status]||order.status}</b></div>
          <div><span>خریدار</span><b>{order.buyer_name||"—"}</b></div>
          <div><span>شماره تماس خریدار</span><b dir="ltr">{order.buyer_phone||"—"}</b></div>
          <div><span>فروشنده</span><b>{order.business_name||"—"}</b></div>
          <div><span>روش ارسال</span><b>{deliveryModeLabel[order.business_delivery_mode]||order.business_delivery_mode||"—"}</b></div>
          <div><span>شهر / منطقه</span><b>{order.city||"—"}{order.area?` · ${order.area}`:""}</b></div>
          <div><span>نشانی</span><b>{order.address||"—"}</b></div>
          <div><span>پخش‌کننده</span><b>{order.distributor_name||"تعیین نشده"}{order.distributor_phone?` · ${order.distributor_phone}`:""}</b></div>
          <div><span>زمان ثبت</span><b>{faDateTime(order.created_at)}</b></div>
          <div><span>زمان به‌روزرسانی</span><b>{faDateTime(order.updated_at)}</b></div>
          <div><span>زمان تحویل تخمینی</span><b>{order.estimated_delivery?faDateTime(order.estimated_delivery):"—"}</b></div>
          <div><span>جمع کالاها</span><b>{toman(order.subtotal)}</b></div>
          <div><span>هزینه ارسال</span><b>{toman(order.shipping_cost)}</b></div>
          <div><span>مبلغ کل</span><b>{toman(order.total)}</b></div>
          <div><span>توضیح خریدار</span><b>{order.note||"—"}</b></div>
        </div>
        <h4 className="admin-detail-title">اقلام سفارش</h4>
        <div className="admin-table-wrap"><table><thead><tr><th>کالا</th><th>واحد</th><th>تعداد</th><th>قیمت واحد</th><th>جمع ردیف</th></tr></thead><tbody>{order.items.map(item=><tr key={item.id}><td>{item.product_name}</td><td>{item.unit}</td><td>{fa(item.quantity)}</td><td>{toman(item.unit_price)}</td><td>{toman(item.line_total)}</td></tr>)}</tbody></table></div>
        {order.review&&<p className="admin-section-note">نظر ثبت‌شده: {fa(order.review.rating)} از ۵{order.review.comment?` · ${order.review.comment}`:""}</p>}
        <div className="admin-modal-actions">
          {order.status==="cancelled"?<button className="admin-export-btn" disabled={dataBusy} onClick={()=>void updateOrder(order,"restore")}>بازگردانی به انتظار تأیید</button>:order.status==="delivered"?null:<button className="admin-row-action danger" disabled={dataBusy} onClick={()=>void updateOrder(order,"cancel")}>لغو سفارش</button>}
        </div>
      </>;
      return shell(`سفارش ${orderCode(order)}`,`${order.buyer_name||"خریدار"} · ${order.business_name||"—"}`,body);
    }
    if(panel.kind==="business"){
      const business=businesses.find(item=>item.id===panel.id);
      if(!business)return missing("کسب‌وکار پیدا نشد");
      const linked=distributors.filter(d=>business.distributor_ids.includes(d.id));
      const businessOrders=orders.filter(o=>o.business===business.id);
      const setBusinessField=(key:keyof BusinessDraft,value:string)=>setBusinessEditDraft(current=>current?{...current,[key]:value}:current);
      const body=editingBusiness&&businessEditDraft?<>
        <div className="admin-business-grid">
          <label>نام کاربری مدیر کسب‌وکار *<input dir="ltr" value={businessEditDraft.ownerUsername} onChange={e=>setBusinessField("ownerUsername",e.target.value)} /></label>
          <label>نام کسب‌وکار *<input value={businessEditDraft.name} onChange={e=>setBusinessField("name",e.target.value)} /></label>
          <label>نوع کسب‌وکار<select value={businessEditDraft.type} onChange={e=>{const next=e.target.value as "corporate"|"local";setBusinessEditDraft(current=>current?{...current,type:next,deliveryMode:next==="corporate"?"network":current.deliveryMode}:current);}}><option value="corporate">کارخانه / فروشنده شرکتی</option><option value="local">فروشنده محلی</option></select></label>
          <label>نام صاحب کسب‌وکار / مدیر<input value={businessEditDraft.ownerName} onChange={e=>setBusinessField("ownerName",e.target.value)} /></label>
          <label>شماره تماس مدیر *<input value={businessEditDraft.phone} onChange={e=>setBusinessField("phone",e.target.value)} /></label>
          <label>ایمیل<input type="email" value={businessEditDraft.email} onChange={e=>setBusinessField("email",e.target.value)} /></label>
          <label>شناسه / شماره ثبت شرکت<input value={businessEditDraft.registrationNumber} onChange={e=>setBusinessField("registrationNumber",e.target.value)} /></label>
          <label>شناسه ملی<input value={businessEditDraft.nationalId} onChange={e=>setBusinessField("nationalId",e.target.value)} /></label>
          <label>شهر اصلی فعالیت *<input value={businessEditDraft.city} onChange={e=>setBusinessField("city",e.target.value)} /></label>
          <label>شهرهای تحت پوشش<input value={businessEditDraft.serviceCities} onChange={e=>setBusinessField("serviceCities",e.target.value)} placeholder="تهران، کرج، قزوین" /></label>
          <label>مناطق تحت پوشش<input value={businessEditDraft.areas} onChange={e=>setBusinessField("areas",e.target.value)} /></label>
          <label>روش ارسال<select value={businessEditDraft.deliveryMode} disabled={businessEditDraft.type==="corporate"} onChange={e=>setBusinessField("deliveryMode",e.target.value)}><option value="self">ارسال توسط خود فروشنده</option><option value="courier">پیک / شرکت حمل</option><option value="network">شبکه پخش اختصاصی</option></select></label>
          <label>وب‌سایت<input value={businessEditDraft.website} onChange={e=>setBusinessField("website",e.target.value)} /></label>
          <label className="wide">نشانی کامل<input value={businessEditDraft.address} onChange={e=>setBusinessField("address",e.target.value)} /></label>
          <label className="wide">توضیحات کسب‌وکار<textarea rows={3} value={businessEditDraft.description} onChange={e=>setBusinessField("description",e.target.value)} /></label>
        </div>
        <div className="admin-business-actions"><button className="admin-export-btn" disabled={dataBusy} onClick={()=>void saveBusinessEdit(business)}>ذخیره تغییرات</button><button className="admin-row-action" disabled={dataBusy} onClick={()=>{setEditingBusiness(false);setBusinessEditDraft(null);}}>انصراف</button></div>
      </>:<>
        <div className="admin-detail-grid">
          <div><span>وضعیت</span><b>{businessStatus(business)}</b></div>
          <div><span>نوع</span><b>{business.type==="corporate"?"کارخانه / شرکتی":"فروشنده محلی"}</b></div>
          <div><span>نام کاربری مدیر</span><b dir="ltr">{business.owner_username||"—"}</b></div>
          <div><span>نام مدیر</span><b>{business.owner_name||"—"}</b></div>
          <div><span>شماره تماس</span><b dir="ltr">{business.phone||"—"}</b></div>
          <div><span>ایمیل</span><b dir="ltr">{business.contact_email||"—"}</b></div>
          <div><span>شهر اصلی</span><b>{business.city||"—"}</b></div>
          <div><span>شهرهای تحت پوشش</span><b>{(business.service_cities||[]).join("، ")||"—"}</b></div>
          <div><span>مناطق تحت پوشش</span><b>{(business.areas||[]).join("، ")||"—"}</b></div>
          <div><span>روش ارسال</span><b>{deliveryModeLabel[business.delivery_mode]||business.delivery_mode}</b></div>
          <div><span>شماره ثبت</span><b>{business.registration_number||"—"}</b></div>
          <div><span>شناسه ملی</span><b>{business.national_id||"—"}</b></div>
          <div><span>وب‌سایت</span><b dir="ltr">{business.website||"—"}</b></div>
          <div><span>امتیاز</span><b>{business.rating_count?`${fa(Number(business.rating_average)||0)} از ۵ · ${fa(business.rating_count)} نظر`:"بدون امتیاز"}</b></div>
          <div><span>زمان ثبت</span><b>{faDateTime(business.created_at)}</b></div>
          <div><span>نشانی</span><b>{business.address||"—"}</b></div>
          <div className="wide"><span>توضیحات</span><b>{business.description||"—"}</b></div>
        </div>
        <h4 className="admin-detail-title">پخش‌کننده‌های متصل</h4>
        <p className="admin-section-note">{linked.length?linked.map(d=>`${d.name} (${d.city}${d.status==="active"?"":" · غیرفعال"})`).join("، "):"پخش‌کننده فعالی متصل نیست."}</p>
        <h4 className="admin-detail-title">نظرات خریداران</h4>
        {business.reviews?.length?<ul className="admin-review-list">{business.reviews.map(review=><li key={review.id}><b>{fa(review.rating)} از ۵</b><span>{review.comment||"بدون متن"}</span><small>{faDate(review.created_at)}</small></li>)}</ul>:<p className="admin-section-note">هنوز نظری برای این کسب‌وکار ثبت نشده است.</p>}
        <p className="admin-section-note">{fa(businessOrders.length)} سفارش ثبت‌شده · فروش غیرلغوشده {toman(salesOfBusiness(business.id))} · {fa(business.products_count)} محصول</p>
        <div className="admin-modal-actions">
          {business.status==="pending"&&<><button className="admin-export-btn" disabled={dataBusy} onClick={()=>void approveBusiness(business)}>تأیید کسب‌وکار</button><button className="admin-row-action danger" disabled={dataBusy} onClick={()=>void rejectBusiness(business)}>رد</button></>}
          {business.status==="approved"&&<button className="admin-row-action danger" disabled={dataBusy} onClick={()=>void suspendBusiness(business)}>تعلیق</button>}
          {(business.status==="suspended"||business.status==="rejected")&&<button className="admin-export-btn" disabled={dataBusy} onClick={()=>void approveBusiness(business)}>تأیید مجدد</button>}
          <button className="admin-row-action" disabled={dataBusy} onClick={()=>void toggleSeller(business)}>{business.active?"غیرفعال‌سازی":"فعال‌سازی"}</button>
          <button className="admin-row-action" disabled={dataBusy} onClick={()=>startEditBusiness(business)}>ویرایش مشخصات</button>
          <button className="admin-row-action" disabled={dataBusy} onClick={()=>{openPanel(null);setSection("products");}}>رفتن به محصولات</button>
        </div>
      </>;
      return shell(business.name,`${business.type==="corporate"?"شرکتی":"محلی"} · ${business.city} · ${businessStatus(business)}`,body);
    }
    if(panel.kind==="product"){
      const product=products.find(item=>item.id===panel.id);
      if(!product)return missing("محصول پیدا نشد");
      const setProductField=(key:keyof ProductDraft,value:string|boolean)=>setProductEditDraft(current=>current?({...current,[key]:value} as ProductDraft):current);
      const body=editingProduct&&productEditDraft?<>
        <div className="admin-business-grid">
          <label>نام محصول *<input value={productEditDraft.name} onChange={e=>setProductField("name",e.target.value)} /></label>
          <label>کد کالا<input value={productEditDraft.sku} onChange={e=>setProductField("sku",e.target.value)} /></label>
          <label>دسته‌بندی *<input value={productEditDraft.category} onChange={e=>setProductField("category",e.target.value)} /></label>
          <label>واحد فروش *<input value={productEditDraft.unit} onChange={e=>setProductField("unit",e.target.value)} /></label>
          <label>قیمت پایه (تومان) *<input inputMode="numeric" value={productEditDraft.basePrice} onChange={e=>setProductField("basePrice",e.target.value)} /></label>
          <label>حداقل سفارش<input inputMode="numeric" value={productEditDraft.moq} onChange={e=>setProductField("moq",e.target.value)} /></label>
          <label>موجودی<input inputMode="numeric" value={productEditDraft.stock} onChange={e=>setProductField("stock",e.target.value)} /></label>
          <label>هزینه ارسال (تومان)<input inputMode="numeric" value={productEditDraft.shippingCost} onChange={e=>setProductField("shippingCost",e.target.value)} /></label>
          <label>ارسال رایگان از مبلغ (تومان)<input inputMode="numeric" value={productEditDraft.freeShippingFrom} onChange={e=>setProductField("freeShippingFrom",e.target.value)} /></label>
          <label>مدت تحویل (روز)<input inputMode="numeric" value={productEditDraft.deliveryDays} onChange={e=>setProductField("deliveryDays",e.target.value)} /></label>
          <label>قیمت پلکانی<input value={productEditDraft.tiers} onChange={e=>setProductField("tiers",e.target.value)} placeholder="مثلاً 10:95000، 25:92000" /></label>
          <label>اعتبار قیمت تا<input type="date" value={productEditDraft.validUntil} onChange={e=>setProductField("validUntil",e.target.value)} /></label>
          <label>وضعیت انتشار<select value={productEditDraft.active?"active":"inactive"} onChange={e=>setProductField("active",e.target.value==="active")}><option value="active">فعال</option><option value="inactive">غیرفعال</option></select></label>
          <label className="wide">نشانی تصویر<input dir="ltr" value={productEditDraft.imageUrl} onChange={e=>setProductField("imageUrl",e.target.value)} placeholder="https://..." /></label>
          <label className="wide">توضیحات<textarea rows={3} value={productEditDraft.description} onChange={e=>setProductField("description",e.target.value)} /></label>
        </div>
        <div className="admin-business-actions"><button className="admin-export-btn" disabled={dataBusy} onClick={()=>void saveProductEdit(product)}>ذخیره تغییرات</button><button className="admin-row-action" disabled={dataBusy} onClick={()=>{setEditingProduct(false);setProductEditDraft(null);}}>انصراف</button></div>
      </>:<>
        <div className="admin-detail-grid">
          <div><span>فروشنده</span><b>{product.business_name}</b></div>
          <div><span>وضعیت</span><b>{product.active?"فعال":"غیرفعال"}</b></div>
          <div><span>دسته‌بندی</span><b>{product.category}</b></div>
          <div><span>واحد فروش</span><b>{product.unit}</b></div>
          <div><span>کد کالا</span><b>{product.sku||"—"}</b></div>
          <div><span>قیمت پایه</span><b>{toman(product.base_price)}</b></div>
          <div><span>حداقل سفارش</span><b>{fa(product.moq)} {product.unit}</b></div>
          <div><span>موجودی</span><b>{fa(product.stock)} {product.unit}</b></div>
          <div><span>هزینه ارسال</span><b>{toman(product.shipping_cost)}</b></div>
          <div><span>ارسال رایگان از</span><b>{Number(product.free_shipping_from)>0?toman(product.free_shipping_from):"ندارد"}</b></div>
          <div><span>مدت تحویل</span><b>{fa(product.delivery_days)} روز</b></div>
          <div><span>اعتبار قیمت تا</span><b>{product.valid_until?faDate(product.valid_until):"بدون محدودیت"}</b></div>
          <div><span>زمان ثبت</span><b>{faDateTime(product.created_at)}</b></div>
          <div><span>آخرین ویرایش</span><b>{faDateTime(product.updated_at)}</b></div>
          <div className="wide"><span>توضیحات</span><b>{product.description||"—"}</b></div>
        </div>
        {product.image_url&&<img className="admin-product-image" src={product.image_url} alt={product.name}/>}
        <h4 className="admin-detail-title">قیمت‌های پلکانی حجمی</h4>
        {product.price_tiers?.length?<div className="admin-table-wrap"><table><thead><tr><th>از تعداد</th><th>قیمت هر واحد</th></tr></thead><tbody>{product.price_tiers.map((tier,index)=><tr key={index}><td>{fa(tier.min)} {product.unit}</td><td>{toman(tier.price)}</td></tr>)}</tbody></table></div>:<p className="admin-section-note">قیمت پلکانی ثبت نشده است.</p>}
        <div className="admin-modal-actions">
          <button className="admin-row-action" disabled={dataBusy} onClick={()=>void toggleProduct(product)}>{product.active?"غیرفعال‌سازی":"فعال‌سازی"}</button>
          <button className="admin-row-action" disabled={dataBusy} onClick={()=>startEditProduct(product)}>ویرایش محصول</button>
          <button className="admin-row-action" disabled={dataBusy} onClick={()=>{openPanel(null);setSection("sellers");}}>رفتن به فروشندگان</button>
        </div>
      </>;
      return shell(product.name,`${product.business_name} · ${product.category}`,body);
    }
    if(panel.kind==="distributor"){
      const distributor=distributors.find(item=>item.id===panel.id);
      if(!distributor)return missing("پخش‌کننده پیدا نشد");
      const linkedBusinesses=businesses.filter(b=>b.distributor_ids.includes(distributor.id));
      const distributorOrders=orders.filter(o=>o.distributor_name===distributor.name);
      const body=<>
        <div className="admin-detail-grid">
          <div><span>وضعیت</span><b>{distributorStatusLabel[distributor.status]||distributor.status}</b></div>
          <div><span>مدیر</span><b dir="ltr">{distributor.owner_username||"—"}</b></div>
          <div><span>استان</span><b>{distributor.province||"—"}</b></div>
          <div><span>شهر</span><b>{distributor.city||"—"}</b></div>
          <div><span>شماره تماس</span><b dir="ltr">{distributor.phone||"—"}</b></div>
          <div><span>نشانی</span><b>{distributor.address||"—"}</b></div>
          <div><span>زمان ثبت</span><b>{faDate(distributor.created_at)}</b></div>
        </div>
        <h4 className="admin-detail-title">کسب‌وکارهای متصل</h4>
        <p className="admin-section-note">{linkedBusinesses.length?linkedBusinesses.map(b=>b.name).join("، "):"کسب‌وکاری به این پخش‌کننده متصل نشده است."}</p>
        <h4 className="admin-detail-title">سفارش‌های ارسال‌شده</h4>
        <p className="admin-section-note">{distributorOrders.length?`${fa(distributorOrders.length)} سفارش با نام این پخش‌کننده ثبت شده است.`:"سفارشی با این پخش‌کننده ثبت نشده است."}</p>
        <div className="admin-modal-actions"><button className="admin-row-action" disabled={dataBusy} onClick={()=>void toggleDistributor(distributor)}>{distributor.status==="active"?"غیرفعال‌سازی":"فعال‌سازی"}</button></div>
      </>;
      return shell(distributor.name,`${distributorStatusLabel[distributor.status]||distributor.status} · ${distributor.city}`,body);
    }
    if(panel.kind==="review"){
      const review=reviews.find(item=>item.id===panel.id);
      if(!review)return missing("نظر پیدا نشد");
      const body=<>
        <div className="admin-detail-grid">
          <div><span>فروشنده</span><b>{review.business_name||"—"}</b></div>
          <div><span>نویسنده</span><b>{review.buyer_username||review.buyer_label||"خریدار"}</b></div>
          <div><span>امتیاز</span><b>{fa(review.rating)} از ۵</b></div>
          <div><span>شماره سفارش</span><b dir="ltr">{review.order_number||"—"}</b></div>
          <div><span>تاریخ ثبت</span><b>{faDateTime(review.created_at)}</b></div>
        </div>
        <p className="admin-review-text">{review.comment||"بدون متن"}</p>
      </>;
      return shell("جزئیات نظر",`${review.business_name||"فروشنده"} · ${fa(review.rating)} از ۵`,body);
    }
    if(panel.kind==="buyer"){
      const buyer=buyerGroups.find(item=>item.id===panel.id);
      if(!buyer)return missing("خریدار پیدا نشد");
      const body=<>
        <div className="admin-detail-grid">
          <div><span>نام خریدار</span><b>{buyer.name}</b></div>
          <div><span>شماره تماس</span><b dir="ltr">{buyer.phone||"—"}</b></div>
          <div><span>شهر</span><b>{buyer.city||"—"}</b></div>
          <div><span>تعداد سفارش</span><b>{fa(buyer.orders.length)} سفارش ({fa(buyer.activeCount)} فعال)</b></div>
          <div><span>مجموع خرید</span><b>{toman(buyer.total)}</b></div>
        </div>
        <h4 className="admin-detail-title">سفارش‌های خریدار</h4>
        <div className="admin-table-wrap"><table><thead><tr><th>شماره سفارش</th><th>فروشنده</th><th>وضعیت</th><th>مبلغ</th><th>عملیات</th></tr></thead><tbody>{buyer.orders.map(order=><tr key={order.id}><td dir="ltr">{orderCode(order)}</td><td>{order.business_name||"—"}</td><td>{order.status_label||orderStatusLabel[order.status]||order.status}</td><td>{toman(orderTotal(order))}</td><td><button className="admin-row-action" onClick={()=>openPanel({kind:"order",id:order.id})}>جزئیات سفارش</button></td></tr>)}</tbody></table></div>
      </>;
      return shell(buyer.name,`${fa(buyer.orders.length)} سفارش · ${toman(buyer.total)}`,body);
    }
    if(panel.kind==="category"){
      const group=categoryGroups.find(item=>item.name===panel.name);
      if(!group)return missing("دسته‌بندی پیدا نشد");
      const body=<>
        <div className="admin-detail-grid">
          <div><span>تعداد محصول</span><b>{fa(group.products.length)} محصول ({fa(group.active)} فعال)</b></div>
          <div><span>موجودی کل</span><b>{fa(group.stock)}</b></div>
          <div><span>کمینه قیمت</span><b>{toman(group.minPrice)}</b></div>
          <div><span>بیشینه قیمت</span><b>{toman(group.maxPrice)}</b></div>
        </div>
        <h4 className="admin-detail-title">محصولات این دسته</h4>
        <div className="admin-table-wrap"><table><thead><tr><th>محصول</th><th>فروشنده</th><th>قیمت پایه</th><th>موجودی</th><th>وضعیت</th><th>عملیات</th></tr></thead><tbody>{group.products.map(product=><tr key={product.id}><td>{product.name}</td><td>{product.business_name}</td><td>{toman(product.base_price)}</td><td>{fa(Number(product.stock)||0)}</td><td><span className={product.active?"admin-pill-ok":"admin-pill-muted"}>{product.active?"فعال":"غیرفعال"}</span></td><td><button className="admin-row-action" onClick={()=>openPanel({kind:"product",id:product.id})}>جزئیات محصول</button></td></tr>)}</tbody></table></div>
      </>;
      return shell(group.name,`${fa(group.products.length)} محصول در این دسته`,body);
    }
    const group=coverageGroups.find(item=>item.city===panel.city);
    if(!group)return missing("شهر پیدا نشد");
    const body=<>
      <h4 className="admin-detail-title">کسب‌وکارهای این شهر</h4>
      {group.businesses.length?<ul className="admin-review-list">{group.businesses.map(b=><li key={b.id}><b>{b.name}</b><span>{businessStatus(b)} · {b.type==="corporate"?"شرکتی":"محلی"}</span><button className="admin-row-action" onClick={()=>openPanel({kind:"business",id:b.id})}>جزئیات</button></li>)}</ul>:<p className="admin-section-note">کسب‌وکاری در این شهر ثبت نشده است.</p>}
      <h4 className="admin-detail-title">پخش‌کننده‌های این شهر</h4>
      {group.distributors.length?<ul className="admin-review-list">{group.distributors.map(d=><li key={d.id}><b>{d.name}</b><span>{distributorStatusLabel[d.status]||d.status}</span><button className="admin-row-action" onClick={()=>openPanel({kind:"distributor",id:d.id})}>جزئیات</button></li>)}</ul>:<p className="admin-section-note">پخش‌کننده‌ای در این شهر ثبت نشده است.</p>}
    </>;
    return shell(group.city,`${group.province||"—"} · ${fa(group.businesses.length)} کسب‌وکار · ${fa(group.distributors.length)} پخش‌کننده`,body);
  };
  if(adminState!=="ready") return <div className="rinna-admin" dir="rtl"><div className="admin-shell"><main className="admin-main">
    {adminState==="checking"?<section className="admin-panel" style={{maxWidth:420,margin:"70px auto",textAlign:"center"}}><h3>در حال بررسی دسترسی مدیر…</h3><p>نشست فعلی از سرور بررسی می‌شود.</p></section>:<section className="admin-panel" style={{maxWidth:420,margin:"70px auto"}}>
      <div className="admin-brand" style={{marginBottom:16}}><span className="admin-brand-mark">R</span><div><b>RINNA CONTROL</b><small>ورود مدیر پلتفرم</small></div></div>
      <h3>ورود به پنل مدیریت</h3>
      <p>ورود فقط برای حساب‌های مدیر (staff) مجاز است.</p>
      <form onSubmit={adminLogin} style={{display:"grid",gap:12,marginTop:14}}>
        <label style={{display:"grid",gap:6}}>نام کاربری<input dir="ltr" autoComplete="username" value={loginForm.username} onChange={e=>setLoginForm(v=>({...v,username:e.target.value}))}/></label>
        <label style={{display:"grid",gap:6}}>رمز عبور<input dir="ltr" type="password" autoComplete="current-password" value={loginForm.password} onChange={e=>setLoginForm(v=>({...v,password:e.target.value}))}/></label>
        <button className="admin-export-btn" type="submit" disabled={loginBusy} style={{justifyContent:"center"}}>{loginBusy?"در حال ورود…":"ورود به پنل مدیریت"}</button>
        {loginError&&<p role="alert" style={{color:"#b3523f",fontSize:12}}>{loginError}</p>}
      </form>
      <p style={{marginTop:12,fontSize:11}}><a href="/">بازگشت به وب‌سایت</a></p>
    </section>}
  </main></div></div>;
  return <div className="rinna-admin" dir="rtl">
    <div className="admin-shell">
      <aside className="admin-sidebar">
        <div className="admin-brand"><span className="admin-brand-mark">R</span><div><b>RINNA CONTROL</b><small>مرکز فرماندهی پلتفرم</small></div></div>
        <div className="admin-search"><Search size={15}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="جست‌وجوی قابلیت یا داده..."/></div>
        <nav>{Object.entries(grouped).map(([group,items])=><section key={group}><small className="admin-nav-group">{group}</small>{items.filter(item=>!query||visibleModules.some(v=>v.id===item.id)).map(item=><button key={item.id} className={section===item.id?"active":""} onClick={()=>setSection(item.id)}><item.icon size={16}/><span>{item.label}</span>{item.id==="orders"&&orders.length>0&&<i>{fa(orders.length)}</i>}{item.id==="cafe-requests"&&pendingCafeRequests>0&&<i>{fa(pendingCafeRequests)}</i>}{item.id==="roastery-requests"&&pendingRoasteryRequests>0&&<i>{fa(pendingRoasteryRequests)}</i>}</button>)}</section>)}</nav>
        <div className="admin-sidebar-foot"><span className="admin-live-dot"/> نشست مدیر متصل به سرور</div>
      </aside>
      <main className="admin-main">
        <header className="admin-topbar"><div><small>RINNA / CONTROL CENTER</small><h1>{selected.label}</h1><p>{selected.description}</p></div><div className="admin-top-actions"><span className="admin-status"><span/> نشست مدیر فعال</span><button onClick={()=>exportData("json")}><Download size={15}/> خروجی کامل</button><button onClick={()=>void adminLogout()}><LogOut size={15}/> خروج</button></div></header>
        {section==="overview"?<>
          <div className="admin-welcome"><div><span>CONTROL ROOM / 01</span><h2>همه‌چیز زیر نظر توئه.</h2><p>نمای زنده از کسب‌وکارها، محصولات، سفارش‌ها و پخش‌کننده‌های ثبت‌شده در سرور.</p></div><div className="admin-welcome-art"><Activity size={72}/><b>RINNA</b><small>OPERATIONS CORE</small></div></div>
          <div className="admin-stat-grid">{quickStats.map((s,i)=><article key={s.label}><span className="admin-stat-icon"><s.icon size={18}/></span><small>{s.label}</small><strong>{s.value}</strong><em>{i===4?"جمع سفارش‌های غیرلغوشده":i===6||i===7?"نیازمند بررسی":"خوانده‌شده از سرور"}</em></article>)}</div>
          <div className="admin-overview-grid"><section className="admin-panel admin-wide"><div className="admin-panel-head"><div><h3>دسترسی سریع</h3><p>عملیات پرتکرار مدیریتی</p></div><Zap size={18}/></div><div className="admin-shortcuts">{[["users","مدیریت کاربران"],["business-applications","درخواست‌های ثبت کسب‌وکار"],["orders","بررسی سفارش‌ها"],["sellers","مدیریت فروشندگان"],["products","مدیریت محصولات"],["distributors","شبکه پخش"],["reviews","نظرات کاربران"],["business-onboarding","ثبت کسب‌وکار"],["database","خروجی داده‌ها"],["security","امنیت پلتفرم"]].map(([id,label])=><button key={id} onClick={()=>setSection(id)}><ArrowUpRight size={15}/>{label}<ChevronLeft size={14}/></button>)}</div></section><section className="admin-panel"><div className="admin-panel-head"><div><h3>وضعیت سامانه</h3><p>کنترل‌های محیط فعلی</p></div><Activity size={18}/></div><div className="admin-health-row"><span>داده‌های بازار عمده</span><b className="ok">از سرور</b></div><div className="admin-health-row"><span>اتصال بک‌اند</span><b className="ok">متصل</b></div><div className="admin-health-row"><span>احراز هویت مدیر</span><b className="ok">فعال (JWT)</b></div><div className="admin-health-row"><span>وضعیت دریافت داده</span><b>{dataBusy?"در حال دریافت":"به‌روز"}</b></div></section></div>
          <section className="admin-panel admin-module-directory"><div className="admin-panel-head"><div><h3>کتابخانه قابلیت‌ها</h3><p>{fa(modules.length)} ابزار و بخش مدیریتی در {fa(Object.keys(grouped).length)} گروه</p></div><span className="admin-count-pill">{fa(modules.length)} MODULES</span></div><div className="admin-module-grid">{modules.filter(x=>x.id!=="overview").map(item=><button key={item.id} onClick={()=>setSection(item.id)}><item.icon size={17}/><span>{item.label}</span><ChevronLeft size={14}/></button>)}</div></section>
        </>:<>
          <div className="admin-module-banner"><div className="admin-module-icon"><selected.icon size={24}/></div><div><h2>{selected.label}</h2><p>{selected.description}</p></div><span>{dataBusy?"در حال دریافت داده…":fa(modules.length)+" ابزار فعال در پنل"}</span></div>
          {section==="users"||section==="sessions"?<UsersAdmin/>:section==="business-applications"?<BusinessApplicationsAdmin/>:section==="cafe-requests"?<CafeAdminRequests/>:section==="roastery-requests"?<RoasteryAdminRequests/>:section==="business-onboarding"?<div className="admin-onboarding-layout">
            <section className="admin-panel admin-data-panel">
              <div className="admin-panel-head"><div><h3>کسب‌وکارهای ثبت‌شده</h3><p>{fa(businesses.length)} کسب‌وکار در سامانه</p></div><button className="admin-export-btn" disabled={dataBusy} onClick={()=>setShowBusinessForm(v=>!v)}><Building2 size={14}/>{showBusinessForm?"بستن فرم":"ثبت کسب‌وکار جدید"}</button></div>
              <div className="admin-table-wrap"><table><thead><tr><th>نام کسب‌وکار</th><th>نوع</th><th>شهر</th><th>مدیر</th><th>شماره تماس</th><th>وضعیت</th><th>عملیات</th><th>فضای کاری</th></tr></thead><tbody>{businesses.map(business=><tr key={business.id}>
                <td>{business.name}{business.products_count>0&&<small> · {fa(business.products_count)} محصول فعال</small>}</td>
                <td>{business.type==="corporate"?"کارخانه / شرکتی":"فروشنده محلی"}</td>
                <td>{business.city}</td>
                <td>{business.owner_name||"—"}<small dir="ltr">{business.owner_username}</small></td>
                <td>{business.phone||"—"}</td>
                <td><span className={business.active&&business.status==="approved"?"admin-pill-ok":"admin-pill-muted"}>{businessStatus(business)}</span></td>
                <td style={{display:"flex",gap:6,flexWrap:"wrap"}}>
                  {business.status==="pending"&&<><button className="admin-row-action" disabled={dataBusy} onClick={()=>void approveBusiness(business)}>تأیید</button><button className="admin-row-action danger" disabled={dataBusy} onClick={()=>void rejectBusiness(business)}>رد</button></>}
                  {business.status==="approved"&&<button className="admin-row-action danger" disabled={dataBusy} onClick={()=>void suspendBusiness(business)}>تعلیق</button>}
                  {(business.status==="suspended"||business.status==="rejected")&&<button className="admin-row-action" disabled={dataBusy} onClick={()=>void approveBusiness(business)}>تأیید مجدد</button>}
                  <button className="admin-row-action" disabled={dataBusy} onClick={()=>void toggleSeller(business)}>{business.active?"غیرفعال‌سازی":"فعال‌سازی"}</button>
                </td>
                <td><a className="admin-row-action" href={"/business/"+business.id}>مشاهده پنل</a></td>
              </tr>)}</tbody></table>{!businesses.length&&!dataBusy&&<div className="admin-empty"><Database size={25}/><b>هنوز کسب‌وکاری ثبت نشده است</b><span>با دکمه «ثبت کسب‌وکار جدید» اولین کسب‌وکار را به یک حساب کاربری وصل کن.</span></div>}</div>
            </section>
            {showBusinessForm&&<section className="admin-panel admin-business-form">
              <div className="admin-panel-head"><div><h3>ثبت مشخصات کسب‌وکار</h3><p>اطلاعات پایه و حساب کاربری مدیر کسب‌وکار</p></div></div>
              <div className="admin-business-grid">
                <label>نام کاربری مدیر کسب‌وکار *<input dir="ltr" value={businessDraft.ownerUsername} onChange={e=>setBusinessDraft(v=>({...v,ownerUsername:e.target.value}))} placeholder="username" /></label>
                <label>نام کسب‌وکار *<input value={businessDraft.name} onChange={e=>setBusinessDraft(v=>({...v,name:e.target.value}))} placeholder="مثلاً شرکت پخش یا کارخانه..." /></label>
                <label>نوع کسب‌وکار<select value={businessDraft.type} onChange={e=>setBusinessDraft(v=>({...v,type:e.target.value as "corporate"|"local",deliveryMode:e.target.value==="corporate"?"network":v.deliveryMode}))}><option value="corporate">کارخانه / فروشنده شرکتی</option><option value="local">فروشنده محلی</option></select></label>
                <label>نام صاحب کسب‌وکار / مدیر<input value={businessDraft.ownerName} onChange={e=>setBusinessDraft(v=>({...v,ownerName:e.target.value}))} placeholder="نام و نام خانوادگی" /></label>
                <label>شماره تماس مدیر *<input value={businessDraft.phone} onChange={e=>setBusinessDraft(v=>({...v,phone:e.target.value}))} placeholder="09..." /></label>
                <label>ایمیل<input type="email" value={businessDraft.email} onChange={e=>setBusinessDraft(v=>({...v,email:e.target.value}))} placeholder="name@company.com" /></label>
                <label>شناسه / شماره ثبت شرکت<input value={businessDraft.registrationNumber} onChange={e=>setBusinessDraft(v=>({...v,registrationNumber:e.target.value}))} /></label>
                <label>شناسه ملی<input value={businessDraft.nationalId} onChange={e=>setBusinessDraft(v=>({...v,nationalId:e.target.value}))} /></label>
                <label>شهر اصلی فعالیت<input value={businessDraft.city} onChange={e=>setBusinessDraft(v=>({...v,city:e.target.value}))} /></label>
                <label>شهرهای تحت پوشش<input value={businessDraft.serviceCities} onChange={e=>setBusinessDraft(v=>({...v,serviceCities:e.target.value}))} placeholder="تهران، کرج، قزوین" /></label>
                <label>مناطق تحت پوشش<input value={businessDraft.areas} onChange={e=>setBusinessDraft(v=>({...v,areas:e.target.value}))} placeholder="شمال تهران، مرکز تهران" /></label>
                <label>روش ارسال<select value={businessDraft.deliveryMode} disabled={businessDraft.type==="corporate"} onChange={e=>setBusinessDraft(v=>({...v,deliveryMode:e.target.value as "self"|"courier"|"network"}))}><option value="self">ارسال توسط خود فروشنده</option><option value="courier">پیک / شرکت حمل</option><option value="network">شبکه پخش اختصاصی</option></select></label>
                <label>وب‌سایت<input value={businessDraft.website} onChange={e=>setBusinessDraft(v=>({...v,website:e.target.value}))} placeholder="https://..." /></label>
                <label className="wide">نشانی کامل<input value={businessDraft.address} onChange={e=>setBusinessDraft(v=>({...v,address:e.target.value}))} placeholder="استان، شهر، خیابان..." /></label>
                <label className="wide">توضیحات کسب‌وکار<textarea value={businessDraft.description} onChange={e=>setBusinessDraft(v=>({...v,description:e.target.value}))} rows={3} placeholder="زمینه فعالیت، معرفی و توضیحات..." /></label>
              </div>
              <div className="admin-business-actions"><button className="admin-export-btn" disabled={dataBusy} onClick={()=>void saveBusiness()}>ثبت کسب‌وکار</button><small>نام کاربری مدیر باید قبلاً در سامانه حساب داشته باشد. کسب‌وکار جدید در وضعیت «در انتظار بررسی» ثبت می‌شود.</small></div>
            </section>}
            <section className="admin-panel admin-data-panel"><div className="admin-panel-head"><div><h3>راهنمای اتصال حساب مدیر</h3><p>مدیریت کاربران از بخش «مدیریت کاربران» انجام می‌شود</p></div></div><p style={{fontSize:12,lineHeight:1.9}}>برای اینکه یک کسب‌وکار بتواند وارد پنل خود شود، ابتدا حساب کاربری مدیر آن را ایجاد کن و سپس در فرم «ثبت کسب‌وکار جدید» نام کاربری همان حساب را وارد کن. پس از تأیید کسب‌وکار، مدیر با ورود به همان حساب از نشانی <code dir="ltr">/business/&lt;شناسه&gt;</code> به پنل دسترسی دارد.</p></section>
          </div>:section==="exports"||section==="database"?<div className="admin-onboarding-layout">
            <section className="admin-panel admin-data-panel">
              <div className="admin-panel-head"><div><h3>خروجی داده‌های سرور</h3><p>دریافت فایل خروجی از داده‌های بارگذاری‌شده</p></div><div className="admin-row-actions"><button className="admin-export-btn" onClick={()=>exportData("json")}><Download size={14}/> خروجی کامل JSON</button><button className="admin-row-action" onClick={()=>exportData("csv")}><Download size={14}/> خروجی کامل CSV</button></div></div>
              <div className="admin-export-grid">
                <article><span>کسب‌وکارها</span><b>{fa(businesses.length)}</b><button className="admin-row-action" onClick={()=>exportData("csv","businesses")}>خروجی CSV</button></article>
                <article><span>محصولات</span><b>{fa(products.length)}</b><button className="admin-row-action" onClick={()=>exportData("csv","products")}>خروجی CSV</button></article>
                <article><span>سفارش‌ها</span><b>{fa(orders.length)}</b><button className="admin-row-action" onClick={()=>exportData("csv","orders")}>خروجی CSV</button></article>
                <article><span>نظرات</span><b>{fa(reviews.length)}</b><button className="admin-row-action" onClick={()=>exportData("csv","reviews")}>خروجی CSV</button></article>
                <article><span>پخش‌کننده‌ها</span><b>{fa(distributors.length)}</b><button className="admin-row-action" onClick={()=>exportData("csv","distributors")}>خروجی CSV</button></article>
              </div>
              <p className="admin-section-note">{section==="database"?"خروجی‌ها از داده‌های زنده بازار عمده ساخته می‌شوند؛ سرویس نسخه پشتیبان‌گیری و بازیابی در سرور پیاده‌سازی نشده است و این بخش فقط امکان دریافت فایل خروجی را می‌دهد.":"خروجی CSV شامل همه کسب‌وکارها، محصولات، سفارش‌ها، نظرات و پخش‌کننده‌هاست و خروجی JSON همه فیلدهای همین فهرست‌ها را نگه می‌دارد."}</p>
            </section>
          </div>:sectionView?<section className="admin-panel admin-data-panel">
            <div className="admin-panel-head"><div><h3>{selected.label}</h3><p>{fa(rows.length)} نتیجه از داده‌های سرور</p></div><button className="admin-export-btn" onClick={()=>exportData("csv")}><Download size={14}/> خروجی CSV</button></div>
            {sectionView.note&&<p className="admin-section-note">{sectionView.note}</p>}
            {sectionView.chips&&<div className="admin-filter-chips"><span>{sectionView.chips.label}</span>{sectionView.chips.options.map(option=><button key={option.value} className={sectionView.chips?.active===option.value?"active":""} onClick={()=>sectionView.chips?.onChange(option.value)}>{option.label}</button>)}</div>}
            <div className="admin-table-wrap"><table><thead><tr><th>شناسه</th><th>عنوان</th><th>جزئیات</th><th>شهر / مشخصات</th><th>وضعیت</th><th>مبلغ</th><th>عملیات</th></tr></thead><tbody>{rows.map((row)=><tr key={row.key||String(row.id)}><td>{row.id}</td><td>{row.name}</td><td>{row.type}</td><td>{row.city}</td><td><span className={row.tone==="ok"?"admin-pill-ok":row.tone==="warn"?"admin-pill-warn":row.tone==="danger"?"admin-pill-danger":"admin-pill-muted"}>{row.status}</span></td><td>{row.price||"—"}</td><td><div className="admin-row-actions">{row.detail&&<button className="admin-row-action" disabled={dataBusy} onClick={row.detail}>جزئیات</button>}{row.action&&row.actionLabel&&<button className="admin-row-action" disabled={dataBusy} onClick={row.action}>{row.actionLabel}</button>}{!row.detail&&!row.action&&<span className="admin-muted">—</span>}</div></td></tr>)}</tbody></table>{rows.length===0&&<div className="admin-empty"><Database size={25}/><b>داده‌ای برای نمایش وجود ندارد</b><span>{sectionView.note||"با ثبت اطلاعات در بخش مربوطه، اینجا به‌روزرسانی می‌شود."}</span></div>}</div>
          </section>:<section className="admin-panel admin-placeholder"><div className="admin-placeholder-icon"><selected.icon size={28}/></div><h3>فضای مدیریت {selected.label}</h3><p>{selected.description}</p><div className="admin-placeholder-note"><AlertTriangle size={16}/> این بخش هنوز به سرویس مستقل سرور متصل نیست. تا زمانی که سرویس آن در سرور پیاده‌سازی شود، فقط داده‌های موجود بازار عمده از دکمه زیر قابل دریافت است.</div><button onClick={()=>exportData("json")}><Download size={15}/> دریافت داده‌های موجود</button></section>}
        </>}
        <footer className="admin-footer"><span>RINNA CONTROL CENTER</span><span>نسخه مدیریتی · {fa(modules.length)} قابلیت تعریف‌شده</span></footer>
      </main>
    </div>
    {renderPanel()}
    {notice&&<div className="admin-toast"><CheckCircle2 size={17}/>{notice}<button onClick={()=>setNotice("")}><X size={14}/></button></div>}
  </div>;
}
