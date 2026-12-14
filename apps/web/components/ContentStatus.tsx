"use client";
import labels from "../generated/status-labels.json";
import { useSite } from "../runtime/context";

export function Status({ value }: { value: string }) {
  const { locale } = useSite();
  const names: Record<string, string> = labels[locale];
  return (
    <span className="hh-meta">
      {Object.hasOwn(names, value) ? names[value] : value}
    </span>
  );
}
