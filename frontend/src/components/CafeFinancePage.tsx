import { useCallback, useEffect, useMemo, useState } from "react";
import { ArrowDownLeft, ArrowUpLeft, BookOpen, CalendarDays, Check, CircleAlert, FileText, Plus, RefreshCw, Wallet, X, Users } from "lucide-react";
import { cafeApiFetch, cafeApiGetAll } from "../services/cafeApiClient";
import "./CafeFinancePage.css";

type Summary={revenue:string|number;discounts:string|number;operating_expenses:string|number;inventory_purchases:string|number;net_operating:string|number;entry_count:number};
type Line={id:number;account_code:string;account_name:string;description:string;debit:string|number;credit:string|number;party_label:string};
type Entry={id:number;entry_number:string;source_type:string;source_id:string;memo:string;entry_date:string;status:string;lines:Line[]};
type Account={code:string;name:string;account_type:string;debit:string|number;credit:string|number;balance:string|number};
type PartyBalance={account_code:string;party_type:string;party_id:number|null;party_label:string;balance:string|number;direction:"payable"|"receivable"};
type Settlement={id:number;direction:string;party_type:string;party_label:string;amount:string|number;payment_method:string;reference:string;settled_at:string};
type Form={direction:"payable"|"receivable";party_type:"supplier"|"customer"|"distributor";party_id:string;party_label:string;amount:string;payment_method:"cash"|"bank"|"card"|"other";reference:string;note:string};
const money=(n:number)=>new Intl.NumberFormat("fa-IR").format(Math.round(n))+" تومان";
const fmt=(v:string)=>new Date(v).toLocaleDateString("fa-IR");
const sourceLabels:Record<string,string>={invoice:"فروش صندوق",expense:"هزینه",purchase_receipt:"رسید خرید",settlement:"تسویه",reversal:"سند برگشتی"};
const typeLabels:Record<string,string>={asset:"دارایی",liability:"بدهی",equity:"حقوق مالکانه",revenue:"درآمد",expense:"هزینه"};
const initialForm:Form={direction:"payable",party_type:"supplier",party_id:"",party_label:"",amount:"",payment_method:"bank",reference:"",note:""};

export default function CafeFinancePage({cafeSlug,brandColor,dark,onToast}:{cafeSlug:string;brandColor:string;dark:boolean;onToast:(message:string)=>void}){
 const [tab,setTab]=useState<"overview"|"journal"|"trial"|"settlements"|"parties">("overview");
 const [summary,setSummary]=useState<Summary|null>(null),[entries,setEntries]=useState<Entry[]>([]),[accounts,setAccounts]=useState<Account[]>([]),[settlements,setSettlements]=useState<Settlement[]>([]),[partyBalances,setPartyBalances]=useState<PartyBalance[]>([]);
 const [from,setFrom]=useState(""),[to,setTo]=useState(""),[loading,setLoading]=useState(true),[error,setError]=useState(""),[modal,setModal]=useState(false),[saving,setSaving]=useState(false),[form,setForm]=useState<Form>(initialForm),[expanded,setExpanded]=useState<number|null>(null);
 const base="/cafe/"+encodeURIComponent(cafeSlug)+"/finance";
 const query=useMemo(()=>{const q=new URLSearchParams();if(from)q.set("from",from);if(to)q.set("to",to);return q.toString()?"?"+q.toString():"";},[from,to]);
 const load=useCallback(async()=>{
  setLoading(true);setError("");
  try{
   const [sr,tr,er,pr,br]=await Promise.all([
    cafeApiFetch(base+"/summary/"+query),cafeApiFetch(base+"/trial-balance/"+query),
    cafeApiGetAll<Entry>(base+"/journal-entries/"+query),
    cafeApiGetAll<Settlement>(base+"/settlements/"),
    cafeApiFetch(base+"/party-balances/"),
   ]);
   if(!sr.ok||!tr.ok||!br.ok)throw new Error("دریافت گزارش مالی ناموفق بود؛ دسترسی حسابدار یا مدیر را بررسی کن.");
   const [s,t,b]=await Promise.all([sr.json(),tr.json(),br.json()]);
   setSummary(s);setAccounts(Array.isArray(t)?t:[]);setEntries(er);setSettlements(pr);setPartyBalances(Array.isArray(b)?b:[]);
  }catch(e){setError(e instanceof Error?e.message:"خطای ارتباط با سرور");setSummary(null);setEntries([]);setAccounts([]);setSettlements([]);setPartyBalances([]);}
  finally{setLoading(false);}
 },[base,query]);
 useEffect(()=>{void load();},[load]);
 const saveSettlement=async()=>{
  if(!form.party_label.trim()||!form.amount||Number(form.amount)<=0){onToast("نام طرف حساب و مبلغ معتبر را وارد کن.");return;}
  setSaving(true);
  try{
   const response=await cafeApiFetch(base+"/settlements/",{method:"POST",headers:{"Content-Type":"application/json","Idempotency-Key":"settle-"+Date.now()+"-"+Math.random().toString(36).slice(2)},body:JSON.stringify({...form,party_id:form.party_id?Number(form.party_id):null})});
   const data=await response.json().catch(()=>({}));
   if(!response.ok)throw new Error(data.detail||data.party_type||"ثبت تسویه انجام نشد.");
   setModal(false);setForm(initialForm);onToast("تسویه با موفقیت ثبت شد و سند حسابداری ایجاد شد.");await load();
  }catch(e){onToast(e instanceof Error?e.message:"ثبت تسویه ناموفق بود.");}
  finally{setSaving(false);}
 };
 const tabItems=[{id:"overview",label:"خلاصه مالی",icon:Wallet},{id:"journal",label:"دفتر روزنامه",icon:BookOpen},{id:"trial",label:"تراز آزمایشی",icon:FileText},{id:"settlements",label:"دریافت و پرداخت",icon:ArrowUpLeft},{id:"parties",label:"طرف حساب‌ها",icon:Users}] as const;
 return <main className={"cf-page "+(dark?"is-dark":"")} style={{"--cf-brand":brandColor} as React.CSSProperties} dir="rtl">
  <header className="cf-header"><div><span className="cf-eyebrow">FINANCE & ACCOUNTING</span><h1>مرکز مالی کافه</h1><p>اسناد ثبت‌شده، مانده حساب‌ها و تسویه‌های مالی در یک نمای یکپارچه.</p></div><button className="cf-refresh" onClick={()=>void load()}><RefreshCw size={16}/>به‌روزرسانی</button></header>
  <section className="cf-filters"><label><CalendarDays size={15}/>از تاریخ<input type="date" value={from} onChange={e=>setFrom(e.target.value)}/></label><label><CalendarDays size={15}/>تا تاریخ<input type="date" value={to} onChange={e=>setTo(e.target.value)}/></label><button onClick={()=>{setFrom("");setTo("");}}>حذف فیلتر تاریخ</button></section>
  {error&&<div className="cf-error"><CircleAlert size={18}/>{error}<button onClick={()=>void load()}>تلاش مجدد</button></div>}
  <nav className="cf-tabs">{tabItems.map(item=><button key={item.id} className={tab===item.id?"active":""} onClick={()=>setTab(item.id)}><item.icon size={16}/>{item.label}</button>)}</nav>
  {loading?<div className="cf-loading"><i/><i/><i/></div>:!summary?<div className="cf-empty">اطلاعات مالی برای نمایش در دسترس نیست.</div>:<>
   {tab==="overview"&&<><section className="cf-kpis">
    <article><span className="positive"><ArrowDownLeft size={17}/></span><small>درآمد فروش</small><b>{money(Number(summary.revenue))}</b></article>
    <article><span className="negative"><ArrowUpLeft size={17}/></span><small>هزینه‌های عملیاتی</small><b>{money(Number(summary.operating_expenses))}</b></article>
    <article><span><BookOpen size={17}/></span><small>خرید ثبت‌شده انبار</small><b>{money(Number(summary.inventory_purchases))}</b></article>
    <article><span><FileText size={17}/></span><small>تعداد اسناد قطعی</small><b>{Number(summary.entry_count).toLocaleString("fa-IR")}</b></article>
   </section>
   <section className="cf-result"><div><span className="cf-eyebrow">OPERATING OVERVIEW</span><h2>مانده درآمد پس از تخفیف و هزینه‌های ثبت‌شده</h2><p>خرید مواد اولیه به‌عنوان موجودی ثبت می‌شود و تا زمان مصرف، هزینه عملیاتی محسوب نمی‌شود.</p></div><strong>{money(Number(summary.net_operating))}</strong></section>
   <section className="cf-panel"><div className="cf-panel-head"><div><h2>آخرین اسناد مالی</h2><p>هر سند به منبع عملیاتی خودش متصل است.</p></div><button onClick={()=>setTab("journal")}>مشاهده دفتر روزنامه</button></div><EntryList entries={entries.slice(0,5)} expanded={expanded} setExpanded={setExpanded}/></section></>}
   {tab==="journal"&&<section className="cf-panel"><div className="cf-panel-head"><div><h2>دفتر روزنامه</h2><p>اسناد قطعی و اسناد معکوس‌شده قابل پیگیری هستند.</p></div></div><EntryList entries={entries} expanded={expanded} setExpanded={setExpanded}/></section>}
   {tab==="trial"&&<section className="cf-panel"><div className="cf-panel-head"><div><h2>تراز آزمایشی</h2><p>جمع گردش بدهکار و بستانکار به تفکیک حساب.</p></div></div><div className="cf-table-wrap"><table className="cf-table"><thead><tr><th>کد</th><th>حساب</th><th>نوع</th><th>بدهکار</th><th>بستانکار</th><th>مانده بدهکار - بستانکار</th></tr></thead><tbody>{accounts.map(a=><tr key={a.code}><td>{a.code}</td><td><b>{a.name}</b></td><td>{typeLabels[a.account_type]||a.account_type}</td><td>{money(Number(a.debit))}</td><td>{money(Number(a.credit))}</td><td className={Number(a.balance)<0?"cf-negative-text":""}>{money(Number(a.balance))}</td></tr>)}</tbody></table></div></section>}
   {tab==="parties"&&<section className="cf-panel"><div className="cf-panel-head"><div><h2>مانده طرف حساب‌ها</h2><p>بدهی تأمین‌کنندگان و مطالبات مشتریان بر اساس اسناد قطعی.</p></div></div><div className="cf-settlement-list">{partyBalances.map((party,i)=><article key={i}><div><b>{party.party_label}</b><small>{party.direction==="payable"?"بدهی به تأمین‌کننده":"طلب از مشتری"} · {party.party_type}</small></div><strong>{money(Number(party.balance))}</strong><button className="cf-primary" onClick={()=>{setForm({...initialForm,direction:party.direction,party_type:party.party_type as Form["party_type"],party_id:party.party_id?String(party.party_id):"",party_label:party.party_label});setModal(true);}}>{party.direction==="payable"?"ثبت پرداخت":"ثبت دریافت"}</button></article>)}{!partyBalances.length&&<div className="cf-empty">مانده باز برای طرف حساب‌ها وجود ندارد.</div>}</div></section>}
   {tab==="settlements"&&<section className="cf-panel"><div className="cf-panel-head"><div><h2>دریافت و پرداخت</h2><p>تسویه به‌صورت سند دوطرفه در دفتر روزنامه ثبت می‌شود.</p></div><button className="cf-primary" onClick={()=>setModal(true)}><Plus size={16}/>ثبت تسویه</button></div><div className="cf-settlement-list">{settlements.map(s=><article key={s.id}><div><b>{s.party_label}</b><small>{s.direction==="payable"?"پرداخت به طرف حساب":"دریافت از طرف حساب"} · {fmt(s.settled_at)}</small></div><strong>{money(Number(s.amount))}</strong><span>{s.payment_method==="cash"?"نقدی":s.payment_method==="bank"?"انتقال بانکی":s.payment_method==="card"?"کارت‌خوان":"سایر"}</span></article>)}{!settlements.length&&<div className="cf-empty">هنوز تسویه‌ای ثبت نشده است.</div>}</div></section>}
  </>}
  {modal&&<div className="cf-overlay" onMouseDown={e=>{if(e.target===e.currentTarget)setModal(false);}}><section className="cf-modal"><header><div><span className="cf-eyebrow">NEW SETTLEMENT</span><h2>ثبت دریافت یا پرداخت</h2></div><button onClick={()=>setModal(false)}><X/></button></header>
   <label>نوع عملیات<select value={form.direction} onChange={e=>setForm({...form,direction:e.target.value as Form["direction"],party_type:e.target.value==="payable"?"supplier":"customer"})}><option value="payable">پرداخت به تأمین‌کننده</option><option value="receivable">دریافت از مشتری</option></select></label>
   <label>نام طرف حساب<input value={form.party_label} onChange={e=>setForm({...form,party_label:e.target.value})} placeholder="نام شخص یا شرکت"/></label>
   <div className="cf-form-grid"><label>شناسه طرف حساب (اختیاری)<input inputMode="numeric" value={form.party_id} onChange={e=>setForm({...form,party_id:e.target.value})} placeholder="شناسه در سامانه"/></label><label>مبلغ (تومان)<input inputMode="decimal" value={form.amount} onChange={e=>setForm({...form,amount:e.target.value})} placeholder="۰"/></label></div>
   <label>روش پرداخت<select value={form.payment_method} onChange={e=>setForm({...form,payment_method:e.target.value as Form["payment_method"]})}><option value="bank">انتقال بانکی</option><option value="cash">نقدی</option><option value="card">کارت‌خوان</option><option value="other">سایر</option></select></label>
   <label>شماره پیگیری<input value={form.reference} onChange={e=>setForm({...form,reference:e.target.value})} placeholder="اختیاری"/></label><label>توضیحات<textarea rows={2} value={form.note} onChange={e=>setForm({...form,note:e.target.value})}/></label>
   <footer><button className="cf-secondary" onClick={()=>setModal(false)}>انصراف</button><button className="cf-primary" disabled={saving} onClick={()=>void saveSettlement()}>{saving?"در حال ثبت…":"ثبت سند تسویه"}</button></footer>
  </section></div>}
 </main>;
}

function EntryList({entries,expanded,setExpanded}:{entries:Entry[];expanded:number|null;setExpanded:(id:number|null)=>void}){
 if(!entries.length)return <div className="cf-empty">در این بازه سندی ثبت نشده است.</div>;
 return <div className="cf-entry-list">{entries.map(entry=><article key={entry.id} className="cf-entry"><button className="cf-entry-head" onClick={()=>setExpanded(expanded===entry.id?null:entry.id)}><div><b>{entry.entry_number}</b><span>{entry.memo}</span><small>{fmt(entry.entry_date)} · {sourceLabels[entry.source_type]||entry.source_type}</small></div><div><span className={"cf-entry-status "+entry.status}>{entry.status==="posted"?"قطعی":"معکوس‌شده"}</span><b>{money(entry.lines.reduce((n,l)=>n+Number(l.debit),0))}</b></div></button>{expanded===entry.id&&<div className="cf-lines"><table><thead><tr><th>حساب</th><th>شرح</th><th>بدهکار</th><th>بستانکار</th></tr></thead><tbody>{entry.lines.map(line=><tr key={line.id}><td>{line.account_code} · {line.account_name}</td><td>{line.description||line.party_label}</td><td>{Number(line.debit)?money(Number(line.debit)):"—"}</td><td>{Number(line.credit)?money(Number(line.credit)):"—"}</td></tr>)}</tbody></table></div>}</article>)}</div>;
}
