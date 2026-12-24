import { useEffect, useState, type FormEvent } from "react";
import { ArrowLeft, LockKeyhole, ShieldCheck } from "lucide-react";
import { backendLogin, backendLogout, cafeApiFetch, clearBackendAuthSession, getBackendAuthSession } from "../services/cafeApiClient";
import "./AdminAuth.css";

export default function AdminAuthPage() {
  const [username,setUsername]=useState("");
  const [password,setPassword]=useState("");
  const [busy,setBusy]=useState(false);
  const [checking,setChecking]=useState(true);
  const [error,setError]=useState("");

  useEffect(()=>{
    let active=true;
    const verifyExistingSession=async()=>{
      if(!getBackendAuthSession()){if(active)setChecking(false);return;}
      try{
        const response=await cafeApiFetch("/admin/cafe-partnership-requests/");
        if(!active)return;
        if(response.ok){window.location.replace("/admin");return;}
        if(response.status===401)clearBackendAuthSession();
        if(response.status===403)setError("این حساب کاربری دسترسی مدیر سامانه را ندارد.");
      }catch{
        if(active)setError("ارتباط با سرور برقرار نشد. اتصال را بررسی و دوباره تلاش کن.");
      }finally{if(active)setChecking(false);}
    };
    void verifyExistingSession();
    return()=>{active=false;};
  },[]);

  const submit=async(event:FormEvent<HTMLFormElement>)=>{
    event.preventDefault();
    if(busy)return;
    if(!username.trim()||!password){setError("نام کاربری و رمز عبور را وارد کن.");return;}
    setBusy(true);setError("");
    try{
      await backendLogin(username.trim(),password);
      const response=await cafeApiFetch("/admin/cafe-partnership-requests/");
      if(!response.ok){
        await backendLogout();
        setError(response.status===403?"ورود انجام شد، اما این حساب مجوز مدیر ندارد.":"اعتبارسنجی دسترسی مدیر از سرور ناموفق بود.");
        return;
      }
      window.location.replace("/admin");
    }catch(failure){
      await backendLogout();
      setError(failure instanceof Error?failure.message:"ورود به پنل مدیریت انجام نشد.");
    }finally{setBusy(false);}
  };

  return <main className="rinna-admin-auth" dir="rtl">
    <div className="admin-auth-orbit admin-auth-orbit-one" aria-hidden="true"/>
    <div className="admin-auth-orbit admin-auth-orbit-two" aria-hidden="true"/>
    <section className="admin-auth-card">
      <a className="admin-auth-brand" href="/" aria-label="بازگشت به صفحه اصلی"><span>R</span><b>RINNA <small>CONTROL CENTER</small></b></a>
      <div className="admin-auth-icon"><ShieldCheck size={25}/></div>
      <span className="admin-auth-eyebrow">SECURE ADMIN ACCESS</span>
      <h1>ورود امن مدیر</h1>
      <p className="admin-auth-intro">برای ورود به مرکز فرماندهی، اطلاعات حساب مدیر را وارد کن. دسترسی فقط پس از تأیید مجوز توسط سرور فعال می‌شود.</p>
      {checking?<div className="admin-auth-checking"><span/> در حال بررسی نشست قبلی…</div>:<form onSubmit={submit} className="admin-auth-form">
        <label>نام کاربری
          <span className="admin-auth-input"><LockKeyhole size={16}/><input dir="ltr" autoComplete="username" value={username} onChange={event=>setUsername(event.target.value)} placeholder="admin username"/></span>
        </label>
        <label>رمز عبور
          <span className="admin-auth-input"><LockKeyhole size={16}/><input dir="ltr" type="password" autoComplete="current-password" value={password} onChange={event=>setPassword(event.target.value)} placeholder="••••••••"/></span>
        </label>
        {error&&<p className="admin-auth-error" role="alert">{error}</p>}
        <button type="submit" disabled={busy}>{busy?"در حال بررسی دسترسی…":"ورود به پنل مدیریت"} <ArrowLeft size={17}/></button>
      </form>}
      <div className="admin-auth-foot"><ShieldCheck size={14}/> احراز مجوز از طریق API بک‌اند RINNA</div>
      <a className="admin-auth-back" href="/">بازگشت به وب‌سایت</a>
    </section>
  </main>;
}
