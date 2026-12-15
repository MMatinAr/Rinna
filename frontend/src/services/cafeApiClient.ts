const AUTH_KEY = "rinna-backend-auth-v1";
export type BackendAuthSession = { access: string; refresh: string; savedAt?: string };
const rawBase = import.meta.env.VITE_API_BASE_URL || "";
const noTrailingSlash = rawBase.endsWith("/") ? rawBase.slice(0, -1) : rawBase;
export const cafeApiBase = noTrailingSlash.endsWith("/api/v1") ? noTrailingSlash.slice(0, -7) : noTrailingSlash;
export const cafeApiUrl = (path: string) => `${cafeApiBase}${path.startsWith("/") ? path : `/${path}`}`;

export function saveBackendAuthSession(session: BackendAuthSession) {
  localStorage.setItem(AUTH_KEY, JSON.stringify({ ...session, savedAt: new Date().toISOString() }));
}
export function getBackendAuthSession(): BackendAuthSession | null {
  try {
    const value = JSON.parse(localStorage.getItem(AUTH_KEY) || "null") as BackendAuthSession | null;
    return value?.access && value?.refresh ? value : null;
  } catch { return null; }
}
export function clearBackendAuthSession() { localStorage.removeItem(AUTH_KEY); }

async function refreshAccessToken(session: BackendAuthSession): Promise<BackendAuthSession | null> {
  try {
    const response = await fetch(cafeApiUrl("/auth/refresh/"), {
      method:"POST", credentials:"include",
      headers:{"Content-Type":"application/json",Accept:"application/json"},
      body:JSON.stringify({refresh:session.refresh})
    });
    if(!response.ok)return null;
    const data=await response.json() as {access?:string;refresh?:string};
    if(!data.access)return null;
    const next={access:data.access,refresh:data.refresh||session.refresh};
    saveBackendAuthSession(next);
    return next;
  } catch { return null; }
}

export async function cafeApiFetch(path:string,init:RequestInit={}):Promise<Response> {
  let session=getBackendAuthSession();
  const send=(access?:string)=>{
    const headers=new Headers(init.headers||{});
    headers.set("Accept",headers.get("Accept")||"application/json");
    if(access)headers.set("Authorization",`Bearer ${access}`);
    return fetch(cafeApiUrl(path),{...init,headers,credentials:"include"});
  };
  let response=await send(session?.access);
  if(response.status===401&&session?.refresh){
    const refreshed=await refreshAccessToken(session);
    if(refreshed){session=refreshed;response=await send(session.access);}
  }
  return response;
}

export async function cafeApiGetAll<T>(path:string):Promise<T[]> {
  const rows:T[]=[];
  const visited=new Set<string>();
  let current=path;
  while(current&&!visited.has(current)){
    visited.add(current);
    const response=await cafeApiFetch(current);
    if(!response.ok)throw new Error(`درخواست فهرست سرور ناموفق بود (${response.status}).`);
    const payload=await response.json();
    if(Array.isArray(payload)){rows.push(...payload as T[]);break;}
    if(Array.isArray(payload.results))rows.push(...payload.results as T[]);
    if(!payload.next)break;
    const currentUrl=cafeApiUrl(current);
    const baseUrl=currentUrl.startsWith("http")?currentUrl:window.location.origin+currentUrl;
    const nextUrl=new URL(payload.next,baseUrl);
    let nextPath=nextUrl.pathname+nextUrl.search;
    if(nextPath.startsWith("/api/v1/"))nextPath=nextPath.slice(7);
    current=nextPath;
  }
  return rows;
}
