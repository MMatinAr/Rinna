export type CatalogKind = "ingredient" | "preparation" | "product" | "modifier" | "companion";
export type ComponentRole = "fixed" | "included" | "optional";
export type RecipeStatus = "draft" | "published";

export type CatalogItem = {
  id: string;
  name: string;
  kind: CatalogKind;
  category: string;
  baseUnit: "g" | "ml" | "pcs";
  active: boolean;
  createdAt: string;
  updatedAt: string;
};

export type RecipeComponent = {
  id: string;
  itemId: string;
  quantity: number;
  unit: "g" | "kg" | "ml" | "l" | "pcs";
  role: ComponentRole;
  note?: string;
};

export type RecipeVersion = {
  id: string;
  version: number;
  status: RecipeStatus;
  outputQuantity: number;
  outputUnit: "g" | "ml" | "pcs";
  components: RecipeComponent[];
  preparationNotes: string;
  createdAt: string;
  publishedAt?: string;
};

export type Recipe = {
  id: string;
  itemId: string;
  currentVersion: number;
  versions: RecipeVersion[];
};

export type RecipeStudioState = {
  schemaVersion: 1;
  catalog: CatalogItem[];
  recipes: Recipe[];
};

export const RECIPE_STUDIO_STORAGE_KEY = "rinna-recipe-studio-v1";
export const emptyRecipeStudio: RecipeStudioState = { schemaVersion: 1, catalog: [], recipes: [] };

export const unitToBase = (quantity: number, unit: RecipeComponent["unit"] | RecipeVersion["outputUnit"]) => {
  if (unit === "kg") return { quantity: quantity * 1000, unit: "g" as const };
  if (unit === "l") return { quantity: quantity * 1000, unit: "ml" as const };
  return { quantity, unit };
};

export function validateRecipe(state: RecipeStudioState, itemId: string, version: RecipeVersion) {
  const errors: string[] = [];
  if (!state.catalog.some(item => item.id === itemId)) errors.push("محصول اصلی در کاتالوگ پیدا نشد.");
  if (!(version.outputQuantity > 0)) errors.push("مقدار خروجی رسپی باید بیشتر از صفر باشد.");
  if (!version.components.length) errors.push("حداقل یک جزء برای رسپی ثبت کنید.");
  for (const component of version.components) {
    const referenced = state.catalog.find(item => item.id === component.itemId);
    if (!referenced) errors.push("یکی از مواد یا اجزای رسپی حذف شده است.");
    if (!(component.quantity > 0) || !Number.isFinite(component.quantity)) errors.push("مقدار هر جزء باید عددی مثبت باشد.");
    if (referenced) {
      const componentBase = unitToBase(component.quantity, component.unit).unit;
      const childRecipe = state.recipes.find(recipe => recipe.itemId === component.itemId);
      const childVersion = childRecipe?.versions.find(entry => entry.version === childRecipe.currentVersion);
      const expectedBase = childVersion ? unitToBase(childVersion.outputQuantity, childVersion.outputUnit).unit : referenced.baseUnit;
      if (componentBase !== expectedBase) errors.push("واحد مصرف «" + referenced.name + "» با واحد پایه یا خروجی رسپی آن سازگار نیست.");
    }
  }
  if (hasRecipeCycle(state, itemId, version.components)) errors.push("این ترکیب باعث ایجاد چرخه در رسپی‌ها می‌شود.");
  return errors;
}

function hasRecipeCycle(state: RecipeStudioState, rootId: string, proposed: RecipeComponent[]) {
  const graph = new Map<string, string[]>();
  for (const recipe of state.recipes) {
    const current = recipe.versions.find(version => version.version === recipe.currentVersion);
    if (current) graph.set(recipe.itemId, current.components.map(component => component.itemId));
  }
  graph.set(rootId, proposed.map(component => component.itemId));
  const visiting = new Set<string>();
  const visited = new Set<string>();
  const walk = (id: string): boolean => {
    if (visiting.has(id)) return true;
    if (visited.has(id)) return false;
    visiting.add(id);
    for (const child of graph.get(id) || []) if (walk(child)) return true;
    visiting.delete(id);
    visited.add(id);
    return false;
  };
  return walk(rootId);
}

export function explodeRecipe(state: RecipeStudioState, itemId: string): Map<string, number> {
  const totals = new Map<string, number>();
  const walk = (currentId: string, requestedQuantity: number, requestedUnit: string, stack: Set<string>) => {
    if (stack.has(currentId)) throw new Error("چرخه در ساختار رسپی شناسایی شد.");
    const recipe = state.recipes.find(entry => entry.itemId === currentId);
    const version = recipe?.versions.find(entry => entry.version === recipe.currentVersion && entry.status === "published")
      || recipe?.versions.find(entry => entry.version === recipe.currentVersion);
    if (!version) {
      const item = state.catalog.find(entry => entry.id === currentId);
      if (item && item.baseUnit !== requestedUnit) throw new Error("واحد مصرف با واحد پایه آیتم هم‌خوانی ندارد.");
      totals.set(currentId, (totals.get(currentId) || 0) + requestedQuantity);
      return;
    }
    const output = unitToBase(version.outputQuantity, version.outputUnit);
    const requested = unitToBase(requestedQuantity, requestedUnit as RecipeComponent["unit"]);
    if (output.unit !== requested.unit || output.quantity <= 0) throw new Error("واحد مصرف جزء با خروجی رسپی زیرمجموعه سازگار نیست.");
    const batchFactor = requested.quantity / output.quantity;
    const nextStack = new Set(stack);
    nextStack.add(currentId);
    for (const component of version.components) {
      if (component.role === "optional") continue;
      const normalized = unitToBase(component.quantity, component.unit);
      walk(component.itemId, normalized.quantity * batchFactor, normalized.unit, nextStack);
    }
  };
  const root = state.recipes.find(entry => entry.itemId === itemId);
  const version = root?.versions.find(entry => entry.version === root.currentVersion);
  if (!version) return totals;
  walk(itemId, version.outputQuantity, version.outputUnit, new Set());
  return totals;
}
