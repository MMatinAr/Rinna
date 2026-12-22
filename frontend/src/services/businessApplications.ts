import {
  cafeApiGetAll,
  cafeApiJson,
  cafeApiMutation,
  getBackendAuthSession
} from "./cafeApiClient";

// درخواست‌های همکاری کافه و رستری روی سرور ذخیره می‌شوند؛ این سرویس همان
// مسیرهای واقعی بک‌اند را برای کاربر و پنل ادمین صدا می‌زند.

export type PartnershipKind = "cafe" | "roastery";
export type PartnershipStatus = "pending" | "approved" | "rejected";

export type PartnershipRequest = {
  id: number;
  kind: PartnershipKind;
  name: string;
  manager_full_name: string;
  phone: string;
  city: string;
  status: PartnershipStatus;
  applicant: string | null;
  reviewed_by: string | null;
  reviewed_at: string | null;
  decision_reason: string;
  created_at: string;
  cafe: number | null;
  roastery: number | null;
  cafe_slug: string | null;
  roastery_slug: string | null;
};

type RawPartnershipRequest = {
  id: number;
  cafe_name?: string;
  roastery_name?: string;
  manager_full_name?: string;
  phone?: string;
  city?: string;
  status?: PartnershipStatus;
  applicant?: string | null;
  reviewed_by?: string | null;
  reviewed_at?: string | null;
  decision_reason?: string;
  created_at?: string;
  cafe?: number | null;
  roastery?: number | null;
  cafe_slug?: string | null;
  roastery_slug?: string | null;
};

export const PARTNERSHIP_REQUESTS_EVENT = "rinna:partnership-requests-updated";

const USER_BASE: Record<PartnershipKind, string> = {
  cafe: "/cafe/partnership-requests/",
  roastery: "/roastery/partnership-requests/"
};

const ADMIN_BASE: Record<PartnershipKind, string> = {
  cafe: "/admin/cafe-partnership-requests/",
  roastery: "/admin/partnership-requests/"
};

const announce = () => {
  try {
    window.dispatchEvent(new CustomEvent(PARTNERSHIP_REQUESTS_EVENT));
    window.dispatchEvent(new CustomEvent("rinna-admin-requests-updated"));
  } catch { /* non-browser */ }
};

function normalize(kind: PartnershipKind, raw: RawPartnershipRequest): PartnershipRequest {
  return {
    id: raw.id,
    kind,
    name: (kind === "cafe" ? raw.cafe_name : raw.roastery_name) || "",
    manager_full_name: raw.manager_full_name || "",
    phone: raw.phone || "",
    city: raw.city || "",
    status: raw.status || "pending",
    applicant: raw.applicant || null,
    reviewed_by: raw.reviewed_by || null,
    reviewed_at: raw.reviewed_at || null,
    decision_reason: raw.decision_reason || "",
    created_at: raw.created_at || "",
    cafe: raw.cafe ?? null,
    roastery: raw.roastery ?? null,
    cafe_slug: raw.cafe_slug || null,
    roastery_slug: raw.roastery_slug || null
  };
}

/** Latest request of each kind for the signed-in user. */
export async function fetchMyPartnershipRequests(): Promise<PartnershipRequest[]> {
  if (!getBackendAuthSession()) return [];
  const kinds: PartnershipKind[] = ["cafe", "roastery"];
  const rows = await Promise.all(kinds.map(async kind => {
    try {
      const payload = await cafeApiJson<{ has_request: boolean; request: RawPartnershipRequest | null }>(
        `${USER_BASE[kind]}me/`
      );
      return payload.has_request && payload.request ? normalize(kind, payload.request) : null;
    } catch {
      return null;
    }
  }));
  return rows.filter((row): row is PartnershipRequest => Boolean(row))
    .sort((a, b) => (b.created_at || "").localeCompare(a.created_at || ""));
}

export async function submitPartnershipRequest(
  kind: PartnershipKind,
  input: { businessName: string; managerName: string; phone: string; city: string }
): Promise<{ request_id: number; status: PartnershipStatus; detail: string }> {
  const body = kind === "cafe"
    ? { cafe_name: input.businessName, manager_full_name: input.managerName, phone: input.phone, city: input.city }
    : { roastery_name: input.businessName, manager_full_name: input.managerName, phone: input.phone, city: input.city };
  const result = await cafeApiMutation<{ request_id: number; status: PartnershipStatus; detail: string }>(
    USER_BASE[kind],
    "POST",
    body,
    "ثبت درخواست انجام نشد. دوباره تلاش کن."
  );
  announce();
  return result;
}

/** Admin list of cafe or roastery partnership requests. */
export async function fetchAdminPartnershipRequests(kind?: PartnershipKind): Promise<PartnershipRequest[]> {
  const kinds: PartnershipKind[] = kind ? [kind] : ["cafe", "roastery"];
  const groups = await Promise.all(kinds.map(async item =>
    (await cafeApiGetAll<RawPartnershipRequest>(ADMIN_BASE[item])).map(row => normalize(item, row))
  ));
  return groups.flat().sort((a, b) => (b.created_at || "").localeCompare(a.created_at || ""));
}

/** Admin approve/reject; the backend takes no input and picks the user from the request. */
export async function decidePartnershipRequest(
  kind: PartnershipKind,
  id: number,
  action: "approve" | "reject"
): Promise<PartnershipRequest> {
  const raw = await cafeApiMutation<RawPartnershipRequest>(
    `${ADMIN_BASE[kind]}${id}/${action}/`,
    "POST",
    {},
    action === "approve" ? "تأیید درخواست ناموفق بود." : "رد درخواست ناموفق بود."
  );
  announce();
  return normalize(kind, raw);
}

/** Panel path for an approved request; a cafe opens its owner portal with slug and username. */
export function panelHrefFor(request: PartnershipRequest): string {
  if (request.kind === "cafe") {
    if (request.cafe_slug && request.applicant) {
      return `/${encodeURIComponent(request.cafe_slug)}/${encodeURIComponent(request.applicant)}`;
    }
    return "/cafe";
  }
  return "/roastery";
}
