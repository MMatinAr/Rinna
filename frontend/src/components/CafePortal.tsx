import { useEffect, useState, type CSSProperties } from "react";
import CafeWorkspace from "./CafeWorkspace";
import { ArrowRight, Check, CheckCircle2, ChefHat, ChevronDown, Eye, EyeOff, KeyRound, LogOut, Plus, RefreshCw, ShieldCheck, Store, UserRound, Users } from "lucide-react";
import { readCafeAccounts, saveCafeAccounts, type CafeAccount, type CafeStaffAccount } from "../data/cafeOnboarding";
import { clearCoffeeAuthSession, getCoffeeAuthSession } from "../services/coffeeMarketIdentity";
import { cafeApiUrl, clearBackendAuthSession, type BackendAuthSession } from "../services/cafeApiClient";
import { beginAuthVerification, clearCafePortalAccess, hasCafePortalAccess } from "../services/authVerification";
import "./CafeOnboarding.css";

const makePassword = () => { const chars="ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@#$%"; const bytes=new Uint32Array(16); if(globalThis.crypto?.getRandomValues)globalThis.crypto.getRandomValues(bytes);else for(let i=0;i<16;i++)bytes[i]=Math.floor(Math.random()*0xffffffff);return Array.from(bytes,n=>chars[n%chars.length]).join(""); };
const clean = (v:string) => v.trim().toLowerCase().replace(/[^a-z0-9\u0600-\u06FF]+/g,"-").replace(/^-|-$/g,"");

type CoSelectOption = { label: string; value: string };
function CoSelect({ value, onChange, options }: { value: string; onChange: (value: string) => void; options: CoSelectOption[] }) {
  const [open, setOpen] = useState(false);
  const selected = options.find(option => option.value === value) || options[0];
  return <div className={`co-select${open ? " is-open" : ""}`}>
    <button type="button" className="co-select-trigger" aria-haspopup="listbox" aria-expanded={open} onClick={() => setOpen(current => !current)}>
      <span>{selected?.label || "انتخاب کنید"}</span><ChevronDown size={16}/>
    </button>
    {open && <>
      <button type="button" className="co-select-backdrop" aria-label="بستن فهرست انتخاب" onClick={() => setOpen(false)}/>
      <div className="co-select-menu" role="listbox" aria-label="انتخاب نقش">
        {options.map(option => <button type="button" role="option" aria-selected={value === option.value} className={`co-select-option${value === option.value ? " selected" : ""}`} key={option.value} onClick={() => { onChange(option.value); setOpen(false); }}>
          <span>{option.label}</span>{value === option.value && <Check size={15}/>}
        </button>)}
      </div>
    </>}
  </div>;
}

export default function CafePortal() {
  const parts=window.location.pathname.split("/").filter(Boolean);
  const slug=decodeURIComponent(parts[0]||"");
  const routeUsername=decodeURIComponent(parts[1]||"");
  const [accounts,setAccounts]=useState<CafeAccount[]>(()=>readCafeAccounts());
  const portalDark=localStorage.getItem(`rinna-cafe:${slug}:rinna-cafe-theme`)==="dark";
  const portalBrand=localStorage.getItem(`rinna-cafe:${slug}:rinna-cafe-brand`)||"#416b55";
  const portalStyle={"--co-accent":portalBrand} as CSSProperties;
  useEffect(()=>{const sync=()=>setAccounts(readCafeAccounts());window.addEventListener("storage",sync);window.addEventListener("rinna-cafe-onboarding-updated",sync);return()=>{window.removeEventListener("storage",sync);window.removeEventListener("rinna-cafe-onboarding-updated",sync);};},[]);
  const account=accounts.find(x=>x.slug===slug);
  const staff=account?.staff?.find(x=>x.username===routeUsername);
  const ownerRoute=account?.username===routeUsername;
  const [username,setUsername]=useState(routeUsername);
  const [password,setPassword]=useState("");
  const [loggedIn,setLoggedIn]=useState(()=>{const session=getCoffeeAuthSession();return Boolean((session?.role==="cafe-owner"&&session.cafeSlug===slug&&session.username===routeUsername)||hasCafePortalAccess(slug,routeUsername));});
  const [showPassword,setShowPassword]=useState(false);
  const [identity,setIdentity]=useState({fullName:account?.ownerName||"",phone:account?.phone||"",nationalId:""});
  const [identityDone,setIdentityDone]=useState(false);
  const [tab,setTab]=useState<"home"|"settings"|"staff">("home");
  const [newStaff,setNewStaff]=useState({name:"",username:"",role:"cashier" as "cashier"|"accountant",password:""});
  const [newCredentials,setNewCredentials]=useState<CafeStaffAccount|null>(null);
  const [editingStaff,setEditingStaff]=useState<CafeStaffAccount|null>(null);
  const [editUsername,setEditUsername]=useState("");
  const [editPassword,setEditPassword]=useState("");
  const [message,setMessage]=useState("");
  const save=(next:CafeAccount[])=>{saveCafeAccounts(next);setAccounts(next);};
  const currentAccount=accounts.find(x=>x.id===account?.id);
  const currentStaff=currentAccount?.staff?.find(x=>x.username===routeUsername);
  const role=currentStaff?.role || "owner";
  const login=async()=>{
    const current=accounts.find(x=>x.slug===slug);
    if(username!==routeUsername){setMessage("نام کاربری باید با لینک اختصاصی شما مطابقت داشته باشد.");return;}
    if(!current||!current.active){setMessage("این حساب پیدا نشد یا غیرفعال است.");return;}
    const ownerMatch=current.username===username&&current.password===password;
    const member=current.staff.find(x=>x.username===username&&x.password===password&&x.active);
    if(!ownerMatch&&(!member||member.username!==routeUsername)){setMessage("نام کاربری یا رمز عبور اشتباه است.");return;}
    let backendAuth:BackendAuthSession|undefined;
    try{
      const response=await fetch(cafeApiUrl("/auth/login/"),{method:"POST",credentials:"include",headers:{"Content-Type":"application/json","Accept":"application/json"},body:JSON.stringify({username,password})});
      if(response.ok){const data=await response.json();if(data.access&&data.refresh)backendAuth={access:data.access,refresh:data.refresh};}
    }catch{/* Local preview login remains available if the backend is offline. */}
    if(ownerMatch){
      const coffeeSession=current.verified?{role:"cafe-owner" as const,accountId:current.id,username:current.username,fullName:current.ownerName,phone:current.phone,cafeSlug:current.slug,cafeName:current.cafeName,signedInAt:new Date().toISOString()}:undefined;
      beginAuthVerification({destination:"cafe-portal",coffeeSession,backendAuth,cafePortal:{slug,username,role:"owner"},returnTo:window.location.pathname});
    }else{
      beginAuthVerification({destination:"cafe-portal",backendAuth,cafePortal:{slug,username,role:"staff"},returnTo:window.location.pathname});
    }
    window.location.href="/verify-otp";
  };
  const verify=()=>{if(identity.fullName.trim().length<3||identity.phone.replace(/\D/g,"").length<10||!/^\d{10}$/.test(identity.nationalId)){setMessage("نام، شماره تماس و کد ملی معتبر را وارد کن.");return;}const next=accounts.map(x=>x.id===account?.id?{...x,verified:false,verificationStatus:"pending" as const,identitySubmission:{fullName:identity.fullName.trim(),phone:identity.phone.trim(),nationalIdLast4:identity.nationalId.slice(-4),submittedAt:new Date().toISOString()}}:x);save(next);setIdentityDone(true);setMessage("اطلاعات هویتی برای بررسی ثبت شد. پس از تأیید مدیر، دسترسی فعال می‌شود.");};
  const changeCredentials=()=>{if(editUsername.trim().length<3||editPassword.length<10){setMessage("نام کاربری حداقل ۳ و رمز عبور حداقل ۱۰ کاراکتر باشد.");return;}if(accounts.some(a=>(a.id!==account?.id&&a.username===clean(editUsername))||(a.staff || []).some(s=>s.username===clean(editUsername)))){setMessage("این نام کاربری قبلاً استفاده شده است.");return;}const normalizedUsername=clean(editUsername);if((currentAccount?.staff || []).some(s=>s.username===normalizedUsername)){setMessage("این نام کاربری قبلاً برای یکی از کارکنان همین کافه ثبت شده است.");return;}const next=accounts.map(a=>a.id===account?.id?{...a,username:normalizedUsername,password:editPassword}:a);save(next);window.history.replaceState({},"","/"+slug+"/"+normalizedUsername);setUsername(normalizedUsername);setMessage("اطلاعات ورود در پیش‌نمایش تغییر کرد.");};
  const addStaff=()=>{if(!newStaff.name.trim()||clean(newStaff.username).length<3||newStaff.password.length<10){setMessage("نام، نام کاربری و رمز حداقل ۱۰ کاراکتری را کامل کن.");return;}if(currentAccount?.username===clean(newStaff.username)||(currentAccount?.staff || []).some(s=>s.username===clean(newStaff.username))){setMessage("این نام کاربری قبلاً استفاده شده است.");return;}const member:CafeStaffAccount={id:"ST-"+Date.now().toString(36),name:newStaff.name.trim(),role:newStaff.role,username:clean(newStaff.username),password:newStaff.password,active:true,createdAt:new Date().toISOString()};const next=accounts.map(a=>a.id===account?.id?{...a,staff:[member,...a.staff]}:a);save(next);setNewCredentials(member);setNewStaff({name:"",username:"",role:"cashier",password:""});setMessage("حساب کارمند ساخته شد.");};
  const toggleStaff=(id:string)=>save(accounts.map(a=>a.id===account?.id?{...a,staff:(a.staff || []).map(s=>s.id===id?{...s,active:!s.active}:s)}:a));
  const saveStaffEdit=()=>{if(!editingStaff||editingStaff.name.trim().length<2||clean(editingStaff.username).length<3){setMessage("نام و نام کاربری معتبر وارد کنید.");return;}const normalized=clean(editingStaff.username);if((currentAccount?.staff||[]).some(s=>s.id!==editingStaff.id&&s.username===normalized)||currentAccount?.username===normalized){setMessage("این نام کاربری قبلاً استفاده شده است.");return;}const next=accounts.map(a=>a.id===account?.id?{...a,staff:(a.staff||[]).map(s=>s.id===editingStaff.id?{...editingStaff,username:normalized,name:editingStaff.name.trim()}:s)}:a);save(next);setEditingStaff(null);setMessage("اطلاعات کارمند ویرایش شد.");};
  const copy=async(v:string)=>{try{await navigator.clipboard.writeText(v);setMessage("کپی شد.");}catch{setMessage("متن را دستی انتخاب و کپی کن.");}};
  if(!account||!ownerRoute&&!staff)return <main className="co-portal co-not-found" dir="rtl"><Store size={34}/><h1>این مسیر اختصاصی معتبر نیست</h1><p>آدرس یا حساب کاربری پیدا نشد. برای دریافت لینک درست با پشتیبانی RINNA تماس بگیر.</p><a href="/">بازگشت به سایت</a></main>;
  if(!loggedIn)return <main className="co-portal" dir="rtl" style={portalStyle}><div className="co-login-card"><div className="co-login-brand"><span>R</span><div><b>RINNA</b><small>پنل اختصاصی {account.cafeName}</small></div></div><div className="co-login-icon"><KeyRound size={25}/></div><h1>ورود به پنل کافه</h1><p>برای ادامه، نام کاربری و رمز عبور اختصاصی خود را وارد کن.</p><form onSubmit={event=>{event.preventDefault();login();}}><label>نام کاربری<input dir="ltr" value={username} onChange={e=>setUsername(e.target.value)} autoComplete="username"/></label><label>رمز عبور<div className="co-password-row"><input dir="ltr" type={showPassword?"text":"password"} value={password} onChange={e=>setPassword(e.target.value)} autoComplete="current-password"/><button type="button" className="co-icon" onClick={()=>setShowPassword(v=>!v)} aria-label="نمایش رمز">{showPassword?<EyeOff size={17}/>:<Eye size={17}/>}</button></div></label><button type="submit" className="co-button co-primary co-full">ورود به پنل <ArrowRight size={16}/></button></form>{message&&<p className="co-message">{message}</p>}<small className="co-login-foot">اگر حساب کاربری در بک‌اند ساخته نشده باشد، ورود محلی فقط برای پیش‌نمایش است و همگام‌سازی سرور فعال نخواهد شد.</small></div></main>;
  if(ownerRoute&&currentAccount?.verificationStatus==="pending")return <main className="co-portal" dir="rtl"><div className="co-login-card"><div className="co-login-icon"><ShieldCheck size={25}/></div><h1>در انتظار تأیید هویت</h1><p>اطلاعات شما ثبت شده است. پس از بررسی و تأیید مدیر RINNA، امکان ورود به فضای کاری فعال می‌شود.</p><small className="co-login-foot">وضعیت درخواست از همین صفحه پس از به‌روزرسانی قابل مشاهده خواهد بود.</small></div></main>;
  if(ownerRoute&&!currentAccount?.verified&&!identityDone)return <main className="co-portal" dir="rtl"><div className="co-login-card co-identity-card"><div className="co-login-icon"><ShieldCheck size={25}/></div><h1>تکمیل اطلاعات هویتی</h1><p>پیش از فعال شدن فضای کاری، اطلاعات هویتی صاحب کافه ثبت می‌شود.</p><label>نام و نام خانوادگی<input value={identity.fullName} onChange={e=>setIdentity(v=>({...v,fullName:e.target.value}))}/></label><label>شماره تماس<input dir="ltr" value={identity.phone} onChange={e=>setIdentity(v=>({...v,phone:e.target.value}))}/></label><label>کد ملی<input dir="ltr" inputMode="numeric" maxLength={10} value={identity.nationalId} onChange={e=>setIdentity(v=>({...v,nationalId:e.target.value.replace(/\D/g,"")}))}/></label><button className="co-button co-primary co-full" onClick={verify}>ثبت اطلاعات برای احراز هویت</button><p className="co-security-note"><ShieldCheck size={15}/> این فرم صرفاً نمایشی است؛ بررسی مدارک و تطبیق هویت باید توسط بک‌اند و سرویس معتبر انجام شود.</p>{message&&<p className="co-message">{message}</p>}</div></main>;
  if(ownerRoute&&currentAccount?.verified===false&&!identityDone)return <main className="co-portal" dir="rtl"><div className="co-login-card"><h1>در انتظار بررسی هویت</h1><p>اطلاعات هویتی ثبت شده و پس از تأیید سرویس احراز هویت، دسترسی فعال می‌شود.</p></div></main>;
  if(loggedIn) return <>
    <CafeWorkspace cafeAccount={currentAccount || account} staffMember={currentStaff} onLogout={()=>{clearCoffeeAuthSession();clearBackendAuthSession();clearCafePortalAccess(slug,routeUsername);setLoggedIn(false);setPassword("");setTab("home");}} onManageStaff={()=>{setMessage("");setTab("staff");}} onManageCredentials={()=>{setMessage("");setTab("settings");}}/>
    {tab==="staff"&&role==="owner"&&<div className={`co-modal-backdrop co-integrated-modal-backdrop${portalDark?" co-dark":""}`} style={portalStyle} onMouseDown={()=>setTab("home")}><div className="co-modal co-staff-integrated-modal" onMouseDown={event=>event.stopPropagation()}>
      <div className="co-modal-head"><div><span className="co-eyebrow">CAFE TEAM</span><h2>مدیریت کارکنان</h2><p>حسابدار و صندوق‌دار را در همین فضای کاری مدیریت کن.</p></div><button className="co-icon" onClick={()=>setTab("home")} aria-label="بستن">×</button></div>
      <div className="co-integrated-staff-create"><h3>افزودن کارمند</h3><div className="co-form-grid"><label>نام و نام خانوادگی<input value={newStaff.name} onChange={e=>setNewStaff(v=>({...v,name:e.target.value}))}/></label><label>نام کاربری<input dir="ltr" value={newStaff.username} onChange={e=>setNewStaff(v=>({...v,username:e.target.value}))}/></label><label>نقش<CoSelect value={newStaff.role} onChange={value=>setNewStaff(v=>({...v,role:value as "cashier"|"accountant"}))} options={[{label:"صندوق‌دار",value:"cashier"},{label:"حسابدار",value:"accountant"}]}/></label><label>رمز عبور<input dir="ltr" type="text" value={newStaff.password} onChange={e=>setNewStaff(v=>({...v,password:e.target.value}))} placeholder="حداقل ۱۰ کاراکتر"/></label></div><div className="co-actions"><button className="co-button co-light" onClick={()=>setNewStaff(v=>({...v,password:makePassword()}))}><RefreshCw size={15}/> ساخت رمز امن</button><button className="co-button co-primary" onClick={addStaff}><Plus size={16}/> ایجاد حساب کارمند</button></div></div>
      <div className="co-integrated-staff-list"><div className="co-integrated-section-head"><h3>کاربران این کافه</h3><span>{currentAccount?.staff.length||0} حساب</span></div>{currentAccount?.staff.map(member=><div className="co-account-row" key={member.id}><div><b>{member.name}</b><small>{member.role==="cashier"?"صندوق‌دار":"حسابدار"} · {member.username} · {member.active?"فعال":"غیرفعال"}</small></div><code dir="ltr">{window.location.origin}/{slug}/{member.username}</code><button className="co-button co-light" onClick={()=>void copy(window.location.origin+"/"+slug+"/"+member.username)}>کپی لینک</button><button className="co-button co-light" onClick={()=>toggleStaff(member.id)}>{member.active?"غیرفعال‌کردن":"فعال‌سازی"}</button><button className="co-button co-light" onClick={()=>setEditingStaff({...member})}>ویرایش</button></div>)}{!currentAccount?.staff.length&&<p className="co-empty-inline">هنوز حساب کارمندی ساخته نشده است.</p>}</div>
      {editingStaff&&<div className="co-integrated-edit"><div className="co-integrated-section-head"><h3>ویرایش {editingStaff.name}</h3><button className="co-icon" onClick={()=>setEditingStaff(null)}>×</button></div><div className="co-form-grid"><label>نام<input value={editingStaff.name} onChange={e=>setEditingStaff(v=>v?{...v,name:e.target.value}:v)}/></label><label>نام کاربری<input dir="ltr" value={editingStaff.username} onChange={e=>setEditingStaff(v=>v?{...v,username:e.target.value}:v)}/></label><label>نقش<CoSelect value={editingStaff.role} onChange={v=>setEditingStaff(x=>x?{...x,role:v as "cashier"|"accountant"}:x)} options={[{label:"صندوق‌دار",value:"cashier"},{label:"حسابدار",value:"accountant"}]}/></label><label>رمز جدید (اختیاری)<input dir="ltr" type="password" value={editingStaff.password} onChange={e=>setEditingStaff(v=>v?{...v,password:e.target.value}:v)}/></label></div><label className="co-integrated-active"><input type="checkbox" checked={editingStaff.active} onChange={e=>setEditingStaff(v=>v?{...v,active:e.target.checked}:v)}/> حساب فعال باشد</label><div className="co-actions"><button className="co-button co-light" onClick={()=>setEditingStaff(null)}>انصراف</button><button className="co-button co-primary" onClick={saveStaffEdit}>ذخیره تغییرات</button></div></div>}
      {newCredentials&&<div className="co-created"><b>حساب کارمند ساخته شد</b><p>لینک: {window.location.origin}/{slug}/{newCredentials.username}</p><p>نام کاربری: {newCredentials.username} · رمز: {newCredentials.password}</p><button className="co-button co-light" onClick={()=>setNewCredentials(null)}>بستن</button></div>}
      {message&&<p className="co-message">{message}</p>}
    </div></div>}
    {tab==="settings"&&role==="owner"&&<div className={`co-modal-backdrop co-integrated-modal-backdrop${portalDark?" co-dark":""}`} style={portalStyle} onMouseDown={()=>setTab("home")}><div className="co-modal co-credentials-integrated-modal" onMouseDown={event=>event.stopPropagation()}>
      <div className="co-modal-head"><div><span className="co-eyebrow">ACCOUNT SECURITY</span><h2>اطلاعات ورود</h2><p>نام کاربری و رمز عبور حساب صاحب کافه را تغییر بده.</p></div><button className="co-icon" onClick={()=>setTab("home")} aria-label="بستن">×</button></div>
      <label>نام کاربری جدید<input dir="ltr" value={editUsername} onChange={e=>setEditUsername(e.target.value)}/></label><label>رمز عبور جدید<input dir="ltr" type="password" value={editPassword} onChange={e=>setEditPassword(e.target.value)} placeholder="حداقل ۱۰ کاراکتر"/></label><button className="co-button co-primary co-full" onClick={changeCredentials}>ذخیره اطلاعات ورود</button>{message&&<p className="co-message">{message}</p>}
    </div></div>}
  </>;
}
