declare module "*.md?raw" {
  const content: string;
  export default content;
}

declare const process: {
  env: Record<string, string | undefined>;
};

interface ImportMetaEnv {
  readonly VITE_POSTHOG_KEY?: string;
  readonly VITE_POSTHOG_HOST?: string;
}
