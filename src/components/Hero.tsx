import { ArrowLeft, CheckCircle2, Store, Truck } from "lucide-react";

export default function Hero() {
  return (
    <section className="hero">
      <div className="container hero-grid">
        <div className="hero-copy">
          <span className="eyebrow"><span className="eyebrow-dot" /> زیرساخت هوشمند خرید و مدیریت کافه‌ها</span>
          <h1>کافه‌ات را<br /><em>هوشمندتر اداره کن.</em></h1>
          <p>از پیدا کردن مواد اولیه و مقایسه تأمین‌کننده‌ها تا مدیریت محصولات، موجودی، فروش و هزینه‌ها؛ همه‌چیز در یک مسیر منظم برای اداره بهتر کافه.</p>
          <div className="hero-actions">
            <a href="#marketplace" className="btn">مشاهده ویترین تأمین <ArrowLeft size={17} /></a>
            <a href="#contact" className="btn btn-outline">همکاری با RINNA</a>
          </div>
          <div className="hero-audience">
            <span><Store size={15} /> برای مدیران کافه</span>
            <span><Truck size={15} /> برای شبکه تأمین</span>
          </div>
          <div className="hero-proof"><CheckCircle2 size={16} /> تأمین، فروش و مدیریت؛ متصل در یک تجربه واحد</div>
        </div>
        <div className="hero-visual">
          <img src="https://images.unsplash.com/photo-1556761175-b413da4baf72?auto=format&fit=crop&w=1400&q=90" alt="صاحبان یک کسب‌وکار در حال برنامه‌ریزی و بررسی عملیات" />
          <div className="hero-overlay" />
          <div className="floating-panel panel-top">
            <span className="mini-icon"><Store size={17} /></span>
            <div><b>بازار یکپارچه تأمین</b><small>محصولات و شرایط خرید در یک نگاه</small></div>
          </div>
          <div className="floating-panel panel-bottom">
            <span className="status-dot" />
            <div><b>از سفارش تا تحویل</b><small>خریدار · تأمین‌کننده · شبکه پخش</small></div>
          </div>
        </div>
      </div>
    </section>
  );
}