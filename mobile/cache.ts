import * as Store from "expo-secure-store";
import { Platform } from "react-native";
import { snapshot, restore } from "./snapshot";
import type { Refund } from "./data";

const key = "backsy.summary.v1";
const options = { keychainAccessible: Store.WHEN_UNLOCKED_THIS_DEVICE_ONLY };
const disabledKey = "backsy.preview.disabled";
let queue = Promise.resolve();
export async function previewEnabled() {
  if (Platform.OS === "web") return false;
  return (await Store.getItemAsync(disabledKey, options)) !== "yes";
}
export function configurePreview(enabled: boolean) {
  const update = queue.then(async () => {
    if (enabled) await Store.deleteItemAsync(disabledKey, options);
    else {
      await Store.setItemAsync(disabledKey, "yes", options);
      await Store.deleteItemAsync(key, options);
    }
  });
  queue = update.catch(() => {});
  return update;
}
export function remember(owner: string, rows?: Refund[]) {
  if (Platform.OS === "web") return;
  const data = rows && owner ? JSON.stringify(snapshot(owner, rows)) : null;
  queue = queue
    .then(async () =>
      data && (await previewEnabled())
        ? Store.setItemAsync(key, data, options)
        : Store.deleteItemAsync(key, options),
    )
    .catch(() => {});
}
export async function cached(owner: string) {
  if (Platform.OS === "web" || !owner) return null;
  await queue;
  if (!(await previewEnabled().catch(() => false))) return null;
  const raw = await Store.getItemAsync(key, options).catch(() => null);
  const value = restore(raw, owner);
  if (raw && !value) remember("");
  return value;
}
