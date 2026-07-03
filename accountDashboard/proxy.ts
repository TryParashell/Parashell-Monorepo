import { authkitProxy } from "@workos-inc/authkit-nextjs";

const redirectUri =
  process.env.NEXT_PUBLIC_WORKOS_REDIRECT_URI ||
  (process.env.APP_URL
    ? `${process.env.APP_URL.replace(/\/+$/, "")}/callback`
    : "");

export default authkitProxy({
  redirectUri,
  middlewareAuth: {
    enabled: true,
    unauthenticatedPaths: [
      "/api/account",
      "/api/mecontrol",
      "/api/stripe/webhook",
    ],
  },
});

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
