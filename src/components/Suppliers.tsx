import { useEffect, useRef } from "react";
import { ArrowLeft, CheckCircle2, Factory, Truck } from "lucide-react";

const benefits = [
  "معرفی محصولات به خریداران تجاری جدید",
  "نمایش شفاف شرایط فروش و اطلاعات کالا",
  "دریافت و پیگیری سفارش‌های ثبت‌شده",
  "اتصال به شبکه توزیع و محدوده‌های پوشش",
];

export default function Suppliers() {
  const sectionRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    const section = sectionRef.current;
    if (!section || window.matchMedia("(prefers-reduced-motion: reduce)").matches || window.matchMedia("(max-width: 760px)").matches) return;

    let frame = 0;
    const updateParallax = () => {
      if (frame) return;
      frame = window.requestAnimationFrame(() => {
        frame = 0;
        const bounds = section.getBoundingClientRect();
        const progress = (window.innerHeight - bounds.top) / (window.innerHeight + bounds.height);
        const offset = (progress - 0.5) * -260;
        section.style.setProperty("--supplier-parallax-y", `${offset.toFixed(1)}px`);
      });
    };

    updateParallax();
    window.addEventListener("scroll", updateParallax, { passive: true });
    window.addEventListener("resize", updateParallax);
    return () => {
      window.removeEventListener("scroll", updateParallax);
      window.removeEventListener("resize", updateParallax);
      if (frame) window.cancelAnimationFrame(frame);
    };
  }, []);

  return (
    <section className="section suppliers supplier-parallax-section" id="suppliers" ref={sectionRef}>
      <div className="supplier-parallax-media" aria-hidden="true">
        <img src="https://images.unsplash.com/photo-1586528116311-ad8dd3c8310d?auto=format&fit=crop&w=2200&q=90" alt="" loading="lazy" />
      </div>
      <div className="supplier-parallax-shade" aria-hidden="true" />
      <div className="container supplier-grid">
        <div className="supplier-copy">
          <span className="eyebrow">شبکه تأمین RINNA</span>
          <h2>یک بازار متصل؛<br /><em>فرصتی برای رشد دوطرفه.</em></h2>
          <p>RINNA فقط ابزار مدیریت کافه نیست. بستری است که خریداران تجاری را به تولیدکنندگان، پخش‌کنندگان و تأمین‌کنندگان محلی وصل می‌کند تا مسیر معرفی محصول، بررسی شرایط و پیگیری سفارش شفاف‌تر شود.</p>
          <ul>{benefits.map(item => <li key={item}><CheckCircle2 size={17} />{item}</li>)}</ul>
          <div className="supplier-types">
            <span><Factory size={16} /> تولیدکنندگان</span>
            <span><Truck size={16} /> پخش‌کنندگان و تأمین‌کنندگان</span>
          </div>
          <a href="/about" className="btn btn-outline">آشنایی با شبکه تأمین <ArrowLeft size={16} /></a>
        </div>
        <div className="supplier-side-note" aria-label="شبکه یکپارچه RINNA">
          <span className="supplier-side-kicker">RINNA NETWORK</span>
          <strong>از تولیدکننده<br />تا کسب‌وکار خریدار</strong>
          <span className="supplier-side-line" />
          <small>کشف محصول · ارتباط · سفارش · مدیریت</small>
        </div>
      </div>
    </section>
  );
}
