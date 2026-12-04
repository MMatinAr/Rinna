import { ChevronDown } from "lucide-react";
import { useAppDispatch, useAppSelector } from "../store/hooks";
import { setFaqOpen } from "../store/uiSlice";

const questions = [
  ["RINNA برای چه کسب‌وکارهایی طراحی شده است؟", "RINNA برای کافه‌ها، رستوران‌ها، فست‌فودها، قنادی‌ها و سایر کسب‌وکارهایی طراحی شده که به خرید منظم مواد اولیه و کالا نیاز دارند."],
  ["چطور برای کافه دسترسی دریافت کنم؟", "فرم همکاری کافه را در همین صفحه تکمیل کن. پس از بررسی درخواست و هماهنگی تیم RINNA، مراحل بعدی و احراز هویت به تو اطلاع داده می‌شود."],
  ["آیا RINNA خودش فروشنده کالا است؟", "RINNA بستر ارتباط و ثبت سفارش میان کسب‌وکار خریدار و تأمین‌کننده است؛ شرایط نهایی فروش و تحویل با فروشنده مربوط هماهنگ می‌شود."],
  ["سفارش چگونه به دست خریدار می‌رسد؟", "در مدل همکاری با تولیدکننده، سفارش می‌تواند از طریق شبکه توزیع مورد توافق تأمین شود. فروشنده محلی نیز می‌تواند ارسال مستقیم یا از طریق پیک را بر عهده بگیرد."],
  ["چطور از قیمت و موجودی کالا مطلع می‌شوم؟", "اطلاعات نمایش‌داده‌شده باید از طرف تأمین‌کننده یا شبکه توزیع به‌روز شود. قیمت و امکان نهایی تأمین هر سفارش بر اساس شرایط ثبت‌شده و تأیید فروشنده مشخص می‌شود."],
  ["آیا اطلاعات ویترین و قیمت‌ها قطعی هستند؟", "اطلاعات ویترین فعلی نمونه نمایشی است. قیمت، موجودی و شرایط نهایی هر سفارش باید پیش از خرید با تأمین‌کننده تأیید شود."],
  ["آیا ثبت درخواست همکاری به معنی شروع قطعی همکاری است؟", "خیر. ثبت درخواست فقط شروع گفت‌وگو و بررسی شرایط است. جزئیات همکاری پس از تماس و توافق طرفین مشخص می‌شود."],
];

export default function FAQ() {
  const dispatch = useAppDispatch();
  const open = useAppSelector(s => s.ui.faqOpen);
  return (
    <section className="section faq-section" id="faq">
      <div className="container faq-grid">
        <div className="section-heading">
          <span className="eyebrow">پاسخ پرسش‌ها</span>
          <h2>قبل از شروع همکاری،<br />شفاف بدان.</h2>
          <p>پاسخ پرسش‌های رایج درباره درخواست همکاری، ویترین تأمین و فضای کاری کافه.</p>
        </div>
        <div className="faq-list">
          {questions.map(([question, answer], index) => (
            <div className={"faq-item " + (open === index ? "faq-active" : "")} key={question}>
              <button type="button" aria-expanded={open === index} onClick={() => dispatch(setFaqOpen(open === index ? null : index))}>
                <span>{question}</span><ChevronDown size={18} />
              </button>
              {open === index && <p>{answer}</p>}
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}