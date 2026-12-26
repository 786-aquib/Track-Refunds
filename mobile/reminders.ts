import { AppState, Platform } from "react-native";
import { useEffect, useState } from "react";
import * as SecureStore from "expo-secure-store";
import { cash, day, type Refund } from "./data";
import { plan } from "./plan";

const native = Platform.OS === "ios" || Platform.OS === "android";
const notifications = native
  ? // Keep the native notification module out of web startup.
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    (require("expo-notifications") as typeof import("expo-notifications"))
  : null;
notifications?.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldPlaySound: false,
    shouldSetBadge: false,
  }),
});
const key = "refundradar.reminderOwner";
const channel = "refund-deadlines";
let queue = Promise.resolve();
async function reconcile(owner: string, records: Refund[]) {
  const n = notifications!;
  const enabled =
    !!owner &&
    (await SecureStore.getItemAsync(key)) === owner &&
    (await n.getPermissionsAsync()).granted;
  const desired = enabled ? plan(records) : [];
  const pending = await n.getAllScheduledNotificationsAsync();
  const keep = new Set<string>();
  for (const item of pending) {
    if (!item.identifier.startsWith("refundradar-")) continue;
    const target = desired.find((d) => d.id === item.identifier);
    const data = item.content.data;
    if (
      target &&
      data?.time === target.time &&
      data?.balance === target.balance &&
      data?.owner === owner &&
      data?.merchant === target.merchant
    )
      keep.add(target.id);
    else await n.cancelScheduledNotificationAsync(item.identifier);
  }
  for (const item of desired) {
    if (keep.has(item.id)) continue;
    const title = item.merchant + " · " + cash(item.balance) + " outstanding";
    const body =
      item.offset === -1
        ? "Your refund is expected tomorrow."
        : item.offset === 0
          ? "Your refund is due today. Did it arrive?"
          : item.offset === 2
            ? "Two days overdue. Check your statement, then open refund details to draft a follow-up."
            : "A week overdue. Open refund details to prepare an escalation and evidence PDF.";
    await n.scheduleNotificationAsync({
      identifier: item.id,
      content: { title, body, data: { ...item, owner } },
      trigger: {
        type: n.SchedulableTriggerInputTypes.DATE,
        date: new Date(item.time),
        channelId: channel,
      },
    });
  }
  return { enabled, count: desired.length };
}

export function useReminders(
  owner: string,
  records: Refund[],
  loading: boolean,
) {
  const [state, set] = useState({ enabled: false, count: 0, error: "" });
  const [tick, refresh] = useState(0);
  const [, setDate] = useState(day());
  useEffect(() => {
    const listener = AppState.addEventListener("change", (s) => {
      if (s === "active") {
        setDate(day());
        refresh((x) => x + 1);
      }
    });
    const timer = setInterval(() => setDate(day()), 60000);
    return () => {
      listener.remove();
      clearInterval(timer);
    };
  }, []);
  useEffect(() => {
    if (!native || loading) return;
    let live = true;
    queue = queue
      .then(async () => {
        if (!live) return;
        const result = await reconcile(owner, records);
        if (live) set({ ...result, error: "" });
      })
      .catch(() => {
        if (live)
          set((prev) => ({
            ...prev,
            error:
              "Could not sync alerts. Check notification settings and retry.",
          }));
      });
    return () => {
      live = false;
    };
  }, [owner, records, loading, tick]);
  async function toggle() {
    const n = notifications!;
    if (state.enabled) await SecureStore.deleteItemAsync(key);
    else {
      if (Platform.OS === "android")
        await n.setNotificationChannelAsync(channel, {
          name: "Refund deadlines",
          importance: n.AndroidImportance.DEFAULT,
        });
      if (!(await n.requestPermissionsAsync()).granted)
        throw Error("Allow notifications in device settings, then try again.");
      await SecureStore.setItemAsync(key, owner);
    }
    refresh((x) => x + 1);
  }
  return { ...state, native, toggle, retry: () => refresh((x) => x + 1) };
}
