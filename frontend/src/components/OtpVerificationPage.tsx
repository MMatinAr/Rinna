import { useEffect, useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, KeyRound, ShieldCheck } from "lucide-react";
import Navbar from "./Navbar";
import Footer from "./Footer";
import { completeAuthVerification, getAuthVerificationChallenge } from "../services/authVerification";
import "./AuthVerification.css";

const normalizeDigits = (value:string) => value.replace(/[۰-۹]/g,d=>String("۰۱۲۳۴۵۶۷۸۹".indexOf(d))).replace(/[٠-٩]/g,d=>String("٠١٢٣٤٥٦٧٨٩".indexOf(d)));

export default function OtpVerificationPage() {
  const [code,setCode]=useState("");
  const [message,setMessage]=useState("");
  const [challenge]=useState(()=>getAuthVerificationChallenge());
  const [completed,setCompleted]=useState(false);
  useEffect(()=>{document.title="تأیید شماره همراه | RINNA";},[]);
  const submit=(event:FormEvent)=>{event.preventDefault();setMessage("");const result=completeAuthVerification(code);if(!result.success){setMessage(result.reason==="expired"?"مهلت این کد به پایان رسیده است. دوباره از صفحه ورود درخواست کد کن.":result.reason==="missing"?"درخواست ورود فعالی پیدا نشد. دوباره وارد شو.":"کد واردشده صحیح نیست. برای تست فرانت‌اند از کد ۱۱۱۱ استفاده کن.");return;}setCompleted(true);window.setTimeout(()=>window.location.replace(result.returnTo||"/"),350);};
  return <><Navbar/><main className="rinna-otp-page" dir="rtl"><section className="rinna-otp-card"><div className="rinna-otp-brand"><span>R</span><b>RINNA</b></div><div className="rinna-otp-icon"><ShieldCheck size={26}/></div>{completed?<><span className="rinna-otp-kicker">VERIFIED</span><h1>تأیید با موفقیت انجام شد</h1><p>در حال انتقال به فضای کاری شما…</p><CheckCircle2 className="rinna-otp-success" size={30}/></>:<><span className="rinna-otp-kicker">TWO-STEP VERIFICATION</span><h1>کد تأیید را وارد کن</h1><p>{challenge?"برای تکمیل ورود، کد چهاررقمی آزمایشی را وارد کن.":"درخواست ورود فعالی پیدا نشد. ابتدا از صفحه ورود اقدام کن."}</p>{challenge?<form onSubmit={submit}><label htmlFor="rinna-otp-code">کد ۴ رقمی</label><input id="rinna-otp-code" className="rinna-otp-input" dir="ltr" inputMode="numeric" autoComplete="one-time-code" maxLength={4} autoFocus value={code} onChange={e=>setCode(normalizeDigits(e.target.value).replace(/\D/g,"").slice(0,4))} placeholder="••••"/><small className="rinna-otp-hint"><KeyRound size={14}/> کد تست: ۱۱۱۱</small><button className="rinna-otp-submit" type="submit" disabled={code.length!==4}>تأیید و ورود <ArrowLeft size={17}/></button>{message&&<p className="rinna-otp-error" role="alert">{message}</p>}</form>:<a className="rinna-otp-submit" href="/login">بازگشت به ورود <ArrowLeft size={17}/></a>}</>}<a className="rinna-otp-back" href={challenge?.destination==="roastery"?"/roastery/login":challenge?.destination==="coffee-market"?"/coffeeMarket/account":"/login"}><ArrowRight size={15}/> بازگشت به صفحه ورود</a><small className="rinna-otp-demo">این مرحله در حال حاضر آزمایشی است؛ کد پیامکی واقعی پس از اتصال سرویس احراز هویت فعال می‌شود.</small></section></main><Footer/></>;
}
