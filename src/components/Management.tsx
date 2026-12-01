import { ArrowLeft, BarChart3, ClipboardList, Boxes, ReceiptText } from "lucide-react";

const items = [
  { icon: Boxes, title: "موجودی و مواد اولیه", text: "موجودی مواد و هشدار کمبود را یک‌جا دنبال کن." },
  { icon: ClipboardList, title: "منو و محصولات", text: "محصولات، دسته‌بندی‌ها، رسپی و افزودنی‌ها را مدیریت کن." },
  { icon: ReceiptText, title: "صندوق و فاکتور", text: "ثبت سفارش و پیگیری پرداخت‌ها با گردش کاری ساده." },
  { icon: BarChart3, title: "حسابداری و گزارش", text: "فروش، هزینه و عملکرد کافه را شفاف‌تر ببین." },
];

export default function Management() {
  return (
    <section className="section management" id="management">
      <div className="container management-grid">
        <div className="management-copy">
          <span className="eyebrow">فضای کاری اختصاصی کافه</span>
          <h2>از سفارش تا فروش؛<br />همه‌چیز منظم‌تر.</h2>
          <p>برای مدیریت روزمره کافه، ابزارهای فروش، منو، انبار، حسابداری و گزارش‌ها را در یک فضای کاری یکپارچه در اختیار داشته باش.</p>
          <a href="/#contact" className="btn">درخواست دسترسی به پنل <ArrowLeft size={16} /></a>
        </div>
        <div className="management-visual">
          <div className="dashboard-window">
            <div className="dashboard-sidebar"><span className="dash-logo" /><i /><i /><i /><i /><i /></div>
            <div className="dashboard-content">
              <div className="dash-top"><b>پیش‌نمایش پنل کسب‌وکار</b><span>DEMO</span></div>
              <div className="dash-stats"><div><small>فروش امروز</small><b>۱۲٫۴ م</b></div><div><small>فاکتور امروز</small><b>۸۶</b></div><div><small>محصولات فعال</small><b>۲۴</b></div></div>
              <div className="chart-box"><div className="chart-label">روند فروش و هزینه</div><svg viewBox="0 0 500 130" role="img" aria-label="نمودار نمونه خرید و هزینه"><path d="M0 100 C60 90 75 110 130 75 S210 92 270 48 S360 65 420 24 S470 32 500 8" fill="none" stroke="#527565" strokeWidth="4" strokeLinecap="round" /><path d="M0 115 C60 105 75 120 130 95 S210 110 270 78 S360 90 420 60 S470 70 500 48" fill="none" stroke="#9ca88c" strokeWidth="3" strokeLinecap="round" /></svg></div>
            </div>
          </div>
          <div className="management-list">{items.map(({ icon: Icon, title, text }) => <div className="management-item" key={title}><span><Icon size={19} /></span><div><b>{title}</b><small>{text}</small></div></div>)}</div>
        </div>
      </div>
    </section>
  );
}
