import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode, type Dispatch, type SetStateAction } from "react";
import {
  Activity, ArrowDownLeft, ArrowUpLeft, BarChart3, Bell, BookOpen, Check, CheckCheck, Store,
  ChevronDown, ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, CircleDollarSign,
  ClipboardList, Clock3, Coffee, Download, Eye, FileImage, FileText, Filter, Home,
  LayoutGrid, LogOut, Menu as MenuIcon, Moon, MoreHorizontal, Package,
  Palette, Plus, Search, Settings, ShoppingBag, SlidersHorizontal, Sparkles, Sun,
  Trash2, TrendingDown, TrendingUp, Users, Utensils, X, QrCode, ScanLine, Camera,
  Wallet, ShieldCheck, CircleAlert, Pencil, Minus, CheckCircle2, Upload, Receipt, Truck
} from "lucide-react";
import {
  cafeAddonLibrary, cafeCategories, cafeStarterCatalog,
  type CafeAddon, type CafeIngredient, type CafeMenuItem
} from "../data/cafeCatalog";
import "./CafeWorkspace.css";

import { CafeMenuManagement } from "./CafeMenuManagement";
import CafeProcurementPage from "./CafeProcurementPage";
import CafeFinancePage from "./CafeFinancePage";
import DigitalMenuStudio from "./DigitalMenuStudio";
import { cafeApiFetch, getBackendAuthSession } from "../services/cafeApiClient";
import {
  addCafeInvoiceItem, cancelSupplyOrder, checkoutCafeInvoice, closeCafeShift, confirmSupplyOrderDelivery,
  createCafeEmployee, createCafeIngredient, createCafeInvoice, createCafeSupplier, createCafeTable, createInventoryTransaction,
  createPurchaseReceipt, deleteCafeTable, downloadReportCsv, errorText, fetchBackendMenu, fetchCafeEmployees, fetchCafeExpenses,
  fetchCafeIngredients, fetchCafeInvoices, fetchCafeProfile, fetchCafeShifts, fetchCafeSuppliers, fetchCafeTables,
  fetchExpensesReport, fetchMenuPriceProposals, fetchProductsReport, fetchPurchaseReceipts, fetchSalesReport,
  fetchShiftsReport, fetchSupplyOrders, finalizeCafeShift, fromBackendPaymentMethod, fromBackendUnit,
  INVENTORY_UNIT_OPTIONS, mapBackendExpense, mapBackendIngredient, mapBackendInvoiceToSale,
  mapBackendPurchaseReceipt, mapBackendShift, mapBackendTable, openCafeShift, patchCafeProfile, payCafeOrder,
  removeCafeInvoiceItem, resendCafeEmployeeInvite, reviewMenuPriceProposal, revokeCafeEmployeeSessions, toBackendPaymentMethod,
  updateCafeEmployee, updateCafeInvoice,
  type BackendEmployee, type BackendEmployeeRole, type BackendExpensesReport, type BackendPriceProposal,
  type BackendProductsReport, type BackendSalesReport,
  type BackendShiftsReport, type BackendSupplyOrder, type CafeInventoryRow, type CafePurchaseRecord
} from "../services/cafeOperationsApi";
import type { CafeAccount, CafeStaffAccount } from "../data/cafeOnboarding";
import type { CafeCoffeePriceProposal } from "../services/coffeeMarketCafeBridge";

type Role = "owner" | "accountant" | "cashier";
type Page = "home" | "reports" | "accounting" | "menu" | "addons" | "inventory" | "users" | "digital" | "orders" | "procurement" | "settings" | "pos" | "shifts";
type CafeSale = { id:string; title?:string; createdAt:string; items:{id:string;productId?:string;name:string;price:number;qty:number;note?:string;addons?:{id:string;name:string;price:number;qty:number}[]}[]; subtotal:number; discount:number; discountType?:"amount"|"percent"; total:number; payment:string; orderType:string; table:string; customer:string; shiftId?:string; cashierName?:string; sourceOrderId?:number; sourceInvoiceId?:number };
type RemoteCafeOrder = { id:number; order_number:string; status:string; payment_status:string; subtotal:string|number; total_price:string|number; notes?:string; created_at:string; table?:{id:number;name:string;table_number:string}|null; items:{id:number;cafe_product:number;product_title:string;unit_price:string|number;quantity:number;total_price:string|number;notes?:string;addons?:{id:number;addon:number;addon_title:string;price:string|number}[]}[] };
type RemoteCafeInvoice = { id:number; invoice_number:string; status:string; order:RemoteCafeOrder };
type CafeTable = { id:string; number:string; name:string; backendId?:number };
type CafeShift = { id:string; cashierName:string; startedAt:string; endedAt?:string; status:"open"|"closed"; invoiceCount:number; total:number; paymentTotals:Record<string,number>; invoiceIds:string[]; expectedCash?:number; countedCash?:number; cashVariance?:number; finalClose?:boolean };
type CafeExpense = { id:string; title:string; category:string; amount:number; date:string; note:string };
type CafeStaff = { id:string; name:string; email:string; role:"accountant"|"cashier"; active:boolean };
type MenuOption = { label: string; value: string; description?: string };

declare global {
  interface Window {
    Tesseract?: {
      createWorker: (langs: string) => Promise<{
        recognize: (image: File) => Promise<{ data: { text: string } }>;
        terminate: () => Promise<void>;
      }>;
    };
  }
}

const money = (value: number) => new Intl.NumberFormat("fa-IR").format(Math.round(value)) + " تومان";
const number = (value: number) => new Intl.NumberFormat("fa-IR").format(value);
const hueToHex = (hue: number) => {
  const s = 0.28, l = 0.42, a = s * Math.min(l, 1 - l);
  const channel = (n: number) => {
    const k = (n + hue / 30) % 12;
    const value = l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1));
    return Math.round(255 * value).toString(16).padStart(2, "0");
  };
  return `#${channel(0)}${channel(8)}${channel(4)}`;
};
const hexToHue = (hex: string) => {
  if (!/^#[0-9a-fA-F]{6}$/.test(hex)) return 145;
  const r = parseInt(hex.slice(1,3),16)/255, g = parseInt(hex.slice(3,5),16)/255, b = parseInt(hex.slice(5,7),16)/255;
  const max = Math.max(r,g,b), min = Math.min(r,g,b), delta = max-min;
  if (!delta) return 0;
  const hue = max === r ? ((g-b)/delta)%6 : max === g ? (b-r)/delta+2 : (r-g)/delta+4;
  return Math.round((hue*60+360)%360);
};
const initialItems = cafeStarterCatalog.slice(0, 24);

function CustomSelect({ value, options, onChange, placeholder = "انتخاب کنید", className = "" }: {
  value: string; options: MenuOption[]; onChange: (value: string) => void; placeholder?: string; className?: string;
}) {
  const [open, setOpen] = useState(false);
  const current = options.find((option) => option.value === value);
  return <div className={`cw-select ${className}`}>
    <button type="button" className={`cw-select-trigger ${open ? "is-open" : ""}`} onClick={() => setOpen(!open)} aria-expanded={open}>
      <span>{current?.label || placeholder}</span><ChevronDown size={16}/>
    </button>
    {open && <>
      <button className="cw-click-away" aria-label="بستن فهرست" onClick={() => setOpen(false)} />
      <div className="cw-select-menu">
        {options.map((option) => <button type="button" key={option.value} className={`cw-select-option ${value === option.value ? "selected" : ""}`} onClick={() => { onChange(option.value); setOpen(false); }}>
          <span><b>{option.label}</b>{option.description && <small>{option.description}</small>}</span>{value === option.value && <Check size={16}/>}
        </button>)}
      </div>
    </>}
  </div>;
}

const navItems: { id: Page; label: string; icon: typeof Home; roles: Role[] }[] = [
  { id: "home", label: "خانه", icon: Home, roles: ["owner", "accountant", "cashier"] },
  { id: "reports", label: "گزارشات", icon: BarChart3, roles: ["owner"] },
  { id: "accounting", label: "حسابداری", icon: CircleDollarSign, roles: ["owner", "accountant"] },
  { id: "menu", label: "مدیریت منو", icon: Utensils, roles: ["owner"] },
  { id: "inventory", label: "موجودی و مواد اولیه", icon: Package, roles: ["owner", "accountant"] },
  { id: "users", label: "کاربران", icon: Users, roles: ["owner"] },
  { id: "digital", label: "منوی دیجیتال", icon: QrCode, roles: ["owner"] },
  { id: "orders", label: "سفارش‌های کافه", icon: ShoppingBag, roles: ["owner", "accountant"] },
  { id: "procurement", label: "خرید و تأمین کالا", icon: Truck, roles: ["owner", "accountant"] },
  { id: "settings", label: "تنظیمات", icon: Settings, roles: ["owner"] },
  { id: "pos", label: "صندوق فروش", icon: Wallet, roles: ["cashier"] },
  { id: "shifts", label: "مدیریت شیفت", icon: Clock3, roles: ["cashier", "owner"] }
];

const sales = [
  { label: "کارت‌خوان", amount: 4250000, color: "#5b8c78" },
  { label: "کارت‌به‌کارت", amount: 1280000, color: "#c59b61" },
  { label: "نقدی", amount: 760000, color: "#8b83b6" },
  { label: "اسنپ‌فود", amount: 1940000, color: "#d77f69" }
];

function CafeWorkspace({ cafeAccount, staffMember, onLogout, onManageStaff, onManageCredentials }: { cafeAccount?: CafeAccount; staffMember?: CafeStaffAccount; onLogout?: () => void; onManageStaff?: () => void; onManageCredentials?: () => void } = {}) {
  const tenantMode = Boolean(cafeAccount);
  const scopedKey = (key: string) => tenantMode ? `rinna-cafe:${cafeAccount!.slug}:${key}` : key;
  const readScoped = (key: string, fallback: string | null = null) => localStorage.getItem(scopedKey(key)) ?? fallback;
  const routeParts = window.location.pathname.split("/").filter(Boolean);
  const routeRole: Role = tenantMode ? (staffMember?.role || "owner") : routeParts.includes("accountant") ? "accountant" : routeParts.includes("cashier") ? "cashier" : "owner";
  const [role, setRole] = useState<Role>(routeRole);
  const [page, setPage] = useState<Page>(routeRole === "cashier" ? "pos" : "home");
  const [collapsed, setCollapsed] = useState(false);
  const [mobileNav, setMobileNav] = useState(false);
  const [dark, setDark] = useState(() => readScoped("rinna-cafe-theme") === "dark");
  const [brandColor, setBrandColor] = useState(() => readScoped("rinna-cafe-brand") || "#547a68");
  const [cafeName, setCafeName] = useState(() => cafeAccount?.cafeName || readScoped("rinna-cafe-name") || "کافه رُستا");
  const [items, setItems] = useState<CafeMenuItem[]>(() => {
    try { const saved = readScoped("rinna-cafe-menu-v2"); if (!saved) return tenantMode ? [] : initialItems; const parsed = JSON.parse(saved) as CafeMenuItem[]; return parsed.map(item => { const legacy = item.companionPriceModelVersion !== 2; const companionTotal = item.addons?.reduce((sum, addon) => sum + Number(addon.price || 0), 0) || 0; return { ...item, price: legacy ? Math.max(0, item.price - companionTotal) : item.price, companionPriceModelVersion: 2, ...(item.source === "template" && item.recipeNeedsReview === undefined ? { recipeNeedsReview: true } : {}) }; }); }
    catch { return tenantMode ? [] : initialItems; }
  });
  const [search, setSearch] = useState("");
  const [menuView, setMenuView] = useState<"products" | "addons" | "materials">("products");
  const [category, setCategory] = useState("all");
  const [menuStatusFilter, setMenuStatusFilter] = useState("all");
  const [selected, setSelected] = useState<string[]>([]);
  const [editorItem, setEditorItem] = useState<CafeMenuItem | null>(null);
  const [showEditor, setShowEditor] = useState(false);
  const [showColorPicker, setShowColorPicker] = useState(false);
  const [showBulk, setShowBulk] = useState(false);
  const [bulkAddon, setBulkAddon] = useState("addon-cookie");
  const [bulkMode, setBulkMode] = useState("increase_percent");
  const [bulkValue, setBulkValue] = useState("10");
  const [addonCatalog, setAddonCatalog] = useState<CafeAddon[]>(() => { try { return JSON.parse(readScoped("rinna-cafe-addons", tenantMode ? "[]" : "null") || "[]") as CafeAddon[]; } catch { return tenantMode ? [] : cafeAddonLibrary; } });
  const [staff, setStaff] = useState<CafeStaff[]>(() => { try { return JSON.parse(readScoped("rinna-cafe-staff", "[]") || "[]") as CafeStaff[]; } catch { return []; } });
  const [scanState, setScanState] = useState<"idle" | "loading" | "ready" | "error">("idle");
  const [scanText, setScanText] = useState("");
  const [scanFile, setScanFile] = useState<string | null>(null);
  const [scanMessage, setScanMessage] = useState("");
  const [toast, setToast] = useState("");
  const [activeInvoice, setActiveInvoice] = useState(4);
  const [transactions, setTransactions] = useState<CafeSale[]>(() => { try { return JSON.parse(readScoped("rinna-cafe-sales", "[]") || "[]") as CafeSale[]; } catch { return []; } });
  const [expenses, setExpenses] = useState<CafeExpense[]>(() => { try { return JSON.parse(readScoped("rinna-cafe-expenses", "[]") || "[]") as CafeExpense[]; } catch { return []; } });
  const [tables,setTables] = useState<CafeTable[]>(()=>{try{return JSON.parse(readScoped("rinna-cafe-tables","[]")||"[]") as CafeTable[];}catch{return [];}});
  const [shifts,setShifts] = useState<CafeShift[]>(()=>{try{return JSON.parse(readScoped("rinna-cafe-shifts","[]")||"[]") as CafeShift[];}catch{return [];}});
  const [pendingInvoiceSnapshot,setPendingInvoiceSnapshot] = useState<CafeSale[]>(()=>{try{return JSON.parse(readScoped("pending-invoices","[]")||"[]") as CafeSale[];}catch{return [];}});
  const [inventorySnapshot,setInventorySnapshot] = useState<{id?:string;name:string;unit:string;qty:number;min:number;unitPrice?:number}[]>(()=>{try{const saved=readScoped("inventory");return saved?JSON.parse(saved):tenantMode?[]:[{name:"دانه قهوه اسپرسو",unit:"کیلوگرم",qty:0.8,min:2},{name:"شیر پرچرب",unit:"لیتر",qty:3,min:8},{name:"سیروپ وانیل",unit:"بطری",qty:0.45,min:1}];}catch{return [];}});
  useEffect(()=>{const sync=(event:Event)=>{const detail=(event as CustomEvent).detail;if(detail?.key===scopedKey("inventory"))setInventorySnapshot(detail.stock||[]);};const syncPending=(event:Event)=>{const detail=(event as CustomEvent).detail;if(detail?.key===scopedKey("pending-invoices"))setPendingInvoiceSnapshot(detail.invoices||[]);};const syncExpenses=(event:Event)=>{const detail=(event as CustomEvent).detail;if(detail?.key===scopedKey("rinna-cafe-expenses")){try{setExpenses(JSON.parse(localStorage.getItem(scopedKey("rinna-cafe-expenses"))||"[]"));}catch{setExpenses([]);}}};window.addEventListener("rinna-inventory-updated",sync);window.addEventListener("rinna-pending-invoices-updated",syncPending);window.addEventListener("rinna-cafe-expenses-updated",syncExpenses);return()=>{window.removeEventListener("rinna-inventory-updated",sync);window.removeEventListener("rinna-pending-invoices-updated",syncPending);window.removeEventListener("rinna-cafe-expenses-updated",syncExpenses);};},[]);
  const [invoiceItems, setInvoiceItems] = useState<{ id: string; name: string; price: number; qty: number }[]>([]);
  const [payment, setPayment] = useState("pos");
  const [showMobileSearch, setShowMobileSearch] = useState(false);
  const [addonTarget, setAddonTarget] = useState<CafeMenuItem | null>(null);
  const [inventoryQuery, setInventoryQuery] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);

  // Tenant workspaces use the real Django API when a backend session exists.
  const backendSlug = cafeAccount?.slug || "";
  const backendMode = Boolean(tenantMode && backendSlug && getBackendAuthSession());

  const refreshBackend = useCallback(async () => {
    if (!backendMode) return;
    // حسابدار و صاحب کافه هزینه‌ها را می‌خوانند؛ برای صندوق‌دار این مسیر بسته است.
    const canReadExpenses = role === "owner" || role === "accountant";
    const [invoices, shiftRows, expenseRows, tableRows, profile, ingredientRows] = await Promise.allSettled([
      fetchCafeInvoices(backendSlug),
      fetchCafeShifts(backendSlug),
      canReadExpenses ? fetchCafeExpenses(backendSlug) : Promise.resolve(null),
      fetchCafeTables(backendSlug),
      fetchCafeProfile(backendSlug),
      fetchCafeIngredients(backendSlug)
    ]);
    if (invoices.status === "fulfilled") setTransactions(invoices.value.filter(invoice => invoice.status === "paid").map(invoice => mapBackendInvoiceToSale(invoice, "صندوق")));
    if (shiftRows.status === "fulfilled") setShifts(shiftRows.value.map(mapBackendShift));
    if (expenseRows.status === "fulfilled" && expenseRows.value) setExpenses(expenseRows.value.filter(row => row.status !== "voided").map(mapBackendExpense));
    if (tableRows.status === "fulfilled") setTables(tableRows.value.filter(row => row.is_active !== false).map(mapBackendTable));
    if (ingredientRows.status === "fulfilled") setInventorySnapshot(ingredientRows.value.map(mapBackendIngredient));
    if (profile.status === "fulfilled") {
      if (profile.value?.name) setCafeName(profile.value.name);
      if (profile.value?.brand_color && /^#[0-9a-fA-F]{6}$/.test(profile.value.brand_color)) setBrandColor(profile.value.brand_color);
    }
    const failed = [invoices, shiftRows, expenseRows, tableRows, profile, ingredientRows].find(result => result.status === "rejected") as PromiseRejectedResult | undefined;
    if (failed) setToast(errorText(failed.reason, "دریافت اطلاعات پنل از سرور ناموفق بود."));
  }, [backendMode, backendSlug, role]);

  const mergeBackendMenu = useCallback(async () => {
    if (!backendMode) return;
    const snapshot = await fetchBackendMenu(backendSlug);
    const remoteAddons = snapshot.addons;
    const remoteItems = snapshot.items;
    setAddonCatalog(current => {
      const used = new Set<string>();
      const merged = current.map(addon => {
        const match = remoteAddons.find(remote => (addon.backendId && remote.backendId === addon.backendId) || remote.name.trim() === addon.name.trim());
        if (!match) return addon;
        used.add(match.id);
        return { ...addon, backendId: match.backendId, ...(match.ingredients.length ? { ingredients: match.ingredients } : {}) };
      });
      return [...merged, ...remoteAddons.filter(remote => !used.has(remote.id))];
    });
    setItems(current => {
      const used = new Set<string>();
      const merged = current.map(item => {
        const remote = remoteItems.find(candidate => (item.backendId && candidate.backendId === item.backendId) || candidate.name.trim().toLowerCase() === item.name.trim().toLowerCase());
        if (!remote) return item;
        used.add(remote.id);
        const ingredients = remote.ingredients.length ? remote.ingredients : item.ingredients;
        const cost = ingredients.reduce((sum, entry) => sum + entry.amount * entry.unitCost, 0);
        return {
          ...item,
          backendId: remote.backendId,
          ingredients,
          cost: ingredients.length ? cost : item.cost,
          addons: item.addons.map(addon => {
            const remoteAddon = remote.addons.find(candidate => candidate.name.trim() === addon.name.trim());
            const catalogAddon = remoteAddons.find(candidate => candidate.name.trim() === addon.name.trim());
            const backendId = addon.backendId ?? remoteAddon?.backendId ?? catalogAddon?.backendId;
            return backendId ? { ...addon, backendId } : addon;
          })
        };
      });
      return [...merged, ...remoteItems.filter(remote => !used.has(remote.id))];
    });
  }, [backendMode, backendSlug]);

  useEffect(() => {
    if (!backendMode) return;
    void refreshBackend();
    void mergeBackendMenu().catch(error => setToast(errorText(error, "دریافت منوی سرور ناموفق بود.")));
  }, [backendMode, backendSlug, refreshBackend, mergeBackendMenu]);

  // Theme and brand stay in the browser as display preferences so the portal shows them before the server responds.
  useEffect(() => { localStorage.setItem(scopedKey("rinna-cafe-theme"), dark ? "dark" : "light"); }, [dark]);
  useEffect(() => { localStorage.setItem(scopedKey("rinna-cafe-brand"), brandColor); }, [brandColor]);
  // Server mode keeps its data on the server; these browser copies are only for the local demo workspace.
  useEffect(() => { if (!backendMode) localStorage.setItem(scopedKey("rinna-cafe-menu-v2"), JSON.stringify(items)); }, [items, backendMode]);
  useEffect(() => { if (!backendMode) localStorage.setItem(scopedKey("rinna-cafe-addons"), JSON.stringify(addonCatalog)); }, [addonCatalog, backendMode]);
  useEffect(() => { if (!backendMode) localStorage.setItem(scopedKey("rinna-cafe-staff"), JSON.stringify(staff)); }, [staff, backendMode]);
  useEffect(() => { if (!backendMode) localStorage.setItem(scopedKey("rinna-cafe-name"), cafeName); }, [cafeName, backendMode]);
  useEffect(() => { if (!backendMode) localStorage.setItem(scopedKey("rinna-cafe-sales"), JSON.stringify(transactions)); }, [transactions, backendMode]);
  useEffect(() => { if (!backendMode) localStorage.setItem(scopedKey("rinna-cafe-expenses"), JSON.stringify(expenses)); }, [expenses, backendMode]);
  useEffect(() => { if (!backendMode) localStorage.setItem(scopedKey("rinna-cafe-tables"), JSON.stringify(tables)); }, [tables, backendMode]);
  useEffect(() => { if (!backendMode) localStorage.setItem(scopedKey("rinna-cafe-shifts"), JSON.stringify(shifts)); }, [shifts, backendMode]);
  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(""), 2600);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const availableNav = navItems.filter((item) => item.roles.includes(role) && !(tenantMode && !backendMode && item.id === "users"));
  const filteredItems = useMemo(() => items.filter((item) =>
    (category === "all" || item.category === category) &&
    (menuStatusFilter === "all" || (menuStatusFilter === "active" ? item.active : !item.active)) &&
    (item.name.toLowerCase().includes(search.trim().toLowerCase()) || item.category.toLowerCase().includes(search.trim().toLowerCase()))
  ), [items, category, search, menuStatusFilter]);

  const registerRecipeMaterials = (recipes:CafeIngredient[]):CafeIngredient[] => {
    const normalized=(value:string)=>value.trim().toLocaleLowerCase("fa-IR").replace(/\s+/g," ");
    if(backendMode){
      // In server mode the ingredients live on the server; only link to the current server snapshot.
      return recipes.map(recipe=>{const match=inventorySnapshot.find(entry=>normalized(entry.name)===normalized(recipe.name));return match?.id?{...recipe,inventoryItemId:match.id}:recipe;});
    }
    const key=scopedKey("inventory");
    const purchaseKey=key+":purchases";
    let stock:{id?:string;name:string;unit:string;qty:number;min:number;unitPrice?:number}[]=[];
    let purchases:{id:string;name:string;quantity:number;unit:string;unitPrice:number;supplier:string;createdAt:string}[]=[];
    try{stock=JSON.parse(localStorage.getItem(key)||"[]");}catch{stock=[];}
    try{purchases=JSON.parse(localStorage.getItem(purchaseKey)||"[]");}catch{purchases=[];}
    let changed=false;
    stock=stock.map((entry,index)=>{if(entry.id)return entry;changed=true;return {...entry,id:`material-${Date.now()}-${index}`};});
    for(const recipe of recipes){
      const name=recipe.name.trim();if(!name)continue;
      const match=stock.find(entry=>normalized(entry.name)===normalized(name));
      if(!match){
        const normalizedName=normalized(name);
        const stockUnit=recipe.inventoryUnit||(normalizedName.includes("شیر")||normalizedName.includes("آب")||normalizedName.includes("سیروپ")||normalizedName.includes("سس")?"لیتر":normalizedName.includes("قهوه")||normalizedName.includes("دانه")||normalizedName.includes("پودر")||normalizedName.includes("شکر")||normalizedName.includes("آرد")?"کیلوگرم":recipe.unit==="g"?"گرم":recipe.unit==="ml"?"میلی‌لیتر":recipe.unit);
        const purchaseQty=Number(recipe.inventoryPurchaseQty||0);
        const purchaseTotal=Number(recipe.inventoryPurchaseTotal||0);
        const hasPurchase=purchaseQty>0&&Number.isFinite(purchaseQty)&&purchaseTotal>=0&&Number.isFinite(purchaseTotal);
        const fallbackPrice=recipe.inventoryUnit==="کیلوگرم"||recipe.inventoryUnit==="لیتر"?Number(recipe.unitCost||0)*1000:Number(recipe.unitCost||0);
        const unitPrice=hasPurchase?purchaseTotal/purchaseQty:fallbackPrice;
        const id=`material-${Date.now()}-${stock.length}`;
        stock.push({id,name,unit:stockUnit,qty:hasPurchase?purchaseQty:0,min:0,unitPrice});
        if(hasPurchase){
          purchases.unshift({id:"buy-"+Date.now()+"-"+purchases.length,name,quantity:purchaseQty,unit:stockUnit,unitPrice,supplier:"",createdAt:new Date().toISOString()});
        }
        changed=true;
      }
    }
    if(changed||recipes.length){
      localStorage.setItem(key,JSON.stringify(stock));
      localStorage.setItem(purchaseKey,JSON.stringify(purchases));
      setInventorySnapshot(stock);
      window.dispatchEvent(new CustomEvent("rinna-inventory-updated",{detail:{key,stock}}));
    }
    return recipes.map(recipe=>{const match=stock.find(entry=>normalized(entry.name)===normalized(recipe.name));return match?{...recipe,inventoryItemId:match.id}:recipe;});
  };
  const changePage = (next: Page) => { setPage(next); setMobileNav(false); setSelected([]); };
  const updateItem = (updated: CafeMenuItem) => setItems((current) => current.map((item) => item.id === updated.id ? updated : item));
  const createItem = () => {
    setEditorItem({ id: `custom-${Date.now()}`, name: "", category: "اسپرسو بار", price: 85000, cost: 0, description: "", active: true, ingredients: [], addons: [], source: "custom" });
    setShowEditor(true);
  };
  const saveEditor = () => {
    if (!editorItem?.name.trim()) { setToast("نام محصول را وارد کنید."); return; }
    const calculatedCost = editorItem.ingredients.reduce((sum, ingredient) => sum + ingredient.amount * ingredient.unitCost, 0);
    const preparedItem = { ...editorItem, cost: calculatedCost };
    registerRecipeMaterials(preparedItem.ingredients);
    if (items.some((item) => item.id === preparedItem.id)) updateItem(preparedItem);
    else setItems((current) => [preparedItem, ...current]);
    setShowEditor(false); setEditorItem(null); setToast("محصول ذخیره شد.");
  };
  const bulkApply = () => {
    if (!selected.length) return;
    const value = Math.max(0, Number(bulkValue) || 0);
    const addon = addonCatalog.find((entry) => entry.id === bulkAddon);
    if ((bulkMode === "add_addon" || bulkMode === "remove_addon") && !addon) { setToast("افزودنی معتبری انتخاب کنید."); return; }
    if (["increase_percent","decrease_percent","increase_fixed","decrease_fixed","set_price"].includes(bulkMode) && value <= 0) { setToast("مقدار تغییر قیمت باید بیشتر از صفر باشد."); return; }
    const count = selected.length;
    setItems(current => current.map(item => {
      if (!selected.includes(item.id)) return item;
      if (bulkMode === "activate") return { ...item, active: true };
      if (bulkMode === "draft") return { ...item, active: false };
      if (bulkMode === "add_addon" && addon) return { ...item, addons: item.addons.some(entry => entry.id === addon.id) ? item.addons : [...item.addons, addon] };
      if (bulkMode === "remove_addon" && addon) return { ...item, addons: item.addons.filter(entry => entry.id !== addon.id) };
      const price = bulkMode === "set_price" ? value : bulkMode === "increase_fixed" ? item.price + value : bulkMode === "decrease_fixed" ? Math.max(0, item.price - value) : bulkMode === "increase_percent" ? item.price * (1 + value / 100) : item.price * (1 - value / 100);
      return { ...item, price: Math.max(0, Math.round(price)) };
    }));
    setSelected([]); setShowBulk(false); setToast(`عملیات گروهی روی ${number(count)} محصول انجام شد.`);
  };

  const loadTesseract = async () => {
    if (window.Tesseract) return;
    await new Promise<void>((resolve, reject) => {
      const script = document.createElement("script");
      script.src = "https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js";
      script.async = true;
      script.onload = () => resolve();
      script.onerror = () => reject(new Error("بارگذاری موتور OCR ناموفق بود."));
      document.head.appendChild(script);
    });
  };

  const scanMenuImage = async (file?: File) => {
    if (!file) return;
    if (!file.type.startsWith("image/")) { setScanMessage("لطفاً یک فایل تصویری انتخاب کنید."); return; }
    setScanFile(URL.createObjectURL(file)); setScanState("loading"); setScanMessage("در حال بارگذاری موتور تشخیص متن فارسی و انگلیسی…");
    try {
      await loadTesseract();
      if (!window.Tesseract) throw new Error("موتور OCR در دسترس نیست.");
      const worker = await window.Tesseract.createWorker("fas+eng");
      const result = await worker.recognize(file);
      await worker.terminate();
      const lines = result.data.text.split(/\r?\n/).map((line) => line.trim()).filter((line) => line.length > 2);
      setScanText(lines.join("\n"));
      setScanState("ready");
      setScanMessage(lines.length ? `${number(lines.length)} خط متنی استخراج شد. موارد را بازبینی و اصلاح کنید.` : "متنی با اطمینان کافی پیدا نشد؛ تصویر واضح‌تری بارگذاری کنید.");
    } catch (error) {
      setScanState("error");
      setScanMessage(error instanceof Error ? error.message : "تشخیص متن انجام نشد. اتصال اینترنت را بررسی کنید.");
    }
  };

  const importScannedItems = () => {
    const names = scanText.split(/\r?\n/).map((line) => line.replace(/[0-9۰-۹٠-٩]+([.,،].*)?$/, "").replace(/[|•·—–-]/g, " ").trim()).filter((line) => line.length > 2 && line.length < 50);
    const unique = [...new Set(names)].slice(0, 80);
    if (!unique.length) { setToast("نام قابل استفاده‌ای پیدا نشد."); return; }
    const imported = unique.map((name, index): CafeMenuItem => ({
      id: `scan-${Date.now()}-${index}`, name, category: "بدون دسته‌بندی", price: 0, cost: 0,
      description: "استخراج‌شده از عکس منو؛ قیمت و رسپی باید بررسی شوند.", active: false, ingredients: [], addons: [], source: "custom"
    }));
    setItems((current) => [...imported, ...current]); setScanState("idle"); setScanText(""); setScanFile(null);
    setToast(`${number(imported.length)} عنوان به‌صورت پیش‌نویس اضافه شد.`);
  };

  const toggleSelected = (id: string) => setSelected((current) => current.includes(id) ? current.filter((value) => value !== id) : [...current, id]);
  const toggleAll = () => setSelected(selected.length === filteredItems.length ? [] : filteredItems.map((item) => item.id));

  return <div className={`cafe-workspace ${dark ? "cw-dark" : ""} cw-role-${role}`} style={{ "--cafe-accent": brandColor } as CSSProperties & { "--cafe-accent": string }}>
    <aside className={`cw-sidebar ${collapsed ? "collapsed" : ""} ${mobileNav ? "mobile-open" : ""}`}>
      <div className="cw-brand-row">
        <div className="cw-brand-mark">r</div>
        {!collapsed && <div className="cw-brand-copy"><b>RINNA</b><small>CAFE WORKSPACE</small></div>}
        <button className="cw-icon-button cw-collapse" onClick={() => setCollapsed(!collapsed)} aria-label="جمع یا باز کردن منو">{collapsed ? <ChevronsLeft size={18}/> : <ChevronsRight size={18}/>}</button>
        <button className="cw-icon-button cw-mobile-close" onClick={() => setMobileNav(false)} aria-label="بستن منو"><X size={19}/></button>
      </div>
      {!collapsed && <div className="cw-cafe-switch"><span className="cw-cafe-avatar">{cafeName.slice(0,1)}</span><span><b>{cafeName}</b><small>فضای کاری کافه</small></span><ChevronDown size={15}/></div>}
      <div className="cw-nav-label">{!collapsed && "فضای کاری"}</div>
      <nav className="cw-nav">
        {availableNav.map((item) => {
          const Icon = item.icon;
          return <button key={item.id} className={`cw-nav-item ${page === item.id ? "active" : ""}`} onClick={() => changePage(item.id)} title={collapsed ? item.label : undefined}>
            <Icon size={19}/>{!collapsed && <span>{item.label}</span>}
          </button>;
        })}
      </nav>
      {tenantMode && role === "owner" && !collapsed && <div className="cw-tenant-actions"><button className="cw-nav-item" onClick={onManageStaff}><Users size={19}/><span>مدیریت کارکنان</span></button><button className="cw-nav-item" onClick={onManageCredentials}><Settings size={19}/><span>اطلاعات ورود</span></button></div>}
      {!collapsed && <div className="cw-sidebar-bottom">
        <div className="cw-help-card"><Sparkles size={17}/><b>به کمک نیاز دارید؟</b><p>راهنمای کوتاه استفاده از پنل کافه</p><button onClick={() => setToast("راهنمای پنل به‌زودی در دسترس قرار می‌گیرد.")}>مشاهده راهنما <ArrowDownLeft size={14}/></button></div>
        <div className="cw-profile"><div className="cw-profile-avatar">{(staffMember?.name || cafeAccount?.ownerName || "م").slice(0,1)}</div><div><b>{staffMember?.name || cafeAccount?.ownerName || "مدیر کافه"}</b><small>{role === "owner" ? "صاحب کافه" : role === "accountant" ? "حسابدار" : "صندوق‌دار"}</small></div><MoreHorizontal size={18}/></div>
      </div>}
    </aside>
    {mobileNav && <button className="cw-mobile-backdrop" onClick={() => setMobileNav(false)} aria-label="بستن منو"/>}
    <main className="cw-main">
      <header className="cw-topbar">
        <div className="cw-topbar-start">
          <button className="cw-icon-button cw-mobile-menu" onClick={() => setMobileNav(true)} aria-label="باز کردن منو"><MenuIcon size={21}/></button>
          <div className="cw-breadcrumb"><span>{cafeName}</span><ChevronLeft size={14}/><b>{availableNav.find((item) => item.id === page)?.label || "خانه"}</b></div>
        </div>
        <div className="cw-topbar-actions">
          {!tenantMode && <div className="cw-role-switch"><ShieldCheck size={15}/><CustomSelect value={role} options={[{label:"صاحب کافه",value:"owner"},{label:"حسابدار",value:"accountant"},{label:"صندوق‌دار",value:"cashier"}]} onChange={(value) => { setRole(value as Role); setPage(value === "cashier" ? "pos" : "home"); }}/></div>}{tenantMode && <button className="cw-icon-button cw-logout-button" onClick={onLogout} title="خروج از حساب" aria-label="خروج از حساب"><LogOut size={18}/></button>}
          <button className="cw-icon-button" onClick={() => setDark(!dark)} aria-label="تغییر حالت رنگ">{dark ? <Sun size={18}/> : <Moon size={18}/>}</button>
          <button className="cw-icon-button cw-notification" onClick={() => setToast("اعلان جدیدی ندارید.")} aria-label="اعلان‌ها"><Bell size={18}/><i/></button>
          <span className="cw-topbar-date">{new Intl.DateTimeFormat("fa-IR", { weekday: "long", day: "numeric", month: "long" }).format(new Date())}</span>
        </div>
      </header>

      <div className="cw-content">
        <input ref={fileInput} type="file" accept="image/*" capture="environment" hidden onChange={(event) => scanMenuImage(event.target.files?.[0])}/>
        {page === "home" && (role === "accountant" ? <AccountantHomePage cafeName={cafeName} onNavigate={changePage} sales={transactions} expenses={expenses} inventory={inventorySnapshot}/> : <HomePage cafeName={cafeName} onNavigate={changePage} toast={setToast} sales={transactions} pendingSales={pendingInvoiceSnapshot} expenses={expenses} inventory={inventorySnapshot} shifts={shifts} role={role}/>)}
        {page === "reports" && <ReportsPage toast={setToast} sales={transactions} expenses={expenses} shifts={shifts} syncBackend={backendMode} cafeSlug={backendSlug}/>}
        {page === "accounting" && (tenantMode ? <CafeFinancePage cafeSlug={cafeAccount!.slug} brandColor={brandColor} dark={dark} onToast={setToast}/> : <AccountingPage sales={transactions} expenses={expenses} setExpenses={setExpenses} toast={setToast}/>)}
        
        {page === "menu" && <CafeMenuManagement
          cafeSlug={cafeAccount?.slug || routeParts[1] || "demo-cafe"}
          items={items}
          setItems={setItems}
          addons={addonCatalog}
          setAddons={setAddonCatalog}
          inventoryItems={inventorySnapshot}
          onRecipeSave={registerRecipeMaterials}
          toast={setToast}
          onSynced={refreshBackend}
          onScanMenu={() => fileInput.current?.click()}
          materialsContent={<InventoryPage query={inventoryQuery} setQuery={setInventoryQuery} canEdit={role === "owner"} toast={setToast} emptyInitial={tenantMode} storageKey={scopedKey("inventory")} syncBackend={backendMode} cafeSlug={backendSlug} onStockChange={setInventorySnapshot}/>}
        />}
        {page === "inventory" && <InventoryPage query={inventoryQuery} setQuery={setInventoryQuery} canEdit={role === "owner"} toast={setToast} emptyInitial={tenantMode} storageKey={scopedKey("inventory")} syncBackend={backendMode} cafeSlug={backendSlug} onStockChange={setInventorySnapshot}/>}
        {page === "users" && (backendMode ? <BackendUsersPage cafeSlug={backendSlug} toast={setToast}/> : <UsersPage staff={staff} setStaff={setStaff} cafeName={cafeName} toast={setToast}/>)}
        {page === "digital" && <DigitalMenuStudio brandColor={brandColor} cafeName={cafeName} cafeSlug={cafeAccount?.slug || routeParts[1] || "demo-cafe"} storageKey={scopedKey("digital-menu-settings")} toast={setToast} onManageMenu={()=>changePage("menu")} onManageTables={()=>changePage("settings")}/>}
        {page === "orders" && <OrdersPage canUpdate={role === "owner"} toast={setToast} emptyInitial={tenantMode} storageKey={tenantMode ? scopedKey("orders") : undefined} priceProposalStorageKey={tenantMode ? scopedKey("rinna-cafe-price-proposals") : undefined} syncBackend={backendMode} cafeSlug={backendSlug} onSynced={refreshBackend}/>}
        {page === "procurement" && <CafeProcurementPage cafeSlug={cafeAccount?.slug || routeParts[1] || "demo-cafe"} onToast={setToast}/>}
        {page === "settings" && <SettingsPage cafeSlug={backendSlug} syncBackend={backendMode} onRefresh={refreshBackend} cafeName={cafeName} setCafeName={setCafeName} brandColor={brandColor} setBrandColor={setBrandColor} showColorPicker={showColorPicker} setShowColorPicker={setShowColorPicker} dark={dark} setDark={setDark} toast={setToast} tables={tables} setTables={setTables}/>}
        {page === "pos" && <PosPage syncBackend={backendMode} onSync={refreshBackend} cafeSlug={cafeAccount?.slug || routeParts[1] || "demo-cafe"} items={backendMode ? items.filter((item) => item.active && item.backendId) : items.filter((item) => item.active)} addonCatalog={addonCatalog} tables={tables} shifts={shifts} staffName={staffMember?.name || cafeAccount?.ownerName || "صندوقدار"} storageKey={scopedKey("pending-invoices")} transactions={transactions} activeInvoice={activeInvoice} setActiveInvoice={setActiveInvoice} onCheckout={(sale) => { setTransactions(current => [sale, ...current]); if(sale.shiftId) setShifts(current=>current.map(shift=>shift.id===sale.shiftId?{...shift,invoiceCount:shift.invoiceCount+1,total:shift.total+sale.total,paymentTotals:{...shift.paymentTotals,[sale.payment]:(shift.paymentTotals[sale.payment]||0)+sale.total},invoiceIds:[...shift.invoiceIds,sale.id]}:shift)); if(backendMode) void refreshBackend(); }} onNavigate={changePage} toast={setToast}/>}
        {page === "shifts" && <ShiftManagementPage cafeSlug={backendSlug} syncBackend={backendMode} onRefresh={refreshBackend} shifts={shifts} setShifts={setShifts} staffName={staffMember?.name || cafeAccount?.ownerName || "صندوقدار"} toast={setToast}/>}
      </div>
      <footer className="cw-footer"><span>RINNA Cafe Workspace</span><span>{backendMode ? "متصل به سرور RINNA · اطلاعات از حساب کافه بارگذاری می‌شود" : "نسخه آزمایشی · داده‌ها در همین مرورگر ذخیره می‌شوند"}</span></footer>
    </main>

    {showEditor && editorItem && <ItemEditor item={editorItem} inventoryItems={inventorySnapshot} onChange={setEditorItem} onClose={() => setShowEditor(false)} onSave={saveEditor}/>}
    {addonTarget && <AddonEditor item={addonTarget} catalog={addonCatalog} onClose={() => setAddonTarget(null)} onSave={(updated) => { updateItem(updated); setAddonTarget(null); setToast("افزودنی‌های محصول ذخیره شد."); }}/>}
    {showBulk && <div className="cw-modal-backdrop" onMouseDown={() => setShowBulk(false)}><div className="cw-modal cw-small-modal cw-bulk-modal" onMouseDown={(event) => event.stopPropagation()}><div className="cw-modal-head"><div><span className="cw-eyebrow">BULK EDITOR</span><h2>عملیات گروهی محصولات</h2><p>{number(selected.length)} محصول انتخاب شده است.</p><div className="cw-bulk-selected-preview"><span>محصولات انتخاب‌شده</span><div>{items.filter(item=>selected.includes(item.id)).slice(0,5).map(item=><b key={item.id}>{item.name}</b>)}{selected.length>5&&<small>و {number(selected.length-5)} محصول دیگر</small>}</div></div></div><button className="cw-icon-button" onClick={() => setShowBulk(false)}><X size={18}/></button></div><label className="cw-field-label">نوع عملیات</label><CustomSelect value={bulkMode} onChange={setBulkMode} options={[{label:"افزایش درصدی قیمت",value:"increase_percent"},{label:"کاهش درصدی قیمت / تخفیف",value:"decrease_percent"},{label:"افزایش مبلغ ثابت",value:"increase_fixed"},{label:"کاهش مبلغ ثابت",value:"decrease_fixed"},{label:"تعیین قیمت یکسان",value:"set_price"},{label:"فعال‌سازی محصولات",value:"activate"},{label:"انتقال به پیش‌نویس",value:"draft"},{label:"افزودن افزودنی",value:"add_addon"},{label:"حذف افزودنی",value:"remove_addon"}]}/>{["increase_percent","decrease_percent","increase_fixed","decrease_fixed","set_price"].includes(bulkMode) && <><label className="cw-field-label">{bulkMode.includes("percent") ? "درصد" : "مبلغ به تومان"}</label><input className="cw-input cw-number-input" type="number" min="0" value={bulkValue} onChange={event=>setBulkValue(event.target.value)} placeholder="مقدار"/></>}{["add_addon","remove_addon"].includes(bulkMode) && <><label className="cw-field-label">افزودنی</label><CustomSelect value={bulkAddon} onChange={setBulkAddon} options={addonCatalog.map(addon=>({label:addon.name,value:addon.id,description:money(addon.price)}))}/></>}<div className="cw-modal-actions"><button className="cw-button cw-button-soft" onClick={() => setShowBulk(false)}>انصراف</button><button className="cw-button cw-button-primary" onClick={bulkApply}>اعمال عملیات</button></div></div></div>}
    {scanState !== "idle" && <div className="cw-modal-backdrop" onMouseDown={() => { if(scanState !== "loading") {setScanState("idle"); setScanFile(null);} }}><div className="cw-modal cw-scan-modal" onMouseDown={(event) => event.stopPropagation()}><div className="cw-modal-head"><div><span className="cw-eyebrow">SMART MENU SCAN</span><h2>استخراج محصولات از عکس منو</h2><p>متن تشخیص‌داده‌شده را بررسی کنید؛ قبل از تأیید هیچ محصولی ثبت نمی‌شود.</p></div><button className="cw-icon-button" onClick={() => {setScanState("idle"); setScanFile(null);}}><X size={18}/></button></div>{scanFile && <img className="cw-scan-preview" src={scanFile} alt="پیش‌نمایش عکس منو"/>}<div className={`cw-scan-status ${scanState}`}>{scanState === "loading" ? <><Activity className="cw-spin" size={18}/>{scanMessage}</> : scanState === "error" ? <><CircleAlert size={18}/>{scanMessage}</> : <><CheckCircle2 size={18}/>{scanMessage}</>}</div>{scanState === "ready" && <><label className="cw-field-label">نام‌های استخراج‌شده (هر محصول در یک خط)</label><textarea className="cw-textarea cw-scan-text" value={scanText} onChange={(event) => setScanText(event.target.value)} dir="auto"/><div className="cw-modal-actions"><button className="cw-button cw-button-soft" onClick={() => {setScanState("idle");setScanFile(null);}}>انصراف</button><button className="cw-button cw-button-primary" onClick={importScannedItems}>ثبت به‌صورت پیش‌نویس</button></div></>}{scanState === "error" && <button className="cw-button cw-button-primary" onClick={() => fileInput.current?.click()}>انتخاب تصویر دیگر</button>}</div></div>}
    {toast && <div className="cw-toast"><CheckCircle2 size={17}/>{toast}</div>}
  </div>;
}

function AccountantHomePage({cafeName,onNavigate,sales,expenses,inventory}:{cafeName:string;onNavigate:(page:Page)=>void;sales:CafeSale[];expenses:CafeExpense[];inventory:{name:string;unit:string;qty:number;min:number}[]}) {
 const today=new Date(),isToday=(value:string)=>new Date(value).toDateString()===today.toDateString();
 const todaySales=sales.filter(sale=>isToday(sale.createdAt)),todayExpenses=expenses.filter(expense=>isToday(expense.date));
 const revenue=todaySales.reduce((sum,sale)=>sum+sale.total,0),expenseTotal=todayExpenses.reduce((sum,expense)=>sum+expense.amount,0);
 const methods=[{id:"cash",label:"نقدی"},{id:"pos",label:"کارت‌خوان"},{id:"transfer",label:"کارت‌به‌کارت"},{id:"snapp",label:"اسنپ‌فود"}].map(method=>({...method,amount:todaySales.filter(sale=>sale.payment===method.id).reduce((sum,sale)=>sum+sale.total,0)}));
 const lowStock=inventory.filter(item=>item.qty<=item.min);
 return <section className="cw-page cw-accountant-home"><div className="cw-page-heading"><div><span className="cw-eyebrow">ACCOUNTANT OVERVIEW</span><h1>مرکز مالی کافه</h1><p>سلامت مالی {cafeName}؛ درآمد، هزینه‌ها و وضعیت مواد اولیه در یک نگاه.</p></div><button className="cw-button cw-button-primary" onClick={()=>onNavigate("accounting")}><CircleDollarSign size={16}/> ورود به حسابداری</button></div>
 <div className="cw-overview-grid"><MetricCard label="درآمد امروز" value={number(revenue)} suffix="تومان" hint={number(todaySales.length)+" فاکتور پرداخت‌شده"} icon={<Wallet/>} tone="green" onClick={()=>onNavigate("accounting")}/><MetricCard label="هزینه امروز" value={number(expenseTotal)} suffix="تومان" hint={number(todayExpenses.length)+" هزینه ثبت‌شده"} icon={<ArrowDownLeft/>} tone="orange" onClick={()=>onNavigate("accounting")}/><MetricCard label="مانده امروز" value={number(revenue-expenseTotal)} suffix="تومان" hint="درآمد منهای هزینه ثبت‌شده" icon={<TrendingUp/>} tone="blue" onClick={()=>onNavigate("accounting")}/><MetricCard label="فاکتورهای امروز" value={number(todaySales.length)} hint="فاکتورهای پرداخت‌شده" icon={<Receipt/>} tone="violet" onClick={()=>onNavigate("accounting")}/></div>
 <div className="cw-home-grid cw-accountant-grid"><div className="cw-panel"><div className="cw-panel-heading"><div><h2>ترکیب روش‌های پرداخت</h2><p>مبالغ دریافتی امروز به تفکیک روش</p></div><span className="cw-panel-tag">امروز</span></div>{methods.map(method=><div className="cw-account-method" key={method.id}><span>{method.label}</span><b>{money(method.amount)}</b></div>)}{!todaySales.length&&<div className="cw-empty cw-empty-compact">هنوز پرداختی امروز ثبت نشده است.</div>}</div>
 <div className="cw-panel"><div className="cw-panel-heading"><div><h2>آخرین تراکنش‌ها</h2><p>فاکتورهای ثبت‌شده در صندوق</p></div><button className="cw-text-button" onClick={()=>onNavigate("accounting")}>دفتر فاکتورها <ChevronLeft size={14}/></button></div>{sales.slice().sort((a,b)=>+new Date(b.createdAt)-+new Date(a.createdAt)).slice(0,6).map(sale=><div className="cw-account-method" key={sale.id}><span><b>{sale.id}</b><small>{sale.customer||sale.orderType} · {new Date(sale.createdAt).toLocaleString("fa-IR")}</small></span><b>{money(sale.total)}</b></div>)}{!sales.length&&<div className="cw-empty cw-empty-compact">تراکنشی برای نمایش وجود ندارد.</div>}</div></div>
 <div className="cw-home-grid cw-home-grid-bottom"><div className="cw-panel"><div className="cw-panel-heading"><div><h2>وضعیت مواد اولیه</h2><p>مواردی که به حداقل موجودی رسیده‌اند</p></div><button className="cw-text-button" onClick={()=>onNavigate("inventory")}>مشاهده انبار <ChevronLeft size={14}/></button></div>{lowStock.length?lowStock.map(item=><div className="cw-account-method" key={item.name}><span><b>{item.name}</b><small>{number(item.qty)} {item.unit} · حداقل {number(item.min)} {item.unit}</small></span><span className="cw-status inactive">نیازمند تأمین</span></div>):<div className="cw-empty cw-empty-compact"><CheckCircle2 size={20}/><b>موجودی بحرانی ثبت نشده است</b></div>}</div>
 <div className="cw-panel"><div className="cw-panel-heading"><div><h2>دسترسی سریع</h2><p>عملیات پرتکرار حسابداری</p></div></div><div className="cw-accountant-actions"><button className="cw-button cw-button-soft" onClick={()=>onNavigate("accounting")}><Receipt size={16}/> دفتر فاکتورها و فروش</button><button className="cw-button cw-button-soft" onClick={()=>onNavigate("accounting")}><ArrowDownLeft size={16}/> ثبت و بررسی هزینه‌ها</button><button className="cw-button cw-button-soft" onClick={()=>onNavigate("orders")}><Package size={16}/> سفارش‌های تأمین</button></div></div></div>
 </section>;
}

function HomePage({cafeName,onNavigate,toast,sales,pendingSales,expenses,inventory,shifts,role}:{cafeName:string;onNavigate:(page:Page)=>void;toast:(message:string)=>void;sales:CafeSale[];pendingSales:CafeSale[];expenses:CafeExpense[];inventory:{name:string;unit:string;qty:number;min:number}[];shifts:CafeShift[];role:Role}) {
 const today=new Date(),isToday=(value:string)=>new Date(value).toDateString()===today.toDateString();
 const todaysSales=sales.filter(s=>isToday(s.createdAt)),todaysPending=pendingSales.filter(s=>isToday(s.createdAt)),todaysExpenses=expenses.filter(e=>isToday(e.date));
 const revenue=todaysSales.reduce((sum,s)=>sum+s.total,0),expenseTotal=todaysExpenses.reduce((sum,e)=>sum+e.amount,0);
 const methods=[{id:"pos",label:"کارت‌خوان"},{id:"transfer",label:"کارت‌به‌کارت"},{id:"cash",label:"نقدی"},{id:"snapp",label:"اسنپ‌فود"}].map(method=>({...method,amount:todaysSales.filter(s=>s.payment===method.id).reduce((sum,s)=>sum+s.total,0)}));
 const lowStock=inventory.filter(item=>item.qty<=item.min);
 const lastSales=sales.filter(s=>isToday(s.createdAt)).sort((a,b)=>+new Date(b.createdAt)-+new Date(a.createdAt)).slice(0,8);
 const activeShift=shifts.find(shift=>shift.status==="open");
 return <section className="cw-page">
  <div className="cw-page-heading"><div><span className="cw-eyebrow">{new Intl.DateTimeFormat("fa-IR",{weekday:"long",day:"numeric",month:"long"}).format(today)}</span><h1>روز بخیر، {role==="cashier"?"صندوق‌دار":"مدیر کافه"} <span>☀️</span></h1><p>خلاصه عملکرد واقعی {cafeName} بر اساس اطلاعات ثبت‌شده در همین کافه.</p></div><button className="cw-button cw-button-soft" onClick={()=>onNavigate(role==="owner"?"reports":"pos")}>{role==="owner"?<><BarChart3 size={16}/> مشاهده گزارشات</>:<><Wallet size={16}/> ورود به صندوق</>}</button></div>
  <div className="cw-overview-grid">
   <MetricCard label="فروش امروز" value={number(revenue)} suffix="تومان" hint={number(todaysSales.length)+" فاکتور پرداخت‌شده"} icon={<Wallet/>} tone="green" onClick={()=>onNavigate(role==="owner"?"reports":"pos")}/>
   <MetricCard label="فاکتورهای امروز" value={number(todaysSales.length+todaysPending.length)} hint={number(todaysSales.length)+" پرداخت‌شده · "+number(todaysPending.length)+" در انتظار پرداخت"} icon={<Receipt/>} tone="violet" onClick={()=>onNavigate("pos")}/>
   {role==="owner"?<><MetricCard label="هزینه‌های امروز" value={number(expenseTotal)} suffix="تومان" hint={number(todaysExpenses.length)+" هزینه ثبت‌شده"} icon={<ArrowDownLeft/>} tone="orange" onClick={()=>onNavigate("reports")}/><MetricCard label="مواد اولیه نیازمند تأمین" value={number(lowStock.length)} hint="بر اساس حداقل موجودی تعریف‌شده" icon={<Package/>} tone="blue" onClick={()=>onNavigate("inventory")}/></>:<><MetricCard label="فروش شیفت جاری" value={number(activeShift?.total||0)} suffix="تومان" hint={number(activeShift?.invoiceCount||0)+" فاکتور پرداخت‌شده"} icon={<CircleDollarSign/>} tone="orange" onClick={()=>onNavigate("pos")}/><MetricCard label="وضعیت شیفت" value={activeShift?"فعال":"بسته"} hint={activeShift?"از "+new Date(activeShift.startedAt).toLocaleTimeString("fa-IR",{hour:"2-digit",minute:"2-digit"}):"برای شروع وارد صندوق شوید"} icon={<Clock3/>} tone="blue" onClick={()=>onNavigate("pos")}/></>}
  </div>
  <div className="cw-home-grid">
   <div className="cw-panel cw-sales-panel"><div className="cw-panel-heading"><div><h2>فروش امروز</h2><p>تفکیک فاکتورهای پرداخت‌شده بر اساس روش پرداخت</p></div><span className="cw-panel-tag">امروز</span></div><div className="cw-sales-total"><b>{number(revenue)}</b><small>تومان</small></div><div className="cw-sales-bar">{methods.map(method=><span key={method.id} style={{width:(revenue?method.amount/revenue*100:0)+"%"}}/>)}</div><div className="cw-sales-list">{methods.map(method=><div key={method.id}><span><i/>{method.label}</span><b>{money(method.amount)}</b></div>)}</div>{!todaysSales.length&&<p className="cw-muted">هنوز فاکتور پرداخت‌شده‌ای برای امروز ثبت نشده است.</p>}</div>
   <div className="cw-panel cw-trend-panel"><div className="cw-panel-heading"><div><h2>آخرین فاکتورها</h2><p>آخرین تراکنش‌های ثبت‌شده در صندوق</p></div><button className="cw-text-button" onClick={()=>onNavigate(role==="owner"?"reports":"pos")}>{role==="owner"?"همه گزارشات":"مشاهده صندوق"} <ChevronLeft size={14}/></button></div>{lastSales.length?lastSales.map(s=><div className="cw-account-method" key={s.id}><span><b>{s.id}</b><small>{s.customer||s.orderType} · {new Date(s.createdAt).toLocaleString("fa-IR")}</small></span><b>{money(s.total)}</b></div>):<div className="cw-empty cw-empty-compact"><Receipt size={22}/><b>هنوز فروشی ثبت نشده است</b><span>پس از پرداخت اولین فاکتور، اطلاعات اینجا نمایش داده می‌شود.</span></div>}</div>
  </div>
  {role==="owner"&&<><div className="cw-home-grid cw-home-grid-bottom">
   <div className="cw-panel"><div className="cw-panel-heading"><div><h2>هشدار مواد اولیه</h2><p>مواد رسیده به حداقل موجودی</p></div><button className="cw-text-button" onClick={()=>onNavigate("inventory")}>مدیریت انبار <ChevronLeft size={14}/></button></div>{lowStock.length?lowStock.map(item=><div className="cw-account-method" key={item.name}><span><b>{item.name}</b><small>{number(item.qty)} {item.unit} باقی‌مانده · حداقل {number(item.min)} {item.unit}</small></span><span className="cw-status inactive">نیازمند تأمین</span></div>):<div className="cw-empty cw-empty-compact"><CheckCircle2 size={22}/><b>هشدار فعالی وجود ندارد</b><span>موجودی مواد اولیه در محدوده مناسب است.</span></div>}</div>
   <div className="cw-panel"><div className="cw-panel-heading"><div><h2>خلاصه امروز</h2><p>جمع‌بندی عملیات روزانه</p></div><span className="cw-panel-tag">امروز</span></div><div className="cw-account-method"><span>فروش خالص</span><b>{money(revenue-expenseTotal)}</b></div><div className="cw-account-method"><span>میانگین فاکتور</span><b>{money(todaysSales.length?revenue/todaysSales.length:0)}</b></div><div className="cw-account-method"><span>فاکتورهای در انتظار</span><b>{number(pendingSales.length)}</b></div></div>
  </div></>}
  {role==="cashier"&&<div className="cw-panel cw-shift-summary"><div className="cw-panel-heading"><div><h2>جمع‌بندی صندوق شیفت جاری</h2><p>مبالغ پرداخت‌شده از زمان شروع شیفت</p></div><span className="cw-status active">{activeShift?"شیفت باز":"بدون شیفت فعال"}</span></div>{[{id:"cash",label:"نقدی"},{id:"pos",label:"کارت‌خوان"},{id:"transfer",label:"کارت‌به‌کارت"},{id:"snapp",label:"آنلاین / اسنپ‌فود"}].map(method=><div className="cw-account-method" key={method.id}><span>{method.label}</span><b>{money(activeShift?.paymentTotals[method.id]||0)}</b></div>)}<button className="cw-button cw-button-primary" onClick={()=>onNavigate("shifts")}>مدیریت شیفت‌ها</button></div>}
  <div className="cw-panel cw-shift-summary"><div className="cw-panel-heading"><div><h2>گزارش شیفت‌ها</h2><p>شیفت‌های تحویل‌شده و جمع نهایی صندوق</p></div><span className="cw-panel-tag">{number(shifts.filter(shift=>shift.finalClose).length)} جمع نهایی</span></div>{shifts.slice().sort((a,b)=>+new Date(b.startedAt)-+new Date(a.startedAt)).slice(0,8).map(shift=><div className="cw-account-method" key={shift.id}><span><b>{shift.finalClose?"جمع نهایی صندوق":"شیفت · "+shift.cashierName}</b><small>{new Date(shift.startedAt).toLocaleString("fa-IR")}{shift.endedAt?" تا "+new Date(shift.endedAt).toLocaleTimeString("fa-IR",{hour:"2-digit",minute:"2-digit"}):""} · {shift.status==="open"?"در حال فعالیت":"تحویل‌شده"} · {number(shift.invoiceCount)} فاکتور</small></span><b>{money(shift.total)}</b></div>)}{!shifts.length&&<p className="cw-muted">هنوز شیفتی تحویل نشده است. پس از ثبت اولین جمع‌بندی، گزارش آن اینجا نمایش داده می‌شود.</p>}</div>
 </section>;
}

function MetricCard({label,value,suffix,hint,icon,tone,onClick,live,trend}: {label:string;value:string;suffix?:string;hint:string;icon:ReactNode;tone:string;onClick?:()=>void;live?:boolean;trend?:"up"|"down"}) {
  return <button className={`cw-metric-card tone-${tone}`} onClick={onClick}><div className="cw-metric-top"><span>{label}</span><i>{icon}</i></div><div className="cw-metric-value">{value}<small>{suffix}</small></div><div className="cw-metric-hint">{live && <i/>}{trend === "up" && <TrendingUp size={13}/>}{hint}</div></button>;
}
function MiniStat({icon,label,value,hint}: {icon:ReactNode;label:string;value:string;hint:string}) { return <div className="cw-mini-stat"><i>{icon}</i><div><small>{label}</small><b>{value}</b><span>{hint}</span></div></div>; }

function ReportsPage({toast,sales,expenses,shifts,syncBackend=false,cafeSlug=""}:{toast:(message:string)=>void;sales:CafeSale[];expenses:CafeExpense[];shifts:CafeShift[];syncBackend?:boolean;cafeSlug?:string}) {
 const [period,setPeriod]=useState("month"),[detail,setDetail]=useState("");
 const [remote,setRemote]=useState<{sales:BackendSalesReport;products:BackendProductsReport;shifts:BackendShiftsReport;expenses:BackendExpensesReport}|null>(null);
 const [loading,setLoading]=useState(false),[exporting,setExporting]=useState(false);
 const range=useMemo(()=>{
   const toDate=new Date();
   const days=period==="week"?7:period==="year"?365:30;
   const fromDate=new Date(toDate);fromDate.setDate(fromDate.getDate()-(days-1));
   const toExclusive=new Date(toDate);toExclusive.setDate(toExclusive.getDate()+1);
   const fmt=(date:Date)=>`${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,"0")}-${String(date.getDate()).padStart(2,"0")}`;
   return {from:fmt(fromDate),to:fmt(toExclusive)};
 },[period]);
 const groupBy=period==="year"?"month":"day";
 useEffect(()=>{
   if(!syncBackend||!cafeSlug)return;
   let active=true;setLoading(true);
   (async()=>{
     try{
       const [salesReport,productsReport,shiftsReport,expensesReport]=await Promise.all([
         fetchSalesReport(cafeSlug,{from:range.from,to:range.to,groupBy}),
         fetchProductsReport(cafeSlug,{from:range.from,to:range.to,sort:"revenue"}),
         fetchShiftsReport(cafeSlug,{from:range.from,to:range.to}),
         fetchExpensesReport(cafeSlug,{from:range.from,to:range.to})
       ]);
       if(active)setRemote({sales:salesReport,products:productsReport,shifts:shiftsReport,expenses:expensesReport});
     }catch(error){if(active)toast(errorText(error,"دریافت گزارش‌ها از سرور ناموفق بود."));}
     finally{if(active)setLoading(false);}
   })();
   return ()=>{active=false;};
 },[syncBackend,cafeSlug,range.from,range.to,groupBy,toast]);
 const now=new Date(),start=new Date(now);
 if(period==="week")start.setDate(now.getDate()-7);else if(period==="month")start.setMonth(now.getMonth()-1);else start.setFullYear(now.getFullYear()-1);
 const inRange=(date:string)=>new Date(date)>=start&&new Date(date)<=now;
 const visible=sales.filter(s=>s.payment!=="pending"&&inRange(s.createdAt)),costs=expenses.filter(e=>inRange(e.date));
 const serverSales=remote?.sales;
 const revenue=syncBackend?(serverSales?Number(serverSales.revenue):0):visible.reduce((n,s)=>n+s.total,0);
 const expenseTotal=syncBackend?(serverSales?Number(serverSales.expense_total):0):costs.reduce((n,e)=>n+e.amount,0);
 const invoiceCount=syncBackend?(serverSales?Number(serverSales.invoice_count):0):visible.length;
 const expenseRowCount=syncBackend?(remote?.expenses.categories||[]).reduce((n,c)=>n+Number(c.count||0),0):costs.length;
 const avg=invoiceCount?revenue/invoiceCount:0;
 const paymentLabel=(id:string)=>({pos:"کارت‌خوان",transfer:"کارت‌به‌کارت",cash:"نقدی",snapp:"اسنپ‌فود"} as Record<string,string>)[id]||id;
 const baseMethods=[{id:"pos",label:"کارت‌خوان"},{id:"transfer",label:"کارت‌به‌کارت"},{id:"cash",label:"نقدی"},{id:"snapp",label:"اسنپ‌فود"}].map(m=>{
   if(syncBackend){
     const entry=serverSales?.payment_breakdown?.[toBackendPaymentMethod(m.id)];
     return {...m,amount:Number(entry?.total||0)};
   }
   return {...m,amount:visible.filter(s=>s.payment===m.id).reduce((n,s)=>n+s.total,0)};
 });
 const knownCodes=new Set(["pos","transfer","cash","snapp"].map(id=>toBackendPaymentMethod(id)));
 const methods=[...baseMethods,...(syncBackend&&serverSales?Object.entries(serverSales.payment_breakdown||{}).filter(([code])=>!knownCodes.has(code)).map(([code,entry])=>({id:code,label:code,amount:Number(entry?.total||0)})):[])];
 const periodLabel=period==="week"?"۷ روز گذشته":period==="year"?"۱۲ ماه گذشته":"۳۰ روز گذشته";
 const metrics=[{label:"فروش خالص",value:number(revenue),suffix:"تومان",hint:number(invoiceCount)+" فاکتور پرداخت‌شده",icon:<Wallet/>,tone:"green"},{label:"هزینه‌ها",value:number(expenseTotal),suffix:"تومان",hint:number(expenseRowCount)+" هزینه ثبت‌شده",icon:<ArrowDownLeft/>,tone:"orange"},{label:"مانده پس از هزینه",value:number(revenue-expenseTotal),suffix:"تومان",hint:"فروش منهای هزینه‌های ثبت‌شده",icon:<TrendingUp/>,tone:"blue"},{label:"میانگین فاکتور",value:number(avg),suffix:"تومان",hint:"میانگین مبلغ فاکتورهای پرداخت‌شده",icon:<Receipt/>,tone:"violet"}];
 const reportShifts:CafeShift[]=syncBackend
   ?(remote?.shifts.shifts||[]).filter(row=>row.status!=="open").map(row=>{
     const paymentTotals:Record<string,number>={};
     for(const [code,entry] of Object.entries(row.payment_breakdown||{}))paymentTotals[fromBackendPaymentMethod(code)]=Number(entry?.total||0);
     return {id:String(row.id),cashierName:row.cashier_name,startedAt:row.started_at,endedAt:row.closed_at||undefined,status:row.status==="open"?"open":"closed",invoiceCount:Number(row.invoice_count||0),total:Number(row.total_sales||0),paymentTotals,invoiceIds:[],expectedCash:row.expected_cash===null||row.expected_cash===undefined?undefined:Number(row.expected_cash),countedCash:row.counted_cash===null||row.counted_cash===undefined?undefined:Number(row.counted_cash),cashVariance:row.cash_variance===null||row.cash_variance===undefined?undefined:Number(row.cash_variance),finalClose:row.status==="finalized"};
   })
   :shifts.filter(shift=>shift.status==="closed"&&inRange(shift.startedAt));
 const reportInvoices=syncBackend
   ?(serverSales?.invoices||[]).map(row=>({id:row.invoice_number,orderType:paymentLabel(fromBackendPaymentMethod(row.payment_method)),subtitle:row.paid_at?new Date(row.paid_at).toLocaleString("fa-IR"):"بدون تاریخ",total:Number(row.total_price)}))
   :visible.map(s=>({id:s.id,orderType:s.orderType,subtitle:`${s.customer||"مشتری ثبت‌نشده"} · ${new Date(s.createdAt).toLocaleString("fa-IR")}`,total:s.total}));
 const expenseCategories=remote?.expenses.categories||[];
 const exportReport=async()=>{
   if(syncBackend&&cafeSlug){
     if(exporting)return;
     setExporting(true);
     try{
       const blob=await downloadReportCsv(cafeSlug,"sales",{from:range.from,to:range.to,groupBy});
       const url=URL.createObjectURL(blob);
       const link=document.createElement("a");
       link.href=url;link.download=`cafe-sales-${range.from}-${range.to}.csv`;link.click();
       URL.revokeObjectURL(url);
       toast("خروجی گزارش دریافت شد.");
     }catch(error){toast(errorText(error,"دریافت خروجی گزارش از سرور ناموفق بود."));}
     finally{setExporting(false);}
     return;
   }
   toast("خروجی گزارش در مرحله بعدی اضافه می‌شود.");
 };
 return <section className="cw-page">
  <div className="cw-page-heading"><div><span className="cw-eyebrow">BUSINESS INSIGHTS</span><h1>گزارشات</h1><p>{loading?"در حال به‌روزرسانی گزارش…":syncBackend?"گزارش زنده از سرور رینا بر اساس فاکتورها و هزینه‌های ثبت‌شده کافه.":"گزارش زنده از فاکتورها و هزینه‌های ثبت‌شده کافه."}</p></div><div className="cw-heading-actions"><CustomSelect value={period} options={[{label:"۳۰ روز گذشته",value:"month"},{label:"۷ روز گذشته",value:"week"},{label:"۱۲ ماه گذشته",value:"year"}]} onChange={setPeriod}/><button className="cw-button cw-button-soft" disabled={exporting} onClick={()=>void exportReport()}><Download size={15}/> خروجی گزارش</button></div></div>
  <div className="cw-overview-grid">{metrics.map(metric=><MetricCard key={metric.label} {...metric} onClick={()=>setDetail(metric.label)} />)}</div>
  {detail&&<div className="cw-panel"><div className="cw-panel-heading"><h2>جزئیات {detail}</h2><button className="cw-icon-button" onClick={()=>setDetail("")}><X size={17}/></button></div><p className="cw-muted">{syncBackend?`داده‌های این گزارش از سرور رینا در بازه ${periodLabel} محاسبه شده‌اند${serverSales?` (${number(serverSales.invoice_count)} فاکتور پرداخت‌شده)`:""}.`:`داده‌های این گزارش از ${number(visible.length)} فاکتور پرداخت‌شده و ${number(costs.length)} هزینه در بازه ${periodLabel} محاسبه شده‌اند.`}</p>{syncBackend&&serverSales&&serverSales.buckets.length>0&&serverSales.buckets.slice(0,12).map(bucket=><div className="cw-account-method" key={bucket.period}><span>{bucket.period}</span><b>{money(Number(bucket.revenue))} <small>({number(bucket.invoice_count)} فاکتور)</small></b></div>)}</div>}
  <div className="cw-home-grid"><div className="cw-panel"><div className="cw-panel-heading"><div><h2>ترکیب روش‌های پرداخت</h2><p>{periodLabel}</p></div></div>{methods.map(m=><div className="cw-account-method" key={m.id}><span>{m.label}</span><b>{money(m.amount)}</b></div>)}</div><div className="cw-panel"><div className="cw-panel-heading"><div><h2>خلاصه هزینه‌ها</h2><p>هزینه‌های ثبت‌شده در بازه انتخابی</p></div></div>{syncBackend?expenseCategories.slice(0,8).map(category=><div className="cw-account-method" key={String(category.category_id??category.category_name)}><span><b>{category.category_name}</b><small>{number(category.count)} هزینه ثبت‌شده</small></span><b>{money(Number(category.total))}</b></div>):costs.slice(0,8).map(e=><div className="cw-account-method" key={e.id}><span><b>{e.title}</b><small>{e.category} · {new Date(e.date).toLocaleDateString("fa-IR")}</small></span><b>{money(e.amount)}</b></div>)}{!(syncBackend?expenseCategories.length:costs.length)&&<div className="cw-empty cw-empty-compact">هزینه‌ای در این بازه ثبت نشده است.</div>}</div></div>
  {syncBackend&&remote&&remote.products.products.length>0&&<div className="cw-panel cw-report-table"><div className="cw-panel-heading"><div><h2>پرفروش‌ترین محصولات</h2><p>{periodLabel}</p></div></div>{remote.products.products.slice(0,8).map(product=><div className="cw-account-method" key={`${product.cafe_product_id}-${product.product_title}`}><span><b>{product.product_title}</b><small>{number(product.quantity)} فروش</small></span><b>{money(Number(product.revenue))}</b></div>)}</div>}
  <div className="cw-panel cw-shift-summary"><div className="cw-panel-heading"><div><h2>عملکرد شیفت‌ها</h2><p>تعداد فاکتور و تفکیک روش پرداخت در هر شیفت</p></div></div>{reportShifts.map(shift=><div className="cw-shift-report-row" key={shift.id}><div><b>{shift.finalClose?"جمع نهایی صندوق":"شیفت "+shift.cashierName}</b><small>{new Date(shift.startedAt).toLocaleString("fa-IR")}{shift.endedAt?" تا "+new Date(shift.endedAt).toLocaleTimeString("fa-IR",{hour:"2-digit",minute:"2-digit"}):""} · {number(shift.invoiceCount)} فاکتور</small></div><div className="cw-shift-methods">{[{id:"cash",label:"نقدی"},{id:"pos",label:"کارت‌خوان"},{id:"transfer",label:"کارت‌به‌کارت"},{id:"snapp",label:"اسنپ‌فود"}].map(method=><span key={method.id}>{method.label}: {money(shift.paymentTotals[method.id]||0)}</span>)}</div><strong>{money(shift.total)}{shift.cashVariance!==undefined&&<small className="cw-shift-variance"> · اختلاف نقدی: {money(shift.cashVariance)}</small>}</strong></div>)}{!reportShifts.length&&<p className="cw-muted">پس از بستن شیفت، جزئیات آن در این گزارش ثبت می‌شود.</p>}</div>
  <div className="cw-panel cw-report-table"><div className="cw-panel-heading"><div><h2>فاکتورهای بازه انتخابی</h2><p>{number(invoiceCount)} فاکتور پرداخت‌شده · {periodLabel}</p></div></div>{reportInvoices.slice(0,30).map(s=><div className="cw-account-method" key={s.id}><span><b>{s.id} · {s.orderType}</b><small>{s.subtitle}</small></span><b>{money(s.total)}</b></div>)}{!reportInvoices.length&&<div className="cw-empty cw-empty-compact">در این بازه فاکتور پرداخت‌شده‌ای ثبت نشده است.</div>}</div>
 </section>;
}

function AccountingPage({sales,expenses,setExpenses,toast}:{sales:CafeSale[];expenses:CafeExpense[];setExpenses:Dispatch<SetStateAction<CafeExpense[]>>;toast:(message:string)=>void}) {
 const [tab,setTab]=useState("overview"),[period,setPeriod]=useState("all"),[title,setTitle]=useState(""),[category,setCategory]=useState("مواد اولیه"),[amount,setAmount]=useState(""),[note,setNote]=useState(""),[cashCount,setCashCount]=useState(""),[showExpense,setShowExpense]=useState(false);
 const visible=sales.filter(s=>period==="all"||(period==="today"&&new Date(s.createdAt).toDateString()===new Date().toDateString()));
 const revenue=visible.reduce((n,s)=>n+s.total,0),expenseTotal=expenses.reduce((n,e)=>n+e.amount,0),cashExpected=visible.filter(s=>s.payment==="cash").reduce((n,s)=>n+s.total,0);
 const addExpense=()=>{const value=Number(amount);if(!title.trim()||!Number.isFinite(value)||value<=0){toast("عنوان و مبلغ معتبر هزینه را وارد کنید.");return;}setExpenses(cur=>[{id:"EXP-"+Date.now(),title:title.trim(),category,amount:value,date:new Date().toISOString(),note:note.trim()},...cur]);setTitle("");setAmount("");setNote("");setShowExpense(false);toast("هزینه در دفتر آزمایشی ثبت شد.");};
 const exportCsv=()=>{const rows=[["شناسه","تاریخ","نوع سفارش","روش پرداخت","مبلغ کل","تخفیف"],...visible.map(s=>[s.id,new Date(s.createdAt).toLocaleString("fa-IR"),s.orderType,s.payment,s.total,s.discount])];const csv="\uFEFF"+rows.map(row=>row.map(v=>'"'+String(v).replace(/"/g,'""')+'"').join(",")).join("\n");const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));const a=document.createElement("a");a.href=url;a.download="rinna-sales-report.csv";a.click();URL.revokeObjectURL(url);};
 return <section className="cw-page">
 <div className="cw-page-heading"><div><span className="cw-eyebrow">ACCOUNTING WORKSPACE</span><h1>مرکز حسابداری</h1><p>درآمد، هزینه‌ها و تسویه صندوق کافه را یکجا مدیریت کنید.</p></div><div className="cw-heading-actions"><CustomSelect value={period} onChange={setPeriod} options={[{label:"تمام تراکنش‌ها",value:"all"},{label:"امروز",value:"today"}]}/><button className="cw-button cw-button-primary" onClick={()=>setShowExpense(v=>!v)}><Plus size={16}/> ثبت هزینه</button></div></div>
 <div className="cw-demo-banner"><ShieldCheck size={16}/> حسابدار به اطلاعات مالی دسترسی دارد؛ داده‌ها آزمایشی و محلی‌اند و سند مالی رسمی محسوب نمی‌شوند.</div>
 <div className="cw-account-tabs">{[["overview","خلاصه مالی"],["sales","فاکتورها و فروش"],["expenses","دفتر هزینه‌ها"],["closing","بستن صندوق"]].map(([id,label])=><button key={id} className={tab===id?"active":""} onClick={()=>setTab(id)}>{label}</button>)}</div>
 {showExpense&&<div className="cw-panel cw-expense-form"><div className="cw-panel-heading"><div><h2>ثبت هزینه جدید</h2><p>هزینه را با دسته‌بندی و توضیح ثبت کنید.</p></div><button className="cw-icon-button" onClick={()=>setShowExpense(false)}><X size={17}/></button></div><div className="cw-editor-grid"><div><label className="cw-field-label">عنوان هزینه</label><input className="cw-input" value={title} onChange={e=>setTitle(e.target.value)} placeholder="مثلاً خرید شیر"/></div><div><label className="cw-field-label">دسته‌بندی</label><CustomSelect value={category} onChange={setCategory} options={["مواد اولیه","حقوق و دستمزد","اجاره","قبوض","تعمیرات","سایر"].map(v=>({label:v,value:v}))}/></div><div><label className="cw-field-label">مبلغ (تومان)</label><input className="cw-input" type="number" min="1" value={amount} onChange={e=>setAmount(e.target.value)} placeholder="0"/></div><div><label className="cw-field-label">توضیحات</label><input className="cw-input" value={note} onChange={e=>setNote(e.target.value)} placeholder="اختیاری"/></div></div><div className="cw-modal-actions"><button className="cw-button cw-button-soft" onClick={()=>setShowExpense(false)}>انصراف</button><button className="cw-button cw-button-primary" onClick={addExpense}>ثبت هزینه</button></div></div>}
 {tab==="overview"&&<><div className="cw-overview-grid"><MetricCard label="فروش ثبت‌شده" value={number(revenue)} suffix="تومان" hint={number(visible.length)+" فاکتور ثبت‌شده"} icon={<Wallet/>} tone="green"/><MetricCard label="هزینه‌های ثبت‌شده" value={number(expenseTotal)} suffix="تومان" hint={number(expenses.length)+" ردیف هزینه"} icon={<ArrowDownLeft/>} tone="orange"/><MetricCard label="مانده پس از هزینه" value={number(revenue-expenseTotal)} suffix="تومان" hint="فروش منهای هزینه‌های ثبت‌شده" icon={<TrendingUp/>} tone="blue"/><MetricCard label="میانگین فاکتور" value={number(visible.length?Math.round(revenue/visible.length):0)} suffix="تومان" hint="میانگین مبلغ فاکتور" icon={<Receipt/>} tone="violet"/></div><div className="cw-home-grid cw-home-grid-bottom"><div className="cw-panel"><div className="cw-panel-heading"><div><h2>ترکیب روش پرداخت</h2><p>فروش بر اساس روش پرداخت</p></div></div>{[{id:"pos",label:"کارت‌خوان"},{id:"transfer",label:"کارت‌به‌کارت"},{id:"cash",label:"نقدی"},{id:"snapp",label:"اسنپ‌فود"}].map(m=><div className="cw-account-method" key={m.id}><span>{m.label}</span><b>{money(visible.filter(s=>s.payment===m.id).reduce((n,s)=>n+s.total,0))}</b></div>)}</div><div className="cw-panel"><div className="cw-panel-heading"><div><h2>آخرین فاکتورها</h2><p>ثبت‌شده توسط صندوق</p></div><button className="cw-text-button" onClick={()=>setTab("sales")}>همه فاکتورها <ChevronLeft size={14}/></button></div>{sales.slice(0,4).map(s=><div className="cw-account-method" key={s.id}><span>{s.id} · {s.orderType}</span><b>{money(s.total)}</b></div>)}{!sales.length&&<div className="cw-empty cw-empty-compact">هنوز فاکتوری ثبت نشده است.</div>}</div></div></>}
 {tab==="sales"&&<div className="cw-panel"><div className="cw-panel-heading"><div><h2>دفتر فاکتورها</h2><p>{number(visible.length)} فاکتور در بازه انتخابی</p></div><button className="cw-button cw-button-soft" onClick={exportCsv}><Download size={15}/> خروجی CSV</button></div><div className="cw-account-table"><div className="cw-account-table-head"><span>شماره فاکتور</span><span>زمان</span><span>نوع سفارش</span><span>پرداخت</span><b>مبلغ نهایی</b></div>{visible.map(s=><div className="cw-account-table-row" key={s.id}><b>{s.id}</b><span>{new Date(s.createdAt).toLocaleString("fa-IR")}</span><span>{s.orderType}{s.table?" · "+s.table:""}</span><span>{({pos:"کارت‌خوان",transfer:"کارت‌به‌کارت",cash:"نقدی",snapp:"اسنپ‌فود"} as Record<string,string>)[s.payment] || s.payment}</span><b>{money(s.total)}</b></div>)}{!visible.length&&<div className="cw-empty cw-empty-compact">فاکتوری برای نمایش وجود ندارد.</div>}</div></div>}
 {tab==="expenses"&&<div className="cw-panel"><div className="cw-panel-heading"><div><h2>دفتر هزینه‌ها</h2><p>هزینه‌های ثبت‌شده در مرورگر</p></div><b>{money(expenseTotal)}</b></div>{expenses.map(e=><div className="cw-account-method" key={e.id}><span><b>{e.title}</b><small>{e.category} · {new Date(e.date).toLocaleDateString("fa-IR")} {e.note?"· "+e.note:""}</small></span><b>{money(e.amount)}</b><button className="cw-icon-button" aria-label="حذف هزینه" onClick={()=>setExpenses(cur=>cur.filter(x=>x.id!==e.id))}><Trash2 size={15}/></button></div>)}{!expenses.length&&<div className="cw-empty cw-empty-compact">هزینه‌ای ثبت نشده است. از دکمه «ثبت هزینه» استفاده کنید.</div>}</div>}
 {tab==="closing"&&<div className="cw-panel cw-closing-panel"><div className="cw-panel-heading"><div><h2>تطبیق وجه نقد صندوق</h2><p>وجه نقد مورد انتظار را با مبلغ شمارش‌شده مقایسه کنید.</p></div><span className="cw-panel-tag">بر اساس فاکتورهای ذخیره‌شده</span></div><div className="cw-cost-preview"><span>وجه نقد مورد انتظار</span><b>{money(cashExpected)}</b></div><label className="cw-field-label">وجه نقد شمارش‌شده (تومان)</label><input className="cw-input" type="number" min="0" value={cashCount} onChange={e=>setCashCount(e.target.value)} placeholder="مبلغ شمارش‌شده را وارد کنید"/>{cashCount!==""&&<div className="cw-cost-preview"><span>اختلاف صندوق</span><b>{money(Number(cashCount)-cashExpected)}</b></div>}<button className="cw-button cw-button-primary" disabled={cashCount===""||Number(cashCount)<0} onClick={()=>toast("تطبیق صندوق در نسخه نمایشی ثبت شد؛ بستن رسمی شیفت به بک‌اند نیاز دارد.")}>ثبت نتیجه تطبیق</button></div>}
 </section>;
}

function InventoryPage({query,setQuery,canEdit,toast,emptyInitial=false,storageKey,syncBackend=false,cafeSlug="",onStockChange}:{query:string;setQuery:(value:string)=>void;canEdit:boolean;toast:(message:string)=>void;emptyInitial?:boolean;storageKey?:string;syncBackend?:boolean;cafeSlug?:string;onStockChange?:(rows:CafeInventoryRow[])=>void}) {
  const [stock,setStock] = useState<CafeInventoryRow[]>(()=>{try{const saved=storageKey?localStorage.getItem(storageKey):null;if(saved)return JSON.parse(saved) as CafeInventoryRow[];return emptyInitial?[]:[{name:"دانه قهوه اسپرسو",unit:"کیلوگرم",qty:0.8,min:2},{name:"شیر پرچرب",unit:"لیتر",qty:3,min:8},{name:"سیروپ وانیل",unit:"بطری",qty:0.45,min:1},{name:"پودر شکلات",unit:"کیلوگرم",qty:4.2,min:1},{name:"شکر",unit:"کیلوگرم",qty:8,min:2}];}catch{return [];}});
  const [busy,setBusy]=useState(false);
  useEffect(()=>{if(storageKey&&!syncBackend)localStorage.setItem(storageKey,JSON.stringify(stock));},[stock,storageKey,syncBackend]);
  const [filter,setFilter]=useState("all");
  const [showAdd,setShowAdd]=useState(false);
  const [materialStep,setMaterialStep]=useState<1|2|3>(1);
  const [newPurchaseQty,setNewPurchaseQty]=useState("1");
  const [newPurchaseTotal,setNewPurchaseTotal]=useState("");
  const [newName,setNewName]=useState("");
  const [newUnit,setNewUnit]=useState("کیلوگرم");
  const [newQty,setNewQty]=useState("0");
  const [newMin,setNewMin]=useState("1");
  const [purchaseTarget,setPurchaseTarget]=useState<string>("");
  const [purchaseQty,setPurchaseQty]=useState("1");
  const [purchaseTotal,setPurchaseTotal]=useState("");
  const [purchaseSupplier,setPurchaseSupplier]=useState("");
  const purchaseStorageKey=(storageKey||"rinna-inventory")+":purchases";
  const [purchaseRecords,setPurchaseRecords]=useState<CafePurchaseRecord[]>(()=>{try{return JSON.parse(localStorage.getItem(purchaseStorageKey)||"[]");}catch{return [];}});
  useEffect(()=>{if(!syncBackend)localStorage.setItem(purchaseStorageKey,JSON.stringify(purchaseRecords));},[purchaseRecords,purchaseStorageKey,syncBackend]);
  const loadServerInventory=useCallback(async()=>{
    if(!syncBackend||!cafeSlug)return;
    const [ingredientRows,receiptRows]=await Promise.all([fetchCafeIngredients(cafeSlug),fetchPurchaseReceipts(cafeSlug)]);
    const mappedStock=ingredientRows.map(mapBackendIngredient);
    setStock(mappedStock);
    setPurchaseRecords(receiptRows.map(mapBackendPurchaseReceipt));
    onStockChange?.(mappedStock);
  },[syncBackend,cafeSlug,onStockChange]);
  useEffect(()=>{
    if(!syncBackend||!cafeSlug)return;
    let active=true;
    (async()=>{
      try{
        const [ingredientRows,receiptRows]=await Promise.all([fetchCafeIngredients(cafeSlug),fetchPurchaseReceipts(cafeSlug)]);
        if(!active)return;
        const mappedStock=ingredientRows.map(mapBackendIngredient);
        setStock(mappedStock);
        setPurchaseRecords(receiptRows.map(mapBackendPurchaseReceipt));
        onStockChange?.(mappedStock);
      }catch(error){if(active)toast(errorText(error,"دریافت موجودی از سرور ناموفق بود."));}
    })();
    return ()=>{active=false;};
  },[syncBackend,cafeSlug,toast,onStockChange]);
  const visible=stock.filter(item=>item.name.includes(query) && (filter==="all" || (filter==="low" ? item.qty<=item.min : item.qty>item.min)));
  const addStock=async()=>{
    const purchaseQty=Number(newPurchaseQty),purchaseTotal=Number(newPurchaseTotal);
    if(!newName.trim()){toast("نام ماده اولیه را وارد کنید.");return;}
    if(stock.some(item=>item.name.trim()===newName.trim())){toast("این ماده اولیه قبلاً ثبت شده است.");return;}
    if(!(purchaseQty>0)||!(purchaseTotal>=0)||!Number.isFinite(purchaseQty)||!Number.isFinite(purchaseTotal)){toast("مقدار و قیمت خرید معتبر وارد کنید.");return;}
    const openingQty=Math.max(0,Number(newQty));
    if(syncBackend&&cafeSlug){
      if(busy)return;
      setBusy(true);
      try{
        const created=await createCafeIngredient(cafeSlug,{name:newName.trim(),unit:newUnit,min:Math.max(0,Number(newMin))});
        if(openingQty>0){await createInventoryTransaction(cafeSlug,{ingredient:created.id,type:"adjustment",quantity:openingQty,notes:"موجودی اولیه"});}
        await createPurchaseReceipt(cafeSlug,{lines:[{ingredient:created.id,quantity:purchaseQty,line_total:purchaseTotal}],notes:"خرید اولیه ماده اولیه"});
        await loadServerInventory();
        setNewName("");setNewQty("0");setNewMin("1");setNewPurchaseQty("1");setNewPurchaseTotal("");setMaterialStep(1);setShowAdd(false);toast("ماده اولیه ثبت شد و رسید خرید در سرور ثبت گردید.");
      }catch(error){toast(errorText(error,"ثبت ماده اولیه در سرور ناموفق بود."));}
      finally{setBusy(false);}
      return;
    }
    const unitPrice=purchaseTotal/purchaseQty;
    setStock(current=>{const next=[{name:newName.trim(),unit:newUnit,qty:Number((openingQty+purchaseQty).toFixed(3)),min:Math.max(0,Number(newMin)),unitPrice},...current];window.dispatchEvent(new CustomEvent("rinna-inventory-updated",{detail:{key:storageKey,stock:next}}));return next;});
    setPurchaseRecords(current=>[{id:"buy-"+Date.now(),name:newName.trim(),quantity:purchaseQty,unit:newUnit,unitPrice,supplier:"",createdAt:new Date().toISOString()},...current]);
    setNewName("");setNewQty("0");setNewMin("1");setNewPurchaseQty("1");setNewPurchaseTotal("");setMaterialStep(1);setShowAdd(false);toast("ماده اولیه با قیمت خرید ثبت شد.");
  };
  const adjust=async(name:string,delta:number)=>{
    const target=stock.find(item=>item.name===name);
    if(!target)return;
    if(syncBackend&&cafeSlug){
      if(!target.backendId){toast("این ماده اولیه در سرور ثبت نشده است.");return;}
      if(busy)return;
      setBusy(true);
      try{
        await createInventoryTransaction(cafeSlug,{ingredient:target.backendId,type:"adjustment",quantity:delta,notes:delta>0?"افزایش موجودی توسط مدیر":"کاهش موجودی توسط مدیر"});
        await loadServerInventory();
        toast("موجودی " + name + " به‌روزرسانی شد.");
      }catch(error){toast(errorText(error,"به‌روزرسانی موجودی در سرور ناموفق بود."));}
      finally{setBusy(false);}
      return;
    }
    setStock(current=>{const next=current.map(item=>item.name===name?{...item,qty:Math.max(0,Number((item.qty+delta).toFixed(2)))}:item);window.dispatchEvent(new CustomEvent("rinna-inventory-updated",{detail:{key:storageKey,stock:next}}));return next;});toast("موجودی " + name + " به‌روزرسانی شد.");
  };
  const receivePurchase=async()=>{
    const qty=Number(purchaseQty),total=Number(purchaseTotal),unitPrice=qty>0?total/qty:0,target=stock.find(item=>item.name===purchaseTarget);
    if(!target||!(qty>0)||total<0||!Number.isFinite(qty)||!Number.isFinite(total)||!Number.isFinite(unitPrice)){toast("ماده، مقدار خرید و قیمت کل معتبر وارد کنید.");return;}
    if(syncBackend&&cafeSlug){
      if(!target.backendId){toast("این ماده اولیه در سرور ثبت نشده است.");return;}
      if(busy)return;
      setBusy(true);
      try{
        let supplierId:number|null=null;
        const supplierName=purchaseSupplier.trim();
        if(supplierName){
          const suppliers=await fetchCafeSuppliers(cafeSlug);
          const match=suppliers.find(entry=>entry.name.trim()===supplierName);
          supplierId=match?match.id:(await createCafeSupplier(cafeSlug,{name:supplierName})).id;
        }
        await createPurchaseReceipt(cafeSlug,{supplier_id:supplierId,lines:[{ingredient:target.backendId,quantity:qty,line_total:total}],notes:"ثبت خرید ماده اولیه"});
        await loadServerInventory();
        setPurchaseTarget("");setPurchaseQty("1");setPurchaseTotal("");setPurchaseSupplier("");toast("رسید خرید ثبت و موجودی ماده اولیه افزایش یافت.");
      }catch(error){toast(errorText(error,"ثبت رسید خرید در سرور ناموفق بود."));}
      finally{setBusy(false);}
      return;
    }
    setStock(current=>{const next=current.map(item=>{if(item.name!==purchaseTarget)return item;const oldPrice=Number(item.unitPrice||0);const historical=purchaseRecords.filter(record=>record.name===item.name);const historyQty=historical.reduce((sum,record)=>sum+record.quantity,0);const historyValue=historical.reduce((sum,record)=>sum+record.quantity*record.unitPrice,0);const knownQty=oldPrice>0?item.qty:historyQty;const knownValue=oldPrice>0?item.qty*oldPrice:historyValue;const averagePrice=(knownQty+qty)>0?(knownValue+qty*unitPrice)/(knownQty+qty):unitPrice;return {...item,qty:Number((item.qty+qty).toFixed(3)),unitPrice:Number(averagePrice.toFixed(4))};});window.dispatchEvent(new CustomEvent("rinna-inventory-updated",{detail:{key:storageKey,stock:next}}));return next;});
    setPurchaseRecords(current=>[{id:"buy-"+Date.now(),name:target.name,quantity:qty,unit:target.unit,unitPrice,supplier:purchaseSupplier.trim(),createdAt:new Date().toISOString()},...current]);
    setPurchaseTarget("");setPurchaseQty("1");setPurchaseTotal("");setPurchaseSupplier("");toast("رسید خرید ثبت و موجودی ماده اولیه افزایش یافت.");
  };
  return <section className="cw-page">
    <div className="cw-page-heading"><div><span className="cw-eyebrow">INVENTORY & PURCHASES</span><h1>مواد اولیه و ثبت خرید</h1><p>مواد مصرفی رسپی‌ها، موجودی انبار و رسید خرید را یکجا مدیریت کنید.</p></div>{canEdit&&<div className="cw-heading-actions"><button className="cw-button cw-button-soft" onClick={()=>setPurchaseTarget(stock[0]?.name||"")} disabled={!stock.length}><ShoppingBag size={16}/> ثبت خرید</button><button className="cw-button cw-button-primary" onClick={()=>setShowAdd(value=>!value)}><Plus size={17}/> افزودن ماده اولیه</button></div>}</div>
    <div className="cw-demo-banner"><Sparkles size={16}/> {syncBackend?"مواد اولیه و رسیدهای خرید از سرور رینا بارگذاری می‌شوند. ثبت خرید، موجودی همان ماده را افزایش می‌دهد.":"مواد اولیه‌ای که در رسپی محصول یا افزودنی استفاده می‌کنید، با همین نام در این فهرست نگهداری می‌شوند. ثبت خرید، موجودی همان ماده را افزایش می‌دهد. داده‌ها فعلاً محلی و آزمایشی‌اند."}</div>
    {canEdit&&showAdd&&<div className="cw-panel cw-material-wizard"><div className="cw-panel-heading"><div><h2>ثبت ماده اولیه</h2><p>سه مرحله کوتاه برای تعریف ماده و قیمت خرید آن.</p></div><button className="cw-icon-button" onClick={()=>{setShowAdd(false);setMaterialStep(1);}}><X size={17}/></button></div><div className="cw-material-steps">{[{n:1,label:"مشخصات"},{n:2,label:"موجودی"},{n:3,label:"قیمت خرید"}].map(item=><button key={item.n} className={materialStep===item.n?"active":materialStep>item.n?"done":""} onClick={()=>setMaterialStep(item.n as 1|2|3)}><span>{materialStep>item.n?"✓":item.n}</span>{item.label}</button>)}</div>{materialStep===1&&<div className="cw-editor-grid"><div><label className="cw-field-label">نام ماده</label><input className="cw-input" value={newName} onChange={event=>setNewName(event.target.value)} placeholder="مثلاً شیر کم‌چرب"/></div><div><label className="cw-field-label">واحد انبار</label><CustomSelect value={newUnit} onChange={setNewUnit} options={(syncBackend?INVENTORY_UNIT_OPTIONS:["کیلوگرم","گرم","لیتر","میلی‌لیتر","بطری","عدد"]).map(unit=>({label:unit,value:unit}))}/></div></div>}{materialStep===2&&<div className="cw-editor-grid"><div><label className="cw-field-label">موجودی اولیه ({newUnit})</label><input className="cw-input" type="number" min="0" value={newQty} onChange={event=>setNewQty(event.target.value)}/></div><div><label className="cw-field-label">حداقل موجودی ({newUnit})</label><input className="cw-input" type="number" min="0" value={newMin} onChange={event=>setNewMin(event.target.value)}/></div></div>}{materialStep===3&&<div className="cw-editor-grid"><div><label className="cw-field-label">مقدار خرید ({newUnit})</label><input className="cw-input" type="number" min="0" value={newPurchaseQty} onChange={event=>setNewPurchaseQty(event.target.value)}/></div><div><label className="cw-field-label">قیمت کل خرید (تومان)</label><input className="cw-input" type="number" min="0" value={newPurchaseTotal} onChange={event=>setNewPurchaseTotal(event.target.value)} placeholder="مثلاً ۵۰۰۰۰"/></div><div><label className="cw-field-label">قیمت هر {newUnit}</label><div className="cw-input cw-material-price-preview">{Number(newPurchaseQty)>0&&newPurchaseTotal?new Intl.NumberFormat("fa-IR").format(Math.round(Number(newPurchaseTotal)/Number(newPurchaseQty)))+" تومان":"پس از ورود قیمت محاسبه می‌شود"}</div></div></div>}<div className="cw-modal-actions">{materialStep>1&&<button className="cw-button cw-button-soft" onClick={()=>setMaterialStep(value=>(value-1) as 1|2|3)}>مرحله قبل</button>}{materialStep<3?<button className="cw-button cw-button-primary" disabled={materialStep===1&&!newName.trim()} onClick={()=>setMaterialStep(value=>(value+1) as 1|2|3)}>مرحله بعد</button>:<button className="cw-button cw-button-primary" disabled={busy} onClick={()=>void addStock()}>ثبت ماده اولیه</button>}</div></div>}
    <div className="cw-menu-toolbar"><div className="cw-search"><Search size={17}/><input value={query} onChange={event=>setQuery(event.target.value)} placeholder="جست‌وجوی ماده اولیه…"/></div><CustomSelect value={filter} onChange={setFilter} options={[{label:"همه وضعیت‌ها",value:"all"},{label:"رو به اتمام",value:"low"},{label:"موجودی مناسب",value:"ok"}]}/></div>
    <div className="cw-table-wrap"><div className="cw-table-head inventory"><span>ماده اولیه</span><span>موجودی فعلی</span><span>حداقل موجودی</span><span>وضعیت</span><span>عملیات</span></div>{visible.map(item=><div className="cw-menu-row inventory" key={item.name}><div className="cw-product-cell"><div className="cw-product-thumb"><Package size={18}/></div><b>{item.name}</b></div><b>{item.qty} {item.unit}</b><span className="cw-muted">{item.min} {item.unit}</span><span className={"cw-status "+(item.qty<=item.min?"inactive":"active")}>{item.qty<=item.min?"نیازمند تأمین":"مناسب"}</span><div className="cw-row-actions">{canEdit&&<><button title="ثبت خرید برای این ماده" disabled={busy} onClick={()=>{setPurchaseTarget(item.name);setPurchaseQty("1");setPurchaseTotal("");}}><ShoppingBag size={16}/></button><button title="افزایش موجودی" disabled={busy} onClick={()=>void adjust(item.name,1)}><Plus size={16}/></button><button title="کاهش موجودی" disabled={busy} onClick={()=>void adjust(item.name,-1)}><Minus size={16}/></button></>}</div></div>)}{visible.length===0&&<div className="cw-empty"><Search size={24}/><b>ماده اولیه‌ای پیدا نشد</b><span>عبارت جست‌وجو یا وضعیت را تغییر دهید.</span></div>}</div>
    <div className="cw-table-footer"><span>{number(visible.length)} ماده اولیه</span><span>{number(purchaseRecords.length)} رسید خرید ثبت‌شده</span></div>
    {purchaseRecords.length>0&&<div className="cw-panel cw-purchase-history"><div className="cw-panel-heading"><div><h2>آخرین رسیدهای خرید</h2><p>ورودی‌های ثبت‌شده برای مواد اولیه</p></div></div>{purchaseRecords.slice(0,5).map(record=><div className="cw-account-method" key={record.id}><span><b>{record.name}</b><small>{record.backendId?record.id+" · ":""}{new Date(record.createdAt).toLocaleString("fa-IR")} {record.supplier?"· "+record.supplier:""}{record.status==="voided"?" · ابطال‌شده":""}</small></span>{record.total!==undefined?<><b>{money(record.total)}</b><span>{number(record.quantity)} {record.unit}</span></>:<><b>+{number(record.quantity)} {record.unit}</b><span>{money(record.quantity*record.unitPrice)}</span></>}</div>)}</div>}
    {purchaseTarget&&<div className="cw-modal-backdrop" onMouseDown={()=>setPurchaseTarget("")}><div className="cw-modal cw-small-modal" onMouseDown={event=>event.stopPropagation()}><div className="cw-modal-head"><div><span className="cw-eyebrow">PURCHASE RECEIPT</span><h2>ثبت خرید ماده اولیه</h2><p>با ثبت رسید، موجودی همین ماده افزایش پیدا می‌کند.</p></div><button className="cw-icon-button" onClick={()=>setPurchaseTarget("")}><X size={18}/></button></div><label className="cw-field-label">ماده اولیه</label><CustomSelect value={purchaseTarget} onChange={setPurchaseTarget} options={stock.map(item=>({label:item.name,value:item.name,description:number(item.qty)+" "+item.unit+" موجود"}))}/><label className="cw-field-label">مقدار خرید ({stock.find(item=>item.name===purchaseTarget)?.unit||"واحد"})</label><input className="cw-input" type="number" min="0.001" step="0.001" value={purchaseQty} onChange={event=>setPurchaseQty(event.target.value)}/><label className="cw-field-label">قیمت کل خرید (تومان)</label><input className="cw-input cw-number-input" type="number" min="0" value={purchaseTotal} onChange={event=>setPurchaseTotal(event.target.value)} placeholder="مثلاً ۵۰۰۰۰"/><label className="cw-field-label">تأمین‌کننده (اختیاری)</label><input className="cw-input" value={purchaseSupplier} onChange={event=>setPurchaseSupplier(event.target.value)} placeholder="نام فروشنده یا تأمین‌کننده"/><div className="cw-modal-actions"><button className="cw-button cw-button-soft" onClick={()=>setPurchaseTarget("")}>انصراف</button><button className="cw-button cw-button-primary" disabled={busy} onClick={()=>void receivePurchase()}>ثبت رسید و افزایش موجودی</button></div></div></div>}
  </section>;
}
function AddonsPage({addons,setAddons,toast,onRecipeSave,inventoryItems}:{addons:CafeAddon[];setAddons:Dispatch<SetStateAction<CafeAddon[]>>;toast:(message:string)=>void;onRecipeSave:(recipes:CafeIngredient[])=>void;inventoryItems:{name:string;unit:string;qty:number;min:number}[]}) {
 const [name,setName]=useState(""),[price,setPrice]=useState("15000"),[editor,setEditor]=useState<CafeAddon|null>(null);
 const update=(updated:CafeAddon)=>setAddons(current=>current.map(entry=>entry.id===updated.id?updated:entry));
 const add=()=>{const value=Number(price);if(!name.trim()||!Number.isFinite(value)||value<0){toast("نام و قیمت معتبر وارد کنید.");return;}setAddons(current=>[{id:"addon-"+Date.now(),name:name.trim(),price:value,ingredients:[],active:true},...current]);setName("");setPrice("15000");toast("افزودنی به کتابخانه اضافه شد.");};
 return <section className="cw-page"><div className="cw-page-heading"><div><span className="cw-eyebrow">ADD-ON LIBRARY</span><h1>مدیریت افزودنی‌ها</h1><p>برای هر افزودنی قیمت، وضعیت فعال‌بودن و رسپی مستقل تعریف کنید.</p></div><span className="cw-panel-tag">{number(addons.length)} افزودنی</span></div>
 <div className="cw-panel"><div className="cw-panel-heading"><div><h2>افزودنی جدید</h2><p>نام و قیمت پایه را وارد کنید.</p></div></div><div className="cw-addon-create"><input className="cw-input" value={name} onChange={e=>setName(e.target.value)} placeholder="مثلاً شات اسپرسو اضافه"/><input className="cw-input cw-number-input" type="number" min="0" value={price} onChange={e=>setPrice(e.target.value)} placeholder="قیمت به تومان"/><button className="cw-button cw-button-primary" onClick={add}><Plus size={16}/> افزودن به کتابخانه</button></div></div>
 <div className="cw-panel"><div className="cw-panel-heading"><div><h2>کتابخانه افزودنی‌ها</h2><p>افزودنی غیرفعال در صندوق برای انتخاب نمایش داده نمی‌شود.</p></div></div><div className="cw-addon-library-grid">{addons.map(addon=><article className="cw-addon-library-card cw-addon-recipe-card" key={addon.id}><div className="cw-addon-card-top"><div><b>{addon.name}</b><small>{addon.ingredients.length?number(addon.ingredients.length)+" ماده در رسپی":"رسپی ثبت نشده"}</small></div><button className={"cw-status cw-status-toggle "+(addon.active===false?"inactive":"active")} onClick={()=>update({...addon,active:addon.active===false})}>{addon.active===false?"غیرفعال":"فعال"}</button></div><label><span>قیمت (تومان)</span><input className="cw-input cw-number-input" type="number" min="0" value={addon.price} onChange={e=>update({...addon,price:Math.max(0,Number(e.target.value)||0)})}/></label><div className="cw-addon-recipe-preview">{addon.ingredients.slice(0,3).map((entry,index)=><span key={index}>{entry.name} · {number(entry.amount)} {entry.unit}</span>)}</div><div className="cw-addon-card-actions"><button className="cw-button cw-button-soft" onClick={()=>setEditor(addon)}><Pencil size={15}/> ویرایش رسپی</button><button className="cw-icon-button" onClick={()=>setAddons(current=>current.filter(item=>item.id!==addon.id))} aria-label={"حذف "+addon.name}><Trash2 size={16}/></button></div></article>)}</div>{!addons.length&&<div className="cw-empty">هنوز افزودنی‌ای ثبت نشده است.</div>}</div>
 {editor&&<AddonRecipeEditor addon={editor} inventoryItems={inventoryItems} onClose={()=>setEditor(null)} onSave={updated=>{update(updated);onRecipeSave(updated.ingredients);setEditor(null);toast("رسپی افزودنی ذخیره شد و مواد اولیه آن در انبار بررسی شد.");}}/>}
 </section>;
}
function AddonRecipeEditor({addon,onClose,onSave,inventoryItems}:{addon:CafeAddon;onClose:()=>void;onSave:(addon:CafeAddon)=>void;inventoryItems:{name:string;unit:string;qty:number;min:number}[]}) {
 const [draft,setDraft]=useState<CafeAddon>({...addon,ingredients:addon.ingredients.map(entry=>({...entry}))});
 const cost=draft.ingredients.reduce((sum,entry)=>sum+entry.amount*entry.unitCost,0);
 const patch=(index:number,value:Partial<CafeIngredient>)=>setDraft(current=>({...current,ingredients:current.ingredients.map((entry,i)=>i===index?{...entry,...value}:entry)}));
 return <div className="cw-modal-backdrop" onMouseDown={onClose}><div className="cw-modal cw-addon-recipe-modal" onMouseDown={e=>e.stopPropagation()}><div className="cw-modal-head"><div><span className="cw-eyebrow">ADD-ON RECIPE</span><h2>رسپی {draft.name}</h2><p>مقادیر مصرفی و بهای تمام‌شده هر افزودنی را مشخص کنید.</p></div><button className="cw-icon-button" onClick={onClose}><X size={18}/></button></div>
 <div className="cw-addon-recipe-fields"><label>نام افزودنی<input className="cw-input" value={draft.name} onChange={e=>setDraft(v=>({...v,name:e.target.value}))}/></label><label>قیمت فروش<input className="cw-input" type="number" min="0" value={draft.price} onChange={e=>setDraft(v=>({...v,price:Math.max(0,Number(e.target.value)||0)}))}/></label><label className="cw-toggle-row"><span>افزودنی فعال باشد</span><input type="checkbox" checked={draft.active!==false} onChange={e=>setDraft(v=>({...v,active:e.target.checked}))}/></label></div>
 <datalist id="cw-inventory-material-options">{inventoryItems.map(entry=><option key={entry.name} value={entry.name}>{entry.qty} {entry.unit} موجود</option>)}</datalist><div className="cw-recipe-heading"><div><h3>مواد اولیه رسپی</h3><p>مقدار مصرف و هزینه هر واحد را وارد کنید.</p></div><button className="cw-button cw-button-soft" onClick={()=>setDraft(v=>({...v,ingredients:[...v.ingredients,{name:"",amount:1,unit:"g",unitCost:0}]}))}><Plus size={15}/> ماده جدید</button></div>
 <div className="cw-addon-recipe-rows">{draft.ingredients.map((entry,index)=><div className="cw-ingredient-editor" key={index}><input className="cw-input" list="cw-inventory-material-options" value={entry.name} placeholder="انتخاب یا نام ماده اولیه" onChange={e=>patch(index,{name:e.target.value})}/><input className="cw-input" type="number" min="0" value={entry.amount} onChange={e=>patch(index,{amount:Math.max(0,Number(e.target.value)||0)})}/><CustomSelect value={entry.unit} onChange={unit=>patch(index,{unit})} options={["g","ml","عدد","کیلوگرم","لیتر"].map(unit=>({label:unit,value:unit}))}/><input className="cw-input" type="number" min="0" value={entry.unitCost} onChange={e=>patch(index,{unitCost:Math.max(0,Number(e.target.value)||0)})}/><button className="cw-icon-button" onClick={()=>setDraft(v=>({...v,ingredients:v.ingredients.filter((_,i)=>i!==index)}))}><Trash2 size={15}/></button></div>)}</div>
 <div className="cw-cost-preview"><span>بهای تمام‌شده افزودنی</span><b>{money(cost)}</b></div><div className="cw-modal-actions"><button className="cw-button cw-button-soft" onClick={onClose}>انصراف</button><button className="cw-button cw-button-primary" onClick={()=>onSave({...draft,name:draft.name.trim()})} disabled={!draft.name.trim()}>ذخیره رسپی</button></div>
 </div></div>;
}

function UsersPage({staff,setStaff,cafeName,toast}:{staff:CafeStaff[];setStaff:Dispatch<SetStateAction<CafeStaff[]>>;cafeName:string;toast:(message:string)=>void}) {
 const [name,setName]=useState(""),[email,setEmail]=useState(""),[role,setRole]=useState<"accountant"|"cashier">("cashier"),[showForm,setShowForm]=useState(false),[editing,setEditing]=useState<CafeStaff|null>(null);
 const slug=encodeURIComponent(cafeName.trim().toLowerCase().replace(/\s+/g,"-")||"cafe");
 const create=()=>{if(!name.trim()||! /^\S+@\S+\.\S+$/.test(email)){toast("نام و ایمیل معتبر وارد کنید.");return;}const id="usr-"+(typeof crypto!=="undefined"&&"randomUUID" in crypto?crypto.randomUUID():Date.now().toString(36));setStaff(current=>[{id,name:name.trim(),email:email.trim(),role,active:true},...current]);setName("");setEmail("");setShowForm(false);toast("حساب کارمند ساخته شد.");};
 const saveEdit=()=>{if(!editing?.name.trim()||! /^\S+@\S+\.\S+$/.test(editing.email)){toast("نام و ایمیل معتبر وارد کنید.");return;}setStaff(current=>current.map(user=>user.id===editing.id?{...editing,name:editing.name.trim(),email:editing.email.trim()}:user));setEditing(null);toast("اطلاعات کارمند ویرایش شد.");};
 const open=(user:CafeStaff)=>window.location.assign("/cafe/"+slug+"/"+user.role+"/"+user.id);
 return <section className="cw-page"><div className="cw-page-heading"><div><span className="cw-eyebrow">TEAM ACCESS</span><h1>کاربران کافه</h1><p>اطلاعات، نقش و وضعیت حساب‌های کارکنان را مدیریت کنید.</p></div><button className="cw-button cw-button-primary" onClick={()=>setShowForm(v=>!v)}><Plus size={17}/> افزودن کارمند</button></div><div className="cw-demo-banner"><ShieldCheck size={16}/> حساب‌ها و مسیرها در این نسخه محلی/آزمایشی‌اند؛ احراز هویت و مجوز قطعی باید در بک‌اند انجام شود.</div>
 {showForm&&<div className="cw-panel"><div className="cw-panel-heading"><div><h2>حساب کارمند جدید</h2><p>برای هر نفر حساب مجزا ایجاد کنید.</p></div><button className="cw-icon-button" onClick={()=>setShowForm(false)}><X size={17}/></button></div><div className="cw-addon-create"><input className="cw-input" value={name} onChange={e=>setName(e.target.value)} placeholder="نام و نام خانوادگی"/><input className="cw-input" type="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="ایمیل کارمند"/><CustomSelect value={role} onChange={v=>setRole(v as "accountant"|"cashier")} options={[{label:"صندوق‌دار",value:"cashier"},{label:"حسابدار",value:"accountant"}]}/></div><div className="cw-modal-actions"><button className="cw-button cw-button-primary" onClick={create}>ساخت حساب کارمند</button></div></div>}
 <div className="cw-panel cw-team-panel">{staff.map(user=><div className="cw-team-row" key={user.id}><span className="cw-team-avatar">{user.name.slice(0,1)}</span><div><b>{user.name}</b><small>{user.email} · {user.id}</small><small dir="ltr">/cafe/{slug}/{user.role}/{user.id}</small></div><span className="cw-category-pill">{user.role==="accountant"?"حسابدار":"صندوق‌دار"}</span><span className={"cw-status "+(user.active?"active":"inactive")}>{user.active?"فعال":"غیرفعال"}</span><button className="cw-button cw-button-soft" onClick={()=>open(user)}>ورود به پنل</button><button className="cw-icon-button" title="ویرایش کارمند" onClick={()=>setEditing({...user})}><Pencil size={16}/></button><button className="cw-icon-button" aria-label="تغییر وضعیت" onClick={()=>setStaff(current=>current.map(entry=>entry.id===user.id?{...entry,active:!entry.active}:entry))}><ShieldCheck size={16}/></button></div>)}{staff.length===0&&<div className="cw-empty cw-empty-compact"><Users size={22}/><b>هنوز حسابداری یا صندوقداری اضافه نشده</b><span>از دکمه افزودن کارمند شروع کنید.</span></div>}</div>
 <div className="cw-panel cw-permission-panel"><h2>مجوزهای پیش‌فرض</h2><p>کنترل واقعی نقش‌ها باید سمت سرور اعمال شود.</p><div className="cw-permission-row"><span>صندوقدار: ثبت فروش و مشاهده فاکتورهای خودش</span><span className="cw-status active">محدود</span></div><div className="cw-permission-row"><span>حسابدار: مشاهده دفتر فروش، هزینه و تسویه</span><span className="cw-status active">مالی</span></div><div className="cw-permission-row"><span>ویرایش منو و قیمت‌ها</span><span className="cw-status inactive">فقط مالک</span></div></div>
 {editing&&<div className="cw-modal-backdrop" onMouseDown={()=>setEditing(null)}><div className="cw-modal cw-staff-edit-modal" onMouseDown={e=>e.stopPropagation()}><div className="cw-modal-head"><div><h2>ویرایش اطلاعات کارمند</h2><p>شناسه حساب ثابت می‌ماند.</p></div><button className="cw-icon-button" onClick={()=>setEditing(null)}><X size={18}/></button></div><label className="cw-field-label">نام و نام خانوادگی</label><input className="cw-input" value={editing.name} onChange={e=>setEditing(v=>v?{...v,name:e.target.value}:v)}/><label className="cw-field-label">ایمیل</label><input className="cw-input" type="email" value={editing.email} onChange={e=>setEditing(v=>v?{...v,email:e.target.value}:v)}/><label className="cw-field-label">نقش</label><CustomSelect value={editing.role} onChange={v=>setEditing(x=>x?{...x,role:v as "cashier"|"accountant"}:x)} options={[{label:"صندوق‌دار",value:"cashier"},{label:"حسابدار",value:"accountant"}]}/><label className="cw-toggle-row"><span>حساب فعال باشد</span><input type="checkbox" checked={editing.active} onChange={e=>setEditing(v=>v?{...v,active:e.target.checked}:v)}/></label><div className="cw-modal-actions"><button className="cw-button cw-button-soft" onClick={()=>setEditing(null)}>انصراف</button><button className="cw-button cw-button-primary" onClick={saveEdit}>ذخیره تغییرات</button></div></div></div>}
 </section>;
}

const backendEmployeeRoleLabels: Record<BackendEmployeeRole, string> = {
  manager: "مدیر",
  accountant: "حسابدار",
  cashier: "صندوق‌دار",
  employee: "کارمند"
};
const backendEmployeeRoleOptions: MenuOption[] = [
  { label: "صندوق‌دار", value: "cashier" },
  { label: "حسابدار", value: "accountant" },
  { label: "کارمند", value: "employee" }
];
const backendEmployeeEditRoleOptions: MenuOption[] = [
  ...backendEmployeeRoleOptions,
  { label: "مدیر", value: "manager" }
];
const backendEmployeeLabel = (employee: BackendEmployee) => employee.username || employee.phone || `کارمند ${employee.id}`;

function BackendUsersPage({ cafeSlug, toast }: { cafeSlug: string; toast: (message: string) => void }) {
  const [rows, setRows] = useState<BackendEmployee[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [showForm, setShowForm] = useState(false);
  const [mode, setMode] = useState<"username" | "phone">("username");
  const [identifier, setIdentifier] = useState("");
  const [role, setRole] = useState<Exclude<BackendEmployeeRole, "manager">>("cashier");
  const [editing, setEditing] = useState<BackendEmployee | null>(null);
  const [inviteLink, setInviteLink] = useState("");

  const load = useCallback(async () => {
    if (!cafeSlug) return;
    setLoading(true);
    try {
      setRows(await fetchCafeEmployees(cafeSlug));
    } catch (error) {
      toast(errorText(error, "دریافت کارکنان از سرور ناموفق بود."));
    } finally {
      setLoading(false);
    }
  }, [cafeSlug, toast]);

  useEffect(() => { void load(); }, [load]);

  const copy = async (value: string) => {
    try { await navigator.clipboard.writeText(value); toast("لینک دعوت کپی شد."); }
    catch { toast("کپی لینک ممکن نشد."); }
  };

  const create = async () => {
    const value = identifier.trim();
    if (!value) { toast(mode === "username" ? "نام کاربری را وارد کنید." : "شماره موبایل را وارد کنید."); return; }
    setBusy(true);
    try {
      const created = await createCafeEmployee(cafeSlug, mode === "username" ? { username: value, role } : { phone: value, role });
      setIdentifier("");
      setShowForm(false);
      setInviteLink(created.invitation_token ? `${window.location.origin}/invite/${created.invitation_token}` : "");
      toast(created.invitation_token ? "دعوت‌نامه ساخته شد؛ لینک دعوت را برای کارمند بفرستید." : "کارمند به کافه اضافه شد.");
      await load();
    } catch (error) {
      toast(errorText(error, "افزودن کارمند در سرور ناموفق بود."));
    } finally {
      setBusy(false);
    }
  };

  const toggleActive = async (employee: BackendEmployee) => {
    const next = !employee.is_active;
    if (!next && !window.confirm(`حساب ${backendEmployeeLabel(employee)} غیرفعال شود؟ نشست‌های فعالش هم باطل می‌شود.`)) return;
    setBusy(true);
    try {
      await updateCafeEmployee(cafeSlug, employee.id, { is_active: next });
      toast(next ? "حساب کارمند فعال شد." : "حساب کارمند غیرفعال و نشست‌هایش باطل شد.");
      await load();
    } catch (error) {
      toast(errorText(error, "تغییر وضعیت کارمند ناموفق بود."));
    } finally {
      setBusy(false);
    }
  };

  const saveEdit = async () => {
    if (!editing) return;
    setBusy(true);
    try {
      await updateCafeEmployee(cafeSlug, editing.id, { role: editing.role, is_active: editing.is_active });
      setEditing(null);
      toast("اطلاعات کارمند در سرور ذخیره شد.");
      await load();
    } catch (error) {
      toast(errorText(error, "ویرایش کارمند در سرور ناموفق بود."));
    } finally {
      setBusy(false);
    }
  };

  const resend = async (employee: BackendEmployee) => {
    setBusy(true);
    try {
      const data = await resendCafeEmployeeInvite(cafeSlug, employee.id);
      setInviteLink(data?.invitation_token ? `${window.location.origin}/invite/${data.invitation_token}` : "");
      toast(data?.invitation_token ? "دعوت‌نامه تازه ساخته شد." : "دعوت‌نامه دوباره ارسال شد.");
      await load();
    } catch (error) {
      toast(errorText(error, "ارسال مجدد دعوت‌نامه ناموفق بود."));
    } finally {
      setBusy(false);
    }
  };

  const revoke = async (employee: BackendEmployee) => {
    if (!window.confirm(`نشست‌های فعال ${backendEmployeeLabel(employee)} باطل شود؟`)) return;
    setBusy(true);
    try {
      await revokeCafeEmployeeSessions(cafeSlug, employee.id);
      toast("نشست‌های کارمند باطل شد.");
    } catch (error) {
      toast(errorText(error, "باطل کردن نشست‌ها ناموفق بود."));
    } finally {
      setBusy(false);
    }
  };

  return <section className="cw-page">
    <div className="cw-page-heading">
      <div><span className="cw-eyebrow">TEAM ACCESS</span><h1>کاربران کافه</h1><p>اطلاعات، نقش و وضعیت حساب‌های کارکنان مستقیماً از سرور خوانده و در سرور ذخیره می‌شود.</p></div>
      <button className="cw-button cw-button-primary" onClick={() => { setShowForm(value => !value); setInviteLink(""); }} disabled={busy}><Plus size={17}/> افزودن کارمند</button>
    </div>
    <div className="cw-demo-banner"><ShieldCheck size={16}/> دسترسی‌ها در سرور کنترل می‌شود؛ فقط مدیر کافه می‌تواند کارکنان را اضافه یا ویرایش کند.</div>
    {showForm && <div className="cw-panel">
      <div className="cw-panel-heading"><div><h2>افزودن کارمند</h2><p>با نام کاربریِ حساب موجود، یا با شماره موبایل و دعوت‌نامه یک‌بارمصرف اضافه کنید.</p></div><button className="cw-icon-button" onClick={() => setShowForm(false)}><X size={17}/></button></div>
      <div className="cw-addon-create">
        <CustomSelect value={mode} onChange={value => { setMode(value as "username" | "phone"); setIdentifier(""); }} options={[{ label: "نام کاربریِ حساب موجود", value: "username" }, { label: "شماره موبایل (دعوت‌نامه)", value: "phone" }]}/>
        <input className="cw-input" dir="ltr" value={identifier} onChange={event => setIdentifier(event.target.value)} placeholder={mode === "username" ? "نام کاربری" : "شماره موبایل مثل 09120000000"}/>
        <CustomSelect value={role} onChange={value => setRole(value as Exclude<BackendEmployeeRole, "manager">)} options={backendEmployeeRoleOptions}/>
      </div>
      <div className="cw-modal-actions"><button className="cw-button cw-button-primary" onClick={() => void create()} disabled={busy}>{busy ? "در حال ذخیره..." : mode === "phone" ? "ساخت دعوت‌نامه" : "افزودن کارمند"}</button></div>
    </div>}
    {inviteLink && <div className="cw-panel">
      <div className="cw-panel-heading"><div><h2>لینک دعوت‌نامه</h2><p>این لینک تا ۷ روز معتبر است و فقط یک بار قابل استفاده است.</p></div><button className="cw-icon-button" onClick={() => setInviteLink("")}><X size={17}/></button></div>
      <div className="cw-addon-create"><input className="cw-input" dir="ltr" readOnly value={inviteLink}/><button className="cw-button cw-button-primary" onClick={() => void copy(inviteLink)}>کپی لینک</button></div>
    </div>}
    <div className="cw-panel cw-team-panel">
      {loading ? <div className="cw-empty cw-empty-compact"><Activity className="cw-spin" size={20}/><b>در حال دریافت کارکنان...</b></div> : rows.map(employee => <div className="cw-team-row" key={employee.id}>
        <span className="cw-team-avatar">{backendEmployeeLabel(employee).slice(0, 1)}</span>
        <div>
          <b>{backendEmployeeLabel(employee)}</b>
          <small>{employee.username && employee.phone ? `${employee.username} · ${employee.phone}` : employee.role === "manager" ? "مدیر کافه" : `شناسه کارمند ${employee.id}`}</small>
          {employee.invitation_status === "pending" && <small>دعوت‌نامه در انتظار پذیرش است</small>}
        </div>
        <span className="cw-category-pill">{backendEmployeeRoleLabels[employee.role] || employee.role}</span>
        <span className={"cw-status " + (employee.is_active ? "active" : "inactive")}>{employee.is_active ? "فعال" : "غیرفعال"}</span>
        {employee.invitation_status === "pending" && <button className="cw-button cw-button-soft" onClick={() => void resend(employee)} disabled={busy}>ارسال مجدد دعوت</button>}
        <button className="cw-icon-button" title="ویرایش کارمند" onClick={() => setEditing({ ...employee })} disabled={busy}><Pencil size={16}/></button>
        <button className="cw-icon-button" title="باطل کردن نشست‌ها" onClick={() => void revoke(employee)} disabled={busy}><LogOut size={16}/></button>
        <button className="cw-icon-button" title={employee.is_active ? "غیرفعال کردن" : "فعال کردن"} aria-label={employee.is_active ? "غیرفعال کردن" : "فعال کردن"} onClick={() => void toggleActive(employee)} disabled={busy}><ShieldCheck size={16}/></button>
      </div>)}
      {!loading && rows.length === 0 && <div className="cw-empty cw-empty-compact"><Users size={22}/><b>هنوز کارمندی ثبت نشده است</b><span>از دکمه افزودن کارمند شروع کنید.</span></div>}
    </div>
    <div className="cw-panel cw-permission-panel"><h2>نقش‌های سرور</h2><p>کنترل دسترسی‌ها سمت سرور اعمال می‌شود و این بخش فقط راهنماست.</p><div className="cw-permission-row"><span>مدیر: مدیریت کامل منو، موجودی، کارکنان و تنظیمات</span><span className="cw-status active">کامل</span></div><div className="cw-permission-row"><span>حسابدار: دفتر فروش، هزینه‌ها و گزارش‌ها</span><span className="cw-status active">مالی</span></div><div className="cw-permission-row"><span>صندوق‌دار و کارمند: ثبت فروش و مشاهده فاکتورهای خودش</span><span className="cw-status active">محدود</span></div></div>
    {editing && <div className="cw-modal-backdrop" onMouseDown={() => setEditing(null)}><div className="cw-modal cw-staff-edit-modal" onMouseDown={event => event.stopPropagation()}>
      <div className="cw-modal-head"><div><h2>ویرایش کارمند</h2><p>نام کاربری و شماره موبایل از حساب کاربری خوانده می‌شود.</p></div><button className="cw-icon-button" onClick={() => setEditing(null)}><X size={18}/></button></div>
      <label className="cw-field-label">نام کاربری یا موبایل</label><input className="cw-input" dir="ltr" readOnly value={editing.username || editing.phone || `کارمند ${editing.id}`}/>
      <label className="cw-field-label">نقش</label><CustomSelect value={editing.role} onChange={value => setEditing(current => current ? { ...current, role: value as BackendEmployeeRole } : current)} options={backendEmployeeEditRoleOptions}/>
      <label className="cw-toggle-row"><span>حساب فعال باشد</span><input type="checkbox" checked={editing.is_active} onChange={event => setEditing(current => current ? { ...current, is_active: event.target.checked } : current)}/></label>
      <div className="cw-modal-actions"><button className="cw-button cw-button-soft" onClick={() => setEditing(null)}>انصراف</button><button className="cw-button cw-button-primary" onClick={() => void saveEdit()} disabled={busy}>ذخیره تغییرات</button></div>
    </div></div>}
  </section>;
}

export default CafeWorkspace;

type CafeOrder = { id:string; supplier:string; date:string; items:string; total:number; status:"در انتظار تأیید"|"در حال آماده‌سازی"|"ارسال شده"|"تحویل شده" };
type SupplyOrderView = {
  id:string; orderNumber:string; source:""|"roastery"|"distributor"; supplier:string; date:string; itemsText:string;
  total:number; subtotal:number; shippingCost:number; statusCode:string; statusLabel:string;
  canConfirm:boolean; canCancel:boolean; hasDiscrepancy:boolean; paymentStatus:string;
  receiptNumber:string|null; receivedAt:string|null; items:BackendSupplyOrder["items"];
};
const supplyStatusLabels: Record<string,string> = {"registered":"ثبت‌شده","pending":"در انتظار تأیید","accepted":"تأییدشده","processing":"در حال آماده‌سازی","shipped":"ارسال‌شده","delivered":"تحویل‌شده","cancelled":"لغوشده"};
const demoSupplyStatusCodes: Record<CafeOrder["status"],string> = {"در انتظار تأیید":"pending","در حال آماده‌سازی":"processing","ارسال شده":"shipped","تحویل شده":"delivered"};
const mapSupplyOrder = (row:BackendSupplyOrder):SupplyOrderView=>({
  id:row.id, orderNumber:row.order_number, source:row.source, supplier:row.supplier_name, date:row.created_at,
  itemsText:row.items.map(item=>`${item.name}${item.package_label?" ("+item.package_label+")":""} × ${number(item.quantity)}`).join("، "),
  total:Number(row.total), subtotal:Number(row.subtotal||0), shippingCost:Number(row.shipping_cost||0),
  statusCode:row.status, statusLabel:row.status_display||supplyStatusLabels[row.status]||row.status,
  canConfirm:Boolean(row.can_confirm_delivery), canCancel:Boolean(row.can_cancel),
  hasDiscrepancy:Boolean(row.has_discrepancy), paymentStatus:row.payment_status||"",
  receiptNumber:row.purchase_receipt_number, receivedAt:row.received_at, items:row.items||[]
});
const mapDemoOrder = (order:CafeOrder):SupplyOrderView=>({
  id:order.id, orderNumber:order.id, source:"", supplier:order.supplier, date:order.date, itemsText:order.items,
  total:order.total, subtotal:order.total, shippingCost:0, statusCode:demoSupplyStatusCodes[order.status]||"pending",
  statusLabel:order.status, canConfirm:false, canCancel:false, hasDiscrepancy:false, paymentStatus:"",
  receiptNumber:null, receivedAt:null, items:[]
});
const mapBackendPriceProposal = (row:BackendPriceProposal):CafeCoffeePriceProposal => {
  const previous = Number(row.current_price);
  const current = Number(row.suggested_price);
  const difference = current - previous;
  return {
    id:String(row.id), orderId:row.purchase_receipt_number||"",
    productId:row.target_id!==null&&row.target_id!==undefined?String(row.target_id):"",
    productName:row.target_name||"محصول",
    roastery:row.ingredient_name?"بر اساس قیمت "+row.ingredient_name:"به‌روزرسانی بهای مواد",
    previousPrice:previous, currentPrice:current, difference,
    differencePercent:previous>0?Number((difference/previous*100).toFixed(1)):0,
    createdAt:row.created_at, status:row.status
  };
};

function OrdersPage({canUpdate,toast,emptyInitial=false,storageKey,priceProposalStorageKey,syncBackend=false,cafeSlug="",onSynced}:{canUpdate:boolean;toast:(message:string)=>void;emptyInitial?:boolean;storageKey?:string;priceProposalStorageKey?:string;syncBackend?:boolean;cafeSlug?:string;onSynced?:()=>Promise<void>|void}) {
  const [orders,setOrders] = useState<CafeOrder[]>(()=>{try{const saved=storageKey?localStorage.getItem(storageKey):null;if(saved)return JSON.parse(saved);return emptyInitial?[]:[{id:"RN-2048",supplier:"پخش قهوه آریا",date:"امروز · ۱۰:۲۴",items:"دانه قهوه، شیر، سیروپ",total:4850000,status:"در انتظار تأیید"},{id:"RN-2041",supplier:"لبنیات سپید",date:"دیروز · ۱۶:۱۰",items:"شیر پرچرب · ۲۴ عدد",total:2160000,status:"در حال آماده‌سازی"},{id:"RN-2036",supplier:"مواد اولیه باران",date:"۲ روز پیش",items:"شکلات، پودر کاکائو، شکر",total:1730000,status:"ارسال شده"}];}catch{return [];}});
  const [remoteOrders,setRemoteOrders] = useState<BackendSupplyOrder[]>([]);
  const [priceProposals,setPriceProposals]=useState<CafeCoffeePriceProposal[]>(()=>{try{return priceProposalStorageKey?JSON.parse(localStorage.getItem(priceProposalStorageKey)||"[]"):[];}catch{return [];}});
  const [filter,setFilter] = useState("all");
  const [activeId,setActiveId] = useState<string|null>(null);
  const [busy,setBusy] = useState(false);
  const [loading,setLoading] = useState(false);
  useEffect(()=>{if(priceProposalStorageKey&&!syncBackend)localStorage.setItem(priceProposalStorageKey,JSON.stringify(priceProposals));},[priceProposals,priceProposalStorageKey,syncBackend]);
  useEffect(()=>{if(storageKey&&!syncBackend)localStorage.setItem(storageKey,JSON.stringify(orders));},[orders,storageKey,syncBackend]);

  const loadRemoteOrders = useCallback(async()=>{
    if(!syncBackend||!cafeSlug)return;
    setLoading(true);
    try{setRemoteOrders(await fetchSupplyOrders(cafeSlug));}
    catch(error){toast(errorText(error,"دریافت سفارش‌های تأمین از سرور ناموفق بود."));}
    finally{setLoading(false);}
  },[syncBackend,cafeSlug,toast]);
  const loadPriceProposals = useCallback(async()=>{
    if(!syncBackend||!cafeSlug)return;
    try{setPriceProposals((await fetchMenuPriceProposals(cafeSlug,"pending")).map(mapBackendPriceProposal));}
    catch{setPriceProposals([]);}
  },[syncBackend,cafeSlug]);
  useEffect(()=>{
    if(!syncBackend)return;
    void loadRemoteOrders();
    void loadPriceProposals();
  },[syncBackend,loadRemoteOrders,loadPriceProposals]);

  const reviewPriceProposal=async(id:string,status:"reviewed"|"dismissed")=>{
    if(syncBackend&&cafeSlug){
      if(busy)return;
      setBusy(true);
      try{
        await reviewMenuPriceProposal(cafeSlug,Number(id),status);
        setPriceProposals(current=>current.map(proposal=>proposal.id===id?{...proposal,status}:proposal));
        toast(status==="reviewed"?"پیشنهاد تغییر قیمت برای بررسی ثبت شد.":"پیشنهاد تغییر قیمت رد شد.");
      }catch(error){toast(errorText(error,"ثبت نتیجه بررسی پیشنهاد قیمت ناموفق بود."));}
      finally{setBusy(false);}
      return;
    }
    setPriceProposals(current=>current.map(proposal=>proposal.id===id?{...proposal,status}:proposal));
    toast(status==="reviewed"?"پیشنهاد تغییر قیمت برای بررسی ثبت شد.":"پیشنهاد تغییر قیمت رد شد.");
  };

  const viewOrders = useMemo(()=>syncBackend?remoteOrders.map(mapSupplyOrder):orders.map(mapDemoOrder),[syncBackend,remoteOrders,orders]);
  const statusMap = new Map<string,string>();
  if(syncBackend)for(const row of remoteOrders)statusMap.set(row.status,row.status_display||supplyStatusLabels[row.status]||row.status);
  const filterOptions = [{label:"همه سفارش‌ها",value:"all"},...(syncBackend?Array.from(statusMap,([value,label])=>({label,value})):["در انتظار تأیید","در حال آماده‌سازی","ارسال شده","تحویل شده"].map(status=>({label:status,value:demoSupplyStatusCodes[status as CafeOrder["status"]]})))];
  const visible = viewOrders.filter(order => filter==="all" || order.statusCode===filter);
  const active = viewOrders.find(order => order.id===activeId) || null;

  const advance = (id:string) => {
    const nextStatus = (status:CafeOrder["status"]):CafeOrder["status"] => status==="در انتظار تأیید" ? "در حال آماده‌سازی" : status==="در حال آماده‌سازی" ? "ارسال شده" : "تحویل شده";
    setOrders(current => current.map(order => order.id===id ? {...order,status:nextStatus(order.status)} : order));
    toast("وضعیت سفارش به‌روزرسانی شد.");
  };
  const confirmDelivery = async(order:SupplyOrderView)=>{
    if(!syncBackend||!cafeSlug)return;
    const prompt = order.source==="roastery"?"با تأیید تحویل، رسید خرید ثبت و کالاها به انبار کافه اضافه می‌شوند. ادامه می‌دهید؟":"با تأیید تحویل، همه اقلام سفارش به انبار کافه اضافه می‌شوند. ادامه می‌دهید؟";
    if(!window.confirm(prompt))return;
    if(busy)return;
    setBusy(true);
    try{
      const updated = await confirmSupplyOrderDelivery(cafeSlug,order.id);
      setRemoteOrders(current=>current.map(row=>row.id===updated.id?updated:row));
      toast("تحویل سفارش تأیید شد و کالاها به انبار وارد شدند.");
      await onSynced?.();
    }catch(error){toast(errorText(error,"تأیید تحویل سفارش ناموفق بود."));}
    finally{setBusy(false);}
  };
  const cancelOrder = async(order:SupplyOrderView)=>{
    if(!syncBackend||!cafeSlug)return;
    if(!window.confirm("سفارش "+order.orderNumber+" لغو شود؟"))return;
    if(busy)return;
    setBusy(true);
    try{
      const updated = await cancelSupplyOrder(cafeSlug,order.id);
      setRemoteOrders(current=>current.map(row=>row.id===updated.id?updated:row));
      toast("سفارش لغو شد.");
    }catch(error){toast(errorText(error,"لغو سفارش ناموفق بود."));}
    finally{setBusy(false);}
  };

  return <section className="cw-page">
    <div className="cw-page-heading"><div><span className="cw-eyebrow">SUPPLIER PROCUREMENT</span><h1>سفارش‌های تأمین کافه</h1><p>سفارش‌های مواد اولیه از تأمین‌کنندگان را پیگیری کنید.</p></div><span className="cw-demo-tag">{syncBackend?"متصل به سرور":"اطلاعات نمایشی"}</span></div>
    <div className="cw-demo-banner"><ShoppingBag size={16}/> {syncBackend?"سفارش‌های خرید کافه از رستری‌ها و توزیع‌کنندگان؛ از این بخش تحویل سفارش را تأیید یا آن را لغو کنید.":"این بخش مربوط به خرید کافه از تأمین‌کنندگان است، نه سفارش مشتریان."}</div>
    {priceProposals.some(proposal=>proposal.status==="pending")&&<div className="cw-price-proposal-panel"><div className="cw-price-proposal-heading"><div><span className="cw-eyebrow">COFFEE COST UPDATE</span><h2>پیشنهادهای بازبینی قیمت منو</h2><p>قیمت خرید قهوه نسبت به خرید قبلی تغییر کرده است. قیمت فروش نوشیدنی‌های وابسته را بررسی کن.</p></div><span>{priceProposals.filter(proposal=>proposal.status==="pending").length} پیشنهاد جدید</span></div>{priceProposals.filter(proposal=>proposal.status==="pending").map(proposal=><div className="cw-price-proposal-row" key={proposal.id}><div><b>{proposal.productName}</b><small>{proposal.roastery}{proposal.orderId?" · "+proposal.orderId:""}</small></div><div><span>قیمت قبلی</span><b>{money(proposal.previousPrice)}</b></div><div><span>قیمت جدید</span><b>{money(proposal.currentPrice)}</b></div><strong className={proposal.difference>0?"increase":"decrease"}>{proposal.difference>0?"+":"−"}{Math.abs(proposal.differencePercent).toLocaleString("fa-IR")}٪</strong><div className="cw-price-proposal-actions"><button disabled={busy} onClick={()=>void reviewPriceProposal(proposal.id,"reviewed")}>بررسی شد</button><button disabled={busy} onClick={()=>void reviewPriceProposal(proposal.id,"dismissed")}>رد پیشنهاد</button></div></div>)}</div>}
    <div className="cw-menu-toolbar"><div className="cw-search"><Search size={17}/><span>سفارش‌های تأمین</span></div><CustomSelect value={filter} onChange={setFilter} options={filterOptions}/></div>
    <div className="cw-panel cw-order-list">{visible.map(order=><div className="cw-order-row" key={order.id}><span className="cw-order-icon"><Package size={19}/></span><div><b>{order.supplier} · {order.orderNumber}</b><small>{order.itemsText||"بدون قلم"} · {syncBackend?new Date(order.date).toLocaleDateString("fa-IR"):order.date}{order.source?" · "+(order.source==="roastery"?"رستری":"توزیع‌کننده"):""}</small></div><span className="cw-status active">{order.statusLabel}</span><b>{money(order.total)}</b><button aria-label="مشاهده سفارش" onClick={()=>setActiveId(order.id)}><ChevronLeft size={18}/></button></div>)}{visible.length===0&&<div className="cw-empty"><Package size={24}/><b>{loading?"در حال دریافت سفارش‌ها…":"سفارشی در این وضعیت نیست"}</b></div>}</div>
    {active&&<div className="cw-modal-backdrop" onMouseDown={()=>setActiveId(null)}><div className="cw-modal cw-small-modal" onMouseDown={event=>event.stopPropagation()}><div className="cw-modal-head"><div><span className="cw-eyebrow">ORDER DETAILS</span><h2>{active.orderNumber}</h2><p>{active.supplier}{active.source?" · "+(active.source==="roastery"?"سفارش رستری":"سفارش توزیع‌کننده"):""}</p></div><button className="cw-icon-button" onClick={()=>setActiveId(null)}><X size={18}/></button></div>
      {active.items.length>0&&active.items.map(item=><div className="cw-cost-preview" key={item.id}><span>{item.name}{item.package_label?" ("+item.package_label+")":""} × {number(item.quantity)}</span><b>{money(Number(item.line_total))}</b></div>)}
      {active.items.length===0&&<div className="cw-cost-preview"><span>اقلام سفارش</span><b>{active.itemsText}</b></div>}
      <div className="cw-cost-preview"><span>مبلغ کالاها</span><b>{money(active.subtotal)}</b></div>
      {active.shippingCost>0&&<div className="cw-cost-preview"><span>هزینه ارسال</span><b>{money(active.shippingCost)}</b></div>}
      <div className="cw-cost-preview"><span>مبلغ نهایی</span><b>{money(active.total)}</b></div>
      <div className="cw-cost-preview"><span>وضعیت سفارش</span><b>{active.statusLabel}</b></div>
      {active.receiptNumber&&<div className="cw-cost-preview"><span>رسید خرید</span><b>{active.receiptNumber}</b></div>}
      {active.hasDiscrepancy&&<div className="cw-cost-preview"><span>مغایرت در تحویل</span><b>دارد</b></div>}
      <div className="cw-modal-actions"><button className="cw-button cw-button-soft" onClick={()=>setActiveId(null)}>بستن</button>{syncBackend&&active.canCancel&&<button className="cw-button cw-button-soft" disabled={busy} onClick={()=>void cancelOrder(active)}>لغو سفارش</button>}{syncBackend&&active.canConfirm&&<button className="cw-button cw-button-primary" disabled={busy} onClick={()=>void confirmDelivery(active)}>تأیید تحویل و ورود به انبار</button>}{!syncBackend&&canUpdate&&active.statusCode!=="delivered"&&<button className="cw-button cw-button-primary" onClick={()=>advance(active.id)}>مرحله بعدی</button>}</div></div></div>}
  </section>;
}

function SettingsPage({cafeSlug,syncBackend,onRefresh,cafeName,setCafeName,brandColor,setBrandColor,showColorPicker,setShowColorPicker,dark,setDark,toast,tables,setTables}:{cafeSlug:string;syncBackend:boolean;onRefresh:()=>Promise<void>;cafeName:string;setCafeName:(v:string)=>void;brandColor:string;setBrandColor:(v:string)=>void;showColorPicker:boolean;setShowColorPicker:(v:boolean)=>void;dark:boolean;setDark:(v:boolean)=>void;toast:(v:string)=>void;tables:CafeTable[];setTables:Dispatch<SetStateAction<CafeTable[]>>}) {
  const [saving,setSaving] = useState(false);
  const saveSettings = async()=>{
    const name=draftName.trim()||"کافه من";
    const color=/^#[0-9a-fA-F]{6}$/.test(hex)?hex:brandColor;
    applyHex(color);setCafeName(name);
    if(!syncBackend||!cafeSlug){toast("تنظیمات ذخیره شد.");return;}
    setSaving(true);
    try{
      await patchCafeProfile(cafeSlug,{name,brand_color:color});
      toast("تنظیمات کافه در سرور ذخیره شد.");
    }catch(error){toast(errorText(error,"ذخیره تنظیمات در سرور ناموفق بود."));}
    finally{setSaving(false);}
  };
  const addTable = async()=>{
    const numberValue=newTableNumber.trim(),name=newTableName.trim();
    if(!numberValue||!name){toast("شماره و نام میز را وارد کنید.");return;}
    if(tables.some(table=>table.number===numberValue)){toast("این شماره میز قبلاً ثبت شده است.");return;}
    if(syncBackend&&cafeSlug){
      setSaving(true);
      try{
        await createCafeTable(cafeSlug,{table_number:numberValue,name});
        setNewTableNumber("");setNewTableName("");
        await onRefresh();
        toast("میز جدید در سرور ثبت شد.");
      }catch(error){toast(errorText(error,"ثبت میز در سرور ناموفق بود."));}
      finally{setSaving(false);}
      return;
    }
    setTables(current=>[...current,{id:"T-"+Date.now(),number:numberValue,name}]);setNewTableNumber("");setNewTableName("");toast("میز جدید اضافه شد.");
  };
  const removeTable = async(table:CafeTable)=>{
    if(syncBackend&&cafeSlug&&table.backendId){
      setSaving(true);
      try{
        await deleteCafeTable(cafeSlug,table.backendId);
        await onRefresh();
        toast("میز از سرور حذف شد.");
      }catch(error){toast(errorText(error,"حذف میز از سرور ناموفق بود."));}
      finally{setSaving(false);}
      return;
    }
    setTables(current=>current.filter(item=>item.id!==table.id));
  };
  const [draftName,setDraftName] = useState(cafeName);
  const [hex,setHex] = useState(brandColor);
  const [hue,setHue] = useState(hexToHue(brandColor));
  const [newTableNumber,setNewTableNumber] = useState("");
  const [newTableName,setNewTableName] = useState("");
  const presets=["#547a68","#5476a5","#8b6a9d","#b87963","#a58b4e","#3f777d","#b05d72","#454c55","#777f56","#a66e45"];
  const applyHex=(value:string)=>{if(/^#[0-9a-fA-F]{6}$/.test(value)){setHex(value);setBrandColor(value);setHue(hexToHue(value));}};
  return <section className="cw-page">
    <div className="cw-page-heading"><div><span className="cw-eyebrow">WORKSPACE SETTINGS</span><h1>تنظیمات کافه</h1><p>نام کافه، هویت بصری و تجربه نمایش پنل را تنظیم کنید.</p></div><button className="cw-button cw-button-primary" disabled={saving} onClick={()=>void saveSettings()}><Check size={16}/> {saving?"در حال ذخیره…":"ذخیره تغییرات"}</button></div>
    <div className="cw-settings-grid">
      <div className="cw-panel cw-settings-card"><h2>اطلاعات کافه</h2><p>نامی که در فضای کاری نمایش داده می‌شود.</p><label className="cw-field-label">نام کافه</label><input className="cw-input" value={draftName} onChange={event=>setDraftName(event.target.value)} placeholder="مثلاً کافه رُستا"/><div className="cw-color-preview"><span className="cw-color-big" style={{background:brandColor}}/><span><b>{draftName||"نام کافه"}</b><small>پیش‌نمایش هویت کافه</small></span></div></div>
      <div className="cw-panel cw-settings-card"><h2>رنگ سازمانی</h2><p>رنگ اصلی پنل و عناصر کلیدی را انتخاب کنید.</p><button className="cw-upload-placeholder" onClick={()=>setShowColorPicker(!showColorPicker)}><Palette size={18}/> {showColorPicker?"بستن انتخابگر رنگ":"انتخاب رنگ سازمانی"}</button>{showColorPicker&&<div className="cw-color-picker"><div className="cw-color-picker-head"><b>رنگ‌های پیشنهادی</b><span>{hex}</span></div><div className="cw-color-swatches">{presets.map(color=><button type="button" key={color} className={hex.toLowerCase()===color?"chosen":""} style={{background:color}} onClick={()=>applyHex(color)} aria-label={color}>{hex.toLowerCase()===color?<Check size={13}/>:null}</button>)}</div><label className="cw-field-label">تنظیم طیف رنگ</label><div className="cw-hue-row"><span className="cw-hue-swatch" style={{background:hueToHex(hue)}}/><input type="range" min="0" max="359" value={hue} onChange={event=>{const next=Number(event.target.value);setHue(next);applyHex(hueToHex(next));}}/></div><label className="cw-field-label">کد HEX</label><input className="cw-input" value={hex} onChange={event=>setHex(event.target.value)} onBlur={()=>applyHex(hex)} dir="ltr" /></div>}<div className="cw-brand-preview"><span>نمونه دکمه</span><button style={{background:brandColor}}>ثبت سفارش</button></div></div>
      <div className="cw-panel cw-settings-card"><h2>حالت نمایش</h2><p>ظاهر روشن یا تیره را برای محیط کار انتخاب کنید.</p><div className="cw-theme-options"><button className={!dark?"selected":""} onClick={()=>setDark(false)}><Sun size={20}/><b>روشن</b><small>پس‌زمینه روشن و ملایم</small></button><button className={dark?"selected":""} onClick={()=>setDark(true)}><Moon size={20}/><b>تیره</b><small>مناسب محیط کم‌نور</small></button></div></div>
      <div className="cw-panel cw-settings-card cw-tables-settings"><h2>مدیریت میزهای کافه</h2><p>میزهای واقعی کافه را تعریف کنید تا صندوق‌دار فقط از همین فهرست استفاده کند.</p><div className="cw-table-create"><input className="cw-input" value={newTableNumber} onChange={e=>setNewTableNumber(e.target.value.replace(/[۰-۹]/g,d=>String("۰۱۲۳۴۵۶۷۸۹".indexOf(d))).replace(/[٠-٩]/g,d=>String("٠١٢٣٤٥٦٧٨٩".indexOf(d))).replace(/[^0-9]/g,""))} placeholder="شماره میز"/><input className="cw-input" value={newTableName} onChange={e=>setNewTableName(e.target.value)} placeholder="نام میز؛ مثلاً تراس یا VIP"/><button className="cw-button cw-button-primary" disabled={saving} onClick={()=>void addTable()}><Plus size={15}/> افزودن میز</button></div><div className="cw-table-chip-list">{tables.map(table=><span key={table.id}>میز {table.number||"—"} · {table.name}<button type="button" aria-label={"حذف میز "+table.number} onClick={()=>void removeTable(table)}><X size={13}/></button></span>)}</div>{!tables.length&&<p className="cw-muted">هنوز میزی تعریف نشده است.</p>}</div>
      <div className="cw-panel cw-settings-card"><h2>وضعیت قابلیت‌ها</h2><p>مرز امکانات نسخه نمایشی</p><div className="cw-setting-row"><span>ذخیره نام و رنگ</span><span className="cw-status active">{syncBackend?"فعال · متصل به سرور":"فعال در مرورگر"}</span></div><div className="cw-setting-row"><span>اتصال حساب و کاربران</span><span className={"cw-status "+(syncBackend?"active":"inactive")}>{syncBackend?"متصل به سرور RINNA":"نیازمند بک‌اند"}</span></div><div className="cw-setting-row"><span>همگام‌سازی چند دستگاه</span><span className={"cw-status "+(syncBackend?"active":"inactive")}>{syncBackend?"فعال روی سرور":"نیازمند بک‌اند"}</span></div></div>
    </div>
  </section>;
}

function ShiftManagementPage({cafeSlug,syncBackend,onRefresh,shifts,setShifts,staffName,toast}:{cafeSlug:string;syncBackend:boolean;onRefresh:()=>Promise<void>;shifts:CafeShift[];setShifts:Dispatch<SetStateAction<CafeShift[]>>;staffName:string;toast:(message:string)=>void}) {
 const current=shifts.find(shift=>shift.status==="open"),today=new Date().toDateString();
 const closedToday=shifts.filter(shift=>!shift.finalClose&&shift.status==="closed"&&new Date(shift.startedAt).toDateString()===today);
 const [busy,setBusy]=useState(false);
 const [showHandover,setShowHandover]=useState(false);
 const [countedCash,setCountedCash]=useState("");
 const useBackend=syncBackend&&Boolean(cafeSlug);
 const start=async()=>{if(current){toast("یک شیفت از قبل باز است.");return;}
  if(useBackend){setBusy(true);try{await openCafeShift(cafeSlug,0,"");await onRefresh();toast("شیفت جدید در سرور شروع شد.");}catch(error){toast(errorText(error,"شروع شیفت در سرور ناموفق بود."));}finally{setBusy(false);}return;}
  setShifts(list=>[...list.filter(shift=>!shift.finalClose||new Date(shift.startedAt).toDateString()!==today),{id:"SH-"+Date.now(),cashierName:staffName,startedAt:new Date().toISOString(),status:"open",invoiceCount:0,total:0,paymentTotals:{},invoiceIds:[]}]);toast("شیفت جدید شروع شد.");};
 const handover=async()=>{if(!current)return;
  if(useBackend){
   const counted=Number(countedCash);
   if(!countedCash.trim()||Number.isNaN(counted)||counted<0){toast("مبلغ نقد شمارش‌شده را وارد کنید.");return;}
   setBusy(true);
   try{await closeCafeShift(cafeSlug,Number(current.id),{counted_cash:counted});setShowHandover(false);setCountedCash("");await onRefresh();toast("شیفت بسته شد و مغایرت نقد در سرور ثبت شد.");}
   catch(error){toast(errorText(error,"بستن شیفت در سرور ناموفق بود."));}
   finally{setBusy(false);}return;
  }
  const expected=current.paymentTotals.cash||0;setShifts(list=>list.map(shift=>shift.id===current.id?{...shift,status:"closed",endedAt:new Date().toISOString(),expectedCash:expected}:shift));toast("شیفت تحویل شد؛ مبالغ بر اساس فاکتورهای پرداخت‌شده ثبت شدند.");};
 const finalClose=async()=>{if(!closedToday.length){toast("برای جمع نهایی ابتدا حداقل یک شیفت را تحویل دهید.");return;}
  if(useBackend){
   const targets=closedToday.filter(shift=>!shift.finalClose);
   if(!targets.length){toast("همه شیفت‌های امروز نهایی شده‌اند.");return;}
   setBusy(true);
   try{for(const shift of targets)await finalizeCafeShift(cafeSlug,Number(shift.id));await onRefresh();toast("جمع نهایی صندوق در سرور ثبت شد.");}
   catch(error){toast(errorText(error,"ثبت جمع نهایی در سرور ناموفق بود."));}
   finally{setBusy(false);}return;
  }
  if(shifts.some(shift=>shift.finalClose&&new Date(shift.startedAt).toDateString()===today)){toast("جمع نهایی امروز قبلاً ثبت شده است.");return;}const paymentTotals=closedToday.reduce((all,shift)=>{Object.entries(shift.paymentTotals).forEach(([key,value])=>all[key]=(all[key]||0)+value);return all;},{} as Record<string,number>);setShifts(list=>[...list,{id:"FINAL-"+Date.now(),cashierName:"جمع نهایی صندوق",startedAt:closedToday[0].startedAt,endedAt:new Date().toISOString(),status:"closed",invoiceCount:closedToday.reduce((n,shift)=>n+shift.invoiceCount,0),total:closedToday.reduce((n,shift)=>n+shift.total,0),paymentTotals,invoiceIds:closedToday.flatMap(shift=>shift.invoiceIds),expectedCash:closedToday.reduce((n,shift)=>n+(shift.expectedCash??shift.paymentTotals.cash??0),0),finalClose:true}]);toast("جمع نهایی صندوق ثبت شد.");};
 const methods=[{id:"cash",label:"نقدی"},{id:"pos",label:"کارت‌خوان"},{id:"transfer",label:"کارت‌به‌کارت"},{id:"snapp",label:"اسنپ‌فود"}];
 return <section className="cw-page cw-shifts-page"><div className="cw-page-heading"><div><span className="cw-eyebrow">SHIFT CONTROL</span><h1>مدیریت شیفت و تحویل صندوق</h1><p>شروع شیفت، مشاهده مبالغ هر روش پرداخت و تحویل پایان شیفت در یک بخش مستقل.</p></div><span className={"cw-status "+(current?"active":"inactive")}>{current?"شیفت باز":"بدون شیفت فعال"}</span></div>
 <div className="cw-shift-command-grid"><div className="cw-panel cw-shift-current"><span className="cw-eyebrow">CURRENT SHIFT</span><h2>{current?current.cashierName:"شیفتی در حال اجرا نیست"}</h2><p>{current?"شروع "+new Date(current.startedAt).toLocaleString("fa-IR"):"برای ثبت فاکتور جدید، یک شیفت شروع کنید."}</p><div className="cw-shift-current-stats"><div><small>فاکتور پرداخت‌شده</small><b>{number(current?.invoiceCount||0)}</b></div><div><small>جمع فروش شیفت</small><b>{money(current?.total||0)}</b></div></div>{current?(showHandover?<div className="cw-shift-close-form"><label className="cw-field-label">مبلغ نقد شمارش‌شده (تومان)</label><input className="cw-input" type="number" min="0" value={countedCash} onChange={event=>setCountedCash(event.target.value)} placeholder={String(current.expectedCash??current.paymentTotals.cash??0)}/><div className="cw-shift-close-actions"><button className="cw-button cw-button-primary" disabled={busy} onClick={()=>void handover()}>{busy?"در حال ثبت…":"تأیید تحویل شیفت"}</button><button className="cw-button cw-button-soft" onClick={()=>{setShowHandover(false);setCountedCash("");}}>انصراف</button></div></div>:<button className="cw-button cw-button-primary" onClick={()=>{if(useBackend){setShowHandover(true);setCountedCash(String(current.expectedCash??current.paymentTotals.cash??0));}else void handover();}}>تحویل شیفت</button>):<button className="cw-button cw-button-primary" disabled={busy} onClick={()=>void start()}>شروع شیفت جدید</button>}</div>
 <div className="cw-panel"><div className="cw-panel-heading"><div><h2>تفکیک روش‌های پرداخت</h2><p>مبالغ از فاکتورهای پرداخت‌شده شیفت فعال محاسبه می‌شوند.</p></div></div>{methods.map(method=><div className="cw-account-method" key={method.id}><span>{method.label}</span><b>{money(current?.paymentTotals[method.id]||0)}</b></div>)}<div className="cw-shift-cash-note">وجه نقد مورد انتظار به‌صورت خودکار از پرداخت‌های «نقدی» محاسبه می‌شود؛ نیازی به ورود فروش نقدی نیست.</div></div></div>
 <div className="cw-panel cw-shift-history"><div className="cw-panel-heading"><div><h2>تاریخچه شیفت‌های امروز</h2><p>تحویل‌های ثبت‌شده و جمع نهایی روز</p></div><button className="cw-button cw-button-soft" onClick={()=>void finalClose()} disabled={!closedToday.length||busy}>ثبت جمع نهایی روز</button></div>{closedToday.length?closedToday.map(shift=><div className="cw-shift-report-row" key={shift.id}><div><b>{shift.cashierName}</b><small>{new Date(shift.startedAt).toLocaleTimeString("fa-IR",{hour:"2-digit",minute:"2-digit"})} تا {shift.endedAt?new Date(shift.endedAt).toLocaleTimeString("fa-IR",{hour:"2-digit",minute:"2-digit"}):"—"} · {number(shift.invoiceCount)} فاکتور</small></div><div className="cw-shift-methods">{methods.map(method=><span key={method.id}>{method.label}: {money(shift.paymentTotals[method.id]||0)}</span>)}</div><strong>{money(shift.total)}</strong></div>):<div className="cw-empty cw-empty-compact">هنوز شیفتی تحویل نشده است.</div>}</div>
 <div className="cw-panel cw-shift-history"><div className="cw-panel-heading"><div><h2>سوابق تمام شیفت‌ها</h2><p>برای مشاهده سوابق روزهای گذشته</p></div></div>{shifts.slice().sort((a,b)=>+new Date(b.startedAt)-+new Date(a.startedAt)).map(shift=><div className="cw-shift-report-row" key={shift.id}><div><b>{shift.finalClose?"جمع نهایی صندوق":shift.cashierName}</b><small>{new Date(shift.startedAt).toLocaleString("fa-IR")} · {shift.status==="open"?"باز":"تحویل‌شده"}</small></div><div className="cw-shift-methods">{methods.map(method=><span key={method.id}>{method.label}: {money(shift.paymentTotals[method.id]||0)}</span>)}</div><strong>{money(shift.total)}</strong></div>)}</div></section>;
}
function PosAddonPicker({itemName,addons,search,setSearch,selected,onToggle,onClose}:{itemName:string;addons:CafeAddon[];search:string;setSearch:(value:string)=>void;selected:{id:string;name:string;price:number;qty:number}[];onToggle:(addon:CafeAddon)=>void;onClose:()=>void}) {
 const visible=addons.filter(addon=>addon.name.toLowerCase().includes(search.trim().toLowerCase()));
 return <div className="cw-modal-backdrop cw-pos-addon-backdrop" onMouseDown={onClose}><div className="cw-modal cw-pos-addon-modal" onMouseDown={event=>event.stopPropagation()}><div className="cw-modal-head"><div><span className="cw-eyebrow">ITEM ADD-ONS</span><h2>افزودنی‌های {itemName}</h2><p>انتخاب‌ها فقط برای همین آیتم در فاکتور اعمال می‌شوند.</p></div><button className="cw-icon-button" onClick={onClose}><X size={19}/></button></div><div className="cw-search cw-pos-addon-search"><Search size={18}/><input autoFocus value={search} onChange={event=>setSearch(event.target.value)} placeholder="جست‌وجوی افزودنی…"/></div><div className="cw-pos-addon-results">{visible.map(addon=>{const active=selected.some(entry=>entry.id===addon.id);return <button type="button" key={addon.id} className={"cw-pos-addon-choice"+(active?" selected":"")} onClick={()=>onToggle(addon)}><span className="cw-pos-addon-check">{active?<Check size={17}/>:<Plus size={17}/>}</span><span><b>{addon.name}</b><small>{addon.ingredients.length?number(addon.ingredients.length)+" ماده در رسپی":"بدون رسپی ثبت‌شده"}</small></span><strong>{money(addon.price)}</strong></button>;})}{!visible.length&&<div className="cw-empty"><Search size={24}/><b>افزودنی‌ای پیدا نشد</b><span>عبارت دیگری جست‌وجو کنید.</span></div>}</div><div className="cw-pos-addon-footer"><span>{number(selected.length)} افزودنی انتخاب شده</span><button className="cw-button cw-button-primary" onClick={onClose}>تأیید افزودنی‌های همین آیتم</button></div></div></div>;
}
function PosPage({syncBackend,onSync,cafeSlug,items,addonCatalog,tables,shifts,staffName,storageKey,transactions,activeInvoice,setActiveInvoice,onCheckout,onNavigate,toast}:{syncBackend:boolean;onSync:()=>Promise<void>;cafeSlug:string;items:CafeMenuItem[];addonCatalog:CafeAddon[];tables:CafeTable[];shifts:CafeShift[];staffName:string;storageKey:string;transactions:CafeSale[];activeInvoice:number;setActiveInvoice:(v:number)=>void;onCheckout:(sale:CafeSale)=>void;onNavigate:(page:Page)=>void;toast:(v:string)=>void}) {
 type Line={id:string;productId?:string;name:string;price:number;qty:number;note?:string;addons:{id:string;name:string;price:number;qty:number;backendId?:number}[]};
 type Draft={number:number;title:string;items:Line[];orderType:string;table:string;customer:string;discount:string;discountType:"amount"|"percent"};
 const [query,setQuery]=useState(""),[category,setCategory]=useState("all"),[editing,setEditing]=useState(false);
 const [draft,setDraft]=useState<Draft|null>(null);
 const [pending,setPending]=useState<CafeSale[]>(()=>{try{return JSON.parse(localStorage.getItem(storageKey)||"[]") as CafeSale[];}catch{return [];}}),[selectedPendingId,setSelectedPendingId]=useState<string|null>(null);
 const [busy,setBusy]=useState(false);
 const [editTarget,setEditTarget]=useState<{invoiceId:number;orderId?:number;id:string;oldItemIds:string[]}|null>(null);
 const useBackend=syncBackend&&Boolean(cafeSlug);
 const syncPending=useCallback(async()=>{
  if(!useBackend)return;
  try{
   const invoices=await fetchCafeInvoices(cafeSlug,"pending_payment");
   setPending(invoices.map(invoice=>mapBackendInvoiceToSale(invoice,staffName)));
  }catch{/* the local copy stays visible until the next successful poll */}
 },[useBackend,cafeSlug,staffName]);
 useEffect(()=>{void syncPending();},[syncPending]);
 const productBackendId=(line:Line)=>items.find(item=>item.id===line.productId)?.backendId??items.find(item=>item.id===line.id)?.backendId;
 const addonBackendIds=(line:Line)=>{
  const product=items.find(item=>item.id===line.productId);
  return line.addons.map(addon=>addon.backendId??addonCatalog.find(entry=>entry.name.trim()===addon.name.trim())?.backendId??product?.addons.find(entry=>entry.name.trim()===addon.name.trim())?.backendId).filter((id):id is number=>typeof id==="number");
 };
 const validateDraftForServer=(current:Draft|null):boolean=>{
  if(!current?.items.length){toast("برای ثبت فاکتور حداقل یک محصول انتخاب کنید.");return false;}
  if(current.orderType==="میز"&&!tables.some(table=>current.table===`میز ${table.number||"—"} · ${table.name}`)){toast("میز انتخاب‌شده معتبر نیست؛ از فهرست میزهای تعریف‌شده انتخاب کنید.");return false;}
  if(current.items.some(line=>productBackendId(line)===undefined)){toast("برخی محصولات این فاکتور در سرور ثبت نشده‌اند؛ ابتدا از بخش منو محصول را همگام کنید.");return false;}
  const missingAddon=current.items.some(line=>line.addons.some(addon=>addonBackendIds({...line,addons:[addon]}).length===0));
  if(missingAddon){toast("برخی افزودنی‌های این فاکتور در سرور ثبت نشده‌اند؛ ابتدا افزودنی‌ها را همگام کنید.");return false;}
  return true;
 };
 /** Creates or replaces the server invoice for the draft (items are always re-sent) and returns its id. */
 const pushInvoiceToBackend=async(current:Draft,existing?:{invoiceId:number;oldItemIds:string[]}):Promise<number>=>{
  const notes=current.title.trim();
  const rawDiscount=Math.max(0,Number(current.discount||0)||0);
  const discountType: "none"|"percent"|"amount"=rawDiscount>0?current.discountType:"none";
  const discountValue=discountType==="none"?0:rawDiscount;
  let invoiceId:number;
  if(existing){
   invoiceId=existing.invoiceId;
   await updateCafeInvoice(cafeSlug,invoiceId,{discount_type:"none",discount_value:0,notes});
   for(const oldId of existing.oldItemIds){if(/^\d+$/.test(oldId))await removeCafeInvoiceItem(cafeSlug,invoiceId,Number(oldId));}
  }else{
   const created=await createCafeInvoice(cafeSlug,{discount_type:"none",discount_value:0,notes});
   invoiceId=created.id;
  }
  for(const line of current.items){
   await addCafeInvoiceItem(cafeSlug,invoiceId,{cafe_product:productBackendId(line) as number,quantity:line.qty,addon_ids:addonBackendIds(line),notes:line.note||""});
  }
  if(discountType!=="none")await updateCafeInvoice(cafeSlug,invoiceId,{discount_type:discountType,discount_value:discountValue,notes});
  return invoiceId;
 };
 const finishDraft=()=>{setDraft(null);setEditing(false);setEditTarget(null);setSplitItems(false);setAddonTargetLine(null);setAddonSearch("");};
  const [addonTargetLine,setAddonTargetLine]=useState<string|null>(null),[addonSearch,setAddonSearch]=useState("");
  const [splitItems,setSplitItems]=useState(false),[customerFocused,setCustomerFocused]=useState(false);
  const currentShift=shifts.find(shift=>shift.status==="open");
 const [onlineOrders,setOnlineOrders]=useState<RemoteCafeOrder[]>([]);
 const [onlineOrdersStatus,setOnlineOrdersStatus]=useState<"connecting"|"connected"|"offline"|"unauthorized">("connecting");
 const [soundEnabled,setSoundEnabled]=useState(false);
 const seenOnlineOrderIds=useRef<Set<number>>(new Set());
 const initialOnlinePoll=useRef(true);
 const playOrderTone=()=>{
   try{
     const AudioContextClass=window.AudioContext;
     const context=new AudioContextClass();
     [0,0.22,0.44].forEach((delay,index)=>{
       const oscillator=context.createOscillator(),gain=context.createGain();
       oscillator.type="sine";oscillator.frequency.value=index===1?1040:880;
       gain.gain.setValueAtTime(0.0001,context.currentTime+delay);
       gain.gain.exponentialRampToValueAtTime(0.16,context.currentTime+delay+0.025);
       gain.gain.exponentialRampToValueAtTime(0.0001,context.currentTime+delay+0.16);
       oscillator.connect(gain);gain.connect(context.destination);
       oscillator.start(context.currentTime+delay);oscillator.stop(context.currentTime+delay+0.18);
     });
     window.setTimeout(()=>void context.close(),900);
   }catch{/* Audio is optional; the visual queue remains available. */}
 };
 useEffect(()=>{
   let active=true;
   const poll=async()=>{
     try{
       const [response,invoicesResponse]=await Promise.all([
         cafeApiFetch(`/cafe/${encodeURIComponent(cafeSlug)}/orders/?status=pending_approval`,{credentials:"include",headers:{Accept:"application/json"}}),
         cafeApiFetch(`/cafe/${encodeURIComponent(cafeSlug)}/invoices/?status=pending_payment`,{credentials:"include",headers:{Accept:"application/json"}})
       ]);
       if(!response.ok){if(active)setOnlineOrdersStatus(response.status===401||response.status===403?"unauthorized":"offline");return;}
       const data=await response.json();
       const orders=(Array.isArray(data)?data:(data.results||[])) as RemoteCafeOrder[];
       const fresh=orders.filter(order=>!seenOnlineOrderIds.current.has(order.id));
       orders.forEach(order=>seenOnlineOrderIds.current.add(order.id));
       if(!initialOnlinePoll.current&&fresh.length){
         if(soundEnabled)playOrderTone();
         if(soundEnabled&&"Notification" in window&&Notification.permission==="granted"){
           new Notification("سفارش آنلاین جدید",{body:`${fresh.length} سفارش منتظر تأیید صندوق است.`});
         }
       }
       if(invoicesResponse.ok){
         const invoiceData=await invoicesResponse.json();
         const invoices=(Array.isArray(invoiceData)?invoiceData:(invoiceData.results||[])) as RemoteCafeInvoice[];
         const recovered=invoices.filter(invoice=>Boolean(invoice.order)).map(invoice=>saleFromOnlineOrder(invoice.order,invoice));
         if(active)setPending(current=>{
           const existingOrders=new Set(current.map(sale=>sale.sourceOrderId).filter((id):id is number=>typeof id==="number"));
           const missing=recovered.filter(sale=>typeof sale.sourceOrderId==="number"&&!existingOrders.has(sale.sourceOrderId));
           return missing.length?[...missing,...current]:current;
         });
       }
       initialOnlinePoll.current=false;
       if(active){setOnlineOrders(orders);setOnlineOrdersStatus("connected");}
     }catch{if(active)setOnlineOrdersStatus("offline");}
   };
   void poll();
   const interval=window.setInterval(()=>void poll(),8000);
   return()=>{active=false;window.clearInterval(interval);};
 },[cafeSlug,soundEnabled]);
 const saleFromOnlineOrder=(order:RemoteCafeOrder,invoice?:RemoteCafeInvoice):CafeSale=>{
   const lines=order.items.map(item=>{
     const addons=(item.addons||[]).map(addon=>({id:String(addon.addon),name:addon.addon_title,price:Number(addon.price),qty:item.quantity}));
     const addonUnitTotal=addons.reduce((sum,addon)=>sum+addon.price,0);
     return {id:String(item.id),productId:String(item.cafe_product),name:item.product_title,price:Math.max(0,Number(item.unit_price)-addonUnitTotal),qty:item.quantity,note:item.notes||"",addons};
   });
   const invoiceNumber=invoice?.invoice_number||order.order_number;
   return {id:invoiceNumber,title:`فاکتور ${invoiceNumber}`,sourceOrderId:order.id,sourceInvoiceId:invoice?.id,createdAt:order.created_at,items:lines,subtotal:Number(order.subtotal),discount:0,total:Number(order.total_price),payment:"pending",orderType:order.table?"میز":"سفارش آنلاین",table:order.table?`میز ${order.table.table_number}${order.table.name?" · "+order.table.name:""}`:"",customer:"مهمان",cashierName:staffName};
 };
 const acceptOnlineOrder=async(order:RemoteCafeOrder)=>{
   try{
     const response=await cafeApiFetch(`/cafe/${encodeURIComponent(cafeSlug)}/orders/${order.id}/accept/`,{method:"POST",credentials:"include",headers:{Accept:"application/json"}});
     if(!response.ok)throw new Error("تأیید سفارش در سرور انجام نشد.");
     const invoice=await response.json() as RemoteCafeInvoice;
     const sale=saleFromOnlineOrder(order,invoice);
     setPending(current=>current.some(item=>item.sourceOrderId===order.id)?current:[sale,...current]);
     setSelectedPendingId(sale.id);
     setOnlineOrders(current=>current.filter(item=>item.id!==order.id));
     toast(`سفارش ${order.order_number} تأیید و به فاکتور در انتظار پرداخت منتقل شد.`);
   }catch(error){toast(error instanceof Error?error.message:"ارتباط با سرور برقرار نشد.");}
 };
 const rejectOnlineOrder=async(order:RemoteCafeOrder)=>{
   try{
     const response=await cafeApiFetch(`/cafe/${encodeURIComponent(cafeSlug)}/orders/${order.id}/reject/`,{method:"POST",credentials:"include",headers:{Accept:"application/json"}});
     if(!response.ok)throw new Error("رد سفارش در سرور انجام نشد.");
     setOnlineOrders(current=>current.filter(item=>item.id!==order.id));
     toast(`سفارش ${order.order_number} رد شد.`);
   }catch(error){toast(error instanceof Error?error.message:"ارتباط با سرور برقرار نشد.");}
 };
 const enableOrderSound=()=>{
   setSoundEnabled(true);
   if("Notification" in window&&Notification.permission==="default")void Notification.requestPermission();
   playOrderTone();
 };
 
 useEffect(()=>{localStorage.setItem(storageKey,JSON.stringify(pending));window.dispatchEvent(new CustomEvent("rinna-pending-invoices-updated",{detail:{key:storageKey,invoices:pending}}));},[pending,storageKey]);
 const subtotal=draft?.items.reduce((sum,item)=>sum+item.price*item.qty+item.addons.reduce((n,addon)=>n+addon.price*addon.qty,0),0)??0;
 const discountInput=Math.max(0,Number(draft?.discount||0)||0);
 const discountValue=Math.min(subtotal,draft?.discountType==="percent"?subtotal*Math.min(100,discountInput)/100:discountInput);
 const total=Math.max(0,subtotal-discountValue);
 const visible=items.filter(item=>(category==="all"||item.category===category)&&item.name.toLowerCase().includes(query.trim().toLowerCase()));
 const paymentOptions=[{label:"کارت‌خوان",value:"pos"},{label:"کارت‌به‌کارت",value:"transfer"},{label:"نقدی",value:"cash"},{label:"اسنپ‌فود",value:"snapp"}];
 const paymentLabel=(value:string)=>paymentOptions.find(option=>option.value===value)?.label||value;
 const customerNames=[...new Set(transactions.map(s=>s.customer.trim()).filter(Boolean))].filter(name=>name.toLowerCase().includes((draft?.customer||"").trim().toLowerCase())).slice(0,5);
 const startInvoice=()=>{if(!currentShift){toast("ابتدا از بخش مدیریت شیفت، شیفت جدید را شروع کنید.");return;}if(editing&&draft?.items.length){toast("ابتدا فاکتور در حال تکمیل را ایجاد کنید.");return;}setEditTarget(null);setDraft({number:activeInvoice,title:"",items:[],orderType:"میز",table:tables[0]?`میز ${tables[0].number||""} · ${tables[0].name}`:"",customer:"",discount:"0",discountType:"amount"});setActiveInvoice(activeInvoice+1);setCategory("all");setQuery("");setEditing(true);setAddonTargetLine(null);setAddonSearch("");};
  const attachedAddonLines=(item:CafeMenuItem,qty:number)=>item.addons.map(addon=>({id:addon.id,name:addon.name,price:addon.price,qty,backendId:addon.backendId}));
  const add=(item:CafeMenuItem,qty=1)=>setDraft(current=>{if(!current)return current;const required=attachedAddonLines(item,1);if(splitItems){const rows=Array.from({length:qty},(_,index)=>({id:item.id+"-"+Date.now()+"-"+index+"-"+Math.random().toString(36).slice(2,5),productId:item.id,name:item.name,price:item.price,qty:1,note:"",addons:attachedAddonLines(item,1)}));return {...current,items:[...current.items,...rows]};}const requiredIds=required.map(addon=>addon.id);const found=current.items.find(entry=>entry.productId===item.id&&!entry.note&&JSON.stringify(entry.addons.map(addon=>addon.id))===JSON.stringify(requiredIds));return {...current,items:found?current.items.map(entry=>entry.id===found.id?{...entry,qty:entry.qty+qty,addons:entry.addons.map(addon=>({...addon,qty:addon.qty+qty}))}:entry):[...current.items,{id:item.id,productId:item.id,name:item.name,price:item.price,qty,note:"",addons:attachedAddonLines(item,qty)}]};});
  const addWithAddon=(item:CafeMenuItem)=>{if(!draft)return;const id=item.id+"-"+Date.now()+"-"+Math.random().toString(36).slice(2,7);setDraft(current=>current?{...current,items:[...current.items,{id,productId:item.id,name:item.name,price:item.price,qty:1,note:"",addons:attachedAddonLines(item,1)}]}:current);setAddonTargetLine(id);setAddonSearch("");};
  const toggleAddonForLine=(lineId:string,addon:CafeAddon)=>setDraft(current=>current?{...current,items:current.items.map(line=>{if(line.id!==lineId)return line;const requiredIds=items.find(product=>product.id===line.productId)?.addons.map(entry=>entry.id)||[];if(requiredIds.includes(addon.id))return line;return {...line,addons:line.addons.some(entry=>entry.id===addon.id)?line.addons.filter(entry=>entry.id!==addon.id):[...line.addons,{id:addon.id,name:addon.name,price:addon.price,qty:line.qty,backendId:addon.backendId}]};})}:current);
 const toggleSplit=(checked:boolean)=>{setSplitItems(checked);setDraft(current=>{if(!current)return current;if(checked)return {...current,items:current.items.flatMap(line=>Array.from({length:line.qty},(_,index)=>({...line,id:line.id+"-split-"+index,qty:1,addons:line.addons.filter(addon=>addon.qty>index).map(addon=>({...addon,qty:1}))})))};const merged:Line[]=[];current.items.forEach(line=>{const key=JSON.stringify([line.productId,line.name,line.price,line.note,line.addons.map(addon=>addon.id)]);const found=merged.find(entry=>JSON.stringify([entry.productId,entry.name,entry.price,entry.note,entry.addons.map(addon=>addon.id)])===key);if(found){found.qty+=line.qty;line.addons.forEach(addon=>{const existing=found.addons.find(value=>value.id===addon.id);if(existing)existing.qty+=addon.qty;else found.addons.push({...addon});});}else merged.push({...line,addons:line.addons.map(addon=>({...addon}))});});return {...current,items:merged};});};
 const changeQty=(id:string,delta:number)=>setDraft(current=>current?{...current,items:current.items.map(item=>item.id===id?{...item,qty:item.qty+delta,addons:item.addons.map(addon=>({...addon,qty:Math.max(0,addon.qty+delta)})).filter(addon=>addon.qty>0)}:item).filter(item=>item.qty>0)}:current);
 const changeAddonQty=(lineId:string,addonId:string,delta:number)=>setDraft(current=>current?{...current,items:current.items.map(line=>{if(line.id!==lineId)return line;const requiredIds=items.find(product=>product.id===line.productId)?.addons.map(addon=>addon.id)||[];if(requiredIds.includes(addonId))return line;return {...line,addons:line.addons.map(addon=>addon.id===addonId?{...addon,qty:addon.qty+delta}:addon).filter(addon=>addon.qty>0)};})}:current);
 const buildSale=(payment:string):CafeSale|null=>{if(!draft?.items.length){toast("برای ثبت فاکتور حداقل یک محصول انتخاب کنید.");return null;}if(draft.orderType==="میز"&&!tables.some(table=>draft.table===`میز ${table.number||"—"} · ${table.name}`)){toast("میز انتخاب‌شده معتبر نیست؛ از فهرست میزهای تعریف‌شده انتخاب کنید.");return null;}if(!currentShift){toast("ابتدا یک شیفت جدید شروع کنید.");return null;}return {id:"RN-"+String(draft.number).padStart(4,"0"),title:draft.title.trim(),createdAt:new Date().toISOString(),items:draft.items.map(item=>({...item,addons:item.addons.map(addon=>({...addon}))})),subtotal,discount:discountValue,discountType:draft.discountType,total,payment,orderType:draft.orderType,table:draft.orderType==="میز"?draft.table:"",customer:draft.customer.trim(),shiftId:currentShift.id,cashierName:staffName};};
 const createPending=async()=>{
  if(useBackend){
   if(busy)return;
   if(!currentShift){toast("ابتدا از بخش مدیریت شیفت، شیفت جدید را شروع کنید.");return;}
   if(!draft||!validateDraftForServer(draft))return;
   setBusy(true);
   try{
    if(editTarget){await pushInvoiceToBackend(draft,{invoiceId:editTarget.invoiceId,oldItemIds:editTarget.oldItemIds});toast("فاکتور ویرایش شد.");}
    else{await pushInvoiceToBackend(draft);toast("فاکتور در انتظار پرداخت ایجاد شد.");}
    finishDraft();
    await Promise.all([onSync(),syncPending()]);
   }catch(error){toast(errorText(error,"ثبت فاکتور در سرور ناموفق بود."));}
   finally{setBusy(false);}
   return;
  }
  const sale=buildSale("pending");if(!sale)return;setPending(current=>[sale,...current]);setSelectedPendingId(sale.id);finishDraft();toast("فاکتور در انتظار پرداخت ایجاد شد.");
 };
 const payDirect=async(method:string)=>{
  if(useBackend){
   if(busy)return;
   if(!currentShift){toast("ابتدا از بخش مدیریت شیفت، شیفت جدید را شروع کنید.");return;}
   if(!draft||!validateDraftForServer(draft))return;
   setBusy(true);
   try{
    let invoiceId:number;
    if(editTarget)invoiceId=await pushInvoiceToBackend(draft,{invoiceId:editTarget.invoiceId,oldItemIds:editTarget.oldItemIds});
    else invoiceId=await pushInvoiceToBackend(draft);
    const paid=await checkoutCafeInvoice(cafeSlug,invoiceId,method);
    toast("فاکتور "+paid.invoice_number+" با روش "+paymentLabel(method)+" ثبت شد.");
    finishDraft();
    await Promise.all([onSync(),syncPending()]);
   }catch(error){toast(errorText(error,"ثبت پرداخت در سرور ناموفق بود."));}
   finally{setBusy(false);}
   return;
  }
  const sale=buildSale(method);if(!sale)return;onCheckout(sale);finishDraft();toast("فاکتور "+sale.id+" با روش "+paymentLabel(method)+" ثبت شد.");
 };
 const confirmPayment=async(sale:CafeSale,method:string)=>{
  if(!currentShift){toast("ابتدا از بخش مدیریت شیفت، یک شیفت را شروع کنید.");return;}
  if(useBackend){
   if(busy)return;
   setBusy(true);
   try{
    if(sale.sourceInvoiceId){const paid=await checkoutCafeInvoice(cafeSlug,sale.sourceInvoiceId,method);toast("فاکتور "+paid.invoice_number+" با روش "+paymentLabel(method)+" ثبت شد.");}
    else if(sale.sourceOrderId){const order=await payCafeOrder(cafeSlug,sale.sourceOrderId,method);toast("پرداخت سفارش "+order.order_number+" با روش "+paymentLabel(method)+" ثبت شد.");}
    else{toast("این فاکتور روی سرور پیدا نشد.");return;}
    setPending(current=>current.filter(item=>item.id!==sale.id));
    await Promise.all([onSync(),syncPending()]);
   }catch(error){toast(errorText(error,"ثبت پرداخت در سرور ناموفق بود."));}
   finally{setBusy(false);}
   return;
  }
  if(sale.sourceOrderId){
   try{await payCafeOrder(cafeSlug,sale.sourceOrderId,method);}
   catch(error){toast(errorText(error,"ثبت پرداخت سفارش آنلاین در سرور ناموفق بود."));return;}
  }
  onCheckout({...sale,payment:method,createdAt:new Date().toISOString(),shiftId:currentShift.id,cashierName:staffName});
  setPending(current=>current.filter(item=>item.id!==sale.id));
  toast("فاکتور "+sale.id+" با روش "+paymentLabel(method)+" ثبت شد.");
 };
 const openInvoice=(sale:CafeSale)=>{
  if(useBackend){
   if(sale.sourceOrderId){toast("فاکتور سفارش آنلاین از خود سفارش ساخته می‌شود و قابل ویرایش نیست.");return;}
   if(!sale.sourceInvoiceId){toast("این فاکتور روی سرور پیدا نشد.");return;}
   setEditTarget({invoiceId:sale.sourceInvoiceId,id:sale.id,oldItemIds:sale.items.map(item=>item.id)});
   setSelectedPendingId(sale.id);
  }else{
   setEditTarget(null);
   setPending(current=>current.filter(item=>item.id!==sale.id));
  }
  setDraft({number:Number(sale.id.replace(/\D/g,""))||activeInvoice,title:sale.title||"",items:sale.items.map(item=>({...item,productId:item.productId||item.id,note:item.note||"",addons:(item.addons||[]).map(addon=>({...addon}))})),orderType:sale.orderType,table:sale.table||(tables[0]?`میز ${tables[0].number||""} · ${tables[0].name}`:""),customer:sale.customer,discount:String(sale.discountType==="percent"&&sale.subtotal?sale.discount/sale.subtotal*100:sale.discount),discountType:sale.discountType||"amount"});
  setEditing(true);setCategory("all");
 };
 const invoiceCard=(sale:CafeSale,paid:boolean)=><article className="cw-pos-invoice-card" key={sale.id} id={"cw-"+sale.id}>
  <div className="cw-pos-invoice-head"><div><span>{sale.title||(sale.orderType==="میز"?sale.table:sale.orderType)||"فاکتور"}</span><b>{sale.id}</b></div><span className={paid?"cw-pos-paid":"cw-pos-waiting"}>{paid?paymentLabel(sale.payment):"در انتظار پرداخت"}</span></div>
  <div className="cw-pos-invoice-items">{sale.items.map(item=><div key={item.id}><span>{item.name}{item.addons?.length? " + "+item.addons.map(addon=>addon.name+(addon.qty>1?" ×"+number(addon.qty):"")).join("، "):""}</span><b>× {number(item.qty)}</b></div>)}</div>
  <div className="cw-pos-invoice-footer"><div><small>{paid?"مبلغ ثبت‌شده":"مبلغ قابل پرداخت"}</small><strong>{money(sale.total)}</strong></div>{!paid&&<><div className="cw-payment-hover"><button type="button" className="cw-payment-trigger">نوع پرداخت <ChevronDown size={15}/></button><div className="cw-payment-menu">{paymentOptions.map(option=><button key={option.value} disabled={busy} onClick={()=>void confirmPayment(sale,option.value)}>{option.label}<Check size={14}/></button>)}</div></div><button className="cw-pos-edit-invoice" onClick={()=>openInvoice(sale)} title="ویرایش فاکتور"><Pencil size={16}/></button></>}</div>
 </article>;
 const recent=[...transactions].sort((a,b)=>+new Date(b.createdAt)-+new Date(a.createdAt)).slice(0,10);
 return <section className="cw-page cw-pos-page">
  <div className="cw-page-heading"><div><span className="cw-eyebrow">POINT OF SALE</span><h1>صندوق فروش</h1><p>ثبت سفارش، پیگیری فاکتورهای باز و مشاهده سوابق پرداخت.</p></div><div className="cw-heading-actions"><span className={"cw-status "+(currentShift?"active":"inactive")}>{currentShift?"شیفت فعال · "+currentShift.cashierName:"بدون شیفت فعال"}</span><button className="cw-button cw-button-soft" onClick={()=>onNavigate("shifts")}><Clock3 size={15}/> مدیریت شیفت</button></div></div>
  <div className="cw-demo-banner"><Wallet size={16}/> {currentShift?"پرداخت‌ها در شیفت فعال ثبت می‌شوند؛ گزارش هر روش پرداخت در بخش مدیریت شیفت قابل مشاهده است.":"برای ثبت فاکتور جدید ابتدا به بخش مدیریت شیفت بروید و شیفت را شروع کنید."} {useBackend?"فاکتورها و پرداخت‌ها روی سرور RINNA ثبت می‌شوند.":"پرداخت‌ها در این نسخه به‌صورت محلی ذخیره می‌شوند."}</div>


  {editing&&draft&&<>
   <div className="cw-pos-edit-heading"><div><b>ثبت فاکتور {String(draft.number).padStart(4,"0")}</b><small>{number(draft.items.reduce((sum,item)=>sum+item.qty,0))} عدد محصول انتخاب شده</small></div><button className="cw-button cw-button-ghost" disabled={busy} onClick={()=>{finishDraft();void syncPending();}}>لغو فاکتور</button></div>
   <div className="cw-pos-category-tabs"><button className={category==="all"?"active":""} onClick={()=>setCategory("all")}>همه</button>{cafeCategories.map(cat=><button key={cat.id} className={category===cat.name?"active":""} onClick={()=>setCategory(cat.name)}>{cat.name}</button>)}</div>
    <div className="cw-pos-workspace">
     <div className="cw-panel cw-pos-products">
      <div className="cw-menu-toolbar"><div className="cw-search"><Search size={16}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder="جست‌وجوی محصول…"/></div></div>
      <div className="cw-pos-grid cw-pos-fast-grid">{visible.map(item=><article className="cw-pos-product-card" key={item.id}>
       <button type="button" className="cw-pos-product-main" onClick={()=>add(item)}><i><Coffee size={17}/></i><b>{item.name}</b><small>{money(item.price+item.addons.reduce((sum,addon)=>sum+addon.price,0))}</small></button>
       <button type="button" className="cw-pos-addon-trigger" aria-label={"افزودنی اختصاصی "+item.name} onClick={()=>addWithAddon(item)}><Plus size={16}/></button>
       <div className="cw-pos-qty-shortcuts">{[2,3,4,5].map(qty=><button key={qty} type="button" onClick={()=>add(item,qty)}>{number(qty)}</button>)}</div>
      </article>)}{!visible.length&&<div className="cw-empty"><Search size={22}/><b>محصول فعالی پیدا نشد</b><span>دسته‌بندی یا عبارت جست‌وجو را تغییر دهید.</span></div>}</div>
     </div>
   <div className="cw-panel cw-pos-cart"><div className="cw-panel-heading"><div><h2>سبد فاکتور</h2><p>{number(draft.items.reduce((sum,item)=>sum+item.qty,0))} عدد محصول</p></div><button className="cw-icon-button" onClick={()=>setDraft(current=>current?{...current,items:[]}:current)} aria-label="خالی کردن فاکتور"><Trash2 size={17}/></button></div>
    <label className="cw-pos-split-toggle"><input type="checkbox" checked={splitItems} onChange={e=>toggleSplit(e.target.checked)}/><span>تفکیک تمام اقلام فاکتور (هر عدد در یک ردیف)</span></label>
    {!draft.items.length?<div className="cw-empty cw-empty-compact"><Receipt size={22}/><b>هنوز محصولی انتخاب نشده</b><span>روی کارت محصول یا عدد تعداد بزنید.</span></div>:draft.items.map(item=><div className="cw-cart-row cw-cart-row-grouped" key={item.id}><div><b>{item.name}</b><small>{money(item.price)} · {money(item.price*item.qty+item.addons.reduce((n,x)=>n+x.price*x.qty,0))}</small><input className="cw-input cw-line-note" value={item.note||""} onChange={e=>setDraft(current=>current?{...current,items:current.items.map(line=>line.id===item.id?{...line,note:e.target.value}:line)}:current)} placeholder="توضیحات این آیتم (اختیاری)"/><div className="cw-line-addon-actions"><button type="button" className="cw-button cw-button-soft" onClick={()=>{setAddonTargetLine(item.id);setAddonSearch("");}}><Plus size={13}/> افزودنی این آیتم</button></div>{item.addons.map(addon=><div className="cw-cart-addon-row" key={addon.id}><span>+ {addon.name}{items.find(product=>product.id===item.productId)?.addons.some(required=>required.id===addon.id)?" · همراه اجباری":""}</span><div>{items.find(product=>product.id===item.productId)?.addons.some(required=>required.id===addon.id)?<b>{number(addon.qty)}</b>:<><button onClick={()=>changeAddonQty(item.id,addon.id,-1)} aria-label="حذف افزودنی"><Minus size={11}/></button><b>{number(addon.qty)}</b><button onClick={()=>changeAddonQty(item.id,addon.id,1)} aria-label="افزایش افزودنی"><Plus size={11}/></button></>}</div></div>)}</div><div><button onClick={()=>changeQty(item.id,-1)} aria-label="کم کردن تعداد"><Minus size={13}/></button><b>{number(item.qty)}</b><button onClick={()=>changeQty(item.id,1)} aria-label="زیاد کردن تعداد"><Plus size={13}/></button></div></div>)}
    <div className="cw-pos-extra"><label className="cw-field-label">عنوان فاکتور</label><input className="cw-input" value={draft.title} onChange={e=>setDraft(v=>v?{...v,title:e.target.value}:v)} placeholder="مثلاً سفارش میز ۳ یا نام مشتری"/><label className="cw-field-label">نوع سفارش</label><CustomSelect className="cw-pos-order-select" value={draft.orderType} onChange={value=>setDraft(current=>current?{...current,orderType:value}:current)} options={[{label:"صرف در کافه · میز",value:"میز"},{label:"بیرون‌بر",value:"بیرون‌بر"},{label:"ارسال",value:"ارسال"}]}/>{draft.orderType==="میز"&&<><label className="cw-field-label">شماره میز</label><CustomSelect className="cw-pos-order-select" value={draft.table} onChange={value=>setDraft(current=>current?{...current,table:value}:current)} options={tables.map(table=>({label:`میز ${table.number||"—"} · ${table.name}`,value:`میز ${table.number||"—"} · ${table.name}`}))} placeholder={tables.length?"انتخاب میز":"ابتدا میز تعریف کنید"}/>{!tables.length&&<small className="cw-muted">صاحب کافه باید از تنظیمات، میزهای کافه را تعریف کند.</small>}</>}
     <label className="cw-field-label">نام مشتری (اختیاری)</label><div className="cw-pos-customer-field"><input className="cw-input" value={draft.customer} onFocus={()=>setCustomerFocused(true)} onBlur={()=>window.setTimeout(()=>setCustomerFocused(false),150)} onChange={e=>setDraft(current=>current?{...current,customer:e.target.value}:current)} placeholder="جست‌وجوی نام مشتری"/>{customerFocused&&customerNames.length>0&&<div className="cw-pos-customer-suggestions">{customerNames.map(name=><button key={name} onMouseDown={e=>e.preventDefault()} onClick={()=>{setDraft(current=>current?{...current,customer:name}:current);setCustomerFocused(false);}}><Users size={13}/>{name}</button>)}</div>}</div>
     <label className="cw-field-label">نوع تخفیف</label><div className="cw-pos-discount-row"><CustomSelect value={draft.discountType} onChange={value=>setDraft(v=>v?{...v,discountType:value as "amount"|"percent"}:v)} options={[{label:"مبلغ ثابت · تومان",value:"amount"},{label:"درصدی · ٪",value:"percent"}]}/><input className="cw-input" type="number" min="0" max={draft.discountType==="percent"?100:subtotal} value={draft.discount} onChange={e=>setDraft(v=>v?{...v,discount:e.target.value}:v)} placeholder={draft.discountType==="percent"?"درصد تخفیف":"مبلغ تخفیف"}/></div>
    </div>
    <div className="cw-cart-total"><span>جمع جزء</span><b>{money(subtotal)}</b></div><div className="cw-cart-total"><span>تخفیف {draft.discountType==="percent"?"("+number(Math.min(100,discountInput))+"٪)":""}</span><b>{money(discountValue)}</b></div><div className="cw-cart-total"><span>مبلغ نهایی</span><b>{money(total)}</b></div>
    <button className="cw-button cw-button-primary cw-checkout" disabled={!draft.items.length||busy} onClick={()=>void createPending()}>{busy?"در حال ثبت…":"ایجاد فاکتور در انتظار پرداخت"}</button>
    <div className="cw-payment-hover cw-pos-direct-pay"><button type="button" className="cw-button cw-button-soft cw-payment-trigger" disabled={busy}>ثبت و پرداخت مستقیم · کارت‌خوان <ChevronDown size={15}/></button><div className="cw-payment-menu">{paymentOptions.map(option=><button key={option.value} disabled={busy} onClick={()=>void payDirect(option.value)}>{option.label}<Check size={14}/></button>)}</div></div>
   </div></div>
  </>}
  {!editing&&<><section className={`cw-pos-online-orders ${onlineOrders.length?"has-new":""}`}><div className="cw-pos-online-orders-head"><div><h2>سفارش‌های آنلاین جدید</h2><p>سفارش‌ها ابتدا نیاز به تأیید صندوق‌دار دارند؛ پس از تأیید وارد فاکتورهای پرداخت‌نشده می‌شوند.</p></div><div><span className="cw-panel-tag">{number(onlineOrders.length)} در انتظار تأیید</span> <span className={"cw-pos-online-connection "+onlineOrdersStatus}>{onlineOrdersStatus==="connected"?"اتصال سرور برقرار":onlineOrdersStatus==="unauthorized"?"اتصال حساب بک‌اند لازم است":onlineOrdersStatus==="offline"?"سرور در دسترس نیست":"در حال اتصال…"}</span> <button type="button" className={"cw-pos-online-sound "+(soundEnabled?"enabled":"")} onClick={enableOrderSound}>{soundEnabled?"صدای اعلان فعال است":"فعال‌سازی صدای اعلان"}</button></div></div>{onlineOrders.length?<div className="cw-pos-online-orders-list">{onlineOrders.map(order=><article className="cw-pos-online-order-card" key={order.id}><header><b>{order.order_number}</b><span>نیازمند تأیید</span></header><div className="cw-pos-online-order-meta"><span>{order.table?`میز ${order.table.table_number}${order.table.name?" · "+order.table.name:""}`:"بدون میز"}</span><span>{new Date(order.created_at).toLocaleTimeString("fa-IR",{hour:"2-digit",minute:"2-digit"})}</span></div><div className="cw-pos-online-order-lines">{order.items.map(item=><span key={item.id}><span>{item.product_title} × {number(item.quantity)}</span><b>{money(Number(item.total_price))}</b></span>)}</div>{order.notes&&<small>{order.notes}</small>}<div className="cw-pos-online-order-footer"><strong>{money(Number(order.total_price))}</strong><div className="cw-pos-online-order-actions"><button className="reject" onClick={()=>void rejectOnlineOrder(order)}>رد سفارش</button><button className="accept" onClick={()=>void acceptOnlineOrder(order)}>تأیید و ساخت فاکتور</button></div></div></article>)}</div>:<div className="cw-empty cw-empty-compact"><Bell size={20}/><b>{onlineOrdersStatus==="unauthorized"?"اتصال حساب بک‌اند برقرار نیست":onlineOrdersStatus==="offline"?"سرویس سفارش‌گیری در دسترس نیست":"سفارش تأییدنشده‌ای وجود ندارد"}</b><span>{onlineOrdersStatus==="unauthorized"?"ورود فعلی پنل کافه محلی است؛ برای دریافت سفارش‌های بین‌دستگاهی باید نشست احراز هویت بک‌اند فعال باشد.":onlineOrdersStatus==="offline"?"پس از در دسترس قرار گرفتن API، صف سفارش‌ها دوباره بررسی می‌شود.":"هنگام ثبت سفارش مهمان، اینجا نمایش داده می‌شود."}</span></div>}</section><section className="cw-pos-pending-section"><div className="cw-panel-heading"><div><h2>فاکتورهای در انتظار پرداخت</h2><p>اولویت اول صندوق · برای پرداخت روش پرداخت را انتخاب کنید.</p></div><span className="cw-panel-tag">{number(pending.length)} فاکتور</span></div><div className="cw-pos-pending-list">{pending.length?pending.map(sale=>invoiceCard(sale,false)):<div className="cw-empty cw-empty-compact"><Receipt size={22}/><b>فاکتور در انتظار پرداختی وجود ندارد</b><span>برای شروع، روی «فاکتور جدید» بزنید.</span></div>}</div></section>
    
    {!editing&&<div className="cw-pos-tabs"><div className="cw-pos-tab-caption">فاکتورهای در انتظار پرداخت</div><div className="cw-pos-open-tabs">{pending.map(sale=><button key={sale.id} className={selectedPendingId===sale.id?"active":""} onClick={()=>{setSelectedPendingId(sale.id);document.getElementById("cw-"+sale.id)?.scrollIntoView({behavior:"smooth",block:"nearest"});}}>{sale.title||sale.id}</button>)}</div><span className="cw-pos-pending-count">{number(pending.length)}</span><button className="cw-pos-new-tab" onClick={startInvoice}><Plus size={17}/> فاکتور جدید</button></div>}
  <section className="cw-pos-recent-section"><div className="cw-panel-heading"><div><h2>۱۰ فاکتور اخیر</h2><p>آخرین فاکتورهای پرداخت‌شده</p></div><span className="cw-panel-tag">{number(recent.length)} فاکتور</span></div><div className="cw-pos-pending-list">{recent.length?recent.map(sale=>invoiceCard(sale,true)):<div className="cw-empty cw-empty-compact"><Receipt size={22}/><b>هنوز فاکتور ثبت‌شده‌ای وجود ندارد</b></div>}</div></section>
   <section className="cw-pos-completed-section"><div className="cw-panel-heading"><div><h2>فاکتورهای ثبت‌شده</h2><p>فاکتورهای پرداخت‌شده با جزئیات اقلام و مبلغ</p></div></div><div className="cw-pos-pending-list">{transactions.length?transactions.map(sale=>invoiceCard(sale,true)):<div className="cw-empty cw-empty-compact">فاکتور پرداخت‌شده‌ای وجود ندارد.</div>}</div></section>
  </>}
   {addonTargetLine&&draft&&<PosAddonPicker itemName={draft.items.find(line=>line.id===addonTargetLine)?.name||"آیتم"} addons={addonCatalog.filter(addon=>addon.active!==false&&!((items.find(product=>product.id===draft.items.find(line=>line.id===addonTargetLine)?.productId)?.addons||[]).some(required=>required.id===addon.id)))} search={addonSearch} setSearch={setAddonSearch} selected={draft.items.find(line=>line.id===addonTargetLine)?.addons||[]} onToggle={addon=>toggleAddonForLine(addonTargetLine,addon)} onClose={()=>setAddonTargetLine(null)} />}
 </section>;
}

function ItemEditor({item,onChange,onClose,onSave,inventoryItems}:{item:CafeMenuItem;onChange:(v:CafeMenuItem)=>void;onClose:()=>void;onSave:()=>void;inventoryItems:{name:string;unit:string;qty:number;min:number}[]}) {
  const update=(patch:Partial<CafeMenuItem>)=>onChange({...item,...patch});
  const cost=item.ingredients.reduce((sum,ingredient)=>sum+ingredient.amount*ingredient.unitCost,0);
  const addIngredient=()=>update({ingredients:[...item.ingredients,{name:"",amount:1,unit:"g",unitCost:0}]});
  const patchIngredient=(index:number,patch:Partial<CafeIngredient>)=>update({ingredients:item.ingredients.map((entry,i)=>i===index?{...entry,...patch}:entry)});
  return <div className="cw-modal-backdrop" onMouseDown={onClose}><div className="cw-modal" onMouseDown={event=>event.stopPropagation()}><div className="cw-modal-head"><div><span className="cw-eyebrow">MENU ITEM</span><h2>مشخصات محصول و رسپی</h2><p>اطلاعات محصول و مواد اولیه را در همین پنجره مدیریت کنید.</p></div><button className="cw-icon-button" onClick={onClose}><X size={18}/></button></div>
    <div className="cw-editor-grid"><div><label className="cw-field-label">نام محصول</label><input className="cw-input" value={item.name} onChange={event=>update({name:event.target.value})} placeholder="مثلاً لاته"/><label className="cw-field-label">دسته‌بندی</label><CustomSelect value={item.category} onChange={value=>update({category:value})} options={[...cafeCategories.map(cat=>({label:cat.name,value:cat.name})),{label:"بدون دسته‌بندی",value:"بدون دسته‌بندی"}]}/><label className="cw-field-label">قیمت فروش (تومان)</label><input className="cw-input" type="number" min="0" value={item.price} onChange={event=>update({price:Math.max(0,Number(event.target.value))})}/><label className="cw-field-label">توضیحات</label><textarea className="cw-textarea" value={item.description} onChange={event=>update({description:event.target.value})}/><label className="cw-toggle-row"><span>نمایش و فروش محصول</span><input type="checkbox" checked={item.active} onChange={event=>update({active:event.target.checked})}/></label></div>
      <div><datalist id="cw-inventory-material-options">{inventoryItems.map(entry=><option key={entry.name} value={entry.name}>{entry.qty} {entry.unit} موجود</option>)}</datalist><div className="cw-recipe-heading"><div><h3>رسپی و مواد اولیه</h3><p>مقدار مصرف و هزینه هر واحد را وارد کنید.</p></div><button className="cw-button cw-button-soft" onClick={addIngredient}><Plus size={15}/> ماده جدید</button></div>{item.ingredients.map((ingredient,index)=><div className="cw-ingredient-editor" key={index}><input className="cw-input" list="cw-inventory-material-options" value={ingredient.name} placeholder="انتخاب یا نام ماده اولیه" onChange={event=>patchIngredient(index,{name:event.target.value})}/><input className="cw-input" type="number" min="0" value={ingredient.amount} onChange={event=>patchIngredient(index,{amount:Math.max(0,Number(event.target.value))})}/><CustomSelect value={ingredient.unit} onChange={unit=>patchIngredient(index,{unit})} options={["g","ml","عدد","کیلوگرم","لیتر"].map(unit=>({label:unit,value:unit}))}/><input className="cw-input" type="number" min="0" value={ingredient.unitCost} onChange={event=>patchIngredient(index,{unitCost:Math.max(0,Number(event.target.value))})} title="هزینه هر واحد"/><button onClick={()=>update({ingredients:item.ingredients.filter((_,i)=>i!==index)})} aria-label="حذف ماده"><Trash2 size={15}/></button></div>)}{item.ingredients.length===0&&<div className="cw-empty cw-empty-compact">هنوز ماده اولیه‌ای ثبت نشده است.</div>}<div className="cw-cost-preview"><span>قیمت تمام‌شده محاسبه‌شده</span><b>{money(cost)}</b></div><div className="cw-cost-preview"><span>سود ناخالص هر واحد</span><b>{money(item.price-cost)}</b></div></div></div>
    <div className="cw-modal-actions"><button className="cw-button cw-button-soft" onClick={onClose}>انصراف</button><button className="cw-button cw-button-primary" onClick={onSave}>ذخیره محصول</button></div>
  </div></div>;
}

function AddonEditor({item,catalog,onClose,onSave}:{item:CafeMenuItem;catalog:CafeAddon[];onClose:()=>void;onSave:(item:CafeMenuItem)=>void}) {
  const [addons,setAddons]=useState<CafeAddon[]>(item.addons);
  const [customName,setCustomName]=useState("");
  const [customPrice,setCustomPrice]=useState("15000");
  const toggle=(addon:CafeAddon)=>setAddons(current=>current.some(entry=>entry.id===addon.id)?current.filter(entry=>entry.id!==addon.id):[...current,addon]);
  const has=(id:string)=>addons.some(addon=>addon.id===id);
  const addCustom=()=>{if(!customName.trim())return;setAddons(current=>[...current,{id:"custom-addon-"+Date.now(),name:customName.trim(),price:Math.max(0,Number(customPrice)),ingredients:[]}]);setCustomName("");};
  return <div className="cw-modal-backdrop" onMouseDown={onClose}><div className="cw-modal cw-small-modal" onMouseDown={event=>event.stopPropagation()}><div className="cw-modal-head"><div><h2>افزودنی‌های {item.name}</h2><p>موارد قابل انتخاب برای این محصول را مشخص کنید.</p></div><button className="cw-icon-button" onClick={onClose}><X size={18}/></button></div><div className="cw-addon-list">{catalog.filter(addon=>addon.active!==false).map(addon=><label className="cw-addon-option" key={addon.id}><input type="checkbox" checked={has(addon.id)} onChange={()=>toggle(addon)}/><span><b>{addon.name}</b><small>{money(addon.price)}</small></span></label>)}</div><div className="cw-custom-addon"><b>افزودنی اختصاصی</b><input className="cw-input" value={customName} onChange={event=>setCustomName(event.target.value)} placeholder="نام افزودنی"/><input className="cw-input" type="number" min="0" value={customPrice} onChange={event=>setCustomPrice(event.target.value)} placeholder="قیمت (تومان)"/><button className="cw-button cw-button-soft" onClick={addCustom}><Plus size={15}/> افزودن به فهرست</button></div><div className="cw-modal-actions"><button className="cw-button cw-button-soft" onClick={onClose}>انصراف</button><button className="cw-button cw-button-primary" onClick={()=>onSave({...item,addons})}>ذخیره افزودنی‌ها</button></div></div></div>;
}
