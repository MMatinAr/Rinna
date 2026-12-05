import { CircleHelp, Info, Mail } from "lucide-react";

export default function Footer() {
  return <footer className="footer"><div className="container">
    <div className="footer-main">
      <div className="footer-brand">
        <a className="brand brand-light" href="/" aria-label="صفحه اصلی RINNA"><span className="brand-logo-crop brand-logo-crop-light"><img className="brand-logo" src="/Minimalist%20RINNA%20Wave%20Logo.png" alt="RINNA" /></span></a>
        <p>زیرساختی یکپارچه برای تأمین مواد اولیه و مدیریت هوشمندتر کسب‌وکارهای کافه‌ای.</p>
        <div className="socials" aria-label="راه‌های ارتباط و آشنایی">
          <a href="/contact" aria-label="ارتباط با RINNA"><Mail size={17} /></a>
          <a href="/support" aria-label="راهنما و پشتیبانی"><CircleHelp size={17} /></a>
          <a href="/about" aria-label="درباره RINNA"><Info size={17} /></a>
        </div>
      </div>
      <div><b>راهکارها</b><a href="/marketplace">ویترین تأمین</a><a href="/#management">مدیریت کافه</a><a href="/#instant-cost">بهای تمام‌شده</a></div>
      <div><b>همکاری</b><a href="/#contact">درخواست همکاری کافه</a><a href="/#suppliers">شبکه تأمین‌کنندگان</a><a href="/roastery/login">همکاری با ما؛ ویژه رستری‌ها</a><a href="/support">راهنما و پشتیبانی</a></div>
      <div><b>درباره RINNA</b><a href="/about">درباره ما</a><a href="/contact">تماس با ما</a><a href="/privacy">حریم خصوصی</a><a href="/terms">قوانین استفاده</a></div>
    </div>
    <div className="footer-bottom"><span>© تمامی حقوق محفوظ است.</span><span>RINNA؛ جریان یکپارچه تأمین و توزیع</span></div>
  </div></footer>;
}
