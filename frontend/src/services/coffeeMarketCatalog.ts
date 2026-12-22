import { useCallback, useEffect, useState } from "react";
import { cafeApiGetAll } from "./cafeApiClient";

export type CoffeeKind = "blend" | "single-origin";
export type CoffeeProduct = {
  id: string; slug: string; name: string; kind: CoffeeKind; arabica: number; robusta: number;
  origin: string; process: string; roast: string; notes: string[]; weight: string; weightGrams: number;
  price: number; rating: number; reviews: number; roasteryId: string; roastery: string;
  roasterySlug?: string; variantId?: number;
  description: string; featured?: boolean; stock: "in-stock" | "preorder";
};
export type CoffeeRoastery = {
  id: string; slug: string; name: string; city: string; description: string; since: string;
  products: number; rating: number; specialties: string[];
};

type BackendVariant = { id: number; quantity: number; unit: string; price: string | number; stock_quantity: number };
type BackendProduct = {
  id: number; name: string; coffee_type: string; roast_level: string; roasted_at: string | null;
  description: string; origin_type: string; tasting_notes: string; brew_recommendation: string;
  origin: string; processing_method: string; image: string | null;
  roastery: { id: number; name: string; slug: string; city: string };
  variants: BackendVariant[];
  rating?: { average?: number | null; count?: number | null } | null;
};
type BackendRoastery = {
  id: number; name: string; slug: string; city: string; bio: string; avatar?: string | null;
  product_count: number; rating?: { average?: number | null; count?: number | null } | null;
};

const roastLabels: Record<string, string> = {
  light: "روشن",
  medium: "متوسط",
  medium_dark: "متوسط رو به تیره",
  dark: "تیره"
};

const splitNotes = (value: string) => value
  .split(/[,،\n]+/)
  .map(part => part.trim())
  .filter(Boolean);

const packageLabel = (grams: number) => {
  if (grams >= 1000 && grams % 1000 === 0) return `${(grams / 1000).toLocaleString("fa-IR")} کیلوگرم`;
  return `${grams.toLocaleString("fa-IR")} گرم`;
};

export function mapBackendRoastery(row: BackendRoastery): CoffeeRoastery {
  return {
    id: String(row.id),
    slug: row.slug,
    name: row.name,
    city: row.city || "—",
    description: row.bio || "رُستری تخصصی عضو بازار قهوه RINNA.",
    since: "—",
    products: row.product_count ?? 0,
    rating: row.rating?.average ?? 0,
    specialties: []
  };
}

export function mapBackendProduct(row: BackendProduct): CoffeeProduct {
  const variants = [...(row.variants || [])].sort((a, b) => Number(a.price) - Number(b.price));
  const base = variants[0];
  const weightGrams = base && base.unit === "gram" ? base.quantity : base ? base.quantity : 0;
  const isBlend = row.origin_type === "blend";
  return {
    id: String(row.id),
    slug: `p-${row.id}`,
    name: row.name,
    kind: isBlend ? "blend" : "single-origin",
    arabica: isBlend ? 70 : 100,
    robusta: isBlend ? 30 : 0,
    origin: row.origin || "—",
    process: row.processing_method || "—",
    roast: roastLabels[row.roast_level] || row.roast_level || "—",
    notes: splitNotes(row.tasting_notes),
    weight: base ? packageLabel(weightGrams) : "—",
    weightGrams,
    price: base ? Math.round(Number(base.price)) : 0,
    rating: row.rating?.average ?? 0,
    reviews: row.rating?.count ?? 0,
    roasteryId: String(row.roastery.id),
    roastery: row.roastery.name,
    roasterySlug: row.roastery.slug,
    variantId: base?.id,
    description: row.description || "",
    stock: variants.some(v => v.stock_quantity > 0) ? "in-stock" : "preorder"
  };
}

type BackendCatalog = { products: CoffeeProduct[]; roasteries: CoffeeRoastery[] };
let catalogRequest: Promise<BackendCatalog> | null = null;

function loadBackendCatalog(force = false): Promise<BackendCatalog> {
  if (force) catalogRequest = null;
  if (!catalogRequest) {
    catalogRequest = Promise.all([
      cafeApiGetAll<BackendProduct>("/market/roastery-products/"),
      cafeApiGetAll<BackendRoastery>("/market/roasteries/")
    ]).then(([productRows, roasteryRows]) => ({
      products: productRows.map(mapBackendProduct),
      roasteries: roasteryRows.map(mapBackendRoastery)
    })).catch(error => {
      catalogRequest = null;
      throw error;
    });
  }
  return catalogRequest;
}

export type CoffeeCatalogSource = "loading" | "server" | "demo";
export type CoffeeCatalog<TProduct extends CoffeeProduct, TRoastery extends CoffeeRoastery> = {
  products: TProduct[];
  roasteries: TRoastery[];
  source: CoffeeCatalogSource;
  refresh: () => Promise<void>;
};

/**
 * Public coffee catalog from GET /market/roastery-products/ and /market/roasteries/.
 * Until the server has published products the pages keep the bundled showcase
 * catalog, flagged with source "demo" so the UI can label it honestly.
 */
export function useCoffeeCatalog<TProduct extends CoffeeProduct, TRoastery extends CoffeeRoastery>(
  fallbackProducts: TProduct[],
  fallbackRoasteries: TRoastery[]
): CoffeeCatalog<TProduct, TRoastery> {
  const [state, setState] = useState<Omit<CoffeeCatalog<TProduct, TRoastery>, "refresh">>({
    products: fallbackProducts,
    roasteries: fallbackRoasteries,
    source: "loading"
  });

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const catalog = await loadBackendCatalog();
        if (!active) return;
        if (catalog.products.length > 0) {
          setState({
            products: catalog.products as TProduct[],
            roasteries: catalog.roasteries as TRoastery[],
            source: "server"
          });
        } else {
          setState({ products: fallbackProducts, roasteries: fallbackRoasteries, source: "demo" });
        }
      } catch {
        if (active) setState({ products: fallbackProducts, roasteries: fallbackRoasteries, source: "demo" });
      }
    })();
    return () => { active = false; };
    // The fallback arrays are module constants; they never change identity.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const refresh = useCallback(async () => {
    try {
      const catalog = await loadBackendCatalog(true);
      if (catalog.products.length > 0) {
        setState({
          products: catalog.products as TProduct[],
          roasteries: catalog.roasteries as TRoastery[],
          source: "server"
        });
      }
    } catch {
      /* keep the current catalog when the refresh fails */
    }
  }, []);

  return { ...state, refresh };
}
