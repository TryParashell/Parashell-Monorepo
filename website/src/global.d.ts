declare module "*.md?raw" {
  const content: string
  export default content
}

declare const process: {
  env: Record<string, string | undefined>
}
