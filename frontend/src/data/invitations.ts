import { cafeApiFetch, readApiError } from "../services/cafeApiClient";

export type InvitationTargetType = "business-owner" | "distributor";
export type InvitationStatus = "pending" | "used" | "revoked" | "expired";

export type CreatedInvitation = {
  id: number;
  target_type: InvitationTargetType;
  target_id: string;
  target_name: string;
  role: string;
  status: InvitationStatus;
  max_uses: number;
  use_count: number;
  expires_at: string;
  url: string;
  token: string;
};

export type InvitationLookup = {
  status: InvitationStatus;
  target_type: InvitationTargetType;
  target_name: string;
  role: string;
  expires_at: string;
};

export type InvitationAcceptance = {
  detail: string;
  target_type: InvitationTargetType;
  target_id: string;
  target_name: string;
};

export type InvitationRecord = {
  id: number;
  target_type: InvitationTargetType;
  target_id: string;
  target_name: string;
  role: string;
  status: InvitationStatus;
  max_uses: number;
  use_count: number;
  expires_at: string;
  used_at: string | null;
  revoked_at: string | null;
  created_at: string;
};

export type CreateInvitationInput = {
  targetType: InvitationTargetType;
  targetId: string;
  targetName?: string;
  role?: string;
};

const ROLE_LABELS: Record<string, string> = {
  owner: "مالک",
  sales: "فروش",
  warehouse: "انبار",
  delivery: "ارسال",
  manager: "مدیر",
  business_owner: "صاحب کسب‌وکار",
};

const STATUS_LABELS: Record<InvitationStatus, string> = {
  pending: "فعال",
  used: "استفاده‌شده",
  revoked: "لغوشده",
  expired: "منقضی‌شده",
};

/**
 * Manufacturer invitations live at the backend root (/invitations/...); tokens
 * are minted, hashed, expired and consumed server-side. cafeApiFetch adds the
 * backend JWT and refreshes it on 401.
 */
export async function createInvitation(input: CreateInvitationInput): Promise<CreatedInvitation> {
  const response = await cafeApiFetch("/invitations/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      target_type: input.targetType,
      target_id: input.targetId,
      target_name: input.targetName || "",
      role: input.role || "",
      max_uses: 1,
    }),
  });
  if (!response.ok) throw new Error(await readApiError(response, "ساخت دعوت‌نامه ناموفق بود."));
  return (await response.json()) as CreatedInvitation;
}

/** Lists this manufacturer's invitations. Tokens are hashed server-side, so URLs are never returned here. */
export async function listInvitations(
  params: { targetType?: InvitationTargetType; targetId?: string } = {},
): Promise<InvitationRecord[]> {
  const query = new URLSearchParams();
  if (params.targetType) query.set("target_type", params.targetType);
  if (params.targetId) query.set("target_id", params.targetId);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  const response = await cafeApiFetch(`/invitations/${suffix}`);
  if (!response.ok) throw new Error(await readApiError(response, "دریافت فهرست دعوت‌نامه‌ها ناموفق بود."));
  const payload = (await response.json()) as { results?: InvitationRecord[] } | InvitationRecord[];
  return Array.isArray(payload) ? payload : payload.results ?? [];
}

export async function revokeInvitation(id: number): Promise<void> {
  const response = await cafeApiFetch(`/invitations/${id}/`, { method: "DELETE" });
  if (!response.ok) throw new Error(await readApiError(response, "لغو دعوت‌نامه ناموفق بود."));
}

/** Returns null when the token is not a manufacturer invitation (e.g. a café invite). */
export async function lookupInvitation(token: string): Promise<InvitationLookup | null> {
  const response = await cafeApiFetch(`/invitations/token/${encodeURIComponent(token)}/`);
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(await readApiError(response, "بررسی دعوت‌نامه ناموفق بود."));
  return (await response.json()) as InvitationLookup;
}

export async function acceptInvitation(token: string): Promise<InvitationAcceptance> {
  const response = await cafeApiFetch(`/invitations/token/${encodeURIComponent(token)}/accept/`, {
    method: "POST",
  });
  if (!response.ok) throw new Error(await readApiError(response, "پذیرش دعوت‌نامه ناموفق بود."));
  return (await response.json()) as InvitationAcceptance;
}

export function invitationRoleLabel(role: string, targetType?: InvitationTargetType): string {
  const key = (role || "").trim();
  if (key && ROLE_LABELS[key]) return ROLE_LABELS[key];
  if (targetType === "business-owner") return ROLE_LABELS.business_owner;
  if (targetType === "distributor") return "عضو پخش";
  return key || "عضو";
}

export function invitationStatusLabel(status: InvitationStatus): string {
  return STATUS_LABELS[status] || status;
}
