import { useCallback, useEffect, useMemo, useState } from "react";
import { ArrowDownLeft, ArrowUpLeft, BookOpen, CalendarDays, Check, CircleAlert, Download, FileText, History, Landmark, ListTree, Lock, LockOpen, Pencil, Plus, RefreshCw, RotateCcw, Scale, Trash2, TrendingUp, Users, Wallet, X } from "lucide-react";
import { cafeApiFetch, cafeApiGetAll, cafeApiJson, cafeApiMutation, readApiError } from "../services/cafeApiClient";
import { confirmAction } from "../utils/alerts";
import "./CafeFinancePage.css";

type Summary={revenue:string|number;discounts:string|number;operating_expenses:string|number;inventory_purchases:string|number;net_operating:string|number;entry_count:number};
type Line={id:number;account_code:string;account_name:string;description:string;debit:string|number;credit:string|number;party_label:string};
type Entry={id:number;entry_number:string;source_type:string;source_id:string;memo:string;entry_date:string;status:string;replacement?:unknown;lines:Line[]};
type TrialRow={code:string;name:string;account_type:string;debit:string|number;credit:string|number;balance:string|number};
type PartyBalance={account_code:string;party_type:string;party_id:number|null;party_label:string;balance:string|number;direction:"payable"|"receivable"};
type Settlement={id:number;direction:string;party_type:string;party_label:string;amount:string|number;payment_method:string;reference:string;settled_at:string};
type LedgerAccountDef={id:number;code:string;name:string;account_type:string;is_system:boolean;is_active:boolean};
type FiscalPeriod={id:number;name:string;start_date:string;end_date:string;status:"open"|"closed";closed_at:string|null;closed_by_name?:string;reopened_at:string|null;reopened_by_name?:string;reopen_reason?:string;created_at:string};
type IncomeStatement={revenue:string|number;discounts:string|number;refunds:string|number;net_sales:string|number;cost_of_goods_sold:string|number;gross_profit:string|number;operating_expenses:string|number;net_profit:string|number};
type BalanceRow={code:string;name:string;balance:string|number};
type BalanceSheet={as_of:string;assets:BalanceRow[];total_assets:string|number;liabilities:BalanceRow[];total_liabilities:string|number;equity:BalanceRow[];unclosed_profit:string|number;total_equity:string|number;balanced:boolean};
type LedgerLine={entry_id:number;entry_number:string;entry_date:string;memo:string;description:string;debit:string|number;credit:string|number;balance:string|number};
type GeneralLedger={account:{code:string;name:string;account_type:string};from:string|null;to:string|null;opening_balance:string|number;lines:LedgerLine[];total_debit:string|number;total_credit:string|number;closing_balance:string|number};
type AgingSupplier={party_id:number;party_label:string;outstanding:string|number;current:string|number;days_1_30:string|number;days_31_60:string|number;days_61_90:string|number;over_90:string|number;unallocated:string|number};
type AgingTotals={outstanding:string|number;current:string|number;days_1_30:string|number;days_31_60:string|number;days_61_90:string|number;over_90:string|number;unallocated:string|number};
type Aging={as_of:string;buckets:{key:string;label:string}[];suppliers:AgingSupplier[];totals:AgingTotals};

type SettlementForm={direction:"payable"|"receivable";party_type:"supplier"|"customer"|"distributor";party_id:string;party_label:string;amount:string;payment_method:"cash"|"bank"|"card"|"other";reference:string;note:string};
type ManualLine={account:string;description:string;debit:string;credit:string};
type ManualForm={memo:string;entry_date:string;lines:ManualLine[]};
type AccountForm={id:number|null;code:string;name:string;account_type:"asset"|"liability"|"equity"|"revenue"|"expense";is_active:boolean};
type PeriodForm={name:string;start_date:string;end_date:string};
type Tab="overview"|"income"|"balance"|"ledger"|"trial"|"journal"|"aging"|"settlements"|"parties"|"periods"|"accounts";

const money=(n:number)=>new Intl.NumberFormat("fa-IR").format(Math.round(n))+" تومان";
const fa=(n:number)=>new Intl.NumberFormat("fa-IR").format(n);
const fmt=(v:string)=>new Date(v).toLocaleDateString("fa-IR");
const sourceLabels:Record<string,string>={invoice:"فروش صندوق",expense:"هزینه",purchase_receipt:"رسید خرید",settlement:"تسویه",reversal:"سند برگشتی",manual:"سند دستی",period_close:"سند اختتامیه"};
const typeLabels:Record<string,string>={asset:"دارایی",liability:"بدهی",equity:"حقوق مالکانه",revenue:"درآمد",expense:"هزینه"};
const partyLabels:Record<string,string>={supplier:"تأمین‌کننده",customer:"مشتری",distributor:"شرکت پخش",other:"سایر"};
const initialForm:SettlementForm={direction:"payable",party_type:"supplier",party_id:"",party_label:"",amount:"",payment_method:"bank",reference:"",note:""};
const emptyManualLine=():ManualLine=>({account:"",description:"",debit:"",credit:""});
const initialManual:ManualForm={memo:"",entry_date:"",lines:[emptyManualLine(),emptyManualLine()]};

export default function CafeFinancePage({cafeSlug,brandColor,dark,onToast}:{cafeSlug:string;brandColor:string;dark:boolean;onToast:(message:string)=>void}){
 const [tab,setTab]=useState<Tab>("overview");
 const [summary,setSummary]=useState<Summary|null>(null),[accounts,setAccounts]=useState<TrialRow[]>([]),[entries,setEntries]=useState<Entry[]>([]),[settlements,setSettlements]=useState<Settlement[]>([]),[partyBalances,setPartyBalances]=useState<PartyBalance[]>([]);
 const [accountDefs,setAccountDefs]=useState<LedgerAccountDef[]>([]),[periods,setPeriods]=useState<FiscalPeriod[]>([]),[income,setIncome]=useState<IncomeStatement|null>(null),[balanceSheet,setBalanceSheet]=useState<BalanceSheet|null>(null),[aging,setAging]=useState<Aging|null>(null);
 const [generalLedger,setGeneralLedger]=useState<GeneralLedger|null>(null),[ledgerCode,setLedgerCode]=useState(""),[ledgerLoading,setLedgerLoading]=useState(false);
 const [from,setFrom]=useState(""),[to,setTo]=useState(""),[loading,setLoading]=useState(true),[error,setError]=useState(""),[saving,setSaving]=useState(false),[expanded,setExpanded]=useState<number|null>(null);
 const [modal,setModal]=useState(false),[form,setForm]=useState<SettlementForm>(initialForm);
 const [manualOpen,setManualOpen]=useState(false),[manualForm,setManualForm]=useState<ManualForm>(initialManual),[correctEntry,setCorrectEntry]=useState<Entry|null>(null),[correctReason,setCorrectReason]=useState("");
 const [accountModal,setAccountModal]=useState<AccountForm|null>(null);
 const [periodModal,setPeriodModal]=useState<PeriodForm|null>(null);
 const [reopenTarget,setReopenTarget]=useState<FiscalPeriod|null>(null),[reopenReason,setReopenReason]=useState("");
 const base="/cafe/"+encodeURIComponent(cafeSlug)+"/finance";
 const dateParams=useMemo(()=>{const p:Record<string,string>={};if(from)p.from=from;if(to)p.to=to;return p;},[from,to]);
 const asOfParams=useMemo(()=>{const p:Record<string,string>={};if(to)p.as_of=to;return p;},[to]);
 const query=useMemo(()=>{const q=new URLSearchParams(dateParams);return q.toString()?"?"+q.toString():"";},[dateParams]);
 const asOfQuery=useMemo(()=>{const q=new URLSearchParams(asOfParams);return q.toString()?"?"+q.toString():"";},[asOfParams]);
 const activeDefs=useMemo(()=>accountDefs.filter(a=>a.is_active),[accountDefs]);
 const filteredEntries=useMemo(()=>entries.filter(e=>{if(from&&e.entry_date<from)return false;if(to&&e.entry_date>to)return false;return true;}),[entries,from,to]);

 const load=useCallback(async()=>{
  setLoading(true);setError("");
  try{
   const [s,t,er,pr,b,ad,pd,inc,bs,ag]=await Promise.all([
    cafeApiJson<Summary>(base+"/summary/"+query,{},"دریافت گزارش مالی ناموفق بود؛ دسترسی حسابدار یا مدیر را بررسی کن."),
    cafeApiJson<TrialRow[]>(base+"/trial-balance/"+query),
    cafeApiGetAll<Entry>(base+"/journal-entries/"),
    cafeApiGetAll<Settlement>(base+"/settlements/"),
    cafeApiJson<PartyBalance[]>(base+"/party-balances/"),
    cafeApiGetAll<LedgerAccountDef>(base+"/accounts/"),
    cafeApiGetAll<FiscalPeriod>(base+"/periods/"),
    cafeApiJson<IncomeStatement>(base+"/reports/income-statement/"+query),
    cafeApiJson<BalanceSheet>(base+"/reports/balance-sheet/"+asOfQuery),
    cafeApiJson<Aging>(base+"/reports/aging/"+asOfQuery),
   ]);
   setSummary(s);setAccounts(Array.isArray(t)?t:[]);setEntries(er);setSettlements(pr);setPartyBalances(Array.isArray(b)?b:[]);
   setAccountDefs(ad);setPeriods(pd);setIncome(inc);setBalanceSheet(bs);setAging(ag);
  }catch(e){
   setError(e instanceof Error?e.message:"خطای ارتباط با سرور");
   setSummary(null);setEntries([]);setAccounts([]);setSettlements([]);setPartyBalances([]);setAccountDefs([]);setPeriods([]);setIncome(null);setBalanceSheet(null);setAging(null);
  }finally{setLoading(false);}
 },[base,query,asOfQuery]);
 useEffect(()=>{void load();},[load]);

 useEffect(()=>{
  if(!ledgerCode&&accountDefs.length){const first=accountDefs.find(a=>a.is_active)||accountDefs[0];setLedgerCode(first.code);}
 },[accountDefs,ledgerCode]);

 useEffect(()=>{
  if(tab!=="ledger"||!ledgerCode){setGeneralLedger(null);setLedgerLoading(false);return;}
  let cancelled=false;
  setLedgerLoading(true);
  const q=new URLSearchParams(dateParams);q.set("account",ledgerCode);
  cafeApiJson<GeneralLedger>(base+"/reports/general-ledger/?"+q.toString())
   .then(data=>{if(!cancelled)setGeneralLedger(data);})
   .catch(e=>{if(!cancelled){setGeneralLedger(null);onToast(e instanceof Error?e.message:"دریافت دفتر کل ناموفق بود.");}})
   .finally(()=>{if(!cancelled)setLedgerLoading(false);});
  return ()=>{cancelled=true;};
 },[tab,ledgerCode,base,dateParams,onToast]);

 const downloadReport=async(path:string,params:Record<string,string>,format:"csv"|"xlsx")=>{
  try{
   const q=new URLSearchParams(params);q.set("export",format);
   const response=await cafeApiFetch(path+"?"+q.toString());
   if(!response.ok)throw new Error(await readApiError(response,"دریافت خروجی گزارش ناموفق بود."));
   const blob=await response.blob();
   let filename="cafe-report."+format;
   const match=/filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(response.headers.get("Content-Disposition")||"");
   if(match?.[1]){try{filename=decodeURIComponent(match[1].trim());}catch{filename=match[1].trim();}}
   if(!filename.toLowerCase().endsWith("."+format))filename+="."+format;
   const url=URL.createObjectURL(blob);
   const link=document.createElement("a");link.href=url;link.download=filename;document.body.appendChild(link);link.click();link.remove();
   window.setTimeout(()=>URL.revokeObjectURL(url),1000);
  }catch(e){onToast(e instanceof Error?e.message:"دریافت خروجی گزارش ناموفق بود.");}
 };
 const exportGroup=(path:string,params:Record<string,string>)=><div className="cf-export">
  <button onClick={()=>void downloadReport(path,params,"csv")}><Download size={14}/>خروجی CSV</button>
  <button onClick={()=>void downloadReport(path,params,"xlsx")}><Download size={14}/>خروجی Excel</button>
 </div>;

 const submitSettlement=async()=>{
  if(!form.party_label.trim()||!form.amount||Number(form.amount)<=0){onToast("نام طرف حساب و مبلغ معتبر را وارد کن.");return;}
  setSaving(true);
  try{
   const response=await cafeApiFetch(base+"/settlements/",{method:"POST",headers:{"Content-Type":"application/json","Idempotency-Key":"settle-"+Date.now()+"-"+Math.random().toString(36).slice(2)},body:JSON.stringify({...form,party_id:form.party_id?Number(form.party_id):null})});
   if(!response.ok)throw new Error(await readApiError(response,"ثبت تسویه انجام نشد."));
   setModal(false);setForm(initialForm);onToast("تسویه با موفقیت ثبت شد و سند حسابداری ایجاد شد.");await load();
  }catch(e){onToast(e instanceof Error?e.message:"ثبت تسویه ناموفق بود.");}
  finally{setSaving(false);}
 };

 const openManual=()=>{setCorrectEntry(null);setCorrectReason("");setManualForm(initialManual);setManualOpen(true);};
 const openCorrect=(entry:Entry)=>{
  setCorrectEntry(entry);setCorrectReason("");
  setManualForm({memo:entry.memo,entry_date:entry.entry_date,lines:entry.lines.map(l=>({account:l.account_code,description:l.description||"",debit:Number(l.debit)?String(l.debit):"",credit:Number(l.credit)?String(l.credit):""}))});
  setManualOpen(true);
 };
 const manualTotals=useMemo(()=>manualForm.lines.reduce((acc,l)=>({debit:acc.debit+(Number(l.debit)||0),credit:acc.credit+(Number(l.credit)||0)}),{debit:0,credit:0}),[manualForm.lines]);
 const updateManualLine=(index:number,patch:Partial<ManualLine>)=>setManualForm(current=>({...current,lines:current.lines.map((line,i)=>i===index?{...line,...patch}:line)}));
 const saveManual=async()=>{
  if(!manualForm.memo.trim()){onToast("شرح سند را وارد کن.");return;}
  const lines=manualForm.lines.map(l=>({account:l.account,description:l.description.trim(),debit:Number(l.debit)||0,credit:Number(l.credit)||0}));
  if(lines.some(l=>!l.account||((l.debit<=0&&l.credit<=0)||(l.debit>0&&l.credit>0)))){onToast("هر ردیف باید حساب و دقیقاً یک مبلغ بدهکار یا بستانکار داشته باشد.");return;}
  if(Math.abs(manualTotals.debit-manualTotals.credit)>0.005){onToast("جمع بدهکار و بستانکار سند برابر نیست.");return;}
  if(manualTotals.debit<=0){onToast("مبلغ سند باید بیشتر از صفر باشد.");return;}
  if(correctEntry&&!correctReason.trim()){onToast("دلیل اصلاح سند را وارد کن.");return;}
  setSaving(true);
  try{
   const payload={memo:manualForm.memo.trim(),...(manualForm.entry_date?{entry_date:manualForm.entry_date}:{}),lines};
   if(correctEntry){
    await cafeApiMutation(base+"/journal-entries/"+correctEntry.id+"/correct/","POST",{...payload,reason:correctReason.trim()},"اصلاح سند ناموفق بود.");
    onToast("سند اصلاحی ثبت و سند قبلی برگشت شد.");
   }else{
    await cafeApiMutation(base+"/journal-entries/","POST",payload,"ثبت سند دستی ناموفق بود.");
    onToast("سند دستی با موفقیت ثبت شد.");
   }
   setManualOpen(false);setCorrectEntry(null);await load();
  }catch(e){onToast(e instanceof Error?e.message:"ثبت سند ناموفق بود.");}
  finally{setSaving(false);}
 };

 const saveAccount=async()=>{
  if(!accountModal)return;
  if(!accountModal.code.trim()||!accountModal.name.trim()){onToast("کد و نام سرفصل الزامی است.");return;}
  setSaving(true);
  try{
   const body={code:accountModal.code.trim(),name:accountModal.name.trim(),account_type:accountModal.account_type,is_active:accountModal.is_active};
   if(accountModal.id){await cafeApiMutation(base+"/accounts/"+accountModal.id+"/","PATCH",body,"ویرایش سرفصل ناموفق بود.");onToast("سرفصل ویرایش شد.");}
   else{await cafeApiMutation(base+"/accounts/","POST",body,"ثبت سرفصل ناموفق بود.");onToast("سرفصل جدید ثبت شد.");}
   setAccountModal(null);await load();
  }catch(e){onToast(e instanceof Error?e.message:"ثبت سرفصل ناموفق بود.");}
  finally{setSaving(false);}
 };
 const toggleAccount=async(acc:LedgerAccountDef)=>{
  if(acc.is_system)return;
  if(acc.is_active){
   const ok=await confirmAction({title:"حذف سرفصل حساب",text:"اگر این سرفصل سند حسابداری داشته باشد به‌جای حذف، غیرفعال می‌شود.",confirmText:"بله، ادامه بده",danger:true});
   if(!ok)return;
   try{
    await cafeApiMutation(base+"/accounts/"+acc.id+"/","DELETE",undefined,"حذف سرفصل ناموفق بود.");
    onToast("درخواست حذف انجام شد؛ سرفصل بدون سند حذف و سرفصل دارای سند غیرفعال شد.");await load();
   }catch(e){onToast(e instanceof Error?e.message:"حذف سرفصل ناموفق بود.");}
  }else{
   const ok=await confirmAction({title:"فعال‌سازی سرفصل حساب",text:"این سرفصل دوباره برای ثبت سند فعال می‌شود.",confirmText:"بله، فعال کن"});
   if(!ok)return;
   try{
    await cafeApiMutation(base+"/accounts/"+acc.id+"/","PATCH",{is_active:true},"فعال‌سازی سرفصل ناموفق بود.");
    onToast("سرفصل فعال شد.");await load();
   }catch(e){onToast(e instanceof Error?e.message:"فعال‌سازی سرفصل ناموفق بود.");}
  }
 };

 const savePeriod=async()=>{
  if(!periodModal)return;
  if(!periodModal.name.trim()||!periodModal.start_date||!periodModal.end_date){onToast("نام و بازه تاریخ دوره مالی الزامی است.");return;}
  setSaving(true);
  try{
   await cafeApiMutation(base+"/periods/","POST",{name:periodModal.name.trim(),start_date:periodModal.start_date,end_date:periodModal.end_date},"ثبت دوره مالی ناموفق بود.");
   setPeriodModal(null);onToast("دوره مالی جدید ثبت شد.");await load();
  }catch(e){onToast(e instanceof Error?e.message:"ثبت دوره مالی ناموفق بود.");}
  finally{setSaving(false);}
 };
 const closePeriod=async(period:FiscalPeriod)=>{
  const ok=await confirmAction({title:"بستن دوره مالی",text:"با بستن دوره «"+period.name+"» سند اختتامیه صادر می‌شود و ثبت سند جدید در این بازه تا زمان بازگشایی ممکن نیست.",confirmText:"بله، دوره را ببند",danger:true});
  if(!ok)return;
  try{
   await cafeApiMutation(base+"/periods/"+period.id+"/close/","POST",{},"بستن دوره مالی ناموفق بود.");
   onToast("دوره مالی بسته شد و سند اختتامیه صادر شد.");await load();
  }catch(e){onToast(e instanceof Error?e.message:"بستن دوره مالی ناموفق بود.");}
 };
 const reopenPeriod=async()=>{
  if(!reopenTarget)return;
  if(!reopenReason.trim()){onToast("دلیل بازگشایی دوره را وارد کن.");return;}
  setSaving(true);
  try{
   await cafeApiMutation(base+"/periods/"+reopenTarget.id+"/reopen/","POST",{reason:reopenReason.trim()},"بازگشایی دوره مالی ناموفق بود.");
   setReopenTarget(null);setReopenReason("");onToast("دوره مالی بازگشایی شد.");await load();
  }catch(e){onToast(e instanceof Error?e.message:"بازگشایی دوره مالی ناموفق بود.");}
  finally{setSaving(false);}
 };

 const tabItems=[{id:"overview",label:"خلاصه مالی",icon:Wallet},{id:"income",label:"سود و زیان",icon:TrendingUp},{id:"balance",label:"ترازنامه",icon:Scale},{id:"ledger",label:"دفتر کل",icon:ListTree},{id:"trial",label:"تراز آزمایشی",icon:FileText},{id:"journal",label:"دفتر روزنامه",icon:BookOpen},{id:"aging",label:"سن بدهی",icon:History},{id:"settlements",label:"دریافت و پرداخت",icon:ArrowUpLeft},{id:"parties",label:"طرف حساب‌ها",icon:Users},{id:"periods",label:"دوره‌های مالی",icon:CalendarDays},{id:"accounts",label:"سرفصل‌ها",icon:Landmark}] as const;

 return <main className={"cf-page "+(dark?"is-dark":"")} style={{"--cf-brand":brandColor} as React.CSSProperties} dir="rtl">
  <header className="cf-header"><div><span className="cf-eyebrow">FINANCE & ACCOUNTING</span><h1>مرکز مالی کافه</h1><p>اسناد ثبت‌شده، گزارش‌های مالی، مانده حساب‌ها و تسویه‌های مالی در یک نمای یکپارچه.</p></div><button className="cf-refresh" onClick={()=>void load()}><RefreshCw size={16}/>به‌روزرسانی</button></header>
  <section className="cf-filters"><label><CalendarDays size={15}/>از تاریخ<input type="date" value={from} onChange={e=>setFrom(e.target.value)}/></label><label><CalendarDays size={15}/>تا تاریخ<input type="date" value={to} onChange={e=>setTo(e.target.value)}/></label><button onClick={()=>{setFrom("");setTo("");}}>حذف فیلتر تاریخ</button><span className="cf-filter-hint">ترازنامه و سن بدهی بر اساس تاریخ «تا تاریخ» محاسبه می‌شوند.</span></section>
  {error&&<div className="cf-error"><CircleAlert size={18}/>{error}<button onClick={()=>void load()}>تلاش مجدد</button></div>}
  <nav className="cf-tabs">{tabItems.map(item=><button key={item.id} className={tab===item.id?"active":""} onClick={()=>setTab(item.id)}><item.icon size={16}/>{item.label}</button>)}</nav>
  {loading?<div className="cf-loading"><i/><i/><i/></div>:!summary?<div className="cf-empty">اطلاعات مالی برای نمایش در دسترس نیست.</div>:<>
   {tab==="overview"&&<><section className="cf-kpis">
    <article><span className="positive"><ArrowDownLeft size={17}/></span><small>درآمد فروش</small><b>{money(Number(summary.revenue))}</b></article>
    <article><span className="negative"><ArrowUpLeft size={17}/></span><small>هزینه‌های عملیاتی</small><b>{money(Number(summary.operating_expenses))}</b></article>
    <article><span><BookOpen size={17}/></span><small>خرید ثبت‌شده انبار</small><b>{money(Number(summary.inventory_purchases))}</b></article>
    <article><span><FileText size={17}/></span><small>تعداد اسناد قطعی</small><b>{fa(Number(summary.entry_count))}</b></article>
   </section>
   <section className="cf-result"><div><span className="cf-eyebrow">OPERATING OVERVIEW</span><h2>مانده درآمد پس از تخفیف و هزینه‌های ثبت‌شده</h2><p>خرید مواد اولیه به‌عنوان موجودی ثبت می‌شود و تا زمان مصرف، هزینه عملیاتی محسوب نمی‌شود.</p></div><strong>{money(Number(summary.net_operating))}</strong></section>
   <section className="cf-panel"><div className="cf-panel-head"><div><h2>آخرین اسناد مالی</h2><p>هر سند به منبع عملیاتی خودش متصل است.</p></div><button onClick={()=>setTab("journal")}>مشاهده دفتر روزنامه</button></div><EntryList entries={filteredEntries.slice(0,5)} expanded={expanded} setExpanded={setExpanded}/></section></>}

   {tab==="income"&&income&&<section className="cf-panel"><div className="cf-panel-head"><div><h2>صورت سود و زیان</h2><p>درآمد، بهای تمام‌شده و هزینه‌ها در بازه انتخابی بر اساس اسناد قطعی.</p></div>{exportGroup(base+"/reports/income-statement/",dateParams)}</div>
    <div className="cf-statement">
     <div><span>درآمد فروش</span><b>{money(Number(income.revenue))}</b></div>
     <div><span>کسر می‌شود: تخفیف فروش</span><b>{money(Number(income.discounts))}</b></div>
     <div><span>کسر می‌شود: مرجوعی فروش</span><b>{money(Number(income.refunds))}</b></div>
     <div className="cf-statement-total"><span>فروش خالص</span><b>{money(Number(income.net_sales))}</b></div>
     <div><span>کسر می‌شود: بهای تمام‌شده فروش</span><b>{money(Number(income.cost_of_goods_sold))}</b></div>
     <div className="cf-statement-total"><span>سود ناخالص</span><b>{money(Number(income.gross_profit))}</b></div>
     <div><span>کسر می‌شود: هزینه‌های عملیاتی</span><b>{money(Number(income.operating_expenses))}</b></div>
     <div className="cf-statement-final"><span>سود خالص</span><b className={Number(income.net_profit)<0?"cf-negative-text":""}>{money(Number(income.net_profit))}</b></div>
    </div></section>}

   {tab==="balance"&&balanceSheet&&<section className="cf-panel"><div className="cf-panel-head"><div><h2>ترازنامه</h2><p>وضعیت دارایی‌ها، بدهی‌ها و حقوق مالکانه تا تاریخ {to?fmt(to):"امروز"}.</p></div>{exportGroup(base+"/reports/balance-sheet/",asOfParams)}</div>
    <div className="cf-sheet-grid">
     <div className="cf-sheet"><h3>دارایی‌ها</h3>{balanceSheet.assets.map(row=><div key={row.code}><span>{row.code} · {row.name}</span><b>{money(Number(row.balance))}</b></div>)}{!balanceSheet.assets.length&&<small>موردی ثبت نشده است.</small>}<div className="cf-sheet-total"><span>جمع دارایی‌ها</span><b>{money(Number(balanceSheet.total_assets))}</b></div></div>
     <div className="cf-sheet"><h3>بدهی‌ها</h3>{balanceSheet.liabilities.map(row=><div key={row.code}><span>{row.code} · {row.name}</span><b>{money(Number(row.balance))}</b></div>)}{!balanceSheet.liabilities.length&&<small>موردی ثبت نشده است.</small>}<div className="cf-sheet-total"><span>جمع بدهی‌ها</span><b>{money(Number(balanceSheet.total_liabilities))}</b></div></div>
     <div className="cf-sheet"><h3>حقوق مالکانه</h3>{balanceSheet.equity.map(row=><div key={row.code}><span>{row.code} · {row.name}</span><b>{money(Number(row.balance))}</b></div>)}<div><span>سود و زیان بسته‌نشده</span><b>{money(Number(balanceSheet.unclosed_profit))}</b></div><div className="cf-sheet-total"><span>جمع حقوق مالکانه</span><b>{money(Number(balanceSheet.total_equity))}</b></div></div>
    </div>
    <div className={"cf-balance-check "+(balanceSheet.balanced?"ok":"bad")}>{balanceSheet.balanced?<><Check size={15}/>ترازنامه متوازن است.</>:<><CircleAlert size={15}/>ترازنامه متوازن نیست؛ اسناد را بررسی کن.</>}</div></section>}

   {tab==="ledger"&&<section className="cf-panel"><div className="cf-panel-head"><div><h2>دفتر کل حساب</h2><p>گردش و مانده یک حساب با امکان خروجی فایل.</p></div><div className="cf-toolbar"><select className="cf-select" value={ledgerCode} onChange={e=>setLedgerCode(e.target.value)} aria-label="انتخاب حساب">{accountDefs.map(a=><option key={a.code} value={a.code}>{a.code} · {a.name}{a.is_active?"":" (غیرفعال)"}</option>)}{!accountDefs.length&&<option value="">حسابی ثبت نشده است</option>}</select>{exportGroup(base+"/reports/general-ledger/",{...dateParams,...(ledgerCode?{account:ledgerCode}:{})})}</div></div>
    {ledgerLoading?<div className="cf-empty">در حال دریافت دفتر کل…</div>:!generalLedger?<div className="cf-empty">حسابی برای نمایش انتخاب کن.</div>:<>
     <div className="cf-ledger-summary"><span>حساب <b>{generalLedger.account.code} · {generalLedger.account.name}</b></span><span>مانده ابتدای بازه <b>{money(Number(generalLedger.opening_balance))}</b></span><span>جمع بدهکار <b>{money(Number(generalLedger.total_debit))}</b></span><span>جمع بستانکار <b>{money(Number(generalLedger.total_credit))}</b></span><span>مانده پایان بازه <b>{money(Number(generalLedger.closing_balance))}</b></span></div>
     {generalLedger.lines.length?<div className="cf-table-wrap"><table className="cf-table"><thead><tr><th>تاریخ</th><th>شماره سند</th><th>شرح سند</th><th>توضیح</th><th>بدهکار</th><th>بستانکار</th><th>مانده</th></tr></thead><tbody>{generalLedger.lines.map((line,i)=><tr key={line.entry_id+"-"+i}><td>{fmt(line.entry_date)}</td><td>{line.entry_number}</td><td>{line.memo}</td><td>{line.description||"—"}</td><td>{Number(line.debit)?money(Number(line.debit)):"—"}</td><td>{Number(line.credit)?money(Number(line.credit)):"—"}</td><td className={Number(line.balance)<0?"cf-negative-text":""}>{money(Number(line.balance))}</td></tr>)}</tbody></table></div>:<div className="cf-empty">در این بازه گردشی برای این حساب ثبت نشده است.</div>}
    </>}</section>}

   {tab==="trial"&&<section className="cf-panel"><div className="cf-panel-head"><div><h2>تراز آزمایشی</h2><p>جمع گردش بدهکار و بستانکار به تفکیک حساب.</p></div>{exportGroup(base+"/trial-balance/",dateParams)}</div><div className="cf-table-wrap"><table className="cf-table"><thead><tr><th>کد</th><th>حساب</th><th>نوع</th><th>بدهکار</th><th>بستانکار</th><th>مانده بدهکار - بستانکار</th></tr></thead><tbody>{accounts.map(a=><tr key={a.code}><td>{a.code}</td><td><b>{a.name}</b></td><td>{typeLabels[a.account_type]||a.account_type}</td><td>{money(Number(a.debit))}</td><td>{money(Number(a.credit))}</td><td className={Number(a.balance)<0?"cf-negative-text":""}>{money(Number(a.balance))}</td></tr>)}</tbody></table></div></section>}

   {tab==="journal"&&<section className="cf-panel"><div className="cf-panel-head"><div><h2>دفتر روزنامه</h2><p>اسناد قطعی، دستی و اسناد معکوس‌شده قابل پیگیری هستند.</p></div><button className="cf-primary" onClick={openManual}><Plus size={16}/>ثبت سند دستی</button></div><EntryList entries={filteredEntries} expanded={expanded} setExpanded={setExpanded} onCorrect={openCorrect}/></section>}

   {tab==="aging"&&aging&&<section className="cf-panel"><div className="cf-panel-head"><div><h2>سن بدهی تأمین‌کنندگان</h2><p>مانده بدهی به تفکیک بازه سررسید تا تاریخ {fmt(aging.as_of)}.</p></div>{exportGroup(base+"/reports/aging/",asOfParams)}</div>
    {aging.suppliers.length?<div className="cf-table-wrap"><table className="cf-table"><thead><tr><th>تأمین‌کننده</th><th>مانده کل</th><th>سررسیدنشده</th><th>۱ تا ۳۰ روز</th><th>۳۱ تا ۶۰ روز</th><th>۶۱ تا ۹۰ روز</th><th>بیش از ۹۰ روز</th><th>بدون سند</th></tr></thead><tbody>{aging.suppliers.map(s=><tr key={s.party_id}><td><b>{s.party_label}</b></td><td>{money(Number(s.outstanding))}</td><td>{money(Number(s.current))}</td><td>{money(Number(s.days_1_30))}</td><td>{money(Number(s.days_31_60))}</td><td>{money(Number(s.days_61_90))}</td><td className={Number(s.over_90)>0?"cf-negative-text":""}>{money(Number(s.over_90))}</td><td>{money(Number(s.unallocated))}</td></tr>)}
     <tr className="cf-total-row"><td><b>جمع</b></td><td>{money(Number(aging.totals.outstanding))}</td><td>{money(Number(aging.totals.current))}</td><td>{money(Number(aging.totals.days_1_30))}</td><td>{money(Number(aging.totals.days_31_60))}</td><td>{money(Number(aging.totals.days_61_90))}</td><td>{money(Number(aging.totals.over_90))}</td><td>{money(Number(aging.totals.unallocated))}</td></tr></tbody></table></div>:<div className="cf-empty">بدهی بازی برای تأمین‌کنندگان وجود ندارد.</div>}</section>}

   {tab==="parties"&&<section className="cf-panel"><div className="cf-panel-head"><div><h2>مانده طرف حساب‌ها</h2><p>بدهی تأمین‌کنندگان و مطالبات مشتریان بر اساس اسناد قطعی.</p></div></div><div className="cf-settlement-list">{partyBalances.map((party,i)=><article key={i}><div><b>{party.party_label}</b><small>{party.direction==="payable"?"بدهی به تأمین‌کننده":"طلب از مشتری"} · {partyLabels[party.party_type]||party.party_type}</small></div><strong>{money(Number(party.balance))}</strong><button className="cf-primary" onClick={()=>{setForm({...initialForm,direction:party.direction,party_type:party.party_type as SettlementForm["party_type"],party_id:party.party_id?String(party.party_id):"",party_label:party.party_label});setModal(true);}}>{party.direction==="payable"?"ثبت پرداخت":"ثبت دریافت"}</button></article>)}{!partyBalances.length&&<div className="cf-empty">مانده باز برای طرف حساب‌ها وجود ندارد.</div>}</div></section>}

   {tab==="settlements"&&<section className="cf-panel"><div className="cf-panel-head"><div><h2>دریافت و پرداخت</h2><p>تسویه به‌صورت سند دوطرفه در دفتر روزنامه ثبت می‌شود.</p></div><button className="cf-primary" onClick={()=>setModal(true)}><Plus size={16}/>ثبت تسویه</button></div><div className="cf-settlement-list">{settlements.map(s=><article key={s.id}><div><b>{s.party_label}</b><small>{s.direction==="payable"?"پرداخت به طرف حساب":"دریافت از طرف حساب"} · {fmt(s.settled_at)}</small></div><strong>{money(Number(s.amount))}</strong><span>{s.payment_method==="cash"?"نقدی":s.payment_method==="bank"?"انتقال بانکی":s.payment_method==="card"?"کارت‌خوان":"سایر"}</span></article>)}{!settlements.length&&<div className="cf-empty">هنوز تسویه‌ای ثبت نشده است.</div>}</div></section>}

   {tab==="periods"&&<section className="cf-panel"><div className="cf-panel-head"><div><h2>دوره‌های مالی</h2><p>بستن دوره سند اختتامیه صادر می‌کند و بازگشایی آن نیازمند دلیل است.</p></div><button className="cf-primary" onClick={()=>setPeriodModal({name:"",start_date:"",end_date:""})}><Plus size={16}/>دوره جدید</button></div>
    {periods.length?<div className="cf-period-list">{periods.map(p=><article key={p.id}>
     <div className="cf-period-main"><div><b>{p.name}</b><span className={"cf-period-status "+p.status}>{p.status==="open"?"باز":"بسته‌شده"}</span></div><small>{fmt(p.start_date)} تا {fmt(p.end_date)}</small>{p.status==="closed"&&p.closed_at&&<small>بسته‌شده در {fmt(p.closed_at)}{p.closed_by_name?" توسط "+p.closed_by_name:""}</small>}{p.reopened_at&&<small>بازگشایی‌شده در {fmt(p.reopened_at)}{p.reopened_by_name?" توسط "+p.reopened_by_name:""}{p.reopen_reason?" · دلیل: "+p.reopen_reason:""}</small>}</div>
     <div className="cf-period-actions">{p.status==="open"?<button className="cf-secondary" onClick={()=>void closePeriod(p)}><Lock size={14}/>بستن دوره</button>:<button className="cf-secondary" onClick={()=>{setReopenTarget(p);setReopenReason("");}}><LockOpen size={14}/>بازگشایی دوره</button>}</div>
    </article>)}</div>:<div className="cf-empty">هنوز دوره مالی ثبت نشده است.</div>}</section>}

   {tab==="accounts"&&<section className="cf-panel"><div className="cf-panel-head"><div><h2>سرفصل‌های حساب</h2><p>سرفصل‌های سیستمی فقط‌خواندنی هستند؛ سرفصل دارای سند قابل حذف نیست و غیرفعال می‌شود.</p></div><button className="cf-primary" onClick={()=>setAccountModal({id:null,code:"",name:"",account_type:"expense",is_active:true})}><Plus size={16}/>سرفصل جدید</button></div>
    <div className="cf-table-wrap"><table className="cf-table"><thead><tr><th>کد</th><th>نام</th><th>نوع</th><th>وضعیت</th><th>عملیات</th></tr></thead><tbody>{accountDefs.map(a=><tr key={a.id}><td>{a.code}</td><td><b>{a.name}</b>{a.is_system&&<span className="cf-system-badge">سیستمی</span>}</td><td>{typeLabels[a.account_type]||a.account_type}</td><td><span className={"cf-account-state "+(a.is_active?"active":"inactive")}>{a.is_active?"فعال":"غیرفعال"}</span></td><td><div className="cf-row-actions">{!a.is_system&&a.is_active&&<button onClick={()=>setAccountModal({id:a.id,code:a.code,name:a.name,account_type:a.account_type as AccountForm["account_type"],is_active:a.is_active})}><Pencil size={14}/>ویرایش</button>}{!a.is_system&&<button className={a.is_active?"danger":""} onClick={()=>void toggleAccount(a)}>{a.is_active?<><Trash2 size={14}/>غیرفعال/حذف</>:<><RotateCcw size={14}/>فعال‌سازی</>}</button>}{a.is_system&&<span className="cf-locked"><Lock size={13}/>فقط‌خواندنی</span>}</div></td></tr>)}</tbody></table></div></section>}
  </>}

  {modal&&<div className="cf-overlay" onMouseDown={e=>{if(e.target===e.currentTarget)setModal(false);}}><section className="cf-modal"><header><div><span className="cf-eyebrow">NEW SETTLEMENT</span><h2>ثبت دریافت یا پرداخت</h2></div><button onClick={()=>setModal(false)}><X/></button></header>
   <label>نوع عملیات<select value={form.direction} onChange={e=>setForm({...form,direction:e.target.value as SettlementForm["direction"],party_type:e.target.value==="payable"?"supplier":"customer"})}><option value="payable">پرداخت به تأمین‌کننده</option><option value="receivable">دریافت از مشتری</option></select></label>
   <label>نام طرف حساب<input value={form.party_label} onChange={e=>setForm({...form,party_label:e.target.value})} placeholder="نام شخص یا شرکت"/></label>
   <div className="cf-form-grid"><label>شناسه طرف حساب (اختیاری)<input inputMode="numeric" value={form.party_id} onChange={e=>setForm({...form,party_id:e.target.value})} placeholder="شناسه در سامانه"/></label><label>مبلغ (تومان)<input inputMode="decimal" value={form.amount} onChange={e=>setForm({...form,amount:e.target.value})} placeholder="۰"/></label></div>
   <label>روش پرداخت<select value={form.payment_method} onChange={e=>setForm({...form,payment_method:e.target.value as SettlementForm["payment_method"]})}><option value="bank">انتقال بانکی</option><option value="cash">نقدی</option><option value="card">کارت‌خوان</option><option value="other">سایر</option></select></label>
   <label>شماره پیگیری<input value={form.reference} onChange={e=>setForm({...form,reference:e.target.value})} placeholder="اختیاری"/></label><label>توضیحات<textarea rows={2} value={form.note} onChange={e=>setForm({...form,note:e.target.value})}/></label>
   <footer><button className="cf-secondary" onClick={()=>setModal(false)}>انصراف</button><button className="cf-primary" disabled={saving} onClick={()=>void submitSettlement()}>{saving?"در حال ثبت…":"ثبت سند تسویه"}</button></footer>
  </section></div>}

  {manualOpen&&<div className="cf-overlay" onMouseDown={e=>{if(e.target===e.currentTarget&&!saving)setManualOpen(false);}}><section className="cf-modal cf-modal-wide"><header><div><span className="cf-eyebrow">{correctEntry?"CORRECT ENTRY":"MANUAL JOURNAL ENTRY"}</span><h2>{correctEntry?"اصلاح سند "+correctEntry.entry_number:"ثبت سند دستی"}</h2></div><button onClick={()=>{if(!saving)setManualOpen(false);}}><X/></button></header>
   {correctEntry&&<p className="cf-modal-note">با ثبت این فرم، سند قبلی برگشت می‌خورد و سند اصلاحی جدید ثبت می‌شود.</p>}
   <div className="cf-form-grid"><label>تاریخ سند<input type="date" value={manualForm.entry_date} onChange={e=>setManualForm({...manualForm,entry_date:e.target.value})}/></label><label>شرح سند<input value={manualForm.memo} onChange={e=>setManualForm({...manualForm,memo:e.target.value})} placeholder="مثلاً اصلاح هزینه اجاره"/></label></div>
   {correctEntry&&<label>دلیل اصلاح<input value={correctReason} onChange={e=>setCorrectReason(e.target.value)} placeholder="دلیل اصلاح سند الزامی است"/></label>}
   <div className="cf-manual-lines">
    <div className="cf-manual-head"><span>حساب</span><span>توضیح</span><span>بدهکار</span><span>بستانکار</span><span/></div>
    {manualForm.lines.map((line,index)=><div className="cf-manual-row" key={index}>
     <select value={line.account} onChange={e=>updateManualLine(index,{account:e.target.value})} aria-label={"حساب ردیف "+(index+1)}><option value="">انتخاب حساب</option>{activeDefs.map(a=><option key={a.code} value={a.code}>{a.code} · {a.name}</option>)}</select>
     <input value={line.description} onChange={e=>updateManualLine(index,{description:e.target.value})} placeholder="اختیاری" aria-label={"توضیح ردیف "+(index+1)}/>
     <input inputMode="decimal" value={line.debit} onChange={e=>updateManualLine(index,{debit:e.target.value,credit:e.target.value?"":line.credit})} placeholder="۰" aria-label={"بدهکار ردیف "+(index+1)}/>
     <input inputMode="decimal" value={line.credit} onChange={e=>updateManualLine(index,{credit:e.target.value,debit:e.target.value?"":line.debit})} placeholder="۰" aria-label={"بستانکار ردیف "+(index+1)}/>
     <button type="button" onClick={()=>setManualForm({...manualForm,lines:manualForm.lines.length>1?manualForm.lines.filter((_,i)=>i!==index):[emptyManualLine()]})} aria-label="حذف ردیف"><X size={15}/></button>
    </div>)}
    <button type="button" className="cf-add-line" onClick={()=>setManualForm({...manualForm,lines:[...manualForm.lines,emptyManualLine()]})}><Plus size={14}/>افزودن ردیف</button>
   </div>
   <div className={"cf-manual-totals "+(Math.abs(manualTotals.debit-manualTotals.credit)<0.005?"ok":"bad")}><span>جمع بدهکار: <b>{money(manualTotals.debit)}</b></span><span>جمع بستانکار: <b>{money(manualTotals.credit)}</b></span><span>{Math.abs(manualTotals.debit-manualTotals.credit)<0.005?"سند تراز است.":"اختلاف: "+money(Math.abs(manualTotals.debit-manualTotals.credit))}</span></div>
   <footer><button className="cf-secondary" onClick={()=>{if(!saving)setManualOpen(false);}}>انصراف</button><button className="cf-primary" disabled={saving} onClick={()=>void saveManual()}>{saving?"در حال ثبت…":correctEntry?"ثبت سند اصلاحی":"ثبت سند"}</button></footer>
  </section></div>}

  {accountModal&&<div className="cf-overlay" onMouseDown={e=>{if(e.target===e.currentTarget&&!saving)setAccountModal(null);}}><section className="cf-modal"><header><div><span className="cf-eyebrow">LEDGER ACCOUNT</span><h2>{accountModal.id?"ویرایش سرفصل حساب":"سرفصل حساب جدید"}</h2></div><button onClick={()=>{if(!saving)setAccountModal(null);}}><X/></button></header>
   <div className="cf-form-grid"><label>کد سرفصل<input value={accountModal.code} onChange={e=>setAccountModal({...accountModal,code:e.target.value})} placeholder="مثلاً 6100"/></label><label>نوع حساب<select value={accountModal.account_type} onChange={e=>setAccountModal({...accountModal,account_type:e.target.value as AccountForm["account_type"]})}>{Object.entries(typeLabels).map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label></div>
   <label>نام سرفصل<input value={accountModal.name} onChange={e=>setAccountModal({...accountModal,name:e.target.value})} placeholder="مثلاً هزینه تبلیغات"/></label>
   <label className="cf-check"><input type="checkbox" checked={accountModal.is_active} onChange={e=>setAccountModal({...accountModal,is_active:e.target.checked})}/>سرفصل فعال باشد</label>
   <footer><button className="cf-secondary" onClick={()=>{if(!saving)setAccountModal(null);}}>انصراف</button><button className="cf-primary" disabled={saving} onClick={()=>void saveAccount()}>{saving?"در حال ثبت…":"ذخیره سرفصل"}</button></footer>
  </section></div>}

  {periodModal&&<div className="cf-overlay" onMouseDown={e=>{if(e.target===e.currentTarget&&!saving)setPeriodModal(null);}}><section className="cf-modal"><header><div><span className="cf-eyebrow">FISCAL PERIOD</span><h2>دوره مالی جدید</h2></div><button onClick={()=>{if(!saving)setPeriodModal(null);}}><X/></button></header>
   <label>نام دوره<input value={periodModal.name} onChange={e=>setPeriodModal({...periodModal,name:e.target.value})} placeholder="مثلاً دی ۱۴۰۵"/></label>
   <div className="cf-form-grid"><label>تاریخ شروع<input type="date" value={periodModal.start_date} onChange={e=>setPeriodModal({...periodModal,start_date:e.target.value})}/></label><label>تاریخ پایان<input type="date" value={periodModal.end_date} onChange={e=>setPeriodModal({...periodModal,end_date:e.target.value})}/></label></div>
   <p className="cf-modal-note">بازه دوره نباید با دوره مالی دیگری هم‌پوشانی داشته باشد.</p>
   <footer><button className="cf-secondary" onClick={()=>{if(!saving)setPeriodModal(null);}}>انصراف</button><button className="cf-primary" disabled={saving} onClick={()=>void savePeriod()}>{saving?"در حال ثبت…":"ثبت دوره مالی"}</button></footer>
  </section></div>}

  {reopenTarget&&<div className="cf-overlay" onMouseDown={e=>{if(e.target===e.currentTarget&&!saving)setReopenTarget(null);}}><section className="cf-modal"><header><div><span className="cf-eyebrow">REOPEN PERIOD</span><h2>بازگشایی دوره {reopenTarget.name}</h2></div><button onClick={()=>{if(!saving)setReopenTarget(null);}}><X/></button></header>
   <label>دلیل بازگشایی<textarea rows={3} value={reopenReason} onChange={e=>setReopenReason(e.target.value)} placeholder="دلیل بازگشایی دوره الزامی است"/></label>
   <p className="cf-modal-note">اگر دوره مالی بسته‌شده بعدی وجود داشته باشد، بازگشایی این دوره ممکن نیست.</p>
   <footer><button className="cf-secondary" onClick={()=>{if(!saving)setReopenTarget(null);}}>انصراف</button><button className="cf-primary" disabled={saving} onClick={()=>void reopenPeriod()}>{saving?"در حال ثبت…":"بازگشایی دوره"}</button></footer>
  </section></div>}
 </main>;
}

function EntryList({entries,expanded,setExpanded,onCorrect}:{entries:Entry[];expanded:number|null;setExpanded:(id:number|null)=>void;onCorrect?:(entry:Entry)=>void}){
 if(!entries.length)return <div className="cf-empty">در این بازه سندی ثبت نشده است.</div>;
 return <div className="cf-entry-list">{entries.map(entry=><article key={entry.id} className="cf-entry"><button className="cf-entry-head" onClick={()=>setExpanded(expanded===entry.id?null:entry.id)}><div><b>{entry.entry_number}</b><span>{entry.memo}</span><small>{fmt(entry.entry_date)} · {sourceLabels[entry.source_type]||entry.source_type}</small></div><div><span className={"cf-entry-status "+entry.status}>{entry.status==="posted"?"قطعی":"معکوس‌شده"}</span><b>{money(entry.lines.reduce((n,l)=>n+Number(l.debit),0))}</b></div></button>{expanded===entry.id&&<div className="cf-lines"><table><thead><tr><th>حساب</th><th>شرح</th><th>بدهکار</th><th>بستانکار</th></tr></thead><tbody>{entry.lines.map(line=><tr key={line.id}><td>{line.account_code} · {line.account_name}</td><td>{line.description||line.party_label}</td><td>{Number(line.debit)?money(Number(line.debit)):"—"}</td><td>{Number(line.credit)?money(Number(line.credit)):"—"}</td></tr>)}</tbody></table>{onCorrect&&entry.source_type==="manual"&&entry.status==="posted"&&<div className="cf-entry-actions"><button className="cf-secondary" onClick={()=>onCorrect(entry)}><Pencil size={14}/>اصلاح سند دستی</button></div>}</div>}</article>)}</div>;
}
