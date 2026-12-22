import {
  buildCoffeeAuthSession,
  saveCoffeeAuthSession
} from "./coffeeMarketIdentity";
import {
  backendResendRegistration,
  backendVerifyRegistration
} from "./cafeApiClient";

// Registration is the only flow that needs an SMS code: the backend issues a
// challenge on POST /auth/register/ and creates the account only after
// POST /auth/register/verify/. Logins with username/password receive tokens
// directly, so they no longer pass through /verify-otp.

export type RegistrationVerification = {
  challengeId: string;
  destination: "coffee-market";
  returnTo: string;
  username: string;
  fullName: string;
  phone: string;
  email?: string;
  maskedDestination: string;
  expiresIn: number;
  createdAt: string;
};

const REGISTRATION_KEY = "rinna-registration-challenge-v1";
const CAFE_ACCESS_KEY = "rinna-cafe-portal-access-v1";
const ROASTERY_ACCESS_KEY = "rinna-roastery-demo-access-v1";

const safeReturnTo = (value: string) =>
  value.startsWith("/") && !value.startsWith("//") && !value.includes("\\") ? value : "/";

export function beginRegistrationVerification(input: Omit<RegistrationVerification, "createdAt">) {
  const challenge: RegistrationVerification = {
    ...input,
    returnTo: safeReturnTo(input.returnTo),
    createdAt: new Date().toISOString()
  };
  sessionStorage.setItem(REGISTRATION_KEY, JSON.stringify(challenge));
}

export function getRegistrationChallenge(): RegistrationVerification | null {
  try {
    const raw = sessionStorage.getItem(REGISTRATION_KEY);
    if (!raw) return null;
    const challenge = JSON.parse(raw) as RegistrationVerification;
    return challenge?.challengeId ? challenge : null;
  } catch {
    return null;
  }
}

export function clearRegistrationChallenge() {
  sessionStorage.removeItem(REGISTRATION_KEY);
}

/** Sends the code to the backend and, on success, stores the backend and coffee sessions. */
export async function verifyRegistrationCode(inputCode: string): Promise<{ returnTo: string }> {
  const challenge = getRegistrationChallenge();
  if (!challenge) throw new Error("درخواست ثبت‌نام فعالی پیدا نشد. دوباره ثبت‌نام کن.");
  const code = inputCode.replace(/[۰-۹]/g, digit => String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit)))
    .replace(/[٠-٩]/g, digit => String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)))
    .replace(/\D/g, "");
  // backendVerifyRegistration stores the JWT pair and throws the server's message on failure.
  const result = await backendVerifyRegistration(challenge.challengeId, code);
  const session = buildCoffeeAuthSession("buyer", result.user, {
    username: challenge.username,
    fullName: challenge.fullName,
    phone: challenge.phone
  });
  if (challenge.email) session.email = challenge.email;
  saveCoffeeAuthSession(session);
  clearRegistrationChallenge();
  return { returnTo: challenge.returnTo };
}

export async function resendRegistrationCode(): Promise<RegistrationVerification> {
  const challenge = getRegistrationChallenge();
  if (!challenge) throw new Error("درخواست ثبت‌نام فعالی پیدا نشد. دوباره ثبت‌نام کن.");
  const next = await backendResendRegistration(challenge.challengeId);
  const updated: RegistrationVerification = {
    ...challenge,
    maskedDestination: next.masked_destination || challenge.maskedDestination,
    expiresIn: next.expires_in || challenge.expiresIn,
    createdAt: new Date().toISOString()
  };
  sessionStorage.setItem(REGISTRATION_KEY, JSON.stringify(updated));
  return updated;
}

export function grantCafePortalAccess(slug: string, username: string, role: "owner" | "staff") {
  localStorage.setItem(CAFE_ACCESS_KEY, JSON.stringify({ slug, username, role }));
}

export function clearCafePortalAccess(slug: string, username: string) {
  try {
    const access = JSON.parse(localStorage.getItem(CAFE_ACCESS_KEY) || "null") as { slug?: string; username?: string } | null;
    if (access && access.slug === slug && access.username === username) localStorage.removeItem(CAFE_ACCESS_KEY);
  } catch {
    localStorage.removeItem(CAFE_ACCESS_KEY);
  }
}

export function grantRoasteryAccess(username: string) {
  localStorage.setItem(ROASTERY_ACCESS_KEY, JSON.stringify({
    username,
    verifiedAt: new Date().toISOString()
  }));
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
