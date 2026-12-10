import { ArrowLeft, Coffee, Flame, Leaf, Store } from "lucide-react";

export default function Marketplace() {
  return (
    <section className="section market-intro" id="marketplace" dir="rtl">
      <div className="container market-intro-inner">
        <div className="market-intro-copy">
          <span className="eyebrow">RINNA COFFEE MARKET</span>
          <h2>قهوه خوب، از رُستری درست شروع می‌شود.</h2>
          <p>بازار تخصصی قهوه RINNA؛ جایی برای کشف دانه‌های تازه‌برشت، شناخت رُستری‌ها و انتخاب ترکیب دقیق متناسب با سلیقه و کسب‌وکارت.</p>
          <a className="market-intro-cta" href="/coffeeMarket">ورود به بازار قهوه <ArrowLeft size={18}/></a>
          <span className="market-intro-footnote">فعلاً فقط قهوه و فقط رُستری‌های تخصصی؛ دسته‌های تازه در آینده اضافه می‌شوند.</span>
        </div>
        <div className="market-intro-visual" aria-hidden="true">
          <div className="market-intro-orbit orbit-one"></div>
          <div className="market-intro-orbit orbit-two"></div>
          <div className="market-intro-bean"><Coffee size={62}/></div>
          <span className="market-intro-chip chip-one"><Flame size={15}/> رُست تازه</span>
          <span className="market-intro-chip chip-two"><Leaf size={15}/> خاستگاه شفاف</span>
          <span className="market-intro-chip chip-three"><Store size={15}/> رُستری‌های منتخب</span>
        </div>
      </div>
    </section>
  );
}
