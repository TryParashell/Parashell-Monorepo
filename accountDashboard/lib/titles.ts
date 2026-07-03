export const TITLES = ["Mr", "Mrs", "Ms", "Mx", "Dr"] as const;

export type Title = (typeof TITLES)[number];

export function isValidTitle(value: string): value is Title {
  return (TITLES as readonly string[]).includes(value);
}
