import { useMemo, useState, type Dispatch, type ReactNode, type SetStateAction } from "react";
import {
  Utensils, Plus, Package, Search, Pencil, Trash2, CheckCircle2, BookOpen,
  SlidersHorizontal, X, Coffee, ShoppingBag, ChevronDown,
  Check, AlertTriangle, Layers3, Power, Copy
} from "lucide-react";
import { cafeCategories, cafeStarterCatalog, type CafeAddon, type CafeIngredient, type CafeMenuItem } from "../data/cafeCatalog";
import "./CafeMenuManagement.css";

type StockItem = { id?: string; name: string; unit: string; qty: number; min: number; unitPrice?: number };
type Tab = "products" | "addons" | "materials";
type SelectOption = { label: string; value: string; description?: string };

const money = (value: number) => new Intl.NumberFormat("fa-IR").format(Math.round(value)) + " تومان";
const number = (value: number) => new Intl.NumberFormat("fa-IR").format(value);
const units = ["g", "ml", "عدد", "کیلوگرم", "لیتر"];
const unitLabel: Record<string, string> = { g: "گرم", ml: "میلی‌لیتر", عدد: "عدد", کیلوگرم: "کیلوگرم", لیتر: "لیتر" };
const normalizedMaterialName = (value: string) => value.trim().toLocaleLowerCase("fa-IR").replace(/\\s+/g, " ");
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

function RecipeEditor({ title, name, setName, ingredients, setIngredients, inventory, addons, selectedAddonIds, setSelectedAddonIds, price, setPrice, category, setCategory, yieldQuantity, setYieldQuantity, yieldUnit, setYieldUnit, needsReview, recipeSourceSheet, active, setActive, description, setDescription, onClose, onSave, isAddon = false }: {
  title: string; name: string; setName: (v: string) => void; ingredients: CafeIngredient[]; setIngredients: (v: CafeIngredient[]) => void;
  inventory: StockItem[]; addons: CafeAddon[]; selectedAddonIds: string[]; setSelectedAddonIds: (v: string[]) => void;
  price: number; setPrice: (v: number) => void; category: string; setCategory: (v: string) => void;
  yieldQuantity?: number; setYieldQuantity: (v: number | undefined) => void; yieldUnit: string; setYieldUnit: (v: string) => void; needsReview: boolean; recipeSourceSheet?: string;
  active: boolean; setActive: (v: boolean) => void; description: string; setDescription: (v: string) => void;
  onClose: () => void; onSave: (recipeReviewed?: boolean) => void; isAddon?: boolean;
}) {
  const [materialSearch, setMaterialSearch] = useState("");
  const [recipeReviewed, setRecipeReviewed] = useState(!needsReview);
  const [showMaterialPicker, setShowMaterialPicker] = useState<number | null>(null);
  const cost = ingredients.reduce((sum, entry) => sum + entry.amount * entry.unitCost, 0);
  const filteredStock = inventory.filter(item => item.name.toLowerCase().includes(materialSearch.toLowerCase()));
  const patch = (index: number, patchValue: Partial<CafeIngredient>) => setIngredients(ingredients.map((entry, i) => i === index ? { ...entry, ...patchValue } : entry));
  const addIngredient = () => setIngredients([...ingredients, { name: "", amount: 1, unit: "g", unitCost: 0 }]);
  const updateMaterialName = (index: number, name: string) => { const match = inventory.find(item => normalizedMaterialName(item.name) === normalizedMaterialName(name)); if (match) { const unit = recipeUnitForStock(match); patch(index, { name, inventoryItemId: match.id, unit, unitCost: recipeUnitPrice(match, unit) }); } else { patch(index, { name, inventoryItemId: undefined, unit: guessRecipeUnit(name), unitCost: 0 }); } };
  const addStockMaterial = (index: number, item: StockItem) => { const unit = recipeUnitForStock(item); patch(index, { name: item.name, unit, inventoryItemId: item.id, unitCost: recipeUnitPrice(item, unit) }); setShowMaterialPicker(null); setMaterialSearch(""); };
  return <div className="cm-overlay" onMouseDown={onClose}>
    <section className="cm-editor" onMouseDown={event => event.stopPropagation()} role="dialog" aria-modal="true" aria-label={title}>
      <header className="cm-editor-head"><div><span className="cm-kicker">{isAddon ? "ADD-ON RECIPE" : "PRODUCT & RECIPE"}</span><h2>{title}</h2><p>مشخصات، وضعیت فروش و مواد مصرفی را یک‌جا مدیریت کنید.</p></div><button className="cm-icon-button" onClick={onClose} aria-label="بستن"><X/></button></header>
      <div className="cm-editor-body">
        <div className="cm-editor-main">
          <div className="cm-section-title"><span className="cm-step">۱</span><div><b>مشخصات اصلی</b><small>اطلاعاتی که در منو و صندوق نمایش داده می‌شود</small></div></div>
          <div className="cm-fields">
            <label className="cm-field cm-field-wide"><span>نام {isAddon ? "افزودنی" : "محصول"} <i>*</i></span><input autoFocus value={name} onChange={e => setName(e.target.value)} placeholder={isAddon ? "مثلاً شات اسپرسو اضافه" : "مثلاً لاته"}/></label>
            {!isAddon && <label className="cm-field"><span>دسته‌بندی</span><Select value={category} onChange={setCategory} options={cafeCategories.map(item => ({ label: item.name, value: item.name }))}/></label>}
            <label className="cm-field"><span>قیمت فروش (تومان)</span><input type="number" min="0" value={price} onChange={e => setPrice(Math.max(0, Number(e.target.value) || 0))}/></label>
            {!isAddon && <label className="cm-field cm-field-wide"><span>توضیحات</span><textarea value={description} onChange={e => setDescription(e.target.value)} placeholder="توضیح کوتاه برای منوی دیجیتال…"/></label>}
          </div>
          {!isAddon && <div className="cm-yield-fields"><label className="cm-field"><span>خروجی رسپی (اختیاری)</span><input type="number" min="0" value={yieldQuantity ?? ""} onChange={e => setYieldQuantity(e.target.value === "" ? undefined : Math.max(0, Number(e.target.value) || 0))} placeholder="مثلاً ۷"/></label><label className="cm-field"><span>واحد خروجی</span><Select value={yieldUnit} onChange={setYieldUnit} placeholder="انتخاب واحد" options={["عدد","بسته","گرم","کیلوگرم","لیتر"].map(unit => ({ label: unit, value: unit }))}/></label></div>}
          {needsReview && <><div className="cm-source-note"><AlertTriangle size={15}/><span><b>رسپی نیازمند بازبینی است</b><small>{recipeSourceSheet ? "منبع: فایل مرجع منو، شیت " + recipeSourceSheet : "این رسپی نمونه تأیید نشده است؛ قبل از فعال‌سازی، مواد و مقدارها را با دستور کافه تطبیق دهید."}</small></span></div><label className="cm-review-confirm"><input type="checkbox" checked={recipeReviewed} onChange={e => setRecipeReviewed(e.target.checked)}/><span>مواد و مقدارهای رسپی را با دستور واقعی کافه تطبیق دادم.</span></label></>}
          <label className="cm-switch-row"><span><b>قابل سفارش باشد</b><small>با غیرفعال‌کردن، در منوی مشتری و صندوق نمایش داده نمی‌شود.</small></span><button type="button" className={"cm-switch" + (active ? " on" : "")} onClick={() => setActive(!active)} aria-pressed={active}><i/></button></label>
          {!isAddon && <><div className="cm-section-title cm-section-spaced"><span className="cm-step">۲</span><div><b>افزودنی‌های قابل انتخاب</b><small>افزودنی‌های فعال را به این محصول متصل کنید.</small></div></div><div className="cm-addon-picker">
            {addons.filter(item => item.active !== false).map(addon => <button type="button" key={addon.id} className={"cm-addon-chip" + (selectedAddonIds.includes(addon.id) ? " selected" : "")} onClick={() => setSelectedAddonIds(selectedAddonIds.includes(addon.id) ? selectedAddonIds.filter(id => id !== addon.id) : [...selectedAddonIds, addon.id])}><span className="cm-chip-check">{selectedAddonIds.includes(addon.id) ? <Check size={12}/> : <Plus size={12}/>}</span><span>{addon.name}</span><small>{money(addon.price)}</small></button>)}
            {!addons.some(item => item.active !== false) && <p className="cm-muted">هنوز افزودنی فعالی ثبت نشده است.</p>}
          </div></>}
        </div>
        <aside className="cm-recipe-side">
          <div className="cm-recipe-title"><div><span className="cm-step">{isAddon ? "۲" : "۳"}</span><div><b>رسپی و مواد اولیه</b><small>مصرف هر واحد محصول</small></div></div><button className="cm-add-line" onClick={addIngredient}><Plus size={15}/> افزودن ماده</button></div>
          {ingredients.length === 0 && <div className="cm-recipe-empty"><BookOpen size={23}/><b>رسپی هنوز تعریف نشده</b><span>مواد مصرفی را اضافه کنید تا هزینه و موجودی قابل پیگیری شود.</span><button onClick={addIngredient}><Plus size={15}/> افزودن اولین ماده</button></div>}
          <div className="cm-ingredient-list">{ingredients.map((entry, index) => <div className="cm-ingredient-card" key={index}>
            <div className="cm-ingredient-top"><span>ماده {number(index + 1)}</span><button onClick={() => setIngredients(ingredients.filter((_, i) => i !== index))} aria-label="حذف ماده"><Trash2 size={15}/></button></div>
            <div className="cm-material-field">
              <input value={entry.name} onFocus={() => { setShowMaterialPicker(index); setMaterialSearch(entry.name); }} onChange={e => { updateMaterialName(index, e.target.value); setMaterialSearch(e.target.value); setShowMaterialPicker(index); }} placeholder="نام ماده اولیه را جست‌وجو کنید"/>
              {showMaterialPicker === index && <><button className="cm-picker-away" onClick={() => setShowMaterialPicker(null)} aria-label="بستن پیشنهادها"/><div className="cm-material-results">
                {filteredStock.map(item => <button key={item.id || item.name} onClick={() => addStockMaterial(index, item)}><span><b>{item.name}</b><small>{number(item.qty)} {unitLabel[item.unit] || item.unit} موجود</small></span><Check size={14}/></button>)}
                {materialSearch.trim() && !inventory.some(item => item.name.toLowerCase() === materialSearch.toLowerCase()) && <button className="cm-create-material" onClick={() => { patch(index, { name: materialSearch.trim(), inventoryItemId: undefined }); setShowMaterialPicker(null); }}><Plus size={14}/> استفاده از «{materialSearch}»؛ هنگام ذخیره در مواد اولیه ثبت می‌شود</button>}
                {filteredStock.length === 0 && !materialSearch.trim() && <p>ماده‌ای پیدا نشد؛ نام جدید را تایپ کنید.</p>}
              </div></>}
            </div>
            <div className="cm-ingredient-fields"><label><span>مقدار</span><input type="number" min="0" value={entry.amount} onChange={e => patch(index, { amount: Math.max(0, Number(e.target.value) || 0) })}/></label><label><span>واحد</span><Select value={entry.unit} onChange={unit => patch(index, { unit })} options={units.map(unit => ({ label: unitLabel[unit], value: unit }))}/></label><label><span>هزینه هر واحد</span><input type="number" min="0" value={entry.unitCost} onChange={e => patch(index, { unitCost: Math.max(0, Number(e.target.value) || 0) })}/></label></div>
            <label className="cm-ingredient-note"><span>یادداشت / توضیح واحد</span><input value={entry.note || ""} onChange={e => patch(index, { note: e.target.value })} placeholder="مثلاً ۱ عدد؛ در صورت نیاز"/></label>
            <div className="cm-ingredient-cost"><span>{entry.amount > 0 ? "هزینه این ردیف" : "مقدار نیازمند بررسی"}</span><b>{entry.amount > 0 ? money(entry.amount * entry.unitCost) : "نامشخص"}</b></div>
          </div>)}</div>
          <div className="cm-recipe-total"><span>بهای تمام‌شده تقریبی</span><b>{money(cost)}</b><small>بر اساس هزینه‌های واردشده در رسپی</small></div>
        </aside>
      </div>
      <footer className="cm-editor-footer"><span className="cm-footer-note"><AlertTriangle size={14}/> پیش از فعال‌سازی، صحت مقادیر رسپی را بررسی کنید.</span><div><button className="cm-button cm-button-quiet" onClick={onClose}>انصراف</button><button className="cm-button cm-button-primary" onClick={() => onSave(recipeReviewed)} disabled={!name.trim()}>ذخیره {isAddon ? "افزودنی" : "محصول"}</button></div></footer>
    </section>
  </div>;
}

export function CafeMenuManagement({ items, setItems, addons, setAddons, inventoryItems, onRecipeSave, toast, materialsContent, onScanMenu }: {
  items: CafeMenuItem[]; setItems: Dispatch<SetStateAction<CafeMenuItem[]>>;
  addons: CafeAddon[]; setAddons: Dispatch<SetStateAction<CafeAddon[]>>;
  inventoryItems: StockItem[]; onRecipeSave: (ingredients: CafeIngredient[]) => CafeIngredient[];
  toast: (message: string) => void; materialsContent: ReactNode; onScanMenu: () => void;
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
  const [addonName, setAddonName] = useState("");
  const [addonPrice, setAddonPrice] = useState("15000");

  const visibleItems = useMemo(() => items.filter(item =>
    (category === "all" || item.category === category) &&
    (status === "all" || (status === "active" ? item.active : !item.active)) &&
    (!search || item.name.toLowerCase().includes(search.toLowerCase()) || item.category.toLowerCase().includes(search.toLowerCase()))
  ).sort((a, b) => sort === "price" ? a.price - b.price : sort === "recent" ? b.id.localeCompare(a.id) : a.name.localeCompare(b.name, "fa")), [items, category, status, search, sort]);
  const activeCount = items.filter(item => item.active).length;
  const recipeCount = items.filter(item => item.ingredients.length > 0 && !item.recipeNeedsReview).length;
  const incompleteCount = items.filter(item => !item.ingredients.length || item.recipeNeedsReview).length;

  const openNewItem = () => setEditorItem({ id: "custom-" + Date.now(), name: "", category: category === "all" ? "اسپرسو بار" : category, price: 0, cost: 0, description: "", active: false, ingredients: [], addons: [], source: "custom" });
  const saveItem = (recipeReviewed = false) => {
    if (!editorItem?.name.trim()) return;
    const ingredients = onRecipeSave(editorItem.ingredients);
    const cost = ingredients.reduce((sum, ingredient) => sum + ingredient.amount * ingredient.unitCost, 0);
    const hasIncompleteRecipe = !ingredients.length || ingredients.some(ingredient => !ingredient.name.trim() || !(ingredient.amount > 0) || !ingredient.unit);
    const updated = { ...editorItem, name: editorItem.name.trim(), ingredients, cost, recipeNeedsReview: editorItem.recipeNeedsReview ? (!recipeReviewed || hasIncompleteRecipe) : false };
    setItems(current => current.some(item => item.id === updated.id) ? current.map(item => item.id === updated.id ? updated : item) : [updated, ...current]);
    setEditorItem(null);
    toast("محصول و رسپی ذخیره شدند؛ مواد جدید به فهرست مواد اولیه متصل شدند.");
  };
  const saveAddon = () => {
    if (!editorAddon?.name.trim()) return;
    const ingredients = onRecipeSave(editorAddon.ingredients);
    setAddons(current => current.some(item => item.id === editorAddon.id) ? current.map(item => item.id === editorAddon.id ? { ...editorAddon, name: editorAddon.name.trim(), ingredients } : item) : [{ ...editorAddon, name: editorAddon.name.trim(), ingredients }, ...current]);
    setEditorAddon(null);
    toast("افزودنی و رسپی آن ذخیره شدند.");
  };
  const addAddon = () => {
    if (!addonName.trim() || Number(addonPrice) < 0) { toast("نام و قیمت معتبر وارد کنید."); return; }
    setEditorAddon({ id: "addon-" + Date.now(), name: addonName.trim(), price: Math.max(0, Number(addonPrice) || 0), ingredients: [], active: false });
    setAddonName(""); setAddonPrice("15000");
  };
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
  const applyBulk = () => {
    if (!selected.length) return;
    const value = Math.max(0, Number(bulkValue) || 0);
    setItems(current => current.map(item => {
      if (!selected.includes(item.id)) return item;
      if (bulkAction === "activate") return { ...item, active: true };
      if (bulkAction === "draft") return { ...item, active: false };
      if (bulkAction === "category") return { ...item, category: bulkCategory };
      if (bulkAction === "increase") return { ...item, price: Math.round(item.price * (1 + value / 100)) };
      if (bulkAction === "decrease") return { ...item, price: Math.max(0, Math.round(item.price * (1 - value / 100))) };
      return item;
    }));
    toast("عملیات گروهی روی " + number(selected.length) + " محصول اعمال شد.");
    setSelected([]); setBulkOpen(false);
  };
  const removeItem = (item: CafeMenuItem) => {
    if (!window.confirm("محصول «" + item.name + "» از منو حذف شود؟")) return;
    setItems(current => current.filter(entry => entry.id !== item.id));
    setSelected(current => current.filter(id => id !== item.id));
    toast("محصول از منو حذف شد.");
  };
  const editItem = (item: CafeMenuItem) => setEditorItem({ ...item, ingredients: item.ingredients.map(entry => ({ ...entry })), addons: [...item.addons] });

  return <section className="cm-workspace">
    <header className="cm-page-heading">
      <div><span className="cm-kicker">CAFE MENU</span><h1>مدیریت منو</h1><p>محصولات، افزودنی‌ها، رسپی و مواد اولیه کافه</p></div>
      <div className="cm-page-actions"><button className="cm-button cm-button-quiet" onClick={onScanMenu}><ShoppingBag size={16}/> اسکن منو</button><button className="cm-button cm-button-primary" onClick={openNewItem}><Plus size={17}/> محصول جدید</button></div>
    </header>
    <div className="cm-tabs" role="tablist" aria-label="مدیریت منو">
      <button role="tab" aria-selected={tab === "products"} className={tab === "products" ? "active" : ""} onClick={() => setTab("products")}><Utensils size={17}/><span>محصولات و رسپی‌ها</span><b>{number(items.length)}</b></button>
      <button role="tab" aria-selected={tab === "addons"} className={tab === "addons" ? "active" : ""} onClick={() => setTab("addons")}><Layers3 size={17}/><span>افزودنی‌ها</span><b>{number(addons.length)}</b></button>
      <button role="tab" aria-selected={tab === "materials"} className={tab === "materials" ? "active" : ""} onClick={() => setTab("materials")}><Package size={17}/><span>مواد اولیه و خرید</span><b>{number(inventoryItems.length)}</b></button>
    </div>

    {tab === "products" && <>
      <div className="cm-stat-grid">
        <article><span className="cm-stat-icon"><Utensils/></span><div><small>کل محصولات</small><b>{number(items.length)}</b><em>در کاتالوگ کافه</em></div></article>
        <article><span className="cm-stat-icon"><CheckCircle2/></span><div><small>قابل سفارش</small><b>{number(activeCount)}</b><em>محصول فعال</em></div></article>
        <article><span className="cm-stat-icon"><BookOpen/></span><div><small>رسپی تکمیل‌شده</small><b>{number(recipeCount)}</b><em>دارای مواد مصرفی</em></div></article>
        <article className={incompleteCount ? "attention" : ""}><span className="cm-stat-icon"><AlertTriangle/></span><div><small>نیازمند تکمیل رسپی</small><b>{number(incompleteCount)}</b><em>پیش از انتشار بررسی شود</em></div></article>
      </div>
      <div className="cm-toolbar"><div className="cm-search"><Search size={17}/><input value={search} onChange={e => setSearch(e.target.value)} placeholder="نام محصول را جست‌وجو کنید"/>{search && <button onClick={() => setSearch("")}><X size={15}/></button>}</div><Select value={status} onChange={setStatus} options={[{ label: "همه وضعیت‌ها", value: "all" }, { label: "فعال", value: "active" }, { label: "پیش‌نویس", value: "draft" }]}/><Select value={sort} onChange={setSort} options={[{ label: "مرتب‌سازی: نام", value: "name" }, { label: "قیمت: کم به زیاد", value: "price" }, { label: "تازه‌ترها", value: "recent" }]}/></div><div className="cm-category-chips" aria-label="فیلتر دسته‌بندی"><button className={category === "all" ? "active" : ""} onClick={() => setCategory("all")}>همه دسته‌ها</button>{cafeCategories.map(item => <button key={item.id} className={category === item.name ? "active" : ""} onClick={() => setCategory(item.name)}>{item.name}</button>)}</div>
      {selected.length > 0 && <div className="cm-bulk-bar"><div><CheckCircle2 size={17}/><b>{number(selected.length)} محصول انتخاب شده</b><small>عملیات روی موارد انتخاب‌شده</small></div><button className="cm-button cm-button-quiet" onClick={() => setBulkOpen(true)}><SlidersHorizontal size={15}/> عملیات گروهی</button><button className="cm-text-button" onClick={() => setSelected([])}>لغو انتخاب</button></div>}
      <div className="cm-list-head"><div><b>فهرست محصولات</b><span>{number(visibleItems.length)} مورد</span></div><button className="cm-text-button" onClick={() => setSelected(selected.length === visibleItems.length ? [] : visibleItems.map(item => item.id))}>{selected.length === visibleItems.length && visibleItems.length ? "لغو انتخاب همه" : "انتخاب همه نتایج"}</button></div>
      {visibleItems.length ? <div className="cm-product-grid">{visibleItems.map(item => <article className="cm-product-card" key={item.id}>
        <div className="cm-card-top"><div className="cm-product-symbol"><Coffee size={20}/></div><span className={"cm-status-pill " + (item.active ? "active" : "draft")}>{item.active ? "فعال" : "پیش‌نویس"}</span><label className="cm-card-check"><input type="checkbox" checked={selected.includes(item.id)} onChange={() => toggleSelected(item.id)}/><i/></label></div>
        <div className="cm-card-title"><h3>{item.name}</h3><span>{item.category}</span></div>
        <div className="cm-card-prices"><div><small>قیمت فروش</small><b>{money(item.price)}</b></div><div><small>بهای تمام‌شده</small><b>{item.cost ? money(item.cost) : "ثبت نشده"}</b></div></div>
        <div className="cm-card-recipe"><span className={item.recipeNeedsReview || !item.ingredients.length ? "no-recipe" : "has-recipe"}>{item.recipeNeedsReview || !item.ingredients.length ? <AlertTriangle size={14}/> : <CheckCircle2 size={14}/>} {item.recipeNeedsReview ? "رسپی نیازمند بازبینی" : item.ingredients.length ? number(item.ingredients.length) + " ماده در رسپی" : "رسپی تعریف نشده"}</span><span>{item.addons.length ? number(item.addons.length) + " افزودنی متصل" : "بدون افزودنی"}</span></div>
        <div className="cm-card-actions"><button className="cm-button cm-button-quiet" onClick={() => editItem(item)}><Pencil size={14}/> ویرایش محصول و رسپی</button><button className="cm-icon-button" title={item.active ? "انتقال به پیش‌نویس" : "فعال‌سازی"} onClick={() => setItems(current => current.map(entry => entry.id === item.id ? { ...entry, active: !entry.active } : entry))}><Power size={16}/></button><button className="cm-icon-button danger" title="حذف محصول" onClick={() => removeItem(item)}><Trash2 size={16}/></button></div>
      </article>)}</div> : <div className="cm-empty"><Search size={26}/><b>محصولی با این مشخصات پیدا نشد</b><span>فیلترها را تغییر دهید یا یک محصول جدید بسازید.</span><button className="cm-button cm-button-primary" onClick={openNewItem}><Plus size={16}/> افزودن محصول</button></div>}
      <section className="cm-library"><div className="cm-library-head"><div><span className="cm-kicker">STARTER CATALOG</span><h2>افزودن از کتابخانه RINNA</h2><p>الگوها به‌صورت پیش‌نویس اضافه می‌شوند؛ رسپی مرجع باید با دستور واقعی کافه تطبیق داده شود.</p></div><button className="cm-button cm-button-quiet" onClick={() => addTemplates()}><Copy size={15}/> افزودن همه الگوها</button></div><div className="cm-library-categories">{cafeCategories.map(item => <button key={item.id} onClick={() => addTemplates(item.name)}><span>{item.name}</span><small>{number(cafeStarterCatalog.filter(template => template.category === item.name).length)} الگو</small><Plus size={15}/></button>)}</div></section>
    </>}

    {tab === "addons" && <section className="cm-addon-view"><div className="cm-subhead"><div><span className="cm-kicker">MODIFIER CATALOG</span><h2>کتابخانه افزودنی‌ها</h2><p>هر افزودنی رسپی مستقل دارد و فقط هنگام انتخاب در سفارش مصرف می‌شود.</p></div><span className="cm-count-badge">{number(addons.length)} افزودنی</span></div>
      <div className="cm-addon-create"><label><span>نام افزودنی جدید</span><input value={addonName} onChange={e => setAddonName(e.target.value)} placeholder="مثلاً شات اسپرسو اضافه"/></label><label><span>قیمت فروش (تومان)</span><input type="number" min="0" value={addonPrice} onChange={e => setAddonPrice(e.target.value)}/></label><button className="cm-button cm-button-primary" onClick={addAddon}><Plus size={16}/> ساخت افزودنی و تعریف رسپی</button></div>
      {addons.length ? <div className="cm-addon-grid">{addons.map(addon => <article className="cm-addon-card" key={addon.id}><div className="cm-addon-card-head"><span className="cm-addon-symbol"><Layers3 size={18}/></span><button className={"cm-status-pill " + (addon.active === false ? "draft" : "active")} onClick={() => setAddons(current => current.map(item => item.id === addon.id ? { ...item, active: item.active === false } : item))}>{addon.active === false ? "غیرفعال" : "فعال"}</button></div><h3>{addon.name}</h3><b className="cm-addon-price">{money(addon.price)}</b><div className="cm-addon-recipe-status">{addon.ingredients.length ? <><CheckCircle2 size={14}/> {number(addon.ingredients.length)} ماده در رسپی</> : <><AlertTriangle size={14}/> رسپی ثبت نشده</>}</div><div className="cm-addon-actions"><button className="cm-button cm-button-quiet" onClick={() => setEditorAddon({ ...addon, ingredients: addon.ingredients.map(entry => ({ ...entry })) })}><Pencil size={14}/> ویرایش رسپی</button><button className="cm-icon-button danger" onClick={() => { if (window.confirm("افزودنی حذف شود؟")) setAddons(current => current.filter(item => item.id !== addon.id)); }}><Trash2 size={15}/></button></div></article>)}</div> : <div className="cm-empty"><Layers3 size={25}/><b>کتابخانه افزودنی‌ها خالی است</b><span>از فرم بالا اولین افزودنی را ایجاد کنید.</span></div>}
    </section>}

    {tab === "materials" && <div className="cm-materials-view">{materialsContent}</div>}

    {editorItem && <RecipeEditor title={editorItem.id.startsWith("custom-") ? "محصول جدید" : "ویرایش محصول"} name={editorItem.name} setName={name => setEditorItem(current => current ? { ...current, name } : current)} ingredients={editorItem.ingredients} setIngredients={ingredients => setEditorItem(current => current ? { ...current, ingredients } : current)} inventory={inventoryItems} addons={addons} selectedAddonIds={editorItem.addons.map(item => item.id)} setSelectedAddonIds={ids => setEditorItem(current => current ? { ...current, addons: addons.filter(addon => ids.includes(addon.id)) } : current)} price={editorItem.price} setPrice={price => setEditorItem(current => current ? { ...current, price } : current)} category={editorItem.category} setCategory={category => setEditorItem(current => current ? { ...current, category } : current)} yieldQuantity={editorItem.recipeYieldQuantity} setYieldQuantity={recipeYieldQuantity => setEditorItem(current => current ? { ...current, recipeYieldQuantity } : current)} yieldUnit={editorItem.recipeYieldUnit || ""} setYieldUnit={recipeYieldUnit => setEditorItem(current => current ? { ...current, recipeYieldUnit } : current)} needsReview={Boolean(editorItem.recipeNeedsReview)} recipeSourceSheet={editorItem.recipeSourceSheet} active={editorItem.active} setActive={active => setEditorItem(current => current ? { ...current, active } : current)} description={editorItem.description} setDescription={description => setEditorItem(current => current ? { ...current, description } : current)} onClose={() => setEditorItem(null)} onSave={reviewed => saveItem(reviewed)}/>}
    {editorAddon && <RecipeEditor title="تعریف رسپی افزودنی" name={editorAddon.name} setName={name => setEditorAddon(current => current ? { ...current, name } : current)} ingredients={editorAddon.ingredients} setIngredients={ingredients => setEditorAddon(current => current ? { ...current, ingredients } : current)} inventory={inventoryItems} addons={[]} selectedAddonIds={[]} setSelectedAddonIds={() => {}} price={editorAddon.price} setPrice={price => setEditorAddon(current => current ? { ...current, price } : current)} category="" setCategory={() => {}} yieldQuantity={undefined} setYieldQuantity={() => {}} yieldUnit="" setYieldUnit={() => {}} needsReview={false} active={editorAddon.active !== false} setActive={active => setEditorAddon(current => current ? { ...current, active } : current)} description="" setDescription={() => {}} onClose={() => setEditorAddon(null)} onSave={() => saveAddon()} isAddon/>}
    {bulkOpen && <div className="cm-overlay" onMouseDown={() => setBulkOpen(false)}><section className="cm-bulk-dialog" onMouseDown={e => e.stopPropagation()}><header className="cm-editor-head"><div><span className="cm-kicker">BULK ACTIONS</span><h2>عملیات گروهی</h2><p>{number(selected.length)} محصول انتخاب شده است.</p></div><button className="cm-icon-button" onClick={() => setBulkOpen(false)}><X/></button></header><div className="cm-bulk-options">{[{value:"activate",label:"فعال‌سازی محصولات",desc:"نمایش در منو و صندوق"},{value:"draft",label:"انتقال به پیش‌نویس",desc:"خروج موقت از منوی قابل سفارش"},{value:"category",label:"تغییر دسته‌بندی",desc:"انتقال همه موارد به یک دسته"},{value:"increase",label:"افزایش قیمت",desc:"افزایش درصدی قیمت فعلی"},{value:"decrease",label:"کاهش قیمت",desc:"کاهش درصدی قیمت فعلی"}].map(option => <button key={option.value} className={bulkAction === option.value ? "selected" : ""} onClick={() => setBulkAction(option.value)}><span className="cm-radio-dot"/><span><b>{option.label}</b><small>{option.desc}</small></span></button>)}</div>{bulkAction === "category" ? <label className="cm-field"><span>دسته‌بندی مقصد</span><Select value={bulkCategory} onChange={setBulkCategory} options={cafeCategories.map(item => ({ label: item.name, value: item.name }))}/></label> : ["increase","decrease"].includes(bulkAction) ? <label className="cm-field"><span>درصد تغییر قیمت</span><input type="number" min="0" value={bulkValue} onChange={e => setBulkValue(e.target.value)}/></label> : null}<footer className="cm-editor-footer"><button className="cm-button cm-button-quiet" onClick={() => setBulkOpen(false)}>انصراف</button><button className="cm-button cm-button-primary" onClick={applyBulk}>اعمال روی {number(selected.length)} محصول</button></footer></section></div>}
  </section>;
}
