import React, { createContext, useContext, useState, useEffect } from "react";
import { Platform } from "react-native";
import * as Store from "expo-secure-store";

const key = "refundradar.typeface";
const classic: Record<number, string> = {
  400: "Inter_400Regular",
  500: "Inter_500Medium",
  600: "Inter_600SemiBold",
  700: "Inter_700Bold",
};
const hand: Record<number, string> = {
  400: "PlaypenSans_400Regular",
  500: "PlaypenSans_500Medium",
  600: "PlaypenSans_600SemiBold",
  700: "PlaypenSans_700Bold",
};
const Typeface = createContext({
  fonts: classic,
  handwritten: false,
  choose: (_value: boolean) => {},
});

export function Typography({ children }: { children: React.ReactNode }) {
  const [handwritten, set] = useState(false);
  useEffect(() => {
    let active = true;
    async function restore() {
      const value =
        Platform.OS === "web"
          ? localStorage.getItem(key)
          : await Store.getItemAsync(key);
      if (active) set(value === "hand");
    }
    restore().catch(() => {});
    return () => {
      active = false;
    };
  }, []);
  function choose(next: boolean) {
    set(next);
    const value = next ? "hand" : "classic";
    if (Platform.OS === "web") {
      try {
        localStorage.setItem(key, value);
      } catch {
        /* Session-only in restricted browsers. */
      }
    } else Store.setItemAsync(key, value).catch(() => {});
  }
  return (
    <Typeface.Provider
      value={{ handwritten, choose, fonts: handwritten ? hand : classic }}
    >
      {children}
    </Typeface.Provider>
  );
}
export function useTypography() {
  return useContext(Typeface);
}
