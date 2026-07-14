import { CompletionsTable } from "@/components/completions-table";

export default function CompletionsPage() {
  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Completions</h1>
        <p className="text-sm text-muted-foreground mt-1">
          Review your chat completions and usage across models.
        </p>
      </div>
      <CompletionsTable />
    </div>
  );
}
