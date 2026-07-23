import type { Locale } from "~/lib/language";
import { dict as en } from "~/i18n/en";
import { dict as zh } from "~/i18n/zh";
import { dict as zht } from "~/i18n/zht";
import { dict as ko } from "~/i18n/ko";
import { dict as de } from "~/i18n/de";
import { dict as es } from "~/i18n/es";
import { dict as fr } from "~/i18n/fr";
import { dict as it } from "~/i18n/it";
import { dict as da } from "~/i18n/da";
import { dict as ja } from "~/i18n/ja";
import { dict as pl } from "~/i18n/pl";
import { dict as ru } from "~/i18n/ru";
import { dict as uk } from "~/i18n/uk";
import { dict as ar } from "~/i18n/ar";
import { dict as no } from "~/i18n/no";
import { dict as br } from "~/i18n/br";
import { dict as th } from "~/i18n/th";
import { dict as tr } from "~/i18n/tr";

export type Key = keyof typeof en;
export type Dict = Record<Key, string>;

const dicts = {
  en,
  zh,
  zht,
  ko,
  de,
  es,
  fr,
  it,
  da,
  ja,
  pl,
  ru,
  uk,
  ar,
  no,
  br,
  th,
  tr,
} satisfies Record<Locale, Dict>;

export function i18n(locale: Locale): Dict {
  return dicts[locale] ?? dicts.en;
}
