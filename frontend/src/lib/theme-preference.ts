"use client";

import { useSyncExternalStore } from "react";

const key = "leadrank-theme";
const listeners = new Set<() => void>();
let preference: boolean | undefined;

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function readPreference() {
  if (preference !== undefined) return preference;
  try {
    return localStorage.getItem(key) === "dark";
  } catch {
    return false;
  }
}

export function useThemePreference() {
  const dark = useSyncExternalStore(subscribe, readPreference, () => false);
  function toggle() {
    preference = !readPreference();
    try {
      localStorage.setItem(key, preference ? "dark" : "light");
    } catch {
      // The current page can still change theme when storage is unavailable.
    }
    listeners.forEach((listener) => listener());
  }
  return [dark, toggle] as const;
}
