# ShadCN First: Check the Registry Before Building Any Component

Before implementing ANY UI component, you MUST check whether shadcn provides it. Hand-writing a component that shadcn already ships is forbidden.

## The Rule

For every component you are about to create (dialogs, sheets, drawers, accordions, menus, tabs, tooltips, popovers, forms, tables, buttons, inputs, and anything similar):

1. Search the shadcn registry FIRST, before writing any JSX or CSS. Use the shadcn MCP (`search_items_in_registries`, `view_items_in_registries`, `get_item_examples_from_registries`) or `pnpm dlx shadcn@latest view @shadcn`.
2. If shadcn provides the component (or a close base), add it through the CLI: `pnpm dlx shadcn@latest add @shadcn/<component>`. Never hand-copy or hand-write the source.
3. Only hand-author a component when the registry has nothing suitable. In that case, state explicitly that you checked the registry and it was not available.

## Required Workflow

1. Identify the component you need.
2. Check the registry (MCP or CLI).
3. Add via the shadcn CLI if it exists.
4. Adapt the generated file only as the workspace stack requires (for example, swapping Lucide icon imports for Phosphor per the frontend stack rule). Keep the shadcn component body intact.
5. Compose your feature from the registry component rather than re-implementing its internals.

## Why

The registry components are accessible, themeable, and consistent with the rest of the system. Re-implementing them by hand fragments the design system, drops accessibility behavior, and creates drift from upstream fixes.
