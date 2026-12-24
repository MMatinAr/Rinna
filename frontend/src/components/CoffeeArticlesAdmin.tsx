import { useEffect, useRef, useState, type FormEvent } from "react";
import { AlignCenter, AlignRight, Bold, CheckCircle2, ChevronDown, Eye, FileImage, Heading2, Heading3, Italic, Link2, List, ListOrdered, Loader2, Pencil, Plus, Quote, Save, Search, Trash2, Underline, X } from "lucide-react";
import { cafeApiFetch, cafeApiGetAll, readApiError } from "../services/cafeApiClient";
import "./CoffeeArticlesAdmin.css";

type Article = {
  id:number; title:string; slug:string; category:string; excerpt:string; content_html:string;
  cover_image_url:string; seo_title:string; seo_description:string; focus_keyword:string;
  status:"draft"|"published"; published_at:string|null; created_at:string; updated_at:string; read_time:number;
};
type Draft = {
  title:string; slug:string; category:string; excerpt:string; content_html:string;
  seo_title:string; seo_description:string; focus_keyword:string; status:"draft"|"published";
};
const emptyDraft=():Draft=>({title:"",slug:"",category:"راهنمای خرید",excerpt:"",content_html:"<p><br></p>",seo_title:"",seo_description:"",focus_keyword:"",status:"draft"});
const fa=(n:number)=>new Intl.NumberFormat("fa-IR").format(n);
const slugify=(value:string)=>value.toLowerCase().trim().replace(/[^a-z0-9\s-]/g,"").replace(/[\s-]+/g,"-").replace(/^-|-$/g,"");
const endpoint="/admin/coffee-market/articles/";

export default function CoffeeArticlesAdmin(){
 const [articles,setArticles]=useState<Article[]>([]);
 const [draft,setDraft]=useState<Draft>(emptyDraft());
 const [editing,setEditing]=useState<number|null>(null);
 const [editorOpen,setEditorOpen]=useState(false);
 const [cover,setCover]=useState<File|null>(null);
 const [removeCover,setRemoveCover]=useState(false);
 const [preview,setPreview]=useState("");
 const [query,setQuery]=useState("");
 const [statusFilter,setStatusFilter]=useState("all");
 const [busy,setBusy]=useState(false);
 const [loading,setLoading]=useState(true);
 const [error,setError]=useState("");
 const [notice,setNotice]=useState("");
 const editor=useRef<HTMLDivElement>(null);
 const fileInput=useRef<HTMLInputElement>(null);

 const load=async()=>{
  setLoading(true);setError("");
  try{const rows=await cafeApiGetAll<Article>(endpoint);setArticles(rows);}
  catch(e){setError(e instanceof Error?e.message:"دریافت مقاله‌ها از سرور ناموفق بود.");}
  finally{setLoading(false);}
 };
 useEffect(()=>{void load();},[]);
 useEffect(()=>{if(editor.current)editor.current.innerHTML=draft.content_html||"<p><br></p>";},[editing]);
 useEffect(()=>{if(!cover){setPreview("");return;}const url=URL.createObjectURL(cover);setPreview(url);return()=>URL.revokeObjectURL(url);},[cover]);

 const setField=<K extends keyof Draft>(key:K,value:Draft[K])=>setDraft(current=>({...current,[key]:value}));
 const reset=()=>{setDraft(emptyDraft());setEditing(null);setEditorOpen(false);setCover(null);setRemoveCover(false);setPreview("");setNotice("");if(editor.current)editor.current.innerHTML="<p><br></p>";};
 const startNew=()=>{reset();setEditorOpen(true);setError("");};
 const edit=(article:Article)=>{
  setEditorOpen(true);
  setEditing(article.id);
  setDraft({title:article.title,slug:article.slug,category:article.category,excerpt:article.excerpt,content_html:article.content_html,seo_title:article.seo_title,seo_description:article.seo_description,focus_keyword:article.focus_keyword,status:article.status});
  setCover(null);setRemoveCover(false);setPreview(article.cover_image_url||"");setError("");setNotice("");
  window.setTimeout(()=>{if(editor.current)editor.current.innerHTML=article.content_html||"<p><br></p>";},0);
 };
 const command=(name:string,value?:string)=>{
  editor.current?.focus();
  document.execCommand(name,false,value);
  if(editor.current)setField("content_html",editor.current.innerHTML);
 };
 const addLink=()=>{
  const url=window.prompt("نشانی لینک را وارد کن (https://…)");
  if(!url)return;
  const safe=/^(https?:\/\/|mailto:|\/)/i.test(url.trim());
  if(!safe){setError("فقط لینک https، http یا نشانی داخلی مجاز است.");return;}
  command("createLink",url.trim());
 };
 const submit=async(event:FormEvent<HTMLFormElement>)=>{
  event.preventDefault();setError("");setNotice("");
  const html=editor.current?.innerHTML||draft.content_html;
  const plain=editor.current?.innerText.trim()||"";
  if(!draft.title.trim()||!draft.excerpt.trim()||!plain){setError("عنوان، خلاصه و متن مقاله الزامی هستند.");return;}
  const finalSlug=draft.slug.trim()||("article-"+Date.now());
  setBusy(true);
  try{
   const body=new FormData();
   Object.entries({...draft,slug:finalSlug,content_html:html}).forEach(([key,value])=>body.append(key,String(value)));
   if(cover)body.append("cover_image",cover);
   if(removeCover)body.append("clear_cover_image","true");
   const response=await cafeApiFetch(editing?endpoint+editing+"/":endpoint,{method:editing?"PATCH":"POST",body});
   if(!response.ok)throw new Error(await readApiError(response,"ذخیره مقاله ناموفق بود."));
   const saved=await response.json() as Article;
   setNotice(saved.status==="published"?"مقاله منتشر شد.":"پیش‌نویس مقاله ذخیره شد.");
   reset();await load();
  }catch(e){setError(e instanceof Error?e.message:"ذخیره مقاله ناموفق بود.");}
  finally{setBusy(false);}
 };
 const remove=async(article:Article)=>{
  if(!window.confirm("مقاله «"+article.title+"» برای همیشه حذف شود؟"))return;
  setBusy(true);setError("");setNotice("");
  try{const response=await cafeApiFetch(endpoint+article.id+"/",{method:"DELETE"});if(!response.ok)throw new Error(await readApiError(response,"حذف مقاله ناموفق بود."));setArticles(rows=>rows.filter(row=>row.id!==article.id));if(editing===article.id)reset();setNotice("مقاله حذف شد.");}
  catch(e){setError(e instanceof Error?e.message:"حذف مقاله ناموفق بود.");}
  finally{setBusy(false);}
 };
 const togglePublish=async(article:Article)=>{
  setBusy(true);setError("");setNotice("");
  try{const response=await cafeApiFetch(endpoint+article.id+"/",{method:"PATCH",headers:{"Content-Type":"application/json"},body:JSON.stringify({status:article.status==="published"?"draft":"published"})});if(!response.ok)throw new Error(await readApiError(response,"تغییر وضعیت انتشار ناموفق بود."));const saved=await response.json() as Article;setArticles(rows=>rows.map(row=>row.id===saved.id?saved:row));setNotice(saved.status==="published"?"مقاله منتشر شد.":"مقاله به پیش‌نویس برگشت.");}
  catch(e){setError(e instanceof Error?e.message:"تغییر وضعیت ناموفق بود.");}
  finally{setBusy(false);}
 };
 const filtered=articles.filter(article=>(statusFilter==="all"||article.status===statusFilter)&&[article.title,article.category,article.slug].join(" ").toLowerCase().includes(query.toLowerCase()));
 const seoTitle=draft.seo_title||draft.title;
 const seoDescription=draft.seo_description||draft.excerpt;
 const seoScore=[!!draft.title,!!draft.slug,!!draft.excerpt,!!draft.focus_keyword,!!draft.seo_title,!!draft.seo_description,!!cover||!!preview,!!(editor.current?.innerText||"").trim()].filter(Boolean).length;
 return <div className="rinna-articles-admin" dir="rtl">
  <header className="raa-heading"><div><span className="raa-eyebrow">RINNA COFFEE JOURNAL / CMS</span><h2>مدیریت مجله قهوه</h2><p>مقاله‌ها، محتوای تحریریه و اطلاعات موتورهای جست‌وجو را از اینجا کنترل کن.</p></div><button className="raa-primary" onClick={startNew}><Plus size={17}/> مقاله جدید</button></header>
  {(error||notice)&&<div className={error?"raa-alert":"raa-notice"} role={error?"alert":"status"}>{error||notice}<button onClick={()=>{setError("");setNotice("");}}><X size={15}/></button></div>}
  <div className="raa-stats"><div><span>کل مقاله‌ها</span><b>{fa(articles.length)}</b></div><div><span>منتشرشده</span><b>{fa(articles.filter(a=>a.status==="published").length)}</b></div><div><span>پیش‌نویس</span><b>{fa(articles.filter(a=>a.status==="draft").length)}</b></div></div>
  {editorOpen?<form className="raa-editor-layout" onSubmit={submit}>
   <section className="raa-editor-main">
    <div className="raa-editor-top"><div><b>{editing?"ویرایش مقاله":"ساخت مقاله جدید"}</b><small>محتوای مقاله و تنظیمات انتشار</small></div><button type="button" className="raa-close" onClick={reset}><X size={17}/></button></div>
    <label className="raa-field">عنوان مقاله<input value={draft.title} onChange={e=>{setField("title",e.target.value);if(!editing&&!draft.slug)setField("slug",slugify(e.target.value));}} placeholder="عنوان روشن و جذاب مقاله"/></label>
    <div className="raa-two-cols"><label className="raa-field">نشانی مقاله (Slug)<input dir="ltr" value={draft.slug} onChange={e=>setField("slug",slugify(e.target.value))} placeholder="coffee-brewing-guide"/></label><label className="raa-field">دسته‌بندی<input value={draft.category} onChange={e=>setField("category",e.target.value)} placeholder="راهنمای خرید"/></label></div>
    <label className="raa-field">خلاصه / توضیح کوتاه<textarea rows={2} maxLength={320} value={draft.excerpt} onChange={e=>setField("excerpt",e.target.value)} placeholder="خلاصه‌ای که در فهرست مقاله‌ها و نتایج جست‌وجو نمایش داده می‌شود."/></label>
    <div className="raa-editor-label"><b>متن مقاله</b><span>برای ساختاردهی محتوا از ابزارهای ویرایش استفاده کن.</span></div>
    <div className="raa-toolbar" role="toolbar" aria-label="ابزارهای ویرایش متن">
     <button type="button" title="پاراگراف" onClick={()=>command("formatBlock","p")}><AlignRight size={16}/></button>
     <button type="button" title="هدینگ ۲" onClick={()=>command("formatBlock","h2")}><Heading2 size={17}/></button>
     <button type="button" title="هدینگ ۳" onClick={()=>command("formatBlock","h3")}><Heading3 size={17}/></button>
     <i/>
     <button type="button" title="پررنگ" onClick={()=>command("bold")}><Bold size={16}/></button>
     <button type="button" title="ایتالیک" onClick={()=>command("italic")}><Italic size={16}/></button>
     <button type="button" title="زیرخط" onClick={()=>command("underline")}><Underline size={16}/></button>
     <i/>
     <button type="button" title="لینک" onClick={addLink}><Link2 size={16}/></button>
     <button type="button" title="فهرست نقطه‌ای" onClick={()=>command("insertUnorderedList")}><List size={17}/></button>
     <button type="button" title="فهرست شماره‌ای" onClick={()=>command("insertOrderedList")}><ListOrdered size={17}/></button>
     <button type="button" title="نقل‌قول" onClick={()=>command("formatBlock","blockquote")}><Quote size={16}/></button>
    </div>
    <div ref={editor} className="raa-rich-editor" contentEditable suppressContentEditableWarning role="textbox" aria-multiline="true" aria-label="متن مقاله" onInput={e=>setField("content_html",e.currentTarget.innerHTML)} data-placeholder="نوشتن مقاله را از اینجا شروع کن…"/>
    <div className="raa-editor-help">ساختار پیشنهادی: یک H1 برای عنوان اصلی صفحه، سپس H2 برای بخش‌های اصلی و H3 برای زیرعنوان‌ها. عنوان صفحه به‌صورت خودکار H1 است.</div>
    <div className="raa-form-actions"><button className="raa-primary" type="submit" disabled={busy}>{busy?<Loader2 className="raa-spin" size={16}/>:<Save size={16}/>} ذخیره {draft.status==="published"?"و انتشار":"پیش‌نویس"}</button><button type="button" className="raa-secondary" onClick={reset}>انصراف</button></div>
   </section>
   <aside className="raa-editor-side">
    <section className="raa-side-card"><h3>انتشار</h3><label className="raa-field">وضعیت مقاله<select value={draft.status} onChange={e=>setField("status",e.target.value as Draft["status"])}><option value="draft">پیش‌نویس</option><option value="published">منتشرشده</option></select></label><p className="raa-muted">پیش‌نویس‌ها در سایت عمومی نمایش داده نمی‌شوند.</p><button className="raa-primary raa-full" type="submit" disabled={busy}><Save size={15}/>{draft.status==="published"?"انتشار مقاله":"ذخیره پیش‌نویس"}</button></section>
    <section className="raa-side-card"><h3>تصویر شاخص</h3><button type="button" className="raa-image-picker" onClick={()=>fileInput.current?.click()}>{preview?<img src={preview} alt="پیش‌نمایش تصویر مقاله"/>:<><FileImage size={26}/><b>انتخاب تصویر</b><small>JPG، PNG یا WebP</small></>}</button><input ref={fileInput} hidden type="file" accept="image/png,image/jpeg,image/webp" onChange={e=>{setCover(e.target.files?.[0]||null);setRemoveCover(false);}}/>{preview&&<button type="button" className="raa-remove-image" onClick={()=>{setCover(null);setPreview("");setRemoveCover(true);}}>حذف تصویر انتخاب‌شده</button>}</section>
    <section className="raa-side-card"><div className="raa-seo-head"><h3>بهینه‌سازی SEO</h3><span>{fa(Math.round(seoScore/8*100))}/۱۰۰</span></div><div className="raa-seo-meter"><span style={{width:(seoScore/8*100)+"%"}}/></div><label className="raa-field">کلمه کلیدی اصلی<input value={draft.focus_keyword} onChange={e=>setField("focus_keyword",e.target.value)} placeholder="مثلاً آسیاب قهوه"/></label><label className="raa-field">عنوان SEO<input maxLength={220} value={draft.seo_title} onChange={e=>setField("seo_title",e.target.value)} placeholder="در صورت خالی بودن، عنوان مقاله"/></label><small className="raa-count">{fa(seoTitle.length)} / ۶۰ نویسه پیشنهادی</small><label className="raa-field">توضیحات متا<textarea rows={3} maxLength={320} value={draft.seo_description} onChange={e=>setField("seo_description",e.target.value)} placeholder="توضیح مختصر و جذاب برای موتور جست‌وجو"/></label><small className="raa-count">{fa(seoDescription.length)} / ۱۶۰ نویسه پیشنهادی</small><div className="raa-seo-preview"><small>پیش‌نمایش نتیجه جست‌وجو</small><b>{seoTitle||"عنوان مقاله"}</b><span>rinna.ir › coffeeMarket › articles › {draft.slug||"article-slug"}</span><p>{seoDescription||"توضیحات متای مقاله اینجا نمایش داده می‌شود."}</p></div></section>
   </aside>
  </form>:null}
  <section className="raa-list-card"><div className="raa-list-head"><div><h3>فهرست مقاله‌ها</h3><p>مقاله‌های منتشرشده و پیش‌نویس‌ها</p></div><div className="raa-list-controls"><div className="raa-search"><Search size={15}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="جست‌وجوی مقاله…"/></div><select value={statusFilter} onChange={e=>setStatusFilter(e.target.value)}><option value="all">همه وضعیت‌ها</option><option value="published">منتشرشده</option><option value="draft">پیش‌نویس</option></select></div></div>
   {loading?<div className="raa-empty"><Loader2 className="raa-spin"/> در حال دریافت مقاله‌ها…</div>:filtered.length?<div className="raa-article-list">{filtered.map(article=><article className="raa-article-row" key={article.id}>{article.cover_image_url?<img src={article.cover_image_url} alt=""/>:<div className="raa-article-placeholder"><FileImage size={22}/></div>}<div className="raa-article-info"><b>{article.title}</b><span>{article.category||"بدون دسته‌بندی"} · {fa(article.read_time)} دقیقه مطالعه</span><small dir="ltr">{article.slug}</small></div><span className={article.status==="published"?"raa-status-published":"raa-status-draft"}>{article.status==="published"?"منتشرشده":"پیش‌نویس"}</span><div className="raa-row-actions"><button title="ویرایش" onClick={()=>edit(article)}><Pencil size={15}/></button><button title={article.status==="published"?"بازگشت به پیش‌نویس":"انتشار"} onClick={()=>void togglePublish(article)} disabled={busy}><Eye size={15}/></button><button title="حذف" onClick={()=>void remove(article)} disabled={busy}><Trash2 size={15}/></button>{article.status==="published"&&<a href={"/coffeeMarket/articles/"+article.slug} target="_blank" rel="noreferrer">مشاهده</a>}</div></article>)}</div>:<div className="raa-empty"><FileImage size={26}/><b>مقاله‌ای پیدا نشد</b><span>{query?"عبارت جست‌وجو یا فیلتر وضعیت را تغییر بده.":"اولین مقاله مجله CoffeeMarket را ایجاد کن."}</span><button className="raa-secondary" onClick={startNew}><Plus size={15}/> افزودن مقاله</button></div>}
  </section>
 </div>;
}
