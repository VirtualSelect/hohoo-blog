"use client";
import { useSite } from "./context";
import dictionary from "../generated/client-messages.json";
import type { Locale, Messages } from "../lib/site-types";
type Values = Readonly<Record<string, string | number>>;
type Message = { id: string; message?: string };
// Only the components using translated keys import this module. The personal
// homepage uses inline labels and doesn't need the dictionary on first paint.
export function translateFor(
  locale: Locale,
  { id, message }: Message,
  values: Values = {},
) {
  const messages: Messages = dictionary[locale];
  return String(messages[id]?.message || message || id).replace(
    /\{(\w+)\}/g,
    (all: string, key: string) => String(values[key] ?? all),
  );
}
export function translate(message: Message, values: Values = {}) {
  return translateFor(useSite().locale, message, values);
}
export default function Translate({
  id,
  children,
  values,
}: {
  id: string;
  children?: string;
  values?: Values;
}) {
  return translate({ id, message: children }, values);
}
