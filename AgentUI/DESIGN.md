# Design System

The visual language for AgentUI. A dark, high-contrast workspace palette derived from a 3D-application UI (viewport, dock widgets, sketcher, output window). Accent 1 (`#4AA5FF`) is the primary accent.

## CSS Variable Map

Drop these into your global stylesheet (`:root`) and reference them everywhere instead of hardcoding hex values.

```css
:root {
  --bg: #191919;
  --surface: #1F1F1F;
  --surface-alt: #232323;
  --elevated: #2D2D2D;
  --border: #080808;
  --border-strong: #646464;
  --text: #FFFFFF;
  --text-muted: #737373;
  --accent: #4AA5FF;
  --selection: #35A047;
  --hover: #323232;
}
```

> The accent can be pulled at runtime from `Themes/ThemeAccentColor1` to respect user customization. `#4AA5FF` is the shipped default.

## Backgrounds

| Color | Hex | Usage |
| --- | --- | --- |
| Primary background | `#191919` | Main window, dock widgets, input fields |
| 3D viewport background / active tab | `#1F1F1F` | Canvas / content area |
| Inactive tab | `#171717` | Slightly recessed background |
| Disabled background | `#151515` | Disabled surfaces |
| Menu background | `#141414` | Menus |
| Tab bar background | `#080808` | Tab bar / darkest border |
| Alternate row background | `#232323` | Zebra rows, button bottom gradient |
| Dialog background | `#2D2D2D` | Dialogs, button top gradient, grid lines |
| Groupbox background | `#323232` | Groupbox surface, general hover background |
| Groupbox border | `#3C3C3C` | Groupbox border |

## Borders & Separators

| Color | Hex | Usage |
| --- | --- | --- |
| General border | `#080808` | Default borders |
| Subtle raised border | `#3C3C3C` | Subtle raised edges |
| Strong border | `#646464` | Strong border, checked tool button outline |
| Border hover | `#FFFFFF` | High-contrast hover border |

## Text

| Color | Hex | Usage |
| --- | --- | --- |
| Primary foreground | `#FFFFFF` | Primary text |
| Disabled text | `#737373` | Disabled / muted text |
| Links | `#0095FF` | Links / URLs |

## Accents

Three theme accents. Accent 1 is the primary accent used for buttons, focus, and highlights.

| Color | Hex | Usage |
| --- | --- | --- |
| Accent 1 (primary, blue) | `#4AA5FF` | Buttons, focus, highlights |
| Accent 2 (purple) | `#B477FF` | Secondary accent |
| Accent 3 (muted blue) | `#557BB6` | Tertiary accent |
| Accent background | `#366DA3` | Accent blended onto surface |
| Accent hover background | `#39546F` | Accent hover surface |
| Text selection background | `#25527F` | Selected text |

## Selection & Hover

From the 3D view and tree controls.

| Color | Hex | Usage |
| --- | --- | --- |
| Selection / active item (green) | `#35A047` | Selection / active item |
| Hover highlight (blue) | `#246EAB` | Hover highlight |

## Semantic / Status

From the Sketcher and output window. Use these for toasts, validation states, and log levels.

| Color | Hex | Usage |
| --- | --- | --- |
| Success (green) | `#8CFF5B` | Success / fully constrained |
| Error (red) | `#FC6C6C` | Error / conflict |
| Failure (light red) | `#FF9090` | Failure |
| Warning (orange) | `#FF945F` | Warning |
| Caution (orange) | `#FFA256` | Caution / redundant |
| Info (light blue) | `#77CBFF` | Informational |
| Log error (salmon) | `#FD7C62` | Log-level error |
