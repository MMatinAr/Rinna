import { useEffect, useMemo, useState, type Dispatch, type ReactNode, type SetStateAction } from "react";
import {
  Utensils, Plus, Package, Search, Pencil, Trash2, CheckCircle2, BookOpen,
  SlidersHorizontal, X, Coffee, ShoppingBag, ChevronDown,
  Check, AlertTriangle, Layers3, Power, Copy, ImagePlus, RefreshCw
} from "lucide-react";
import { cafeCategories, cafeStarterCatalog, type CafeAddon, type CafeIngredient, type CafeMenuItem } from "../data/cafeCatalog";
import { cafeApiFetch, cafeApiGetAll, getBackendAuthSession } from "../services/cafeApiClient";
import {
  archiveCafeAddon, archiveCafeProduct, bulkUpdateCafeProducts, createCafeCategory, fetchCafeCategories,
  syncCafeRecipes, updateCafeAddonStatus, updateCafeProductStatus, type BackendCategoryRow
} from "../services/cafeOperationsApi";
import "./CafeMenuManagement.css";

type StockItem = { id?: string; name: string; unit: string; qty: number; min: number; unitPrice?: number };
type Tab = "products" | "addons" | "materials";
type SelectOption = { label: string; value: string; description?: string };

const money = (value: number) => new Intl.NumberFormat("fa-IR").format(Math.round(value)) + " تومان";
const number = (value: number) => new Intl.NumberFormat("fa-IR").format(value);
const unitLabel: Record<string, string> = { g: "گرم", ml: "میلی‌لیتر", عدد: "عدد", کیلوگرم: "کیلوگرم", لیتر: "لیتر" };
const normalizedMaterialName = (value: string) => value.trim().toLocaleLowerCase("fa-IR").replace(/\s+/g, " ");
const recipeUnitForStock = (item: StockItem) => {
  const unit = item.unit.trim().toLocaleLowerCase("fa-IR");
  if (unit === "لیتر" || unit === "l" || unit === "liter") return "ml";
  if (unit === "کیلوگرم" || unit === "kg" || unit === "کیلو") return "g";
  if (unit === "گرم" || unit === "g") return "g";
  if (unit === "میلی‌لیتر" || unit === "میلی لیتر" || unit === "ml") return "ml";
  if (unit === "عدد" || unit === "بطری" || unit === "بسته") return "عدد";
  return item.unit;
};
const recipeUnitPrice = (item: StockItem, recipeUnit: string) => {
  const price = Number(item.unitPrice || 0);
  const stockUnit = item.unit.trim().toLocaleLowerCase("fa-IR");
  if ((stockUnit === "لیتر" || stockUnit === "l" || stockUnit === "liter") && recipeUnit === "ml") return price / 1000;
  if ((stockUnit === "کیلوگرم" || stockUnit === "kg" || stockUnit === "کیلو") && recipeUnit === "g") return price / 1000;
  if ((stockUnit === "گرم" || stockUnit === "g") && (recipeUnit === "کیلوگرم" || recipeUnit === "kg" || recipeUnit === "کیلو")) return price * 1000;
  if ((stockUnit === "میلی‌لیتر" || stockUnit === "میلی لیتر" || stockUnit === "ml") && (recipeUnit === "لیتر" || recipeUnit === "l")) return price * 1000;
  return price;
};
const guessRecipeUnit = (name: string) => {
  const value = name.toLocaleLowerCase("fa-IR");
  if (value.includes("شیر") || value.includes("آب") || value.includes("سیروپ") || value.includes("سس")) return "ml";
  if (value.includes("قهوه") || value.includes("دانه") || value.includes("پودر") || value.includes("شکر") || value.includes("آرد")) return "g";
  return "عدد";
};


function Select({ value, options, onChange, placeholder = "انتخاب کنید" }: { value: string; options: SelectOption[]; onChange: (value: string) => void; placeholder?: string }) {
  const [open, setOpen] = useState(false);
  const selected = options.find(option => option.value === value);
  return <div className="cm-select">
    <button type="button" className={"cm-select-trigger" + (open ? " is-open" : "")} onClick={() => setOpen(v => !v)} aria-expanded={open}>
      <span>{selected?.label || placeholder}</span><ChevronDown size={16}/>
    </button>
    {open && <><button type="button" className="cm-select-away" aria-label="بستن فهرست" onClick={() => setOpen(false)}/><div className="cm-select-menu">
      {options.map(option => <button type="button" key={option.value} className={"cm-select-option" + (option.value === value ? " selected" : "")} onClick={() => { onChange(option.value); setOpen(false); }}>
        <span><b>{option.label}</b>{option.description && <small>{option.description}</small>}</span>{option.value === value && <Check size={15}/>}
      </button>)}
    </div></>}
  </div>;
}

function RecipeEditor({ title, name, setName, ingredients, setIngredients, inventory, addons, selectedAddonIds, setSelectedAddonIds, price, setPrice, category, setCategory, categoryOptions, needsReview, recipeSourceSheet, active, setActive, description, setDescription, imageUrl, setImageUrl, onClose, onSave, isAddon = false, saleUnit = "عدد", setSaleUnit, profitMultiplier = 2.8, setProfitMultiplier }: {
  title: string; name: string; setName: (v: string) => void; ingredients: CafeIngredient[]; setIngredients: (v: CafeIngredient[]) => void;
  inventory: StockItem[]; addons: CafeAddon[]; selectedAddonIds: string[]; setSelectedAddonIds: (v: string[]) => void;
  price: number; setPrice: (v: number) => void; category: string; setCategory: (v: string) => void; categoryOptions: string[];
  needsReview: boolean; recipeSourceSheet?: string;
  active: boolean; setActive: (v: boolean) => void; description: string; setDescription: (v: string) => void;
  imageUrl?: string; setImageUrl?: (v: string | undefined) => void;
  onClose: () => void; onSave: (recipeReviewed?: boolean, multiplier?: number) => void; isAddon?: boolean;
  saleUnit?: string; setSaleUnit?: (v: string) => void; profitMultiplier?: number; setProfitMultiplier?: (v: number) => void;
}) {
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [materialSearch, setMaterialSearch] = useState("");
  const [materialOpen, setMaterialOpen] = useState(false);
  const [recipeReviewed, setRecipeReviewed] = useState(!needsReview);
  const [priceManuallyEdited, setPriceManuallyEdited] = useState(price > 0);
  const [expandedIndex, setExpandedIndex] = useState<number | null>(null);
  const [newMaterialIndex, setNewMaterialIndex] = useState<number | null>(null);
  const [newStockUnit, setNewStockUnit] = useState("لیتر");
  const [purchaseQuantity, setPurchaseQuantity] = useState("1");
  const [purchaseTotal, setPurchaseTotal] = useState("");
  const [imageProcessing, setImageProcessing] = useState(false);
  const processProductImage = (file?: File) => {
    if (!file || !setImageUrl) return;
    if (!file.type.startsWith("image/")) return;
    setImageProcessing(true);
    const objectUrl = URL.createObjectURL(file);
    const image = new Image();
    image.onload = () => {
      const max = 1200;
      const scale = Math.min(1, max / Math.max(image.width, image.height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(image.width * scale));
      canvas.height = Math.max(1, Math.round(image.height * scale));
      const context = canvas.getContext("2d");
      if (!context) { URL.revokeObjectURL(objectUrl); setImageProcessing(false); return; }
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
      canvas.toBlob(blob => {
        URL.revokeObjectURL(objectUrl);
        if (!blob) { setImageProcessing(false); return; }
        const reader = new FileReader();
        reader.onload = () => { setImageUrl(String(reader.result)); setImageProcessing(false); };
        reader.onerror = () => setImageProcessing(false);
        reader.readAsDataURL(blob);
      }, "image/webp", 0.82);
    };
    image.onerror = () => { URL.revokeObjectURL(objectUrl); setImageProcessing(false); };
    image.src = objectUrl;
  };
  const cost = ingredients.reduce((sum, entry) => sum + entry.amount * entry.unitCost, 0);
  const attachedAddonsTotal = isAddon ? 0 : addons.filter(addon => selectedAddonIds.includes(addon.id)).reduce((sum, addon) => sum + addon.price, 0);
  const suggestedPrice = Math.round(cost * Math.max(0, profitMultiplier) / 1000) * 1000 + attachedAddonsTotal;
  useEffect(() => { if (!priceManuallyEdited) setPrice(Math.max(0, suggestedPrice - attachedAddonsTotal)); }, [suggestedPrice, priceManuallyEdited]);
  const filteredStock = inventory.filter(item => item.name.toLocaleLowerCase("fa-IR").includes(materialSearch.toLocaleLowerCase("fa-IR")));
  const patch = (index: number, patchValue: Partial<CafeIngredient>) => setIngredients(ingredients.map((entry, i) => i === index ? { ...entry, ...patchValue } : entry));
  const addIngredient = () => { const next = [...ingredients, { name: "", amount: 1, unit: "g", unitCost: 0 }]; setIngredients(next); setExpandedIndex(next.length - 1); setNewMaterialIndex(null); };
  const updateMaterialName = (index: number, value: string) => {
    const match = inventory.find(item => normalizedMaterialName(item.name) === normalizedMaterialName(value));
    if (match) { const unit = recipeUnitForStock(match); patch(index, { name: value, inventoryItemId: match.id, unit, unitCost: recipeUnitPrice(match, unit) }); }
    else patch(index, { name: value, inventoryItemId: undefined, unit: guessRecipeUnit(value), unitCost: 0 });
  };
  const addStockMaterial = (index: number, item: StockItem) => { const unit = recipeUnitForStock(item); patch(index, { name: item.name, unit, inventoryItemId: item.id, unitCost: recipeUnitPrice(item, unit) }); setExpandedIndex(index); setMaterialSearch(""); setNewMaterialIndex(null); };
  const createMaterialPrice = () => {
    if (newMaterialIndex === null) return;
    const qty = Number(purchaseQuantity), total = Number(purchaseTotal);
    if (!(ingredients[newMaterialIndex]?.name.trim()) || !(qty > 0) || !(total >= 0) || !Number.isFinite(qty) || !Number.isFinite(total)) return;
    const unit = newStockUnit === "کیلوگرم" ? "g" : newStockUnit === "لیتر" ? "ml" : newStockUnit === "گرم" ? "g" : newStockUnit === "میلی‌لیتر" ? "ml" : "عدد";
    const unitCost = total / (qty * (newStockUnit === "کیلوگرم" || newStockUnit === "لیتر" ? 1000 : 1));
    patch(newMaterialIndex, { unit, unitCost, inventoryUnit: newStockUnit, inventoryPurchaseQty: qty, inventoryPurchaseTotal: total, inventoryItemId: undefined });
    setNewMaterialIndex(null);
    setExpandedIndex(null);
  };
  const goTo = (target: 1 | 2 | 3) => {
    if (target > 1 && !name.trim()) { setStep(1); return; }
    setStep(target);
  };
  return <div className="cm-overlay" onMouseDown={onClose}>
    <section className="cm-editor cm-wizard-editor" onMouseDown={event => event.stopPropagation()} role="dialog" aria-modal="true" aria-label={title}>
      <header className="cm-editor-head"><div><span className="cm-kicker">{isAddon ? "ADD-ON SETUP" : "MENU ITEM SETUP"}</span><h2>{title}</h2><p>سه مرحله کوتاه؛ هر زمان خواستی می‌توانی بین مراحل جابه‌جا شوی.</p></div><button className="cm-icon-button" onClick={onClose} aria-label="بستن"><X/></button></header>
      <nav className="cm-wizard-steps" aria-label="مراحل ثبت">
        {[{n:1,label:"مشخصات"},{n:2,label:"رسپی و مواد اولیه"},{n:3,label:"قیمت و انتشار"}].map(item => <button type="button" key={item.n} className={step === item.n ? "active" : step > item.n ? "done" : ""} onClick={() => goTo(item.n as 1|2|3)}><span>{step > item.n ? <Check size={15}/> : item.n}</span><b>{item.label}</b></button>)}
      </nav>
      <div className="cm-wizard-content">
        {step === 1 && <section className="cm-wizard-panel">
          <div className="cm-wizard-intro"><span className="cm-step">۱</span><div><h3>اول مشخصات را وارد کنیم</h3><p>نام و واحدی که این مورد با آن فروخته یا مصرف می‌شود.</p></div></div>
          <div className="cm-wizard-fields">
            <label className="cm-field cm-field-wide"><span>نام {isAddon ? "افزودنی" : "محصول"} <i>*</i></span><input autoFocus value={name} onChange={e => setName(e.target.value)} placeholder={isAddon ? "مثلاً شات اسپرسو اضافه" : "مثلاً لاته"}/></label>
            {!isAddon && <label className="cm-field"><span>دسته‌بندی</span><Select value={category} onChange={setCategory} options={categoryOptions.map(name => ({label:name,value:name}))}/></label>}
            <label className="cm-field"><span>واحد {isAddon ? "افزودنی" : "فروش"}</span><Select value={saleUnit} onChange={v => setSaleUnit?.(v)} options={["عدد","لیوان","فنجان","بسته","پرس","کیلوگرم","لیتر"].map(v=>({label:v,value:v}))}/></label>
            {!isAddon && <label className="cm-field cm-field-wide"><span>توضیحات</span><textarea value={description} onChange={e=>setDescription(e.target.value)} placeholder="توضیح کوتاه برای منوی دیجیتال…"/></label>}
            
            {needsReview && <div className="cm-source-note"><AlertTriangle size={15}/><span><b>رسپی نیازمند بازبینی است</b><small>{recipeSourceSheet ? "منبع: فایل مرجع منو، شیت "+recipeSourceSheet : "الگوی نمونه است؛ پیش از انتشار آن را بررسی کنید."}</small></span></div>}
          </div>
        </section>}
        {step === 2 && <section className="cm-wizard-panel">
          <div className="cm-wizard-intro"><span className="cm-step">۲</span><div><h3>مواد تشکیل‌دهنده</h3><p>ماده را جست‌وجو کن؛ اگر وجود نداشت همان‌جا ثبتش کن.</p></div><button className="cm-button cm-button-primary" onClick={addIngredient}><Plus size={15}/> افزودن ماده</button></div>
          {ingredients.length === 0 && <div className="cm-recipe-empty"><BookOpen size={25}/><b>هنوز ماده‌ای اضافه نشده</b><span>برای شروع، اولین ماده را جست‌وجو یا ثبت کن.</span><button onClick={addIngredient}><Plus size={15}/> افزودن اولین ماده</button></div>}
          <div className="cm-wizard-ingredients">{ingredients.map((entry,index)=><article className={"cm-wizard-ingredient "+(expandedIndex===index?"expanded":"")} key={index}>
            <button type="button" className="cm-wizard-ingredient-head" onClick={()=>setExpandedIndex(expandedIndex===index?null:index)}><span className="cm-wizard-ingredient-index">{number(index+1)}</span><span className="cm-wizard-ingredient-name"><b>{entry.name || "ماده اولیه جدید"}</b><small>{entry.amount || 0} {unitLabel[entry.unit]||entry.unit} · {money(entry.amount*entry.unitCost)}</small></span><ChevronDown size={17}/></button>
            {expandedIndex===index && <div className="cm-wizard-ingredient-body">
              <div className="cm-material-field"><input value={entry.name} onFocus={()=>{setMaterialSearch(entry.name);setMaterialOpen(true);}} onBlur={()=>setTimeout(()=>setMaterialOpen(false),140)} onChange={e=>{updateMaterialName(index,e.target.value);setMaterialSearch(e.target.value);setMaterialOpen(true);setNewMaterialIndex(null);}} placeholder="جست‌وجوی ماده اولیه…"/>{materialOpen && <div className="cm-material-results"><button type="button" className="cm-create-material" onMouseDown={e=>e.preventDefault()} onClick={()=>{patch(index,{name:materialSearch.trim(),inventoryItemId:undefined});setNewMaterialIndex(index);setPurchaseQuantity("1");setPurchaseTotal("");setNewStockUnit(guessRecipeUnit(materialSearch)==="ml"?"لیتر":guessRecipeUnit(materialSearch)==="g"?"کیلوگرم":"عدد");setMaterialOpen(false);}}><Plus size={14}/>{materialSearch.trim()?`ثبت «${materialSearch.trim()}» به‌عنوان ماده جدید`:"ثبت ماده اولیه جدید"}</button>{filteredStock.map(item=><button type="button" key={item.id||item.name} onMouseDown={e=>e.preventDefault()} onClick={()=>addStockMaterial(index,item)}><span><b>{item.name}</b><small>{item.unit} · موجودی {item.qty}</small></span><Check size={14}/></button>)}{!filteredStock.length&&<p className="cm-muted">ماده‌ای با این نام پیدا نشد؛ از گزینه ثبت ماده جدید استفاده کن.</p>}</div>}</div>
              {newMaterialIndex===index && <div className="cm-new-material-box"><b>ثبت ماده اولیه و قیمت خرید</b><label className="cm-field"><span>نام ماده اولیه</span><input value={entry.name} onChange={e=>{updateMaterialName(index,e.target.value);setMaterialSearch(e.target.value);}} placeholder="نام ماده اولیه را وارد کن"/></label><div className="cm-wizard-fields"><label className="cm-field"><span>واحد خرید</span><Select value={newStockUnit} onChange={setNewStockUnit} options={["گرم","کیلوگرم","میلی‌لیتر","لیتر","عدد"].map(v=>({label:v,value:v}))}/></label><label className="cm-field"><span>مقدار خرید</span><input type="number" min="0" value={purchaseQuantity} onChange={e=>setPurchaseQuantity(e.target.value)}/></label><label className="cm-field"><span>قیمت کل خرید (تومان)</span><input type="number" min="0" value={purchaseTotal} onChange={e=>setPurchaseTotal(e.target.value)} placeholder="مثلاً ۵۰۰۰۰"/></label></div><button className="cm-button cm-button-primary" disabled={!purchaseTotal || !(Number(purchaseQuantity)>0)} onClick={createMaterialPrice}>ثبت ماده و قیمت</button></div>}
              <div className="cm-wizard-fields cm-recipe-amount-fields"><label className="cm-field"><span>مقدار مصرف</span><input type="number" min="0" value={entry.amount} onChange={e=>patch(index,{amount:Math.max(0,Number(e.target.value)||0)})}/></label><label className="cm-field"><span>واحد مصرف</span><Select value={entry.unit} onChange={v=>{const stockItem=inventory.find(i=>i.id===entry.inventoryItemId);let nextCost=entry.unitCost;if(stockItem)nextCost=recipeUnitPrice(stockItem,v);else if(entry.unit==="g"&&v==="کیلوگرم")nextCost=entry.unitCost*1000;else if(entry.unit==="کیلوگرم"&&v==="g")nextCost=entry.unitCost/1000;else if(entry.unit==="ml"&&v==="لیتر")nextCost=entry.unitCost*1000;else if(entry.unit==="لیتر"&&v==="ml")nextCost=entry.unitCost/1000;patch(index,{unit:v,unitCost:nextCost});}} options={(() => { const stockItem=inventory.find(item=>item.id===entry.inventoryItemId); const base=stockItem?.unit || entry.inventoryUnit || entry.unit; const normalized=base.toLocaleLowerCase("fa-IR"); const allowed=(normalized==="کیلوگرم"||normalized==="kg"||normalized==="کیلو"||normalized==="گرم"||normalized==="g")?["g","کیلوگرم"]:(normalized==="لیتر"||normalized==="l"||normalized==="liter"||normalized==="میلی‌لیتر"||normalized==="میلی لیتر"||normalized==="ml")?["ml","لیتر"]:["عدد"]; return allowed.map(v=>({label:unitLabel[v],value:v})); })()}/></label></div>
              <div className="cm-wizard-ingredient-foot"><span>هزینه این مقدار</span><b>{money(entry.amount*entry.unitCost)}</b><button type="button" className="cm-text-button" onClick={()=>{setIngredients(ingredients.filter((_,i)=>i!==index));setExpandedIndex(null);setNewMaterialIndex(null);}}>حذف ماده</button></div>
            </div>}
          </article>)}</div>
          <div className="cm-recipe-total"><span>بهای تمام‌شده رسپی</span><b>{money(cost)}</b><small>بر اساس قیمت خرید ثبت‌شده مواد</small></div>
        </section>}
        {step === 3 && <section className="cm-wizard-panel">
          <div className="cm-wizard-intro"><span className="cm-step">۳</span><div><h3>قیمت‌گذاری و انتشار</h3><p>قیمت پیشنهادی را ببین و در صورت نیاز تغییر بده.</p></div></div>
          {!isAddon && <div className="cm-addon-picker"><b className="cm-field-label">اقلام همراه اجباری</b><p className="cm-muted">این موارد همیشه همراه محصول سرو می‌شوند و قیمتشان جدا از ضریب سود به قیمت محصول اضافه می‌شود.</p>{addons.filter(a=>a.active!==false).map(addon=><button type="button" key={addon.id} className={"cm-addon-chip "+(selectedAddonIds.includes(addon.id)?"selected":"")} onClick={()=>setSelectedAddonIds(selectedAddonIds.includes(addon.id)?selectedAddonIds.filter(id=>id!==addon.id):[...selectedAddonIds,addon.id])}><span className="cm-chip-check">{selectedAddonIds.includes(addon.id)?<Check size={12}/>:<Plus size={12}/>}</span><span>{addon.name}</span><small>{money(addon.price)}</small></button>)}{!addons.some(a=>a.active!==false)&&<p className="cm-muted">افزودنی فعالی ثبت نشده است.</p>}<div className="cm-addon-total"><span>جمع قیمت اقلام همراه (خارج از ضریب سود)</span><b>{money(attachedAddonsTotal)}</b></div></div>}
          <label className="cm-switch-row"><span><b>قابل سفارش باشد</b><small>با غیرفعال‌کردن، در منوی مشتری و صندوق نمایش داده نمی‌شود.</small></span><button type="button" className={"cm-switch "+(active?"on":"")} onClick={()=>setActive(!active)} aria-pressed={active}><i/></button></label>
          {!isAddon && <div className="cm-product-image-field"><div><b>تصویر محصول</b><small>تصویر فقط در صورت فعال بودن «منوی عکس‌دار» در تنظیمات منوی دیجیتال نمایش داده می‌شود.</small></div><div className="cm-product-image-control">{imageUrl?<img src={imageUrl} alt={name || "پیش‌نمایش محصول"}/>:<span><ImagePlus size={24}/><small>بدون تصویر</small></span>}<label className="cm-button cm-button-quiet">{imageProcessing?"در حال آماده‌سازی…":imageUrl?"تغییر تصویر":"انتخاب تصویر"}<input type="file" accept="image/*" hidden disabled={imageProcessing} onChange={event=>{processProductImage(event.target.files?.[0]);event.currentTarget.value="";}}/></label>{imageUrl&&<button type="button" className="cm-text-button" onClick={()=>setImageUrl?.(undefined)}>حذف تصویر</button>}</div></div>}
          <div className="cm-pricing-grid"><label className="cm-field"><span>ضریب سود</span><input type="number" min="0" step="0.1" value={profitMultiplier} onChange={e=>setProfitMultiplier?.(Math.max(0,Number(e.target.value)||0))}/></label><div className="cm-suggested-price"><small>قیمت پیشنهادی نهایی</small><b>{money(suggestedPrice)}</b><span>هزینه رسپی × ضریب + قیمت اقلام همراه</span></div><label className="cm-field"><span>قیمت نهایی با اقلام همراه (قابل ویرایش)</span><input type="number" min="0" value={price+attachedAddonsTotal} onChange={e=>{setPriceManuallyEdited(true);setPrice(Math.max(0,(Number(e.target.value)||0)-attachedAddonsTotal));}}/></label></div>
          {needsReview && <label className="cm-review-confirm"><input type="checkbox" checked={recipeReviewed} onChange={e=>setRecipeReviewed(e.target.checked)}/><span>رسپی را با دستور واقعی کافه تطبیق داده‌ام.</span></label>}
        </section>}
      </div>
      <footer className="cm-editor-footer"><span className="cm-footer-note">{step===1?"مرحله ۱ از ۳":step===2?"مرحله ۲ از ۳":"مرحله ۳ از ۳"} · اطلاعات در پایان مرحله سوم ذخیره می‌شود.</span><div>{step>1&&<button className="cm-button cm-button-quiet" onClick={()=>setStep((step-1) as 1|2|3)}>قبلی</button>}{step<3?<button className="cm-button cm-button-primary" disabled={step===1&&!name.trim()} onClick={()=>goTo((step+1) as 1|2|3)}>مرحله بعدی <ChevronDown size={15}/></button>:<><button className="cm-button cm-button-quiet" onClick={onClose}>انصراف</button><button className="cm-button cm-button-primary" onClick={()=>onSave(recipeReviewed,profitMultiplier)} disabled={!name.trim()}>ثبت {isAddon?"افزودنی":"محصول"}</button></>}</div></footer>
    </section>
  </div>;
}

export function CafeMenuManagement({ cafeSlug, items, setItems, addons, setAddons, inventoryItems, onRecipeSave, toast, materialsContent, onScanMenu, onSynced }: {
  cafeSlug: string; items: CafeMenuItem[]; setItems: Dispatch<SetStateAction<CafeMenuItem[]>>;
  addons: CafeAddon[]; setAddons: Dispatch<SetStateAction<CafeAddon[]>>;
  inventoryItems: StockItem[]; onRecipeSave: (ingredients: CafeIngredient[]) => CafeIngredient[];
  toast: (message: string) => void; materialsContent: ReactNode; onScanMenu: () => void;
  onSynced?: () => void | Promise<void>;
}) {
  const [tab, setTab] = useState<Tab>("products");
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("all");
  const [status, setStatus] = useState("all");
  const [sort, setSort] = useState("name");
  const [selected, setSelected] = useState<string[]>([]);
  const [editorItem, setEditorItem] = useState<CafeMenuItem | null>(null);
  const [editorAddon, setEditorAddon] = useState<CafeAddon | null>(null);
  const [bulkOpen, setBulkOpen] = useState(false);
  const [bulkAction, setBulkAction] = useState("activate");
  const [bulkValue, setBulkValue] = useState("10");
  const [bulkCategory, setBulkCategory] = useState("اسپرسو بار");
  const [syncingProducts, setSyncingProducts] = useState(false);
  const backend = Boolean(cafeSlug && getBackendAuthSession());
  const [serverCategories, setServerCategories] = useState<BackendCategoryRow[]>([]);
  const [actionBusy, setActionBusy] = useState(false);

  useEffect(() => {
    if (!backend || !cafeSlug) return;
    let cancelled = false;
    fetchCafeCategories(cafeSlug)
      .then(rows => { if (!cancelled) setServerCategories(rows); })
      .catch(() => { if (!cancelled) setServerCategories([]); });
    return () => { cancelled = true; };
  }, [backend, cafeSlug]);

  const categoryNames = useMemo(() => {
    const names = new Set<string>();
    serverCategories.forEach(row => names.add(row.name));
    cafeCategories.forEach(row => names.add(row.name));
    items.forEach(item => { if (item.category) names.add(item.category); });
    return Array.from(names);
  }, [serverCategories, items]);

  const visibleItems = useMemo(() => items.filter(item =>
    (category === "all" || item.category === category) &&
    (status === "all" || (status === "active" ? item.active : !item.active)) &&
    (!search || item.name.toLowerCase().includes(search.toLowerCase()) || item.category.toLowerCase().includes(search.toLowerCase()))
  ).sort((a, b) => sort === "price" ? a.price - b.price : sort === "recent" ? b.id.localeCompare(a.id) : a.name.localeCompare(b.name, "fa")), [items, category, status, search, sort]);
  const activeCount = items.filter(item => item.active).length;
  const recipeCount = items.filter(item => item.ingredients.length > 0 && !item.recipeNeedsReview).length;
  const incompleteCount = items.filter(item => !item.ingredients.length || item.recipeNeedsReview).length;

  const openNewItem = () => setEditorItem({ id: "custom-" + Date.now(), name: "", category: category === "all" ? (categoryNames[0] || "اسپرسو بار") : category, price: 0, cost: 0, description: "", active: false, ingredients: [], addons: [], source: "custom", profitMultiplier: 2.8, unit: "عدد" });
  const syncProductsToBackend = async (products: CafeMenuItem[], addonCatalog: CafeAddon[] = addons): Promise<Map<string, number> | null> => {
    if (!cafeSlug || !getBackendAuthSession()) {
      toast("برای همگام‌سازی منو، ابتدا با حساب متصل به بک‌اند وارد شوید.");
      return null;
    }
    setSyncingProducts(true);
    try {
      const categories = await cafeApiGetAll<{id:number;name:string;sort_order?:number}>(`/cafe/${encodeURIComponent(cafeSlug)}/menu/categories/`);
      const categoryIds = new Map(categories.map(item => [item.name, item.id]));
      const categoryNames = [...new Set(products.map(item => item.category.trim()).filter(Boolean))];
      for (const name of categoryNames) {
        if (categoryIds.has(name)) continue;
        const response = await cafeApiFetch(`/cafe/${encodeURIComponent(cafeSlug)}/menu/categories/`, {
          method:"POST", headers:{"Content-Type":"application/json"},
          body:JSON.stringify({name,sort_order:categories.length})
        });
        if (!response.ok) throw new Error(`ساخت دسته‌بندی «${name}» در سرور ناموفق بود.`);
        const created = await response.json();
        categoryIds.set(name, created.id);
        categories.push(created);
      }

      const remoteAddons = await cafeApiGetAll<{id:number;name:string;price:string|number;status:string}>(`/cafe/${encodeURIComponent(cafeSlug)}/menu/addons/`);
      const addonBackendIds = new Map<string,number>();
      for (const addon of addonCatalog) {
        const existing = remoteAddons.find(remote => remote.id === addon.backendId || remote.name === addon.name);
        const payload = { name:addon.name.trim(), description:"", price:String(Math.max(0,addon.price)), status:addon.active===false?"inactive":"active" };
        const endpoint = existing
          ? `/cafe/${encodeURIComponent(cafeSlug)}/menu/addons/${existing.id}/`
          : `/cafe/${encodeURIComponent(cafeSlug)}/menu/addons/`;
        const response = await cafeApiFetch(endpoint,{method:existing?"PATCH":"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
        if (!response.ok) throw new Error(`همگام‌سازی افزودنی «${addon.name}» ناموفق بود.`);
        const saved = await response.json();
        addonBackendIds.set(addon.id,Number(saved.id));
        if(!existing)remoteAddons.push(saved);
      }
      setAddons(current=>current.map(addon=>addonBackendIds.has(addon.id)?{...addon,backendId:addonBackendIds.get(addon.id)}:addon));

      const remoteProducts = await cafeApiGetAll<{id:number;name:string;category_name?:string|null;image?:string|null}>(`/cafe/${encodeURIComponent(cafeSlug)}/menu/products/`);
      const backendIds = new Map<string,number>();

      for (const item of products) {
        const categoryId = categoryIds.get(item.category);
        const existing = remoteProducts.find(product =>
          product.id === item.backendId ||
          (product.name === item.name && (product.category_name || "") === item.category)
        );
        const productId = item.backendId || existing?.id;
        const form = new FormData();
        form.append("name",item.name.trim());
        form.append("description",item.description || "");
        form.append("price",String(Math.max(0,item.price)));
        form.append("status",item.active?"published":"unavailable");
        if (categoryId) form.append("category",String(categoryId));
        if (item.imageUrl?.startsWith("data:image/")) {
          const imageResponse = await fetch(item.imageUrl);
          const imageBlob = await imageResponse.blob();
          form.append("image",imageBlob,`${item.id}.webp`);
        } else if (item.imageRemoved && productId) {
          form.append("clear_image","true");
        }
        const endpoint = productId
          ? `/cafe/${encodeURIComponent(cafeSlug)}/menu/products/${productId}/`
          : `/cafe/${encodeURIComponent(cafeSlug)}/menu/products/`;
        const response = await cafeApiFetch(endpoint,{method:productId?"PATCH":"POST",body:form});
        if (!response.ok) {
          const error = await response.json().catch(()=>({}));
          throw new Error(typeof error.detail==="string"?error.detail:`همگام‌سازی محصول «${item.name}» ناموفق بود.`);
        }
        const saved = await response.json();
        const savedProductId=Number(saved.id);
        if(!existing)remoteProducts.push({...saved,category_name:item.category});
        backendIds.set(item.id,savedProductId);
        const desiredAddonIds=item.addons.filter(addon=>addon.active!==false).map(addon=>addonBackendIds.get(addon.id)).filter((id):id is number=>typeof id==="number");
        const linksResponse=await cafeApiFetch(`/cafe/${encodeURIComponent(cafeSlug)}/menu/products/${savedProductId}/addons/`);
        if(!linksResponse.ok)throw new Error(`دریافت افزودنی‌های محصول «${item.name}» ناموفق بود.`);
        const linksPayload=await linksResponse.json();
        const currentLinks=(Array.isArray(linksPayload)?linksPayload:linksPayload.results||[]) as {addon:number}[];
        const desiredSet=new Set(desiredAddonIds);
        for(const link of currentLinks){
          if(!desiredSet.has(link.addon)){
            const deleteResponse=await cafeApiFetch(`/cafe/${encodeURIComponent(cafeSlug)}/menu/products/${savedProductId}/addons/${link.addon}/`,{method:"DELETE"});
            if(!deleteResponse.ok)throw new Error(`حذف افزودنی قدیمی از محصول «${item.name}» ناموفق بود.`);
          }
        }
        const currentSet=new Set(currentLinks.map(link=>link.addon));
        for(const addonId of desiredAddonIds){
          if(currentSet.has(addonId))continue;
          const linkResponse=await cafeApiFetch(`/cafe/${encodeURIComponent(cafeSlug)}/menu/products/${savedProductId}/addons/`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({addon:addonId})});
          if(!linkResponse.ok)throw new Error(`اتصال افزودنی به محصول «${item.name}» ناموفق بود.`);
        }
      }

      setItems(current=>current.map(item=>backendIds.has(item.id)?{...item,backendId:backendIds.get(item.id),imageRemoved:false,addons:item.addons.map(addon=>addonBackendIds.has(addon.id)?{...addon,backendId:addonBackendIds.get(addon.id)}:addon)}:item));

      const recipeTargets: { target: { type: "product" | "addon"; id: number }; label: string; ingredients: CafeIngredient[] }[] = [];
      for (const addon of addonCatalog) {
        const addonId = addonBackendIds.get(addon.id) ?? addon.backendId;
        if (addonId) recipeTargets.push({ target: { type: "addon", id: addonId }, label: addon.name, ingredients: addon.ingredients });
      }
      for (const item of products) {
        const productId = backendIds.get(item.id);
        if (productId) recipeTargets.push({ target: { type: "product", id: productId }, label: item.name, ingredients: item.ingredients });
      }
      const recipeResult = await syncCafeRecipes(cafeSlug, recipeTargets);
      const recipeNote = recipeResult.createdIngredients > 0 ? ` و ${number(recipeResult.createdIngredients)} ماده تازه در انبار ساخته شد` : "";

      toast(`${number(backendIds.size)} محصول و ${number(addonBackendIds.size)} افزودنی، همراه با ${number(recipeResult.syncedRecipes)} رسپی همگام شدند${recipeNote}.`);
      void onSynced?.();
      return backendIds;
    } catch (error) {
      toast(error instanceof Error?error.message:"همگام‌سازی منوی آنلاین انجام نشد.");
      return null;
    } finally {
      setSyncingProducts(false);
    }
  };

  const toggleProductActive = async (item: CafeMenuItem) => {
    const nextActive = !item.active;
    if (!backend) {
      setItems(current => current.map(entry => entry.id === item.id ? { ...entry, active: nextActive } : entry));
      return;
    }
    if (!item.backendId) {
      const nextItem = { ...item, active: nextActive };
      setItems(current => current.map(entry => entry.id === item.id ? nextItem : entry));
      await syncProductsToBackend([nextItem]);
      return;
    }
    if (actionBusy) return;
    setActionBusy(true);
    try {
      await updateCafeProductStatus(cafeSlug, item.backendId, nextActive ? "published" : "unavailable");
      setItems(current => current.map(entry => entry.id === item.id ? { ...entry, active: nextActive } : entry));
      toast(nextActive ? "محصول در سرور منتشر شد." : "محصول از منوی قابل سفارش خارج شد.");
      void onSynced?.();
    } catch (error) {
      toast(error instanceof Error ? error.message : "تغییر وضعیت محصول در سرور ناموفق بود.");
    } finally {
      setActionBusy(false);
    }
  };

  const toggleAddonActive = async (addon: CafeAddon) => {
    const nextActive = addon.active === false;
    if (!backend) {
      setAddons(current => current.map(item => item.id === addon.id ? { ...item, active: nextActive } : item));
      return;
    }
    if (!addon.backendId) {
      const nextAddons = addons.map(item => item.id === addon.id ? { ...item, active: nextActive } : item);
      setAddons(nextAddons);
      await syncProductsToBackend(items, nextAddons);
      return;
    }
    if (actionBusy) return;
    setActionBusy(true);
    try {
      await updateCafeAddonStatus(cafeSlug, addon.backendId, nextActive ? "active" : "inactive");
      setAddons(current => current.map(item => item.id === addon.id ? { ...item, active: nextActive } : item));
      toast(nextActive ? "افزودنی در سرور فعال شد." : "افزودنی در سرور غیرفعال شد.");
      void onSynced?.();
    } catch (error) {
      toast(error instanceof Error ? error.message : "تغییر وضعیت افزودنی در سرور ناموفق بود.");
    } finally {
      setActionBusy(false);
    }
  };

  const removeAddon = async (addon: CafeAddon) => {
    if (!window.confirm("افزودنی «" + addon.name + "» حذف شود؟")) return;
    if (backend && addon.backendId) {
      if (actionBusy) return;
      setActionBusy(true);
      try {
        await archiveCafeAddon(cafeSlug, addon.backendId);
        toast("افزودنی در سرور غیرفعال شد و در فهرست به‌صورت غیرفعال می‌ماند.");
      } catch (error) {
        toast(error instanceof Error ? error.message : "حذف افزودنی از سرور ناموفق بود.");
        setActionBusy(false);
        return;
      }
      setActionBusy(false);
      void onSynced?.();
      // The server keeps the addon as inactive so old invoices stay valid.
      setAddons(current => current.map(item => item.id === addon.id ? { ...item, active: false } : item));
      return;
    }
    toast("افزودنی حذف شد.");
    setAddons(current => current.filter(item => item.id !== addon.id));
    setItems(current => current.map(item => ({ ...item, addons: item.addons.filter(linked => linked.id !== addon.id) })));
  };

  const saveItem = (recipeReviewed = false, recipeMultiplier = editorItem?.profitMultiplier ?? 2.8) => {
    if (!editorItem?.name.trim()) return;
    const ingredients = onRecipeSave(editorItem.ingredients);
    const cost = ingredients.reduce((sum, ingredient) => sum + ingredient.amount * ingredient.unitCost, 0);
    const hasIncompleteRecipe = !ingredients.length || ingredients.some(ingredient => !ingredient.name.trim() || !(ingredient.amount > 0) || !ingredient.unit);
    const updated = { ...editorItem, name: editorItem.name.trim(), ingredients, cost, profitMultiplier: recipeMultiplier, companionPriceModelVersion: 2, recipeNeedsReview: editorItem.recipeNeedsReview ? (!recipeReviewed || hasIncompleteRecipe) : false };
    setItems(current => current.some(item => item.id === updated.id) ? current.map(item => item.id === updated.id ? updated : item) : [updated, ...current]);
    setEditorItem(null);
    if(backend) void syncProductsToBackend([updated]);
    else toast("محصول و رسپی در همین مرورگر ذخیره شدند؛ برای انتشار بین دستگاه‌ها، همگام‌سازی بک‌اند لازم است.");
  };
  const saveAddon = (_reviewed = true, recipeMultiplier = editorAddon?.profitMultiplier ?? 2.8) => {
    if (!editorAddon?.name.trim()) return;
    const ingredients = onRecipeSave(editorAddon.ingredients);
    const updatedAddon={...editorAddon,name:editorAddon.name.trim(),ingredients,profitMultiplier:recipeMultiplier};
    const nextAddons=addons.some(item=>item.id===updatedAddon.id)?addons.map(item=>item.id===updatedAddon.id?updatedAddon:item):[updatedAddon,...addons];
    setAddons(nextAddons);
    setEditorAddon(null);
    if(backend)void syncProductsToBackend(items,nextAddons);
    else toast("افزودنی و رسپی در همین مرورگر ذخیره شدند؛ برای انتشار آنلاین باید با حساب بک‌اند همگام شوند.");
  };
  const addAddon = () => setEditorAddon({ id: "addon-" + Date.now(), name: "", price: 0, ingredients: [], active: false, profitMultiplier: 2.8, unit: "عدد" });
  const addTemplates = (categoryName?: string) => {
    const source = cafeStarterCatalog.filter(item => !categoryName || item.category === categoryName);
    const existing = new Set(items.map(item => item.id));
    const fresh = source.filter(item => !existing.has(item.id)).map(item => ({ ...item, ingredients: item.ingredients.map(entry => ({ ...entry })), addons: [], active: false }));
    if (!fresh.length) { toast("الگوهای این دسته قبلاً اضافه شده‌اند."); return; }
    const sourced = fresh.filter(item => item.recipeSourceSheet && !item.recipeNeedsReview);
    const linkedIngredients = sourced.length ? onRecipeSave(sourced.flatMap(item => item.ingredients)) : [];
    let ingredientIndex = 0;
    const sourcedIds = new Set(sourced.map(item => item.id));
    const prepared = fresh.map(item => sourcedIds.has(item.id) ? { ...item, ingredients: item.ingredients.map(() => linkedIngredients[ingredientIndex++]) } : item);
    setItems(current => [...prepared, ...current]);
    toast(number(prepared.length) + " الگوی پیش‌نویس اضافه شد؛ مواد رسپی‌های دارای منبع تأییدشده به موجودی متصل شدند و الگوهای دیگر نیازمند بازبینی‌اند.");
  };
  const toggleSelected = (id: string) => setSelected(current => current.includes(id) ? current.filter(item => item !== id) : [...current, id]);
  const applyBulk = async () => {
    if (!selected.length) return;
    const value = Math.max(0, Number(bulkValue) || 0);
    if (backend) {
      if (actionBusy || syncingProducts) return;
      setActionBusy(true);
      try {
        const selectedItems = items.filter(item => selected.includes(item.id));
        const unsynced = selectedItems.filter(item => !item.backendId);
        let idMap = new Map<string, number>();
        if (unsynced.length) {
          const synced = await syncProductsToBackend(unsynced);
          if (synced) idMap = synced;
        }
        const productIds = selectedItems.map(item => item.backendId ?? idMap.get(item.id)).filter((id): id is number => typeof id === "number");
        if (!productIds.length) throw new Error("محصول انتخاب‌شده‌ای در سرور ثبت نشده است.");
        const payload: Parameters<typeof bulkUpdateCafeProducts>[1] = { product_ids: productIds };
        if (bulkAction === "activate") payload.status = "published";
        else if (bulkAction === "draft") payload.status = "draft";
        else if (bulkAction === "category") {
          let target = serverCategories.find(row => row.name === bulkCategory);
          if (!target) {
            const created = await createCafeCategory(cafeSlug, bulkCategory, serverCategories.length);
            setServerCategories(current => [...current, created]);
            target = created;
          }
          payload.category = target.id;
        } else if (bulkAction === "increase" || bulkAction === "decrease") {
          if (!(value > 0)) throw new Error("درصد تغییر قیمت را وارد کن.");
          if (bulkAction === "decrease" && value >= 100) throw new Error("درصد کاهش قیمت باید کمتر از ۱۰۰ باشد.");
          payload.price_change_type = "percent";
          payload.price_change_value = bulkAction === "increase" ? value : -value;
        }
        await bulkUpdateCafeProducts(cafeSlug, payload);
        toast("عملیات گروهی روی " + number(selectedItems.length) + " محصول در سرور اعمال شد.");
        void onSynced?.();
      } catch (error) {
        toast(error instanceof Error ? error.message : "عملیات گروهی روی محصولات ناموفق بود.");
        setActionBusy(false);
        return;
      }
      setActionBusy(false);
    } else {
      toast("عملیات گروهی روی " + number(selected.length) + " محصول اعمال شد.");
    }
    setItems(current => current.map(item => {
      if (!selected.includes(item.id)) return item;
      if (bulkAction === "activate") return { ...item, active: true };
      if (bulkAction === "draft") return { ...item, active: false };
      if (bulkAction === "category") return { ...item, category: bulkCategory };
      if (bulkAction === "increase") return { ...item, price: Math.round(item.price * (1 + value / 100)) };
      if (bulkAction === "decrease") return { ...item, price: Math.max(0, Math.round(item.price * (1 - value / 100))) };
      return item;
    }));
    setSelected([]); setBulkOpen(false);
  };
  const removeItem = async (item: CafeMenuItem) => {
    if (!window.confirm("محصول «" + item.name + "» از منو حذف شود؟")) return;
    if (backend && item.backendId) {
      if (actionBusy) return;
      setActionBusy(true);
      try {
        await archiveCafeProduct(cafeSlug, item.backendId);
        toast("محصول از منو حذف شد.");
      } catch (error) {
        toast(error instanceof Error ? error.message : "حذف محصول از سرور ناموفق بود.");
        setActionBusy(false);
        return;
      }
      setActionBusy(false);
      void onSynced?.();
    } else {
      toast("محصول از منو حذف شد.");
    }
    setItems(current => current.filter(entry => entry.id !== item.id));
    setSelected(current => current.filter(id => id !== item.id));
  };
  const editItem = (item: CafeMenuItem) => setEditorItem({ ...item, ingredients: item.ingredients.map(entry => ({ ...entry })), addons: [...item.addons] });

  return <section className="cm-workspace">
    <header className="cm-page-heading">
      <div><span className="cm-kicker">CAFE MENU</span><h1>مدیریت منو</h1><p>محصولات، افزودنی‌ها، رسپی و مواد اولیه کافه</p></div>
      <div className="cm-page-actions"><button className="cm-button cm-button-quiet" onClick={onScanMenu}><ShoppingBag size={16}/> اسکن منو</button><button className="cm-button cm-button-quiet" disabled={syncingProducts} onClick={()=>void syncProductsToBackend(items)}><RefreshCw size={15} className={syncingProducts?"cm-spin":""}/> {syncingProducts?"در حال همگام‌سازی…":"همگام‌سازی منوی آنلاین"}</button><button className="cm-button cm-button-primary" onClick={openNewItem}><Plus size={17}/> محصول جدید</button></div>
    </header>
    <div className="cm-tabs" role="tablist" aria-label="مدیریت منو">
      <button role="tab" aria-selected={tab === "products"} className={tab === "products" ? "active" : ""} onClick={() => setTab("products")}><Utensils size={17}/><span>محصولات و رسپی‌ها</span><b>{number(items.length)}</b></button>
      <button role="tab" aria-selected={tab === "addons"} className={tab === "addons" ? "active" : ""} onClick={() => setTab("addons")}><Layers3 size={17}/><span>افزودنی‌ها</span><b>{number(addons.length)}</b></button>
      <button role="tab" aria-selected={tab === "materials"} className={tab === "materials" ? "active" : ""} onClick={() => setTab("materials")}><Package size={17}/><span>مواد اولیه و خرید</span><b>{number(inventoryItems.length)}</b></button>
    </div>

    {tab === "products" && <>
      <div className="cm-toolbar"><div className="cm-search"><Search size={17}/><input value={search} onChange={e => setSearch(e.target.value)} placeholder="نام محصول را جست‌وجو کنید"/>{search && <button onClick={() => setSearch("")}><X size={15}/></button>}</div><Select value={status} onChange={setStatus} options={[{ label: "همه وضعیت‌ها", value: "all" }, { label: "فعال", value: "active" }, { label: "پیش‌نویس", value: "draft" }]}/><Select value={sort} onChange={setSort} options={[{ label: "مرتب‌سازی: نام", value: "name" }, { label: "قیمت: کم به زیاد", value: "price" }, { label: "تازه‌ترها", value: "recent" }]}/></div><div className="cm-category-chips" aria-label="فیلتر دسته‌بندی"><button className={category === "all" ? "active" : ""} onClick={() => setCategory("all")}>همه دسته‌ها</button>{categoryNames.map(name => <button key={name} className={category === name ? "active" : ""} onClick={() => setCategory(name)}>{name}</button>)}</div>
      {selected.length > 0 && <div className="cm-bulk-bar"><div><CheckCircle2 size={17}/><b>{number(selected.length)} محصول انتخاب شده</b><small>عملیات روی موارد انتخاب‌شده</small></div><button className="cm-button cm-button-quiet" onClick={() => setBulkOpen(true)}><SlidersHorizontal size={15}/> عملیات گروهی</button><button className="cm-text-button" onClick={() => setSelected([])}>لغو انتخاب</button></div>}
      <div className="cm-list-head"><div><b>فهرست محصولات</b><span>{number(visibleItems.length)} مورد</span></div><button className="cm-text-button" onClick={() => setSelected(selected.length === visibleItems.length ? [] : visibleItems.map(item => item.id))}>{selected.length === visibleItems.length && visibleItems.length ? "لغو انتخاب همه" : "انتخاب همه نتایج"}</button></div>
      {visibleItems.length ? <div className="cm-product-grid">{visibleItems.map(item => <article className="cm-product-card" key={item.id}>
        <div className="cm-card-top"><div className="cm-product-symbol"><Coffee size={20}/></div><span className={"cm-status-pill " + (item.active ? "active" : "draft")}>{item.active ? "فعال" : "پیش‌نویس"}</span><label className="cm-card-check"><input type="checkbox" checked={selected.includes(item.id)} onChange={() => toggleSelected(item.id)}/><i/></label></div>
        <div className="cm-card-title"><h3>{item.name}</h3><span>{item.category}</span></div>
        <div className="cm-card-prices"><div><small>قیمت پایه</small><b>{money(item.price)}</b></div><div><small>اقلام همراه</small><b>{money(item.addons.reduce((sum,addon)=>sum+addon.price,0))}</b></div><div><small>مجموع قابل دریافت</small><b>{money(item.price+item.addons.reduce((sum,addon)=>sum+addon.price,0))}</b></div></div>
        <div className="cm-card-recipe"><span className={item.recipeNeedsReview || !item.ingredients.length ? "no-recipe" : "has-recipe"}>{item.recipeNeedsReview || !item.ingredients.length ? <AlertTriangle size={14}/> : <CheckCircle2 size={14}/>} {item.recipeNeedsReview ? "رسپی نیازمند بازبینی" : item.ingredients.length ? number(item.ingredients.length) + " ماده در رسپی" : "رسپی تعریف نشده"}</span><span>{item.addons.length ? number(item.addons.length) + " افزودنی متصل" : "بدون افزودنی"}</span></div>
        <div className="cm-card-actions"><button className="cm-button cm-button-quiet" onClick={() => editItem(item)}><Pencil size={14}/> ویرایش محصول و رسپی</button><button className="cm-icon-button" title={item.active ? "انتقال به پیش‌نویس" : "فعال‌سازی"} disabled={actionBusy} onClick={() => void toggleProductActive(item)}><Power size={16}/></button><button className="cm-icon-button danger" title="حذف محصول" disabled={actionBusy} onClick={() => void removeItem(item)}><Trash2 size={16}/></button></div>
      </article>)}</div> : <div className="cm-empty"><Search size={26}/><b>محصولی با این مشخصات پیدا نشد</b><span>فیلترها را تغییر دهید یا یک محصول جدید بسازید.</span><button className="cm-button cm-button-primary" onClick={openNewItem}><Plus size={16}/> افزودن محصول</button></div>}
      <section className="cm-library"><div className="cm-library-head"><div><span className="cm-kicker">STARTER CATALOG</span><h2>افزودن از کتابخانه RINNA</h2><p>الگوها به‌صورت پیش‌نویس اضافه می‌شوند؛ رسپی مرجع باید با دستور واقعی کافه تطبیق داده شود.</p></div><button className="cm-button cm-button-quiet" onClick={() => addTemplates()}><Copy size={15}/> افزودن همه الگوها</button></div><div className="cm-library-categories">{cafeCategories.map(item => <button key={item.id} onClick={() => addTemplates(item.name)}><span>{item.name}</span><small>{number(cafeStarterCatalog.filter(template => template.category === item.name).length)} الگو</small><Plus size={15}/></button>)}</div></section>
    </>}

    {tab === "addons" && <section className="cm-addon-view"><div className="cm-subhead"><div><span className="cm-kicker">MODIFIER CATALOG</span><h2>کتابخانه افزودنی‌ها</h2><p>هر افزودنی رسپی مستقل دارد و فقط هنگام انتخاب در سفارش مصرف می‌شود.</p></div><span className="cm-count-badge">{number(addons.length)} افزودنی</span></div>
      <div className="cm-addon-create"><p>برای ثبت افزودنی، مشخصات، رسپی و قیمت‌گذاری را در همان فرایند سه‌مرحله‌ای کامل کن.</p><button className="cm-button cm-button-primary" onClick={addAddon}><Plus size={16}/> افزودنی جدید</button></div>
      {addons.length ? <div className="cm-addon-grid">{addons.map(addon => <article className="cm-addon-card" key={addon.id}><div className="cm-addon-card-head"><span className="cm-addon-symbol"><Layers3 size={18}/></span><button className={"cm-status-pill " + (addon.active === false ? "draft" : "active")} disabled={actionBusy} onClick={() => void toggleAddonActive(addon)}>{addon.active === false ? "غیرفعال" : "فعال"}</button></div><h3>{addon.name}</h3><b className="cm-addon-price">{money(addon.price)}</b><div className="cm-addon-recipe-status">{addon.ingredients.length ? <><CheckCircle2 size={14}/> {number(addon.ingredients.length)} ماده در رسپی</> : <><AlertTriangle size={14}/> رسپی ثبت نشده</>}</div><div className="cm-addon-actions"><button className="cm-button cm-button-quiet" onClick={() => setEditorAddon({ ...addon, ingredients: addon.ingredients.map(entry => ({ ...entry })) })}><Pencil size={14}/> ویرایش رسپی</button><button className="cm-icon-button danger" disabled={actionBusy} onClick={() => void removeAddon(addon)}><Trash2 size={15}/></button></div></article>)}</div> : <div className="cm-empty"><Layers3 size={25}/><b>کتابخانه افزودنی‌ها خالی است</b><span>از فرم بالا اولین افزودنی را ایجاد کنید.</span></div>}
    </section>}

    {tab === "materials" && <div className="cm-materials-view">{materialsContent}</div>}

    {editorItem && <RecipeEditor title={editorItem.id.startsWith("custom-") ? "محصول جدید" : "ویرایش محصول"} name={editorItem.name} setName={name => setEditorItem(current => current ? { ...current, name } : current)} ingredients={editorItem.ingredients} setIngredients={ingredients => setEditorItem(current => current ? { ...current, ingredients } : current)} inventory={inventoryItems} addons={addons} selectedAddonIds={editorItem.addons.map(item => item.id)} setSelectedAddonIds={ids => setEditorItem(current => current ? { ...current, addons: addons.filter(addon => ids.includes(addon.id)) } : current)} price={editorItem.price} setPrice={price => setEditorItem(current => current ? { ...current, price } : current)} saleUnit={editorItem.unit || "عدد"} setSaleUnit={unit => setEditorItem(current => current ? { ...current, unit } : current)} profitMultiplier={editorItem.profitMultiplier ?? 2.8} setProfitMultiplier={profitMultiplier => setEditorItem(current => current ? { ...current, profitMultiplier } : current)} category={editorItem.category} setCategory={category => setEditorItem(current => current ? { ...current, category } : current)} categoryOptions={categoryNames} needsReview={Boolean(editorItem.recipeNeedsReview)} recipeSourceSheet={editorItem.recipeSourceSheet} active={editorItem.active} setActive={active => setEditorItem(current => current ? { ...current, active } : current)} description={editorItem.description} setDescription={description => setEditorItem(current => current ? { ...current, description } : current)} imageUrl={editorItem.imageUrl} setImageUrl={imageUrl => setEditorItem(current => current ? { ...current, imageUrl, imageRemoved: !imageUrl } : current)} onClose={() => setEditorItem(null)} onSave={(reviewed, multiplier) => saveItem(reviewed, multiplier)}/>}
    {editorAddon && <RecipeEditor title="تعریف رسپی افزودنی" name={editorAddon.name} setName={name => setEditorAddon(current => current ? { ...current, name } : current)} ingredients={editorAddon.ingredients} setIngredients={ingredients => setEditorAddon(current => current ? { ...current, ingredients } : current)} inventory={inventoryItems} addons={[]} selectedAddonIds={[]} setSelectedAddonIds={() => {}} price={editorAddon.price} setPrice={price => setEditorAddon(current => current ? { ...current, price } : current)} saleUnit={editorAddon.unit || "عدد"} setSaleUnit={unit => setEditorAddon(current => current ? { ...current, unit } : current)} profitMultiplier={editorAddon.profitMultiplier ?? 2.8} setProfitMultiplier={profitMultiplier => setEditorAddon(current => current ? { ...current, profitMultiplier } : current)} category="" setCategory={() => {}} categoryOptions={[]} needsReview={false} active={editorAddon.active !== false} setActive={active => setEditorAddon(current => current ? { ...current, active } : current)} description="" setDescription={() => {}} onClose={() => setEditorAddon(null)} onSave={(reviewed, multiplier) => saveAddon(reviewed, multiplier)} isAddon/>}
    {bulkOpen && <div className="cm-overlay" onMouseDown={() => setBulkOpen(false)}><section className="cm-bulk-dialog" onMouseDown={e => e.stopPropagation()}><header className="cm-editor-head"><div><span className="cm-kicker">BULK ACTIONS</span><h2>عملیات گروهی</h2><p>{number(selected.length)} محصول انتخاب شده است.</p></div><button className="cm-icon-button" onClick={() => setBulkOpen(false)}><X/></button></header><div className="cm-bulk-options">{[{value:"activate",label:"فعال‌سازی محصولات",desc:"نمایش در منو و صندوق"},{value:"draft",label:"انتقال به پیش‌نویس",desc:"خروج موقت از منوی قابل سفارش"},{value:"category",label:"تغییر دسته‌بندی",desc:"انتقال همه موارد به یک دسته"},{value:"increase",label:"افزایش قیمت",desc:"افزایش درصدی قیمت فعلی"},{value:"decrease",label:"کاهش قیمت",desc:"کاهش درصدی قیمت فعلی"}].map(option => <button key={option.value} className={bulkAction === option.value ? "selected" : ""} onClick={() => setBulkAction(option.value)}><span className="cm-radio-dot"/><span><b>{option.label}</b><small>{option.desc}</small></span></button>)}</div>{bulkAction === "category" ? <label className="cm-field"><span>دسته‌بندی مقصد</span><Select value={bulkCategory} onChange={setBulkCategory} options={categoryNames.map(name => ({ label: name, value: name }))}/></label> : ["increase","decrease"].includes(bulkAction) ? <label className="cm-field"><span>درصد تغییر قیمت</span><input type="number" min="0" value={bulkValue} onChange={e => setBulkValue(e.target.value)}/></label> : null}<footer className="cm-editor-footer"><button className="cm-button cm-button-quiet" onClick={() => setBulkOpen(false)}>انصراف</button><button className="cm-button cm-button-primary" disabled={actionBusy || syncingProducts} onClick={() => void applyBulk()}>اعمال روی {number(selected.length)} محصول</button></footer></section></div>}
  </section>;
}
