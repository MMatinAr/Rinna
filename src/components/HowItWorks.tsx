import { Search, ShoppingCart, PackageCheck, MapPin } from "lucide-react";

const steps = [
  { icon: MapPin, n: "۰۱", title: "درخواست همکاری", text: "اطلاعات کافه و راه ارتباطی‌ات را در فرم ثبت کن." },
  { icon: Search, n: "۰۲", title: "بررسی و هماهنگی", text: "تیم RINNA درخواست را بررسی می‌کند و برای ادامه مسیر تماس می‌گیرد." },
  { icon: ShoppingCart, n: "۰۳", title: "دریافت دسترسی", text: "پس از تأیید و تکمیل مراحل هویتی، دسترسی فضای کاری صادر می‌شود." },
  { icon: PackageCheck, n: "۰۴", title: "شروع مدیریت کافه", text: "منو، موجودی، فروش و کارکنان را در پنل اختصاصی مدیریت کن." },
];

export default function HowItWorks() {
  return (
    <section className="section how-section" id="how-it-works">
      <div className="container">
        <div className="section-heading centered">
          <span className="eyebrow">شروع کار با RINNA</span>
          <h2>از درخواست همکاری تا مدیریت کافه.</h2>
          <p>مسیر شروع همکاری و راه‌اندازی فضای کاری کافه ساده و مرحله‌به‌مرحله است.</p>
        </div>
        <div className="steps-grid">
          {steps.map(({ icon: Icon, n, title, text }) => (
            <div className="step" key={n}>
              <div className="step-top"><span className="step-icon"><Icon size={20} /></span><span className="step-number">{n}</span></div>
              <h3>{title}</h3><p>{text}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}