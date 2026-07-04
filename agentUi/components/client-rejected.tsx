export function ClientRejected() {
  return (
    <div className="flex h-svh w-full items-center justify-center bg-background px-6">
      <div className="flex max-w-sm flex-col items-center gap-3 text-center">
        <div
          aria-hidden
          className="flex size-12 items-center justify-center rounded-full border border-[var(--ps-error)]/40 bg-[var(--ps-error)]/10"
        >
          <svg
            viewBox="0 0 24 24"
            className="size-6 text-[var(--ps-error)]"
            fill="none"
            stroke="currentColor"
            strokeWidth={2}
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <circle cx="12" cy="12" r="9" />
            <path d="m15 9-6 6" />
            <path d="m9 9 6 6" />
          </svg>
        </div>
        <h1 className="text-base font-semibold text-foreground">
          Client not accepted
        </h1>
        <p className="text-sm text-muted-foreground">
          This interface should only be accessed through the Parashell embedded
          loader.
        </p>
      </div>
    </div>
  )
}
