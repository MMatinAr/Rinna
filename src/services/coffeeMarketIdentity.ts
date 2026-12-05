import { readCafeAccounts } from "../data/cafeOnboarding";

export type CoffeeAccountRole = "buyer" | "cafe-owner";
export type CoffeeAuthSession = {
  role: CoffeeAccountRole;
  accountId: string;
  username: string;
  fullName: string;
  phone?: string;
  cafeSlug?: string;
  cafeName?: string;
  signedInAt: string;
};
type BuyerAccount = { id:string; username:string; fullName:string; phone:string; salt:string; passwordHash:string; createdAt:string };
const SESSION_KEY="rinna-coffee-auth-session-v1";
const BUYERS_KEY="rinna-coffee-buyer-accounts-v1";
const normalizeDigits=(value:string)=>value.replace(/[۰-۹]/g,digit=>String("۰۱۲۳۴۵۶۷۸۹".indexOf(digit))).replace(/[٠-٩]/g,digit=>String("٠١٢٣٤٥٦٧٨٩".indexOf(digit)));

function read<T>(key:string,fallback:T):T{try{const raw=localStorage.getItem(key);return raw?JSON.parse(raw) as T:fallback;}catch{return fallback;}}
function write<T>(key:string,value:T){localStorage.setItem(key,JSON.stringify(value));}
function bytesToHex(bytes:ArrayBufferLike){return Array.from(new Uint8Array(bytes),b=>b.toString(16).padStart(2,"0")).join("");}
async function hashPassword(password:string,salt:string){
  if(!globalThis.crypto?.subtle)throw new Error("مرورگر شما از رمزنگاری امن پشتیبانی نمی‌کند.");
  const key=await crypto.subtle.importKey("raw",new TextEncoder().encode(password),"PBKDF2",false,["deriveBits"]);
  const bits=await crypto.subtle.deriveBits({name:"PBKDF2",salt:new TextEncoder().encode(salt),iterations:120000,hash:"SHA-256"},key,256);
  return bytesToHex(bits);
}
export function saveCoffeeAuthSession(session:CoffeeAuthSession){write(SESSION_KEY,session);window.dispatchEvent(new CustomEvent("rinna:coffee-auth-updated"));}
export function clearCoffeeAuthSession(){localStorage.removeItem(SESSION_KEY);window.dispatchEvent(new CustomEvent("rinna:coffee-auth-updated"));}
export function getCoffeeAuthSession():CoffeeAuthSession|null{
  const session=read<CoffeeAuthSession|null>(SESSION_KEY,null);
  if(!session)return null;
  if(session.role==="cafe-owner"){
    const account=readCafeAccounts().find(item=>item.id===session.accountId&&item.slug===session.cafeSlug&&item.username===session.username&&item.active&&item.verified);
    if(!account){clearCoffeeAuthSession();return null;}
    return {...session,cafeName:account.cafeName,fullName:account.ownerName,phone:account.phone};
  }
  return session.role==="buyer"?session:null;
}
export async function registerCoffeeBuyer(input:{username:string;password:string;fullName:string;phone:string}):Promise<CoffeeAuthSession>{
  const username=input.username.trim().toLowerCase();
  if(!/^[a-z0-9._-]{3,24}$/.test(username))throw new Error("نام کاربری باید ۳ تا ۲۴ نویسه و شامل حروف انگلیسی یا عدد باشد.");
  if(input.password.length<8)throw new Error("رمز عبور باید حداقل ۸ کاراکتر باشد.");
  if(input.fullName.trim().length<3)throw new Error("نام و نام خانوادگی را کامل وارد کن.");
  const normalizedPhone=normalizeDigits(input.phone).replace(/[\s-]/g,"");
  if(!/^09\d{9}$/.test(normalizedPhone))throw new Error("شماره موبایل معتبر وارد کن.");
  const buyers=read<BuyerAccount[]>(BUYERS_KEY,[]);
  if(buyers.some(item=>item.username===username))throw new Error("این نام کاربری قبلاً ثبت شده است.");
  const salt=bytesToHex(crypto.getRandomValues(new Uint8Array(16)).buffer);
  const account:BuyerAccount={id:"BUY-"+Date.now().toString(36),username,fullName:input.fullName.trim(),phone:normalizedPhone,salt,passwordHash:await hashPassword(input.password,salt),createdAt:new Date().toISOString()};
  write(BUYERS_KEY,[account,...buyers]);
  const session:CoffeeAuthSession={role:"buyer",accountId:account.id,username,fullName:account.fullName,phone:account.phone,signedInAt:new Date().toISOString()};
  saveCoffeeAuthSession(session);return session;
}
export async function loginCoffeeAccount(input:{role:CoffeeAccountRole;username:string;password:string}):Promise<CoffeeAuthSession>{
  const username=input.username.trim().toLowerCase();
  if(input.role==="cafe-owner"){
    const account=readCafeAccounts().find(item=>item.username.toLowerCase()===username&&item.password===input.password&&item.active);
    if(!account)throw new Error("نام کاربری یا رمز عبور صاحب کافه اشتباه است.");
    if(!account.verified)throw new Error("حساب کافه پیدا شد، اما احراز هویت هنوز تأیید نشده است. ابتدا از مسیر اختصاصی کافه وارد شو: /"+account.slug+"/"+account.username);
    const session:CoffeeAuthSession={role:"cafe-owner",accountId:account.id,username:account.username,fullName:account.ownerName,phone:account.phone,cafeSlug:account.slug,cafeName:account.cafeName,signedInAt:new Date().toISOString()};
    saveCoffeeAuthSession(session);return session;
  }
  const account=read<BuyerAccount[]>(BUYERS_KEY,[]).find(item=>item.username===username);
  if(!account||await hashPassword(input.password,account.salt)!==account.passwordHash)throw new Error("نام کاربری یا رمز عبور اشتباه است.");
  const session:CoffeeAuthSession={role:"buyer",accountId:account.id,username:account.username,fullName:account.fullName,phone:account.phone,signedInAt:new Date().toISOString()};
  saveCoffeeAuthSession(session);return session;
}
