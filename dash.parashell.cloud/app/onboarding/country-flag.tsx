import * as Flags from "country-flag-icons/react/3x2";

export function CountryFlag({ code, title }: { code: string; title?: string }) {
  const Flag = Flags[code.toUpperCase() as keyof typeof Flags];

  if (!Flag) {
    return <span className="h-4 w-6 shrink-0" aria-hidden="true" />;
  }

  return <Flag title={title} className="h-4 w-6 shrink-0" />;
}
