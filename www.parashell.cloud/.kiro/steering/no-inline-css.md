# No Inline CSS

All styling lives in CSS, not scattered inline across markup. This applies to every frontend file in the workspace.

## Forbidden

- Inline `style={{ ... }}` attributes on any element.
- Tailwind arbitrary-value hacks used to inject CSS, e.g. `[--shell-max:64rem]`, `[mask-image:...]`, `w-[1234px]`, `bg-[#abc123]`, or any `[...]` bracket utility that encodes a raw CSS value or custom property override.
- Defining or overriding CSS custom properties (`--foo`) from JSX class strings.
- Hand-rolled `<style>` tags inside components.

## Required

- Put shared values, layout primitives, and design tokens in `src/app/globals.css` (custom properties, `@theme`, `@utility`, `@layer` rules).
- When a utility needs to vary, change its definition or its CSS variable default in `globals.css` rather than overriding it inline at the call site.
- In markup, use only named Tailwind utility classes and the project's own `@utility` classes (e.g. `shell`, `shell-narrow`). No bracket values.
- If a one-off value is genuinely needed, add a named utility or token in `globals.css` and reference it by name.

## Why

Styling decisions stay centralized, themeable, and reviewable in one place. Inline values fork the design system, bypass the token layer, and make global changes impossible.
