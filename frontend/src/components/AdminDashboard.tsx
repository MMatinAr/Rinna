import { useCallback, useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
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
  type ApiBusiness, type ApiBusinessInput, type ApiDistributor, type ApiOrder, type ApiProduct, type ApiReview
} from "../services/wholesaleApi";
import { confirmAction, notifyError, notifyMessage, notifySuccess } from "../utils/alerts";
import CafeAdminRequests from "./CafeAdminRequests";
import RoasteryAdminRequests from "./RoasteryAdminRequests";
import { ONBOARDING_EVENT } from "../data/cafeOnboarding";

type ModuleItem = { id: string; label: string; group: string; icon: typeof LayoutDashboard; description: string };
const modules: ModuleItem[] = [
  {id:"overview",label:"نمای کلی",group:"مرکز فرماندهی",icon:LayoutDashboard,description:"سلامت کلی پلتفرم، شاخص‌ها و اتفاقات مهم"},
  {id:"users",label:"مدیریت کاربران",group:"مدیریت کاربران",icon:Users,description:"مشاهده، جست‌وجو و مدیریت حساب‌های کاربری"},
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
const toman = (n:number) => fa(Math.round(n))+" تومان";
const splitList = (value:string) => value.split(/[،,\n]/).map(v=>v.trim()).filter(Boolean);
const businessStatusLabel:Record<string,string> = { pending:"در انتظار بررسی", approved:"تأییدشده", rejected:"ردشده", suspended:"تعلیق‌شده" };
const distributorStatusLabel:Record<string,string> = { active:"فعال", pending:"در انتظار تأیید", suspended:"تعلیق‌شده", rejected:"ردشده" };
const emptyBusinessDraft = {name:"",type:"corporate" as "corporate"|"local",ownerUsername:"",ownerName:"",phone:"",email:"",registrationNumber:"",nationalId:"",city:"تهران",serviceCities:"تهران",areas:"",address:"",website:"",description:"",deliveryMode:"network" as "network"|"self"|"courier"};

type RowAction = { id:string|number; name:string; type:string; city:string; status:string; price?:string; actionLabel?:string; action?:()=>void };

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
    }catch(error){void notifyError("دریافت اطلاعات مدیریت ناموفق بود",error instanceof Error?error.message:"");}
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
    if(action==="cancel"&&!await confirmAction({title:"لغو سفارش؟",text:"سفارش "+order.order_number+" لغو می‌شود و موجودی کالاها برمی‌گردد.",confirmText:"بله، لغو سفارش",danger:true}))return;
    setDataBusy(true);
    try{await adminOrderAction(order.id,action);await refreshData();announce(action==="cancel"?"سفارش لغو شد.":"سفارش به انتظار تأیید برگشت.");}
    catch(error){void notifyError("تغییر وضعیت سفارش ناموفق بود",error instanceof Error?error.message:"");}
    finally{setDataBusy(false);}
  };
  const exportData=(format:"json"|"csv")=>{
    const payload={exportedAt:new Date().toISOString(),businesses,products,orders,reviews,distributors};
    const csvRow=(cols:(string|number)[])=>cols.map(v=>`"${String(v??"").replace(/"/g,'""')}"`).join(",");
    const body=format==="json"?JSON.stringify(payload,null,2):[
      csvRow(["type","id","name","status","city","extra"]),
      ...businesses.map(b=>csvRow(["business",b.id,b.name,businessStatus(b),b.city,b.owner_username])),
      ...products.map(p=>csvRow(["product",p.id,p.name,p.active?"active":"inactive",p.business_city,p.base_price])),
      ...orders.map(o=>csvRow(["order",o.order_number,o.buyer_name,o.status,o.city,o.total])),
      ...reviews.map(r=>csvRow(["review",r.id,r.business_name||"",r.rating+" از ۵","",r.comment])),
      ...distributors.map(d=>csvRow(["distributor",d.id,d.name,d.status,d.city,d.province]))
    ].join("\n");
    const blob=new Blob([body],{type:format==="json"?"application/json":"text/csv;charset=utf-8"});
    const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="rinna-admin-export."+format;a.click();URL.revokeObjectURL(url);
    announce("خروجی اطلاعات آماده شد.");
  };

  const contentRows:RowAction[] = section==="sellers"||section==="seller-verify"||section==="seller-rating"||section==="seller-report"
    ? businesses.map(x=>({id:x.id,name:x.name,type:x.type==="corporate"?"شرکتی":"محلی",city:x.city,status:businessStatus(x),action:()=>void toggleSeller(x),actionLabel:x.active?"تعلیق":"فعال‌سازی"}))
    : section==="products"||section==="categories"||section==="pricing"||section==="stock"||section==="discounts"
    ? products.map(x=>({id:x.id,name:x.name,type:x.category,city:x.business_name+" · "+x.unit,status:x.active?"فعال":"غیرفعال",price:toman(x.base_price),action:()=>void toggleProduct(x),actionLabel:x.active?"غیرفعال‌سازی":"فعال‌سازی"}))
    : section==="distributors"||section==="coverage"||section==="delivery"
    ? distributors.map(x=>({id:x.id,name:x.name,type:x.province||"—",city:x.city,status:distributorStatusLabel[x.status]||x.status,action:()=>void toggleDistributor(x),actionLabel:x.status==="active"?"غیرفعال‌سازی":"فعال‌سازی"}))
    : section==="orders"||section==="returns"||section==="invoices"||section==="refunds"
    ? orders.map(x=>({id:x.order_number,name:x.buyer_name||"خریدار",type:x.business_name||"—",city:x.city||"—",status:x.status_label||x.status,price:toman(Number(x.total)||0),
        action:x.status==="cancelled"?()=>void updateOrder(x,"restore"):x.status==="delivered"?undefined:()=>void updateOrder(x,"cancel"),
        actionLabel:x.status==="cancelled"?"بازگردانی به انتظار":x.status==="delivered"?"": "لغو سفارش"}))
    : section==="reviews"||section==="reports"
    ? reviews.map(x=>({id:x.id,name:x.business_name||x.buyer_username||"فروشنده",type:x.comment||"بدون متن",city:x.rating+" از ۵",status:"ثبت‌شده",price:"—"}))
    : [];
  const rows=contentRows.filter((x)=>[x.id,x.name,x.type,x.city,x.status].join(" ").toLowerCase().includes(query.toLowerCase()));
  const quickStats=[{label:"فروشندگان فعال",value:activeSellers,icon:Store},{label:"محصولات فعال",value:activeProducts,icon:Package},{label:"پخش‌کننده‌های فعال",value:activeDistributors,icon:Truck},{label:"سفارش‌های ثبت‌شده",value:orders.length,icon:ShoppingCart},{label:"مجموع ارزش سفارش‌ها",value:toman(totalSales),icon:Wallet},{label:"نظرات ثبت‌شده",value:reviews.length,icon:Activity}];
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
          <div className="admin-stat-grid">{quickStats.map((s,i)=><article key={s.label}><span className="admin-stat-icon"><s.icon size={18}/></span><small>{s.label}</small><strong>{s.value}</strong><em>{i===4?"جمع سفارش‌های غیرلغوشده":"خوانده‌شده از سرور"}</em></article>)}</div>
          <div className="admin-overview-grid"><section className="admin-panel admin-wide"><div className="admin-panel-head"><div><h3>دسترسی سریع</h3><p>عملیات پرتکرار مدیریتی</p></div><Zap size={18}/></div><div className="admin-shortcuts">{[["orders","بررسی سفارش‌ها"],["sellers","مدیریت فروشندگان"],["products","مدیریت محصولات"],["distributors","شبکه پخش"],["reviews","نظرات کاربران"],["business-onboarding","ثبت کسب‌وکار"],["database","خروجی داده‌ها"],["security","امنیت پلتفرم"]].map(([id,label])=><button key={id} onClick={()=>setSection(id)}><ArrowUpRight size={15}/>{label}<ChevronLeft size={14}/></button>)}</div></section><section className="admin-panel"><div className="admin-panel-head"><div><h3>وضعیت سامانه</h3><p>کنترل‌های محیط فعلی</p></div><Activity size={18}/></div><div className="admin-health-row"><span>داده‌های بازار عمده</span><b className="ok">از سرور</b></div><div className="admin-health-row"><span>اتصال بک‌اند</span><b className="ok">متصل</b></div><div className="admin-health-row"><span>احراز هویت مدیر</span><b className="ok">فعال (JWT)</b></div><div className="admin-health-row"><span>وضعیت دریافت داده</span><b>{dataBusy?"در حال دریافت":"به‌روز"}</b></div></section></div>
          <section className="admin-panel admin-module-directory"><div className="admin-panel-head"><div><h3>کتابخانه قابلیت‌ها</h3><p>{fa(modules.length)} ابزار و بخش مدیریتی در {fa(Object.keys(grouped).length)} گروه</p></div><span className="admin-count-pill">{fa(modules.length)} MODULES</span></div><div className="admin-module-grid">{modules.filter(x=>x.id!=="overview").map(item=><button key={item.id} onClick={()=>setSection(item.id)}><item.icon size={17}/><span>{item.label}</span><ChevronLeft size={14}/></button>)}</div></section>
        </>:<>
          <div className="admin-module-banner"><div className="admin-module-icon"><selected.icon size={24}/></div><div><h2>{selected.label}</h2><p>{selected.description}</p></div><span>{dataBusy?"در حال دریافت داده…":fa(modules.length)+" ابزار فعال در پنل"}</span></div>
          {section==="cafe-requests"?<CafeAdminRequests/>:section==="roastery-requests"?<RoasteryAdminRequests/>:section==="business-onboarding"?<div className="admin-onboarding-layout">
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
          </div>:contentRows.length>0?<section className="admin-panel admin-data-panel"><div className="admin-panel-head"><div><h3>اطلاعات ثبت‌شده</h3><p>{fa(rows.length)} نتیجه از داده‌های سرور</p></div><button className="admin-export-btn" onClick={()=>exportData("csv")}><Download size={14}/> خروجی CSV</button></div><div className="admin-table-wrap"><table><thead><tr><th>شناسه</th><th>عنوان</th><th>جزئیات</th><th>شهر / مشخصات</th><th>وضعیت</th><th>مبلغ</th><th>عملیات</th></tr></thead><tbody>{rows.map((row)=><tr key={String(row.id)}><td>{row.id}</td><td>{row.name}</td><td>{row.type}</td><td>{row.city}</td><td><span className={row.status==="فعال"||row.status==="ثبت‌شده"||row.status==="تأییدشده"||row.status==="تأیید شده"||row.status==="تحویل شده"?"admin-pill-ok":"admin-pill-muted"}>{row.status}</span></td><td>{row.price||"—"}</td><td>{row.action&&row.actionLabel?<button className="admin-row-action" disabled={dataBusy} onClick={row.action}>{row.actionLabel}</button>:<span className="admin-muted">—</span>}</td></tr>)}</tbody></table>{rows.length===0&&<div className="admin-empty"><Database size={25}/><b>داده‌ای برای نمایش وجود ندارد</b><span>با ثبت اطلاعات در بخش مربوطه، اینجا به‌روزرسانی می‌شود.</span></div>}</div></section>:<section className="admin-panel admin-placeholder"><div className="admin-placeholder-icon"><selected.icon size={28}/></div><h3>فضای مدیریت {selected.label}</h3><p>{selected.description}</p><div className="admin-placeholder-note"><AlertTriangle size={16}/> این ماژول در حال حاضر به داده یا API مستقل متصل نیست. ساختار دسترسی و جایگاه آن آماده است، اما برای عملیات واقعی باید سرویس بک‌اند مربوطه پیاده‌سازی شود.</div><button onClick={()=>exportData("json")}><Download size={15}/> دریافت داده‌های موجود</button></section>}
        </>}
        <footer className="admin-footer"><span>RINNA CONTROL CENTER</span><span>نسخه مدیریتی · {fa(modules.length)} قابلیت تعریف‌شده</span></footer>
      </main>
    </div>
    {notice&&<div className="admin-toast"><CheckCircle2 size={17}/>{notice}<button onClick={()=>setNotice("")}><X size={14}/></button></div>}
  </div>;
}
