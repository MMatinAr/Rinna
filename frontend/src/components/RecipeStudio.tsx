import { useMemo, useState } from "react";
import { ArrowRight, BookOpen, Check, ChevronDown, CircleAlert, FlaskConical, Layers3, Plus, Search, Trash2 } from "lucide-react";
import {
  emptyRecipeStudio, explodeRecipe, RECIPE_STUDIO_STORAGE_KEY, validateRecipe,
  type CatalogItem, type CatalogKind, type ComponentRole, type Recipe, type RecipeComponent, type RecipeStudioState, type RecipeVersion
} from "../data/recipeModel";
import "./RecipeStudio.css";

const uid = () => typeof crypto !== "undefined" && "randomUUID" in crypto ? crypto.randomUUID() : "r-" + Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
const kindLabels: Record<CatalogKind, string> = { ingredient: "ماده اولیه", preparation: "نیمه‌آماده", product: "محصول قابل فروش", modifier: "افزودنی", companion: "آیتم همراه" };
const roleLabels: Record<ComponentRole, string> = { fixed: "جزء ثابت", included: "همراه محصول", optional: "انتخابی مشتری" };
const readState = (): RecipeStudioState => {
  try {
    const saved = localStorage.getItem(RECIPE_STUDIO_STORAGE_KEY);
    if (!saved) return emptyRecipeStudio;
    const parsed = JSON.parse(saved) as RecipeStudioState;
    return parsed?.schemaVersion === 1 && Array.isArray(parsed.catalog) && Array.isArray(parsed.recipes) ? parsed : emptyRecipeStudio;
  } catch { return emptyRecipeStudio; }
};
const moneylessUnitLabels = { g: "گرم", kg: "کیلوگرم", ml: "میلی‌لیتر", l: "لیتر", pcs: "عدد" };
const unitBase = (unit: string) => unit === "kg" ? "g" : unit === "l" ? "ml" : unit === "pcs" ? "pcs" : unit;
const blankVersion = (): RecipeVersion => ({ id: uid(), version: 1, status: "draft", outputQuantity: 1, outputUnit: "pcs", components: [], preparationNotes: "", createdAt: new Date().toISOString() });

export default function RecipeStudio() {
  const [state, setState] = useState<RecipeStudioState>(readState);
  const [filter, setFilter] = useState<"all" | CatalogKind>("all");
  const [query, setQuery] = useState("");
  const [selectedId, setSelectedId] = useState("");
  const [draftName, setDraftName] = useState("");
  const [draftKind, setDraftKind] = useState<CatalogKind>("product");
  const [draftCategory, setDraftCategory] = useState("");
  const [draftUnit, setDraftUnit] = useState<"g" | "ml" | "pcs">("pcs");
  const [showCreate, setShowCreate] = useState(false);
  const [componentSearch, setComponentSearch] = useState("");
  const [newIngredient, setNewIngredient] = useState("");
  const [componentAmount, setComponentAmount] = useState("1");
  const [componentUnit, setComponentUnit] = useState<RecipeComponent["unit"]>("g");
  const [componentRole, setComponentRole] = useState<ComponentRole>("fixed");
  const [outputQuantity, setOutputQuantity] = useState("1");
  const [outputUnit, setOutputUnit] = useState<RecipeVersion["outputUnit"]>("pcs");
  const [notes, setNotes] = useState("");
  const [message, setMessage] = useState("");

  const persist = (next: RecipeStudioState) => {
    setState(next);
    localStorage.setItem(RECIPE_STUDIO_STORAGE_KEY, JSON.stringify(next));
  };
  const visible = useMemo(() => state.catalog.filter(item => (filter === "all" || item.kind === filter) && item.name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())), [state, filter, query]);
  const selected = state.catalog.find(item => item.id === selectedId);
  const recipe = state.recipes.find(item => item.itemId === selectedId);
  const version = recipe?.versions.find(item => item.version === recipe.currentVersion);
  const selectedComponents = version?.components || [];
  const validation = selected && version ? validateRecipe(state, selected.id, version) : [];
  const consumption = useMemo(() => {
    if (!selected || !version) return [];
    try {
      return [...explodeRecipe(state, selected.id).entries()].map(([id, quantity]) => ({ item: state.catalog.find(entry => entry.id === id), quantity })).filter(entry => entry.item);
    } catch { return []; }
  }, [state, selected, version]);

  const createItem = () => {
    if (draftName.trim().length < 2) { setMessage("نام آیتم را وارد کنید."); return; }
    const item: CatalogItem = { id: uid(), name: draftName.trim(), kind: draftKind, category: draftCategory.trim() || "بدون دسته‌بندی", baseUnit: draftUnit, active: true, createdAt: new Date().toISOString(), updatedAt: new Date().toISOString() };
    const next = { ...state, catalog: [item, ...state.catalog] };
    if (draftKind !== "ingredient") next.recipes = [{ id: uid(), itemId: item.id, currentVersion: 1, versions: [blankVersion()] }, ...state.recipes];
    persist(next); setSelectedId(item.id); setDraftName(""); setDraftCategory(""); setShowCreate(false); setMessage("آیتم به کاتالوگ یکپارچه اضافه شد.");
  };
  const addComponent = (itemId: string) => {
    if (!selected || !version) return;
    const amount = Number(componentAmount);
    if (!(amount > 0)) { setMessage("مقدار جزء باید بیشتر از صفر باشد."); return; }
    const component: RecipeComponent = { id: uid(), itemId, quantity: amount, unit: componentUnit, role: componentRole };
    const updatedVersion = { ...version, components: [...version.components, component] };
    const errors = validateRecipe(state, selected.id, updatedVersion);
    if (errors.some(error => error.includes("چرخه"))) { setMessage(errors.find(error => error.includes("چرخه")) || "چرخه نامعتبر"); return; }
    const next = { ...state, recipes: state.recipes.map(entry => entry.itemId === selected.id ? { ...entry, versions: entry.versions.map(v => v.version === version.version ? updatedVersion : v) } : entry) };
    persist(next); setComponentSearch(""); setMessage("جزء به رسپی اضافه شد.");
  };
  const createIngredientInline = () => {
    if (!newIngredient.trim()) { setMessage("نام ماده اولیه را وارد کنید."); return; }
    const item: CatalogItem = { id: uid(), name: newIngredient.trim(), kind: "ingredient", category: "مواد اولیه", baseUnit: unitBase(componentUnit) as CatalogItem["baseUnit"], active: true, createdAt: new Date().toISOString(), updatedAt: new Date().toISOString() };
    if (!selected || !version) return;
    const component: RecipeComponent = { id: uid(), itemId: item.id, quantity: Number(componentAmount) || 1, unit: componentUnit, role: componentRole };
    const next: RecipeStudioState = { ...state, catalog: [item, ...state.catalog], recipes: state.recipes.map(entry => entry.itemId === selected.id ? { ...entry, versions: entry.versions.map(v => v.version === version.version ? { ...v, components: [...v.components, component] } : v) } : entry) };
    const errors = validateRecipe(next, selected.id, next.recipes.find(entry => entry.itemId === selected.id)!.versions.find(v => v.version === version.version)!);
    if (errors.some(error => error.includes("چرخه"))) { setMessage("این ماده باعث ایجاد چرخه در رسپی می‌شود."); return; }
    persist(next); setNewIngredient(""); setMessage("ماده اولیه ساخته و به رسپی اضافه شد.");
  };
  const updateRecipe = (patch: Partial<RecipeVersion>) => {
    if (!selected || !version) return;
    persist({ ...state, recipes: state.recipes.map(entry => entry.itemId === selected.id ? { ...entry, versions: entry.versions.map(v => v.version === version.version ? { ...v, ...patch } : v) } : entry) });
  };
  const removeComponent = (id: string) => updateRecipe({ components: selectedComponents.filter(component => component.id !== id) });
  const publish = () => {
    if (!selected || !version) return;
    const errors = validateRecipe(state, selected.id, version);
    if (errors.length) { setMessage(errors.join(" ")); return; }
    const published = { ...version, status: "published" as const, publishedAt: new Date().toISOString() };
    persist({ ...state, recipes: state.recipes.map(entry => entry.itemId === selected.id ? { ...entry, versions: entry.versions.map(v => v.version === version.version ? published : v) } : entry) });
    setMessage("نسخه رسپی منتشر شد.");
  };
  const startNewVersion = () => {
    if (!selected || !recipe || !version) return;
    const nextVersion = Math.max(...recipe.versions.map(entry => entry.version)) + 1;
    const cloned = { ...version, id: uid(), version: nextVersion, status: "draft" as const, createdAt: new Date().toISOString(), publishedAt: undefined, components: version.components.map(component => ({ ...component, id: uid() })) };
    persist({ ...state, recipes: state.recipes.map(entry => entry.itemId === selected.id ? { ...entry, currentVersion: nextVersion, versions: [...entry.versions, cloned] } : entry) });
    setMessage("نسخه جدید ساخته شد؛ نسخه قبلی حفظ شده است.");
  };

  return <main className="rs-shell" dir="rtl">
    <header className="rs-header"><a href="/cafe" className="rs-back"><ArrowRight size={17}/> بازگشت به پنل کافه</a><div><span className="rs-eyebrow">RINNA ERP · RECIPE STUDIO</span><h1>استودیو کاتالوگ و رسپی</h1><p>یک شناسه برای هر آیتم؛ از ماده اولیه تا محصول نهایی و افزودنی.</p></div><div className="rs-counts"><b>{state.catalog.length}</b><span>آیتم کاتالوگ</span><b>{state.recipes.length}</b><span>رسپی</span></div></header>
    <div className="rs-layout">
      <aside className="rs-catalog">
        <div className="rs-search"><Search size={16}/><input value={query} onChange={event => setQuery(event.target.value)} placeholder="جست‌وجوی کاتالوگ"/></div>
        <div className="rs-filters"><button className={filter === "all" ? "active" : ""} onClick={() => setFilter("all")}>همه</button>{(Object.keys(kindLabels) as CatalogKind[]).map(kind => <button key={kind} className={filter === kind ? "active" : ""} onClick={() => setFilter(kind)}>{kindLabels[kind]}</button>)}</div>
        <div className="rs-catalog-list">{visible.map(item => <button key={item.id} className={selectedId === item.id ? "selected" : ""} onClick={() => { setSelectedId(item.id); const found = state.recipes.find(entry => entry.itemId === item.id); const current = found?.versions.find(entry => entry.version === found.currentVersion); setOutputQuantity(String(current?.outputQuantity ?? 1)); setOutputUnit(current?.outputUnit ?? "pcs"); setNotes(current?.preparationNotes ?? ""); setMessage(""); }}><span className="rs-item-icon"><Layers3 size={16}/></span><span><b>{item.name}</b><small>{kindLabels[item.kind]} · {item.category}</small></span><ChevronDown size={15}/></button>)}{visible.length === 0 && <p className="rs-empty">آیتمی پیدا نشد. از دکمه افزودن آیتم شروع کنید.</p>}</div>
        <button className="rs-create" onClick={() => setShowCreate(v => !v)}><Plus size={16}/> افزودن آیتم جدید</button>
        {showCreate && <div className="rs-create-form"><input value={draftName} onChange={e => setDraftName(e.target.value)} placeholder="نام آیتم"/><input value={draftCategory} onChange={e => setDraftCategory(e.target.value)} placeholder="دسته‌بندی"/><div className="rs-choice">{(Object.keys(kindLabels) as CatalogKind[]).map(kind => <button key={kind} className={draftKind === kind ? "active" : ""} onClick={() => setDraftKind(kind)}>{kindLabels[kind]}</button>)}</div><div className="rs-choice">{(["g","ml","pcs"] as const).map(unit => <button key={unit} className={draftUnit === unit ? "active" : ""} onClick={() => setDraftUnit(unit)}>{moneylessUnitLabels[unit]}</button>)}</div><button className="rs-primary" onClick={createItem}>ثبت آیتم</button></div>}
      </aside>
      <section className="rs-editor">
        {!selected && <div className="rs-welcome"><BookOpen size={34}/><h2>از کاتالوگ شروع کن</h2><p>یک آیتم را انتخاب یا آیتم تازه‌ای ایجاد کن تا رسپی آن را تعریف کنیم.</p></div>}
        {selected && <><div className="rs-editor-head"><div><span className="rs-eyebrow">{kindLabels[selected.kind]}</span><h2>{selected.name}</h2><p>{selected.category} · واحد پایه: {moneylessUnitLabels[selected.baseUnit]}</p></div><span className={"rs-status " + (version?.status === "published" ? "published" : "draft")}>{version?.status === "published" ? "منتشرشده" : "پیش‌نویس"}</span></div>
          {selected.kind === "ingredient" ? <div className="rs-welcome rs-ingredient-info"><FlaskConical size={28}/><h3>ماده اولیه انبار</h3><p>این آیتم رسپی مستقل ندارد و می‌تواند در رسپی محصولات یا نیمه‌آماده‌ها استفاده شود.</p></div> : <><div className="rs-output"><label>خروجی این رسپی</label><div><input type="number" min="0.001" step="any" value={outputQuantity} onChange={e => setOutputQuantity(e.target.value)} onBlur={() => updateRecipe({ outputQuantity: Math.max(0, Number(outputQuantity) || 0) })}/><div className="rs-choice">{(["g","ml","pcs"] as const).map(unit => <button key={unit} className={outputUnit === unit ? "active" : ""} onClick={() => { setOutputUnit(unit); updateRecipe({ outputUnit: unit }); }}>{moneylessUnitLabels[unit]}</button>)}</div></div></div>
            <div className="rs-components-head"><div><h3>اجزای رسپی</h3><p>مواد اولیه، نیمه‌آماده یا آیتم همراه را انتخاب کن.</p></div><span>{selectedComponents.length} جزء</span></div>
            <div className="rs-add-component"><div className="rs-search"><Search size={15}/><input value={componentSearch} onChange={e => setComponentSearch(e.target.value)} placeholder="جست‌وجوی آیتم موجود"/></div><div className="rs-component-results">{state.catalog.filter(item => item.id !== selected.id && item.name.toLocaleLowerCase().includes(componentSearch.trim().toLocaleLowerCase())).slice(0,5).map(item => <button key={item.id} onClick={() => addComponent(item.id)}>{item.name}<small>{kindLabels[item.kind]}</small><Plus size={14}/></button>)}</div>
              <div className="rs-component-fields"><input type="number" min="0.001" step="any" value={componentAmount} onChange={e => setComponentAmount(e.target.value)} aria-label="مقدار جزء"/><div className="rs-choice">{(["g","kg","ml","l","pcs"] as const).map(unit => <button key={unit} className={componentUnit === unit ? "active" : ""} onClick={() => setComponentUnit(unit)}>{moneylessUnitLabels[unit]}</button>)}</div></div>
              <div className="rs-choice rs-role-choice">{(Object.keys(roleLabels) as ComponentRole[]).map(role => <button key={role} className={componentRole === role ? "active" : ""} onClick={() => setComponentRole(role)}>{roleLabels[role]}</button>)}</div>
              <div className="rs-inline-create"><input value={newIngredient} onChange={e => setNewIngredient(e.target.value)} placeholder="یا نام ماده اولیه جدید"/><button onClick={createIngredientInline}><Plus size={14}/> ساخت و افزودن</button></div>
            </div>
            <div className="rs-component-list">{selectedComponents.map(component => { const item = state.catalog.find(entry => entry.id === component.itemId); return <div key={component.id}><span><b>{item?.name || "آیتم حذف‌شده"}</b><small>{roleLabels[component.role]}</small></span><strong>{component.quantity} {moneylessUnitLabels[component.unit]}</strong><button onClick={() => removeComponent(component.id)} aria-label="حذف جزء"><Trash2 size={15}/></button></div>; })}{!selectedComponents.length && <p className="rs-empty">هنوز جزئی برای این رسپی ثبت نشده است.</p>}</div>
            <label className="rs-notes">مراحل آماده‌سازی و توضیحات<textarea value={notes} onChange={e => setNotes(e.target.value)} onBlur={() => updateRecipe({ preparationNotes: notes })} rows={3} placeholder="روش آماده‌سازی، زمان، دما و نکات کنترل کیفیت…"/></label>
            <div className="rs-review"><div><h3>پیش‌نمایش مصرف موجودی</h3><p>مصرف ثابت و آیتم‌های همراه؛ افزودنی انتخابی مشتری در این محاسبه لحاظ نمی‌شود.</p></div>{consumption.map(entry => <div key={entry.item!.id}><span>{entry.item!.name}</span><b>{entry.quantity.toLocaleString("fa-IR", { maximumFractionDigits: 3 })} {moneylessUnitLabels[entry.item!.baseUnit]}</b></div>)}</div>
            {validation.length > 0 && <div className="rs-errors"><CircleAlert size={16}/><span>{validation.join(" ")}</span></div>}
            <div className="rs-actions"><button className="rs-secondary" onClick={startNewVersion} disabled={!recipe}>ایجاد نسخه جدید</button><button className="rs-primary" onClick={publish}><Check size={16}/> اعتبارسنجی و انتشار رسپی</button></div>
          </>}
        </>}
      </section>
    </div>
    {message && <div className="rs-toast">{message}</div>}
    <footer className="rs-footer">پیش‌نمایش فرانت‌اند · ذخیره محلی مرورگر · قیمت‌گذاری و ثبت انبار در این ماژول انجام نمی‌شود.</footer>
  </main>;
}
