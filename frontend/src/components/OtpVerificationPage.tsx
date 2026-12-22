import { useEffect, useRef, useState, type ChangeEvent, type FormEvent, type KeyboardEvent } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, MessageSquareText, ShieldCheck } from "lucide-react";
import Navbar from "./Navbar";
import Footer from "./Footer";
import { completeAuthVerification, getAuthVerificationChallenge } from "../services/authVerification";
import "./AuthVerification.css";

const DEMO_OTP_CODE = "1111";

const normalizeDigits = (value:string) => value.replace(/[۰-۹]/g,d=>String("۰۱۲۳۴۵۶۷۸۹".indexOf(d))).replace(/[٠-٩]/g,d=>String("٠١٢٣٤٥٦٧٨٩".indexOf(d)));

export default function OtpVerificationPage() {
  const [digits,setDigits]=useState<string[]>(["","","",""]);
  const [flash,setFlash]=useState(-1);
  const [message,setMessage]=useState("");
  const [challenge]=useState(()=>getAuthVerificationChallenge());
  const [completed,setCompleted]=useState(false);
  const [autoFilled,setAutoFilled]=useState(false);
  const cellRefs=useRef<Array<HTMLInputElement|null>>([]);
  const code=digits.join("");

  useEffect(()=>{document.title="تأیید شماره همراه | RINNA";},[]);

  // اتوفیل کد آزمایشی: رقم‌به‌رقم داخل خانه‌ها، با فلش انیمیشنی روی هر خانه
  useEffect(()=>{
    if(!challenge||completed)return;
    const timers:number[]=[];
    DEMO_OTP_CODE.split("").forEach((digit,index)=>{
      timers.push(window.setTimeout(()=>{
        setDigits(previous=>previous.map((cell,i)=>i===index?digit:cell));
        setFlash(index);
      },900+index*360));
    });
    timers.push(window.setTimeout(()=>{setFlash(-1);setAutoFilled(true);},900+DEMO_OTP_CODE.length*360+180));
    return ()=>timers.forEach(window.clearTimeout);
  },[challenge,completed]);

  const focusCell=(index:number)=>{
    const target=Math.max(0,Math.min(3,index));
    const cell=cellRefs.current[target];
    if(cell){cell.focus();cell.select();}
  };

  const onCellChange=(index:number,event:ChangeEvent<HTMLInputElement>)=>{
    const raw=normalizeDigits(event.target.value).replace(/\D/g,"");
    setMessage("");
    if(raw.length>1){ // چسباندن یا تایپ سریع: پخش رقم‌ها در خانه‌های بعدی
      setDigits(previous=>{
        const next=[...previous];
        let cursor=index;
        for(const ch of raw.slice(0,4-index)){next[cursor]=ch;cursor++;}
        return next;
      });
      focusCell(index+raw.length);
      return;
    }
    const digit=raw.slice(-1);
    setDigits(previous=>previous.map((cell,i)=>i===index?digit:cell));
    if(digit)focusCell(index+1);
  };

  const onCellKeyDown=(index:number,event:KeyboardEvent<HTMLInputElement>)=>{
    if(event.key==="Backspace"){
      event.preventDefault();
      setDigits(previous=>previous.map((cell,i)=>i===index||i===index-1?"":cell));
      focusCell(index-1);
    } else if(event.key==="ArrowLeft"){focusCell(index+1);}
    else if(event.key==="ArrowRight"){focusCell(index-1);}
  };

  const submit=(event:FormEvent)=>{event.preventDefault();setMessage("");const result=completeAuthVerification(code);if(!result.success){setMessage(result.reason==="expired"?"مهلت این کد به پایان رسیده است. دوباره از صفحه ورود درخواست کد کن.":result.reason==="missing"?"درخواست ورود فعالی پیدا نشد. دوباره وارد شو.":"کد واردشده صحیح نیست. برای تست فرانت‌اند از کد ۱۱۱۱ استفاده کن.");return;}setCompleted(true);window.setTimeout(()=>window.location.replace(result.returnTo||"/"),550);};

  return <div className="premium-shell"><Navbar/><main className="rinna-otp-page" dir="rtl"><section className="rinna-otp-card">
    <div className="rinna-otp-brand"><span>R</span><b>RINNA</b></div>
    <div className="rinna-otp-icon"><ShieldCheck size={26}/></div>
    {completed
      ? <><span className="rinna-otp-kicker">VERIFIED</span><h1>تأیید با موفقیت انجام شد</h1><p>در حال انتقال به صفحه اصلی RINNA…</p><CheckCircle2 className="rinna-otp-success" size={30}/></>
      : <><span className="rinna-otp-kicker">TWO-STEP VERIFICATION</span><h1>کد تأیید را وارد کن</h1><p>{challenge?"کد چهاررقمی ارسال‌شده به شماره همراهت را در جعبه زیر وارد کن.":"درخواست ورود فعالی پیدا نشد. ابتدا از صفحه ورود اقدام کن."}</p>
        {challenge?<form onSubmit={submit}>
          <div className={"rinna-otp-boxes"+(autoFilled?" is-autofilled":"")}>
            <div className="rinna-otp-boxes-head"><MessageSquareText size={15}/> کد تأیید پیامکی</div>
            <div className="rinna-otp-cells" dir="ltr">
              {digits.map((digit,index)=><input
                key={index}
                ref={el=>{cellRefs.current[index]=el;}}
                className={"rinna-otp-cell"+(digit?" is-filled":"")+(flash===index?" is-flash":"")}
                value={digit}
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={1}
                autoFocus={index===0}
                aria-label={"رقم "+(index+1)+" کد تأیید"}
                onChange={e=>onCellChange(index,e)}
                onKeyDown={e=>onCellKeyDown(index,e)}
              />)}
            </div>
            <div className="rinna-otp-boxes-foot">{autoFilled?"کد آزمایشی به‌صورت خودکار پر شد؛ فقط تأیید را بزن.":"کد آزمایشی به‌زودی به‌صورت خودکار پر می‌شود."}</div>
          </div>
          <button className="rinna-otp-submit" type="submit" disabled={code.length!==4}>تأیید و ورود <ArrowLeft size={17}/></button>
          {message&&<p className="rinna-otp-error" role="alert">{message}</p>}
        </form>
        :<a className="rinna-otp-submit" href="/login">بازگشت به ورود <ArrowLeft size={17}/></a>}
      </>}
    <a className="rinna-otp-back" href={challenge?.destination==="roastery"?"/roastery/login":challenge?.destination==="coffee-market"?"/coffeeMarket/account":"/login"}><ArrowRight size={15}/> بازگشت به صفحه ورود</a>
    <small className="rinna-otp-demo">این مرحله در حال حاضر آزمایشی است؛ کد پیامکی واقعی پس از اتصال سرویس احراز هویت فعال می‌شود.</small>
  </section></main><Footer/></div>;
}
