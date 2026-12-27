import { useEffect, useState } from "react";
import { Platform } from "react-native";
import * as SecureStore from "expo-secure-store";
import { request } from "./data";

const projectId = process.env.EXPO_PUBLIC_EAS_PROJECT_ID;
const available =
  !!projectId &&
  ((Platform.OS === "android" && process.env.EXPO_PUBLIC_PUSH_ANDROID === "true") ||
    (Platform.OS === "ios" && process.env.EXPO_PUBLIC_PUSH_IOS === "true"));
const key = "backsy.remote";
type Device = { owner: string; token: string };

async function saved(): Promise<Device | null> {
  const raw = await SecureStore.getItemAsync(key);
  return raw ? JSON.parse(raw) : null;
}

async function register(token: string, enabled: boolean) {
  await request("/push/device", { token, enabled });
}

export function useRemoteAlerts(owner: string) {
  const [active, setActive] = useState("");
  const [problem, setProblem] = useState("");
  useEffect(() => {
    if (!owner || !available) return;
    let cancelled = false;
    async function renew() {
      const device = await saved();
      if (cancelled || device?.owner !== owner) return;
      setActive(owner);
      const n = await import("expo-notifications");
      if (!(await n.getPermissionsAsync()).granted) {
        if (!cancelled) await disable();
        return;
      }
      const { data } = await n.getExpoPushTokenAsync({ projectId });
      if (cancelled) return;
      if (data !== device.token) await register(device.token, false);
      if (cancelled) return;
      await register(data, true);
      if (!cancelled)
        await SecureStore.setItemAsync(key, JSON.stringify({ owner, token: data }));
    }
    renew().catch(() => {
      if (!cancelled) setProblem("Couldn’t renew alerts. Check Gmail and reconnect alerts.");
    });
    return () => { cancelled = true; };

    async function disable() {
      const device = await saved();
      if (device?.owner !== owner || cancelled) return;
      await register(device.token, false);
      if (!cancelled) {
        await SecureStore.deleteItemAsync(key);
        setActive("");
      }
    }
  }, [owner]);

  async function disable() {
    if (!available) return;
    const device = await saved();
    if (device?.owner === owner) {
      await register(device.token, false);
      await SecureStore.deleteItemAsync(key);
    }
    setActive("");
    setProblem("");
  }

  async function toggle() {
    if (active === owner) return disable();
    const n = await import("expo-notifications");
    if (Platform.OS === "android")
      await n.setNotificationChannelAsync("default", {
        name: "Refund activity", importance: n.AndroidImportance.DEFAULT,
      });
    if (!(await n.requestPermissionsAsync()).granted)
      throw Error("Allow notifications in device settings to get alerts.");
    const { data } = await n.getExpoPushTokenAsync({ projectId });
    await register(data, true);
    await SecureStore.setItemAsync(key, JSON.stringify({ owner, token: data }));
    setActive(owner);
    setProblem("");
  }
  async function signOut() {
    if (!available) return;
    await Promise.race([
      disable().catch(() => undefined),
      new Promise((resolve) => setTimeout(resolve, 2000)),
    ]);
  }
  return { available, enabled: active === owner, problem, toggle, signOut };
}
