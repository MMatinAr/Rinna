import { useEffect, useRef, useState, type ChangeEvent, type FormEvent, type KeyboardEvent } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, MessageSquareText, RefreshCw, ShieldCheck } from "lucide-react";
import Navbar from "./Navbar";
import Footer from "./Footer";
import {
  getRegistrationChallenge,
  resendRegistrationCode,
  verifyRegistrationCode,
  type RegistrationVerification
} from "../services/authVerification";
import "./AuthVerification.css";

const normalizeDigits = (value: string) => value
  .replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
  .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));

export default function OtpVerificationPage() {
  const [digits, setDigits] = useState<string[]>(["", "", "", ""]);
  const [message, setMessage] = useState("");
  const [challenge, setChallenge] = useState<RegistrationVerification | null>(() => getRegistrationChallenge());
  const [completed, setCompleted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [resendBusy, setResendBusy] = useState(false);
  const cellRefs = useRef<Array<HTMLInputElement | null>>([]);
  const code = digits.join("");

  useEffect(() => { document.title = "تأیید شماره همراه | RINNA"; }, []);

  const focusCell = (index: number) => {
    const target = Math.max(0, Math.min(3, index));
    const cell = cellRefs.current[target];
    if (cell) { cell.focus(); cell.select(); }
  };

  const onCellChange = (index: number, event: ChangeEvent<HTMLInputElement>) => {
    const raw = normalizeDigits(event.target.value).replace(/\D/g, "");
    setMessage("");
    if (raw.length > 1) {
      setDigits(previous => {
        const next = [...previous];
        let cursor = index;
        for (const ch of raw.slice(0, 4 - index)) { next[cursor] = ch; cursor++; }
        return next;
      });
      focusCell(index + raw.length);
      return;
    }
    const digit = raw.slice(-1);
    setDigits(previous => previous.map((cell, i) => i === index ? digit : cell));
    if (digit) focusCell(index + 1);
  };

  const onCellKeyDown = (index: number, event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Backspace") {
      event.preventDefault();
      setDigits(previous => previous.map((cell, i) => i === index || i === index - 1 ? "" : cell));
      focusCell(index - 1);
    } else if (event.key === "ArrowLeft") { focusCell(index + 1); }
    else if (event.key === "ArrowRight") { focusCell(index - 1); }
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setMessage("");
    if (code.length !== 4 || busy) return;
    setBusy(true);
    try {
      const result = await verifyRegistrationCode(code);
      setCompleted(true);
      window.setTimeout(() => window.location.replace(result.returnTo || "/"), 450);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "تأیید کد ثبت‌نام انجام نشد.");
    } finally {
      setBusy(false);
    }
  };

  const resend = async () => {
    if (resendBusy) return;
    setMessage("");
    setResendBusy(true);
    try {
      const updated = await resendRegistrationCode();
      setChallenge(updated);
      setDigits(["", "", "", ""]);
      setMessage("کد تأیید جدید ارسال شد.");
      focusCell(0);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "ارسال دوباره کد تأیید انجام نشد.");
    } finally {
      setResendBusy(false);
    }
  };

  const minutes = challenge ? Math.max(1, Math.round(challenge.expiresIn / 60)) : 5;

  return <div className="premium-shell"><Navbar /><main className="rinna-otp-page" dir="rtl"><section className="rinna-otp-card">
    <div className="rinna-otp-brand"><span>R</span><b>RINNA</b></div>
    <div className="rinna-otp-icon"><ShieldCheck size={26} /></div>
    {completed
      ? <><span className="rinna-otp-kicker">VERIFIED</span><h1>تأیید با موفقیت انجام شد</h1><p>حساب شما ساخته شد؛ در حال انتقال به صفحه بعدی…</p><CheckCircle2 className="rinna-otp-success" size={30} /></>
      : <><span className="rinna-otp-kicker">PHONE VERIFICATION</span><h1>کد تأیید را وارد کن</h1>
        <p>{challenge
          ? `کد چهاررقمی ارسال‌شده به شماره ${challenge.maskedDestination || challenge.phone} را وارد کن. این کد تا ${minutes} دقیقه معتبر است.`
          : "درخواست ثبت‌نام فعالی پیدا نشد. ابتدا ثبت‌نام را شروع کن."}</p>
        {challenge ? <form onSubmit={submit}>
          <div className="rinna-otp-boxes">
            <div className="rinna-otp-boxes-head"><MessageSquareText size={15} /> کد تأیید پیامکی</div>
            <div className="rinna-otp-cells" dir="ltr">
              {digits.map((digit, index) => <input
                key={index}
                ref={el => { cellRefs.current[index] = el; }}
                className={"rinna-otp-cell" + (digit ? " is-filled" : "")}
                value={digit}
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={1}
                autoFocus={index === 0}
                aria-label={"رقم " + (index + 1) + " کد تأیید"}
                onChange={e => onCellChange(index, e)}
                onKeyDown={e => onCellKeyDown(index, e)}
              />)}
            </div>
            <div className="rinna-otp-boxes-foot">کد را از پیامک دریافتی وارد کن و دکمه تأیید را بزن.</div>
          </div>
          <button className="rinna-otp-submit" type="submit" disabled={code.length !== 4 || busy}>{busy ? "در حال تأیید…" : "تأیید و ساخت حساب"} <ArrowLeft size={17} /></button>
          <button className="rinna-otp-back" type="button" onClick={() => void resend()} disabled={resendBusy}><RefreshCw size={15} /> {resendBusy ? "در حال ارسال…" : "ارسال دوباره کد"}</button>
          {message && <p className="rinna-otp-error" role="alert">{message}</p>}
        </form>
          : <a className="rinna-otp-submit" href="/register">رفتن به ثبت‌نام <ArrowLeft size={17} /></a>}
      </>}
    <a className="rinna-otp-back" href="/register"><ArrowRight size={15} /> بازگشت به ثبت‌نام</a>
  </section></main><Footer /></div>;
}
