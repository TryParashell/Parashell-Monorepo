import { Cpu } from "lucide-react";
import { cn } from "@/lib/utils";
import { ClaudeLogo, OpenAILogo, GeminiLogo } from "@/components/logos";
import { modelProvider } from "@/lib/model-format";

export function ModelLogo({
  model,
  className,
}: {
  model: string;
  className?: string;
}) {
  const key = modelProvider(model).toLowerCase();
  const logoClassName = cn("size-4 shrink-0", className);

  if (key.includes("openai") || key.includes("gpt")) {
    return <OpenAILogo className={logoClassName} />;
  }
  if (key.includes("anthropic") || key.includes("claude")) {
    return <ClaudeLogo className={logoClassName} />;
  }
  if (key.includes("google") || key.includes("gemini")) {
    return <GeminiLogo className={logoClassName} />;
  }
  return (
    <Cpu className={cn("size-4 shrink-0 text-muted-foreground", className)} />
  );
}
