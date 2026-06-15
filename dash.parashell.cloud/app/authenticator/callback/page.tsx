import { withAuth } from "@workos-inc/authkit-nextjs";
import { ConsentForm } from "./consent-form";

export default async function AuthenticatorCallbackPage({
  searchParams,
}: {
  searchParams: Promise<{ [key: string]: string | string[] | undefined }>;
}) {
  const { user } = await withAuth({ ensureSignedIn: true });
  const params = await searchParams;

  const url = typeof params.url === "string" ? params.url : null;
  const codeChallenge = typeof params.code_challenge === "string" ? params.code_challenge : null;
  const codeChallengeMethod = typeof params.code_challenge_method === "string" ? params.code_challenge_method : "S256";
  const state = typeof params.state === "string" ? params.state : null;

  if (!url) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="w-full max-w-md rounded-lg border border-border bg-card p-8 text-center">
          <h1 className="text-xl font-semibold text-card-foreground">Invalid Request</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            No callback URL was provided. The application that sent you here did not include a valid redirect URL.
          </p>
        </div>
      </div>
    );
  }

  if (!codeChallenge) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="w-full max-w-md rounded-lg border border-border bg-card p-8 text-center">
          <h1 className="text-xl font-semibold text-card-foreground">Invalid Request</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            No PKCE code challenge was provided. The application must use Authorization Code Flow with PKCE.
          </p>
        </div>
      </div>
    );
  }

  let callbackHost: string;
  try {
    callbackHost = new URL(url).host;
  } catch {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="w-full max-w-md rounded-lg border border-border bg-card p-8 text-center">
          <h1 className="text-xl font-semibold text-card-foreground">Invalid Request</h1>
          <p className="mt-2 text-sm text-muted-foreground">
            The callback URL provided is not a valid URL.
          </p>
        </div>
      </div>
    );
  }

  return (
    <ConsentForm
      redirectUri={url}
      codeChallenge={codeChallenge}
      codeChallengeMethod={codeChallengeMethod}
      state={state}
      appHost={callbackHost}
      userEmail={user.email}
    />
  );
}
