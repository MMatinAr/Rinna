import { ArrowLeft, ArrowUpLeft, CheckCircle2, Store, Truck } from "lucide-react";

export default function Hero() {
  return (
    <section className="hero hero-flow" aria-labelledby="home-hero-title">
      <div className="hero-flow-grid" aria-hidden="true" />
      <div className="hero-flow-glow hero-flow-glow-a" aria-hidden="true" />
      <div className="hero-flow-glow hero-flow-glow-b" aria-hidden="true" />
      <svg className="hero-flow-art" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
        <defs>
          <linearGradient id="rinna-flow-gradient" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#d7a477" stopOpacity="0" />
            <stop offset="48%" stopColor="#e9bd91" stopOpacity=".95" />
            <stop offset="100%" stopColor="#a8c9a9" stopOpacity=".12" />
          </linearGradient>
          <linearGradient id="rinna-r-gradient" x1="0%" y1="100%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#d6a174" stopOpacity=".12" />
            <stop offset="55%" stopColor="#e6b98b" stopOpacity=".92" />
            <stop offset="100%" stopColor="#d6a174" stopOpacity=".12" />
          </linearGradient>
          <filter id="rinna-flow-blur" x="-80%" y="-80%" width="260%" height="260%">
            <feGaussianBlur stdDeviation="7" />
          </filter>
        </defs>

        <g className="hero-orbit-lines" fill="none" stroke="#d8e4d7" strokeWidth="1">
          <path d="M-120 690 C210 510 290 810 590 620 S980 260 1250 420 S1510 610 1740 350" />
          <path d="M-100 760 C200 580 330 850 630 670 S1000 330 1270 490 S1510 670 1730 430" />
          <path d="M-80 610 C190 430 330 730 610 540 S980 180 1280 340 S1510 530 1730 270" />
          <path d="M-80 300 C190 470 350 160 640 330 S1020 690 1280 520 S1530 320 1720 570" />
        </g>

        <g className="hero-flow-traces" fill="none" stroke="url(#rinna-flow-gradient)" strokeWidth="2.2" strokeLinecap="round">
          <path d="M-120 690 C210 510 290 810 590 620 S980 260 1250 420 S1510 610 1740 350" />
          <path d="M-100 300 C190 470 350 160 640 330 S1020 690 1280 520 S1530 320 1720 570" />
          <path d="M-100 760 C200 580 330 850 630 670 S1000 330 1270 490 S1510 670 1730 430" />
        </g>

        <g className="hero-r-mark">
          <text x="800" y="650" textAnchor="middle" fill="none" stroke="url(#rinna-r-gradient)" strokeWidth="2.2" fontSize="650" fontWeight="800" fontFamily="Arial, sans-serif">R</text>
          <text x="800" y="650" textAnchor="middle" fill="none" stroke="#e9bd91" strokeOpacity=".22" strokeWidth="8" fontSize="650" fontWeight="800" fontFamily="Arial, sans-serif" filter="url(#rinna-flow-blur)">R</text>
        </g>

        <g className="hero-flow-points">
          <circle cx="250" cy="610" r="4" />
          <circle cx="590" cy="620" r="3" />
          <circle cx="1030" cy="350" r="4" />
          <circle cx="1330" cy="460" r="3" />
        </g>
      </svg>

      <div className="container hero-flow-content">
        <span className="eyebrow hero-flow-eyebrow"><span className="eyebrow-dot" /> پلتفرم یکپارچه تأمین و مدیریت کسب‌وکار</span>
        <h1 id="home-hero-title">از تأمین تا مدیریت؛<br /><em>همه‌چیز یک‌جا.</em></h1>
        <p>RINNA کافه‌ها و کسب‌وکارها را به تولیدکنندگان، پخش‌کنندگان و تأمین‌کنندگان متصل می‌کند؛ در کنار ابزارهایی برای مدیریت محصولات، موجودی، فروش و هزینه‌ها.</p>
        <div className="hero-actions hero-flow-actions">
          <a href="#marketplace" className="btn">مشاهده ویترین تأمین <ArrowLeft size={17} /></a>
          <a href="#contact" className="btn btn-outline">همکاری با RINNA <ArrowUpLeft size={16} /></a>
        </div>
        <div className="hero-audience hero-flow-audience">
          <span><Store size={15} /> برای کافه‌ها و خریداران</span>
          <span><Truck size={15} /> برای تولیدکنندگان و پخش</span>
        </div>
        <div className="hero-proof hero-flow-proof"><CheckCircle2 size={16} /> یک شبکه برای ارتباط، تأمین و مدیریت</div>
      </div>
      <div className="hero-flow-bottom" aria-hidden="true"><span>SUPPLY</span><i /><span>CONNECT</span><i /><span>MANAGE</span></div>
    </section>
  );
}
