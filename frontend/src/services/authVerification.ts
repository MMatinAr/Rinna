import { saveCoffeeAuthSession, type CoffeeAuthSession } from "./coffeeMarketIdentity";
import { saveBackendAuthSession, type BackendAuthSession } from "./cafeApiClient";

export type AuthVerificationChallenge = {
  id: string;
  createdAt: string;
  returnTo: string;
  destination: "coffee-market" | "cafe-portal" | "roastery";
  coffeeSession?: CoffeeAuthSession;
  backendAuth?: BackendAuthSession;
  cafePortal?: { slug: string; username: string; role: "owner" | "staff" };
  roasteryUsername?: string;
};

const CHALLENGE_KEY = "rinna-auth-verification-pending-v1";
const CAFE_ACCESS_KEY = "rinna-cafe-portal-access-v1";
const ROASTERY_ACCESS_KEY = "rinna-roastery-demo-access-v1";
const OTP_CHALLENGE_TTL_MS = 5 * 60 * 1000;

const normalizeDigits = (value: string) => value
  .replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
  .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));

export function beginAuthVerification(input: Omit<AuthVerificationChallenge, "id" | "createdAt">) {
  const challenge: AuthVerificationChallenge = {
    ...input,
    id: "OTP-" + Date.now().toString(36),
    createdAt: new Date().toISOString(),
    returnTo: input.returnTo.startsWith("/") && !input.returnTo.startsWith("//") && !input.returnTo.includes("\\") ? input.returnTo : "/"
  };
  sessionStorage.setItem(CHALLENGE_KEY, JSON.stringify(challenge));
}

export function getAuthVerificationChallenge(): AuthVerificationChallenge | null {
  try {
    const raw = sessionStorage.getItem(CHALLENGE_KEY);
    return raw ? JSON.parse(raw) as AuthVerificationChallenge : null;
  } catch {
    return null;
  }
}

export function clearCafePortalAccess(slug: string, username: string) {
  try {
    const access = JSON.parse(localStorage.getItem(CAFE_ACCESS_KEY) || "null") as { slug?: string; username?: string } | null;
    if (access && access.slug === slug && access.username === username) localStorage.removeItem(CAFE_ACCESS_KEY);
  } catch {
    localStorage.removeItem(CAFE_ACCESS_KEY);
  }
}

export function hasCafePortalAccess(slug: string, username: string) {
  try {
    const access = JSON.parse(localStorage.getItem(CAFE_ACCESS_KEY) || "null") as { slug?: string; username?: string } | null;
    return Boolean(access && access.slug === slug && access.username === username);
  } catch {
    return false;
  }
}

export function completeAuthVerification(inputCode: string): { success: boolean; returnTo?: string; reason?: "missing" | "expired" | "invalid" } {
  const code = normalizeDigits(inputCode).replace(/\D/g, "");
  const challenge = getAuthVerificationChallenge();
  if (!challenge) return { success: false, reason: "missing" };
  const createdAt = Date.parse(challenge.createdAt);
  const challengeAge = Date.now() - createdAt;
  if (!Number.isFinite(createdAt) || challengeAge < 0 || challengeAge > OTP_CHALLENGE_TTL_MS) {
    clearAuthVerificationChallenge();
    return { success: false, reason: "expired" };
  }
  if (code !== "1111") return { success: false, reason: "invalid" };

  if (challenge.coffeeSession) saveCoffeeAuthSession(challenge.coffeeSession);
  if (challenge.backendAuth) saveBackendAuthSession(challenge.backendAuth);
  if (challenge.cafePortal) localStorage.setItem(CAFE_ACCESS_KEY, JSON.stringify(challenge.cafePortal));
  if (challenge.destination === "roastery") {
    localStorage.setItem(ROASTERY_ACCESS_KEY, JSON.stringify({
      username: challenge.roasteryUsername || "",
      verifiedAt: new Date().toISOString()
    }));
  }

  sessionStorage.removeItem(CHALLENGE_KEY);
  return { success: true, returnTo: challenge.returnTo };
}

export function hasRoasteryAccess() {
  try {
    const access = JSON.parse(localStorage.getItem(ROASTERY_ACCESS_KEY) || "null") as { username?: string } | null;
    return Boolean(access?.username);
  } catch {
    return false;
  }
}

export function clearRoasteryAccess() {
  localStorage.removeItem(ROASTERY_ACCESS_KEY);
}

export function clearAuthVerificationChallenge() {
  sessionStorage.removeItem(CHALLENGE_KEY);
}
