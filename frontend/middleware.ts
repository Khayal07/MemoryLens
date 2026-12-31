import { ipAddress } from "@vercel/functions/headers";
import { next } from "@vercel/functions/middleware";

declare const process: { env: Record<string, string | undefined> };

export const config = { matcher: "/api/:path*", runtime: "nodejs" };

/** Vercel runs this before it passes a request on to the API ("rewrites" in vercel.json). The
 *  API only sees this project as the caller, so the visitor's address goes along, and the
 *  secret proves that it comes from here. Whatever a visitor sends in these two is replaced. */
export default function middleware(request: Request): Response {
  const headers = new Headers(request.headers);
  headers.set("x-visitor-ip", ipAddress(request) ?? "");
  headers.set("x-origin-secret", process.env.ORIGIN_SECRET ?? "");
  return next({ request: { headers } });
}
