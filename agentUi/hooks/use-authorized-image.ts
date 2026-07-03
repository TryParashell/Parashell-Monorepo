import * as React from "react";

import { useAuthStore } from "@/lib/auth/auth-store";

export function useAuthorizedImage(src: string | null): string | null {
  const [objectUrl, setObjectUrl] = React.useState<string | null>(null);

  React.useEffect(() => {
    if (!src) {
      setObjectUrl(null);
      return;
    }

    let active = true;
    let created: string | null = null;

    const token = useAuthStore.getState().getAccessToken();
    const headers: Record<string, string> = {};
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }

    fetch(src, { headers, cache: "no-store" })
      .then(async (res) => {
        if (!res.ok) {
          throw new Error(`Request failed with status ${res.status}`);
        }
        return res.blob();
      })
      .then((blob) => {
        if (!active) {
          return;
        }
        created = URL.createObjectURL(blob);
        setObjectUrl(created);
      })
      .catch(() => {
        if (active) {
          setObjectUrl(null);
        }
      });

    return () => {
      active = false;
      if (created) {
        URL.revokeObjectURL(created);
      }
    };
  }, [src]);

  return objectUrl;
}
