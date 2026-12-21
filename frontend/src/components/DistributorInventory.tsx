import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowDownLeft, ArrowUpLeft, ClipboardList, History, PackagePlus, PencilLine, Plus, PowerOff, Search, X } from "lucide-react";
import RinnaSelect from "./RinnaSelect";
import { confirmAction } from "../utils/alerts";
import {
  adjustDistributorStock,
  createDistributorProduct,
  deactivateDistributorProduct,
  getDistributorPriceHistory,
  getDistributorStockMovements,
  updateDistributorProduct,
  type CatalogItem,
  type DistributorProduct,
  type PriceHistoryRow,
  type ProductPayload,
  type StockMovement,
} from "../services/distributorApi";

type Props = {
  products: DistributorProduct[];
  catalog: CatalogItem[];
  initialQuery?: string;
  onProductsChanged: () => Promise<void>;
  onNotify: (message: string, isError?: boolean) => void;
};

type LedgerRow = {
  id: number;
  productId: number;
  productName: string;
  packageLabel: string;
  type: StockMovement["type"];
  stockDelta: number;
  reservedDelta: number;
  stockAfter: number;
  reservedAfter: number;
  reference: string;
  note: string;
  createdBy: string;
  createdAt: string;
};

type StockDialog = { product: DistributorProduct; mode: "receipt" | "adjustment" };
type ProductDialog = { mode: "create" | "edit"; product?: DistributorProduct };
type ProductForm = {
  catalog_item: string;
  sku: string;
  package_label: string;
  base_quantity: string;
  price: string;
  stock_quantity: string;
  minimum_order_quantity: string;
  low_stock_threshold: string;
  is_active: string;
};

const UNIT_LABELS: Record<string, string> = {
  gram: "گرم",
  kilogram: "کیلوگرم",
  milliliter: "میلی‌لیتر",
  liter: "لیتر",
  piece: "عدد",
};

const MOVEMENT_LABELS: Record<string, string> = {
  opening: "موجودی اولیه",
  adjustment: "اصلاح موجودی",
  reservation: "رزرو سفارش",
  release: "آزادسازی رزرو",
  shipment: "ارسال سفارش",
  return: "مرجوعی",
};

const fa = (value: number) => new Intl.NumberFormat("fa-IR", { maximumFractionDigits: 3 }).format(value);
const num = (value: string | number | null | undefined) => Number(value ?? 0);
const toman = (value: number) => fa(value) + " تومان";
const unitLabel = (unit?: string) => UNIT_LABELS[unit || ""] || unit || "";
const toEnglishDigits = (value: string) =>
  value
    .replace(/[۰-۹]/g, (digit) => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
    .replace(/[٠-٩]/g, (digit) => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));
const timeLabel = (value: string) => {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("fa-IR", { dateStyle: "short", timeStyle: "short" }).format(date);
};
const formatDecimalInput = (raw: string) => {
  let value = toEnglishDigits(raw).replace(/[^0-9.\-]/g, "");
  const negative = value.startsWith("-");
  value = value.replace(/-/g, "");
  const [head, ...rest] = value.split(".");
  value = rest.length ? head + "." + rest.join("") : head;
  return (negative ? "-" : "") + value;
};
const packageText = (product: Pick<DistributorProduct, "package_label" | "catalog_item_detail">) => {
  if (product.package_label) return product.package_label;
  const unit = unitLabel(product.catalog_item_detail?.base_unit);
  return unit ? "۱ " + unit : "بسته";
};

const emptyProductForm = (): ProductForm => ({
  catalog_item: "",
  sku: "",
  package_label: "",
  base_quantity: "1",
  price: "",
  stock_quantity: "0",
  minimum_order_quantity: "1",
  low_stock_threshold: "0",
  is_active: "true",
});

export default function DistributorInventory({ products, catalog, initialQuery = "", onProductsChanged, onNotify }: Props) {
  const [query, setQuery] = useState(initialQuery);
  const [filter, setFilter] = useState("all");

  useEffect(() => {
    setQuery(initialQuery);
  }, [initialQuery]);

  const [ledger, setLedger] = useState<LedgerRow[]>([]);
  const [ledgerLoading, setLedgerLoading] = useState(false);
  const [ledgerError, setLedgerError] = useState("");

  const [stockDialog, setStockDialog] = useState<StockDialog | null>(null);
  const [stockAmount, setStockAmount] = useState("");
  const [stockNote, setStockNote] = useState("");
  const [stockError, setStockError] = useState("");
  const [stockSaving, setStockSaving] = useState(false);

  const [productDialog, setProductDialog] = useState<ProductDialog | null>(null);
  const [productForm, setProductForm] = useState<ProductForm>(emptyProductForm);
  const [productError, setProductError] = useState("");
  const [productSaving, setProductSaving] = useState(false);

  const [priceProduct, setPriceProduct] = useState<DistributorProduct | null>(null);
  const [priceRows, setPriceRows] = useState<PriceHistoryRow[]>([]);
  const [priceLoading, setPriceLoading] = useState(false);
  const [priceError, setPriceError] = useState("");
  const priceRequestRef = useRef(0);
  const [rowBusy, setRowBusy] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;
    if (!products.length) {
      setLedger([]);
      setLedgerError("");
      setLedgerLoading(false);
      return;
    }
    setLedgerLoading(true);
    setLedgerError("");
    Promise.allSettled(
      products.map(async (product) => {
        const rows = await getDistributorStockMovements(product.id);
        return rows.map<LedgerRow>((row) => ({
          id: row.id,
          productId: product.id,
          productName: product.catalog_item_detail?.name || product.sku,
          packageLabel: packageText(product),
          type: row.type,
          stockDelta: num(row.stock_delta),
          reservedDelta: num(row.reserved_delta),
          stockAfter: num(row.stock_after),
          reservedAfter: num(row.reserved_after),
          reference: row.reference || "",
          note: row.note || "",
          createdBy: row.created_by || "سیستم",
          createdAt: row.created_at,
        }));
      })
    ).then((results) => {
      if (cancelled) return;
      const combined = results.flatMap((result) => (result.status === "fulfilled" ? result.value : []));
      combined.sort((a, b) => new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime());
      setLedger(combined);
      if (results.some((result) => result.status === "rejected")) {
        setLedgerError("دریافت گردش موجودی برخی کالاها ناموفق بود؛ برای مشاهده کامل، صفحه را به‌روزرسانی کن.");
      }
      setLedgerLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [products]);

  const modalOpen = Boolean(stockDialog || productDialog || priceProduct);
  useEffect(() => {
    if (!modalOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.preventDefault();
      if (stockSaving || productSaving) return;
      priceRequestRef.current += 1;
      setStockDialog(null);
      setProductDialog(null);
      setPriceProduct(null);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [modalOpen, stockSaving, productSaving]);

  const visibleProducts = useMemo(() => {
    const search = query.trim().toLowerCase();
    return products.filter((product) => {
      const name = product.catalog_item_detail?.name || "";
      const category = product.catalog_item_detail?.category || "";
      const matchesQuery = !search || (name + " " + product.sku + " " + category).toLowerCase().includes(search);
      const available = num(product.available_quantity);
      const threshold = num(product.low_stock_threshold);
      const matchesFilter =
        filter === "all" ||
        (filter === "low" && product.is_active && available <= threshold) ||
        (filter === "ok" && product.is_active && available > threshold) ||
        (filter === "inactive" && !product.is_active);
      return matchesQuery && matchesFilter;
    });
  }, [products, query, filter]);

  const activeProducts = products.filter((product) => product.is_active);
  const totalPhysical = activeProducts.reduce((sum, product) => sum + num(product.stock_quantity), 0);
  const totalReserved = activeProducts.reduce((sum, product) => sum + num(product.reserved_quantity), 0);
  const totalAvailable = activeProducts.reduce((sum, product) => sum + num(product.available_quantity), 0);
  const lowCount = activeProducts.filter((product) => num(product.available_quantity) <= num(product.low_stock_threshold)).length;

  const openStockDialog = (product: DistributorProduct, mode: "receipt" | "adjustment") => {
    setStockDialog({ product, mode });
    setStockAmount("");
    setStockNote("");
    setStockError("");
  };

  const closeStockDialog = () => {
    if (stockSaving) return;
    setStockDialog(null);
    setStockError("");
  };

  const saveStock = async () => {
    if (!stockDialog) return;
    const { product, mode } = stockDialog;
    const amount = Number(formatDecimalInput(stockAmount).replace(/\.$/, ""));
    if (!stockAmount.trim() || !Number.isFinite(amount) || amount === 0 || (mode === "receipt" && amount < 0)) {
      setStockError(mode === "receipt" ? "تعداد ورودی باید عددی بزرگ‌تر از صفر باشد." : "مقدار اصلاح باید عددی غیرصفر باشد؛ مثبت برای افزایش و منفی برای کاهش.");
      return;
    }
    if (!stockNote.trim()) {
      setStockError("علت اصلاح موجودی الزامی است.");
      return;
    }
    const currentStock = num(product.stock_quantity);
    const reserved = num(product.reserved_quantity);
    const delta = mode === "receipt" ? Math.abs(amount) : amount;
    const nextStock = currentStock + delta;
    if (nextStock < reserved) {
      setStockError(`موجودی جدید (${fa(nextStock)}) نمی‌تواند از مقدار رزروشده (${fa(reserved)}) کمتر باشد.`);
      return;
    }
    if (nextStock < 0) {
      setStockError("موجودی نمی‌تواند منفی شود.");
      return;
    }
    const confirmed = await confirmAction({
      title: mode === "receipt" ? "تأیید ورود کالا؟" : "تأیید اصلاح موجودی؟",
      text: `موجودی «${product.catalog_item_detail?.name || product.sku}» از ${fa(currentStock)} به ${fa(nextStock)} تغییر می‌کند. علت ثبت‌شده: ${stockNote.trim()}`,
      confirmText: "بله، ثبت کن",
    });
    if (!confirmed) return;
    setStockSaving(true);
    setStockError("");
    try {
      await adjustDistributorStock(product.id, delta, stockNote.trim());
    } catch (error) {
      setStockError(error instanceof Error ? error.message : "اصلاح موجودی ناموفق بود.");
      setStockSaving(false);
      return;
    }
    setStockSaving(false);
    setStockDialog(null);
    onNotify("موجودی انبار اصلاح و در گردش ثبت شد.");
    try {
      await onProductsChanged();
    } catch {
      onNotify("اصلاح موجودی ثبت شد اما به‌روزرسانی فهرست ناموفق بود؛ صفحه را به‌روزرسانی کن.", true);
    }
  };

  const openCreate = () => {
    setProductDialog({ mode: "create" });
    setProductForm(emptyProductForm());
    setProductError("");
  };

  const openEdit = (product: DistributorProduct) => {
    setProductDialog({ mode: "edit", product });
    setProductForm({
      catalog_item: String(product.catalog_item),
      sku: product.sku || "",
      package_label: product.package_label || "",
      base_quantity: String(num(product.base_quantity)),
      price: String(num(product.price)),
      stock_quantity: String(num(product.stock_quantity)),
      minimum_order_quantity: String(num(product.minimum_order_quantity)),
      low_stock_threshold: String(num(product.low_stock_threshold)),
      is_active: product.is_active ? "true" : "false",
    });
    setProductError("");
  };

  const closeProductDialog = () => {
    if (productSaving) return;
    setProductDialog(null);
    setProductError("");
  };

  const catalogOptions = useMemo(() => {
    const items = catalog.filter((item) => item.is_active || (productDialog?.mode === "edit" && item.id === productDialog.product?.catalog_item));
    return items;
  }, [catalog, productDialog]);

  const selectedCatalogItem = catalogOptions.find((item) => String(item.id) === productForm.catalog_item) ||
    (productDialog?.mode === "edit" ? productDialog.product?.catalog_item_detail ?? null : null);

  const saveProduct = async () => {
    if (!productDialog) return;
    const editing = productDialog.mode === "edit" ? productDialog.product : undefined;
    const catalogId = Number(productForm.catalog_item);
    if (!Number.isInteger(catalogId) || catalogId <= 0) {
      setProductError("محصول مرجع را از کاتالوگ رسمی انتخاب کن.");
      return;
    }
    const sku = productForm.sku.trim();
    if (!sku) {
      setProductError("شناسه کالا (SKU) را وارد کن.");
      return;
    }
    const price = Number(formatDecimalInput(productForm.price));
    const baseQuantity = Number(formatDecimalInput(productForm.base_quantity));
    const minimumOrder = Number(formatDecimalInput(productForm.minimum_order_quantity));
    const lowThreshold = Number(formatDecimalInput(productForm.low_stock_threshold));
    const initialStock = Number(formatDecimalInput(productForm.stock_quantity));
    if (!productForm.price.trim() || !Number.isFinite(price) || price < 0) {
      setProductError("قیمت فروش را به شکل عدد نامنفی وارد کن.");
      return;
    }
    if (!Number.isFinite(baseQuantity) || baseQuantity <= 0) {
      setProductError("مقدار در هر بسته باید بزرگ‌تر از صفر باشد.");
      return;
    }
    if (!Number.isFinite(minimumOrder) || minimumOrder <= 0) {
      setProductError("حداقل مقدار سفارش باید بزرگ‌تر از صفر باشد.");
      return;
    }
    if (!Number.isFinite(lowThreshold) || lowThreshold < 0) {
      setProductError("آستانه هشدار موجودی نمی‌تواند منفی باشد.");
      return;
    }
    if (!editing && (!Number.isFinite(initialStock) || initialStock < 0)) {
      setProductError("موجودی اولیه نمی‌تواند منفی باشد.");
      return;
    }

    const basePayload: Omit<ProductPayload, "stock_quantity"> = {
      catalog_item: catalogId,
      sku,
      package_label: productForm.package_label.trim(),
      base_quantity: baseQuantity,
      price,
      minimum_order_quantity: minimumOrder,
      low_stock_threshold: lowThreshold,
    };

    setProductSaving(true);
    setProductError("");
    try {
      if (editing) {
        await updateDistributorProduct(editing.id, { ...basePayload, is_active: productForm.is_active === "true" });
      } else {
        await createDistributorProduct({ ...basePayload, stock_quantity: initialStock });
      }
    } catch (error) {
      setProductError(error instanceof Error ? error.message : "ذخیره کالا ناموفق بود.");
      setProductSaving(false);
      return;
    }
    setProductSaving(false);
    setProductDialog(null);
    onNotify(editing ? "اطلاعات کالا ذخیره شد." : "کالای جدید به عرضه اضافه شد.");
    try {
      await onProductsChanged();
    } catch {
      onNotify("اطلاعات کالا ذخیره شد اما به‌روزرسانی فهرست ناموفق بود؛ صفحه را به‌روزرسانی کن.", true);
    }
  };

  const closePriceHistory = () => {
    priceRequestRef.current += 1;
    setPriceProduct(null);
  };

  const openPriceHistory = async (product: DistributorProduct) => {
    const requestId = priceRequestRef.current + 1;
    priceRequestRef.current = requestId;
    setPriceProduct(product);
    setPriceRows([]);
    setPriceError("");
    setPriceLoading(true);
    try {
      const rows = await getDistributorPriceHistory(product.id);
      if (priceRequestRef.current === requestId) setPriceRows(rows);
    } catch (error) {
      if (priceRequestRef.current === requestId) {
        setPriceError(error instanceof Error ? error.message : "دریافت تاریخچه قیمت ناموفق بود.");
      }
    } finally {
      if (priceRequestRef.current === requestId) setPriceLoading(false);
    }
  };

  const deactivateProduct = async (product: DistributorProduct) => {
    const name = product.catalog_item_detail?.name || product.sku;
    const confirmed = await confirmAction({
      title: "غیرفعال‌سازی کالا؟",
      text: `کالای «${name}» از عرضه فعال خارج می‌شود و برای سفارش جدید قابل انتخاب نخواهد بود.`,
      confirmText: "بله، غیرفعال کن",
      danger: true,
    });
    if (!confirmed) return;
    setRowBusy(product.id);
    try {
      await deactivateDistributorProduct(product.id);
    } catch (error) {
      onNotify(error instanceof Error ? error.message : "غیرفعال‌سازی کالا ناموفق بود.", true);
      setRowBusy(null);
      return;
    }
    onNotify(`کالای «${name}» غیرفعال شد.`);
    try {
      await onProductsChanged();
    } catch {
      onNotify("کالا غیرفعال شد اما به‌روزرسانی فهرست ناموفق بود؛ صفحه را به‌روزرسانی کن.", true);
    }
    setRowBusy(null);
  };

  const exportLedger = () => {
    const rows = [
      ["زمان", "محصول", "بسته", "نوع عملیات", "تغییر موجودی", "تغییر رزرو", "موجودی پس از تغییر", "رزرو پس از تغییر", "توضیح", "مرجع", "کاربر"],
      ...ledger.map((row) => [
        timeLabel(row.createdAt),
        row.productName,
        row.packageLabel,
        MOVEMENT_LABELS[row.type] || row.type,
        row.stockDelta,
        row.reservedDelta,
        row.stockAfter,
        row.reservedAfter,
        row.note,
        row.reference,
        row.createdBy,
      ]),
    ];
    const csv = "\uFEFF" + rows.map((row) => row.map((cell) => '"' + String(cell).replace(/"/g, '""') + '"').join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8;" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "rinna-inventory-ledger.csv";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  const stockPreview = (() => {
    if (!stockDialog || !stockAmount.trim()) return null;
    const amount = Number(formatDecimalInput(stockAmount).replace(/\.$/, ""));
    if (!Number.isFinite(amount)) return null;
    const delta = stockDialog.mode === "receipt" ? Math.abs(amount) : amount;
    const nextStock = num(stockDialog.product.stock_quantity) + delta;
    const availableAfter = nextStock - num(stockDialog.product.reserved_quantity);
    return { nextStock, availableAfter };
  })();

  return (
    <div className="dist-inventory-workspace">
      <div className="dist-inventory-stats">
        <div><small>موجودی فیزیکی</small><b>{fa(totalPhysical)} <small>واحد</small></b></div>
        <div><small>رزروشده برای سفارش‌ها</small><b>{fa(totalReserved)} <small>واحد</small></b></div>
        <div><small>موجودی قابل فروش</small><b className="dist-inv-available">{fa(totalAvailable)} <small>واحد</small></b></div>
        <div><small>محصولات نیازمند تأمین</small><b className="dist-warn-number">{fa(lowCount)}</b></div>
      </div>

      <div className="dist-inv-explainer">
        <div><b>موجودی قابل فروش = موجودی فیزیکی − رزرو سفارش‌ها</b><small>ورود کالا موجودی فیزیکی را افزایش می‌دهد؛ هر اصلاح با ثبت علت انجام می‌شود و در دفتر گردش موجودی می‌ماند. تغییر قیمت هم در تاریخچه قیمت ثبت می‌شود.</small></div>
        <span>SERVER INVENTORY LEDGER</span>
      </div>

      <div className="dist-toolbar">
        <label className="dist-search"><Search size={17} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="جست‌وجوی نام، شناسه یا دسته محصول..." /></label>
        <div className="dist-filter-wrap">
          <RinnaSelect
            ariaLabel="فیلتر موجودی"
            value={filter}
            onChange={setFilter}
            options={[
              { value: "all", label: "همه کالاها" },
              { value: "low", label: "کم‌موجود" },
              { value: "ok", label: "موجود" },
              { value: "inactive", label: "غیرفعال" },
            ]}
          />
        </div>
        <span className="dist-result-count">{fa(visibleProducts.length)} محصول</span>
        <button type="button" className="dist-btn dist-btn-primary" onClick={openCreate}><Plus size={16} /> افزودن کالا</button>
      </div>

      <section className="dist-panel dist-table-panel">
        <div className="dist-table-scroll">
          <table className="dist-table dist-inventory-table">
            <thead>
              <tr><th>محصول</th><th>شناسه کالا</th><th>قیمت فروش</th><th>فیزیکی</th><th>رزرو</th><th>قابل فروش</th><th>وضعیت</th><th>عملیات انبار</th></tr>
            </thead>
            <tbody>
              {visibleProducts.map((product) => {
                const available = num(product.available_quantity);
                const threshold = num(product.low_stock_threshold);
                const isLow = available <= threshold;
                const disabled = rowBusy === product.id;
                return (
                  <tr key={product.id}>
                    <td data-label="محصول">
                      <b>{product.catalog_item_detail?.name || product.sku}</b>
                      <small className="dist-subcell">{packageText(product)}{product.catalog_item_detail?.category ? " · " + product.catalog_item_detail.category : ""}</small>
                    </td>
                    <td data-label="شناسه کالا">{product.sku}</td>
                    <td data-label="قیمت فروش">
                      <b className="dist-official-price">{toman(num(product.price))}</b>
                      <small className="dist-subcell">حداقل سفارش: {fa(num(product.minimum_order_quantity))} · هشدار: {fa(threshold)}</small>
                    </td>
                    <td data-label="موجودی فیزیکی"><b>{fa(num(product.stock_quantity))}</b></td>
                    <td data-label="رزروشده">{fa(num(product.reserved_quantity))}</td>
                    <td data-label="قابل فروش"><b className={isLow ? "dist-inv-low" : "dist-inv-available"}>{fa(available)}</b></td>
                    <td data-label="وضعیت">
                      {!product.is_active
                        ? <span className="dist-status neutral"><i />غیرفعال</span>
                        : available <= 0
                          ? <span className="dist-status danger"><i />ناموجود</span>
                          : <span className={"dist-status " + (isLow ? "warning" : "success")}><i />{isLow ? "نیازمند تأمین" : "موجود"}</span>}
                    </td>
                    <td data-label="عملیات انبار">
                      <div className="dist-inv-actions dist-inv-actions-wide">
                        <button type="button" className="dist-inv-action dist-inv-action-receipt" disabled={disabled} onClick={() => openStockDialog(product, "receipt")}><PackagePlus size={14} /> ورود کالا</button>
                        <button type="button" className="dist-inv-action dist-inv-action-adjust" disabled={disabled} onClick={() => openStockDialog(product, "adjustment")}><PencilLine size={14} /> اصلاح موجودی</button>
                        <button type="button" className="dist-inv-action dist-inv-action-more" disabled={disabled} onClick={() => openEdit(product)}>ویرایش</button>
                        <button type="button" className="dist-inv-action dist-inv-action-more" disabled={disabled} onClick={() => void openPriceHistory(product)}><History size={14} /> تاریخچه قیمت</button>
                        {product.is_active && (
                          <button type="button" className="dist-inv-action dist-inv-action-danger" disabled={disabled} onClick={() => void deactivateProduct(product)}><PowerOff size={14} /> غیرفعال‌سازی</button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          {visibleProducts.length === 0 && (
            <div className="dist-empty">
              <b>{products.length === 0 ? "هنوز کالایی به عرضه اضافه نشده" : "محصولی پیدا نشد"}</b>
              <p>{products.length === 0 ? "با دکمه «افزودن کالا» اولین محصول را از کاتالوگ رسمی به عرضه اضافه کن." : "عبارت جست‌وجو یا فیلتر را تغییر بده."}</p>
            </div>
          )}
        </div>
      </section>

      <section className="dist-panel dist-inv-ledger">
        <div className="dist-panel-head">
          <div><span className="dist-eyebrow">STOCK MOVEMENTS</span><h2>دفتر گردش موجودی</h2></div>
          <button className="dist-btn dist-btn-outline" onClick={exportLedger} disabled={ledger.length === 0}>خروجی گردش کالا</button>
        </div>
        {ledgerError && <div className="dist-inv-error">{ledgerError}</div>}
        {ledgerLoading && ledger.length === 0
          ? <div className="dist-inv-empty"><ClipboardList size={22} /><b>در حال دریافت گردش موجودی...</b></div>
          : ledger.length === 0
            ? <div className="dist-inv-empty"><ClipboardList size={22} /><b>هنوز گردش موجودی ثبت نشده</b><span>ورود کالا، اصلاح موجودی یا تغییر وضعیت سفارش‌ها اینجا ثبت می‌شود.</span></div>
            : <div className="dist-inv-ledger-list">
              {ledger.slice(0, 20).map((row) => {
                const delta = row.stockDelta !== 0 ? row.stockDelta : row.reservedDelta;
                const positive = delta > 0;
                const negative = delta < 0;
                const iconTone = row.type === "adjustment" ? "adjust" : positive ? "positive" : "neutral";
                return (
                  <div className="dist-inv-ledger-row" key={row.productId + "-" + row.id}>
                    <span className={"dist-inv-ledger-icon " + iconTone}>{positive ? <ArrowDownLeft size={16} /> : <ArrowUpLeft size={16} />}</span>
                    <div>
                      <b>{row.productName} <small style={{ display: "inline" }}>· {row.packageLabel}</small></b>
                      <small>
                        {MOVEMENT_LABELS[row.type] || row.type}
                        {row.reference ? " · " + row.reference : ""}
                        {row.note ? " · " + row.note : ""}
                        {" · " + row.createdBy}
                      </small>
                    </div>
                    <strong className={positive ? "positive" : negative ? "negative" : ""}>
                      {row.stockDelta === 0 ? "رزرو " : ""}{positive ? "+" : ""}{fa(delta)}
                    </strong>
                    <time>{timeLabel(row.createdAt)}</time>
                  </div>
                );
              })}
            </div>}
      </section>

      {stockDialog && (
        <div className="dist-modal-backdrop" onClick={closeStockDialog}>
          <section className="dist-modal dist-inv-modal" role="dialog" aria-modal="true" aria-labelledby="inventory-movement-title" onClick={(event) => event.stopPropagation()}>
            <button className="dist-modal-close" onClick={closeStockDialog} aria-label="بستن"><X size={18} /></button>
            <span className="dist-eyebrow">{stockDialog.mode === "receipt" ? "GOODS RECEIPT" : "STOCK ADJUSTMENT"}</span>
            <h2 id="inventory-movement-title">{stockDialog.mode === "receipt" ? "ثبت ورود کالا" : "اصلاح موجودی فیزیکی"}</h2>
            <p>{stockDialog.product.catalog_item_detail?.name || stockDialog.product.sku} · {stockDialog.product.sku}</p>
            <div className="dist-inv-modal-summary">
              <span>فیزیکی فعلی <b>{fa(num(stockDialog.product.stock_quantity))}</b></span>
              <span>رزروشده <b>{fa(num(stockDialog.product.reserved_quantity))}</b></span>
              <span>قابل فروش <b>{fa(num(stockDialog.product.available_quantity))}</b></span>
            </div>
            <label className="dist-form-label">
              {stockDialog.mode === "receipt" ? "تعداد ورودی" : "مقدار تغییر موجودی (مثبت برای افزایش، منفی برای کاهش)"}
              <input
                type="text"
                inputMode="decimal"
                dir="ltr"
                autoFocus
                value={stockAmount}
                onChange={(event) => {
                  const next = formatDecimalInput(event.target.value);
                  setStockAmount(stockDialog.mode === "receipt" ? next.replace(/-/g, "") : next);
                }}
                placeholder={stockDialog.mode === "receipt" ? "مثلاً 20" : "مثلاً 5 یا 3-"}
              />
            </label>
            {stockPreview && (
              <div className="dist-inv-preview">
                موجودی پس از عملیات: <b>{fa(stockPreview.nextStock)}</b> · قابل فروش: <b>{fa(stockPreview.availableAfter)}</b>
              </div>
            )}
            <label className="dist-form-label">
              علت عملیات
              <textarea rows={3} value={stockNote} onChange={(event) => setStockNote(event.target.value)} placeholder="مثلاً رسید خرید شماره ۱۲۳ یا مغایرت شمارش انبار" />
            </label>
            {stockError && <div className="dist-inv-error">{stockError}</div>}
            <button className="dist-btn dist-btn-primary dist-btn-full" onClick={() => void saveStock()} disabled={stockSaving}>
              {stockSaving ? "در حال ثبت..." : stockDialog.mode === "receipt" ? "ثبت ورود کالا" : "ثبت اصلاح موجودی"}
            </button>
          </section>
        </div>
      )}

      {productDialog && (
        <div className="dist-modal-backdrop" onClick={closeProductDialog}>
          <section className="dist-modal dist-inv-modal" role="dialog" aria-modal="true" aria-labelledby="inventory-product-title" onClick={(event) => event.stopPropagation()}>
            <button className="dist-modal-close" onClick={closeProductDialog} aria-label="بستن"><X size={18} /></button>
            <span className="dist-eyebrow">{productDialog.mode === "edit" ? "EDIT PRODUCT" : "NEW PRODUCT"}</span>
            <h2 id="inventory-product-title">{productDialog.mode === "edit" ? "ویرایش کالای عرضه" : "افزودن کالا به عرضه"}</h2>
            <p>کالای مرجع را از کاتالوگ رسمی انتخاب کن؛ قیمت فروش، بسته‌بندی و حد سفارش را خودت تعیین می‌کنی.</p>
            <label className="dist-form-label">
              آیتم کاتالوگ رسمی
              <select
                value={productForm.catalog_item}
                onChange={(event) => {
                  const value = event.target.value;
                  const item = catalogOptions.find((row) => String(row.id) === value);
                  setProductForm((current) => ({
                    ...current,
                    catalog_item: value,
                    sku: current.sku.trim() ? current.sku : item?.sku || "",
                  }));
                }}
              >
                <option value="">انتخاب محصول مرجع</option>
                {catalogOptions.map((item) => (
                  <option key={item.id} value={item.id}>{item.name} · {unitLabel(item.base_unit)}{item.category ? " · " + item.category : ""}</option>
                ))}
              </select>
            </label>
            {selectedCatalogItem && (
              <div className="dist-catalog-reference">
                <span>کالای مرجع</span>
                <b>{selectedCatalogItem.name}</b>
                <small>{unitLabel(selectedCatalogItem.base_unit)}{selectedCatalogItem.category ? " · " + selectedCatalogItem.category : ""}</small>
              </div>
            )}
            <div className="dist-form-grid">
              <label className="dist-form-label">
                شناسه کالا (SKU)
                <input value={productForm.sku} onChange={(event) => setProductForm({ ...productForm, sku: event.target.value })} placeholder="مثلاً KAL-1001" />
              </label>
              <label className="dist-form-label">
                برچسب بسته‌بندی
                <input value={productForm.package_label} onChange={(event) => setProductForm({ ...productForm, package_label: event.target.value })} placeholder="مثلاً بسته ۱ کیلوگرمی" />
              </label>
            </div>
            <div className="dist-form-grid">
              <label className="dist-form-label">
                مقدار در هر بسته (واحد پایه{selectedCatalogItem ? ": " + unitLabel(selectedCatalogItem.base_unit) : ""})
                <input type="text" inputMode="decimal" dir="ltr" value={productForm.base_quantity} onChange={(event) => setProductForm({ ...productForm, base_quantity: formatDecimalInput(event.target.value) })} />
              </label>
              <label className="dist-form-label">
                قیمت فروش (تومان)
                <input type="text" inputMode="decimal" dir="ltr" value={productForm.price} onChange={(event) => setProductForm({ ...productForm, price: formatDecimalInput(event.target.value).replace(/-/g, "") })} placeholder="۰" />
              </label>
            </div>
            <div className="dist-form-grid">
              <label className="dist-form-label">
                حداقل مقدار سفارش
                <input type="text" inputMode="decimal" dir="ltr" value={productForm.minimum_order_quantity} onChange={(event) => setProductForm({ ...productForm, minimum_order_quantity: formatDecimalInput(event.target.value).replace(/-/g, "") })} />
              </label>
              <label className="dist-form-label">
                آستانه هشدار موجودی
                <input type="text" inputMode="decimal" dir="ltr" value={productForm.low_stock_threshold} onChange={(event) => setProductForm({ ...productForm, low_stock_threshold: formatDecimalInput(event.target.value).replace(/-/g, "") })} />
              </label>
            </div>
            {productDialog.mode === "create" ? (
              <label className="dist-form-label">
                موجودی اولیه
                <input type="text" inputMode="decimal" dir="ltr" value={productForm.stock_quantity} onChange={(event) => setProductForm({ ...productForm, stock_quantity: formatDecimalInput(event.target.value).replace(/-/g, "") })} placeholder="۰" />
              </label>
            ) : (
              <>
                <div className="dist-inv-modal-summary">
                  <span>موجودی فعلی <b>{fa(num(productDialog.product?.stock_quantity))}</b></span>
                  <span>رزروشده <b>{fa(num(productDialog.product?.reserved_quantity))}</b></span>
                  <span>قابل فروش <b>{fa(num(productDialog.product?.available_quantity))}</b></span>
                </div>
                <small className="dist-inv-hint">برای تغییر موجودی از دکمه‌های «ورود کالا» و «اصلاح موجودی» استفاده کن؛ تغییر قیمت در تاریخچه قیمت ثبت می‌شود.</small>
                <label className="dist-form-label">
                  وضعیت عرضه
                  <select value={productForm.is_active} onChange={(event) => setProductForm({ ...productForm, is_active: event.target.value })}>
                    <option value="true">فعال</option>
                    <option value="false">غیرفعال</option>
                  </select>
                </label>
              </>
            )}
            {productError && <div className="dist-inv-error">{productError}</div>}
            <button className="dist-btn dist-btn-primary dist-btn-full" onClick={() => void saveProduct()} disabled={productSaving}>
              {productSaving ? "در حال ذخیره..." : productDialog.mode === "edit" ? "ذخیره تغییرات" : "ثبت کالا"}
            </button>
          </section>
        </div>
      )}

      {priceProduct && (
        <div className="dist-modal-backdrop" onClick={closePriceHistory}>
          <section className="dist-modal dist-inv-modal" role="dialog" aria-modal="true" aria-labelledby="inventory-price-title" onClick={(event) => event.stopPropagation()}>
            <button className="dist-modal-close" onClick={closePriceHistory} aria-label="بستن"><X size={18} /></button>
            <span className="dist-eyebrow">PRICE HISTORY</span>
            <h2 id="inventory-price-title">تاریخچه قیمت</h2>
            <p>{priceProduct.catalog_item_detail?.name || priceProduct.sku} · {priceProduct.sku}</p>
            {priceLoading
              ? <div className="dist-inv-empty"><b>در حال دریافت تاریخچه قیمت...</b></div>
              : priceError
                ? <div className="dist-inv-error">{priceError}</div>
                : priceRows.length === 0
                  ? <div className="dist-inv-empty"><b>هنوز تغییری در قیمت این کالا ثبت نشده است.</b></div>
                  : <div className="dist-inv-ledger-list">
                    {priceRows.map((row) => (
                      <div className="dist-inv-ledger-row dist-price-history-row" key={row.id}>
                        <span className="dist-inv-ledger-icon adjust"><History size={16} /></span>
                        <div>
                          <b>{toman(num(row.previous_price))} ← {toman(num(row.new_price))}</b>
                          <small>{timeLabel(row.effective_at)}{row.changed_by_name ? " · " + row.changed_by_name : ""}{row.note ? " · " + row.note : ""}</small>
                        </div>
                      </div>
                    ))}
                  </div>}
          </section>
        </div>
      )}
    </div>
  );
}
