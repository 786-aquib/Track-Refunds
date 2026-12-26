import * as Store from "expo-secure-store";
import { Platform } from "react-native";
import { snapshot, restore } from "./snapshot";
import type { Refund } from "./data";

const key = "backsy.summary.v1";
const options = { keychainAccessible: Store.WHEN_UNLOCKED_THIS_DEVICE_ONLY };
let queue = Promise.resolve();
export function remember(owner: string, rows?: Refund[]) {
  if (Platform.OS === "web") return;
  const data = rows && owner ? JSON.stringify(snapshot(owner, rows)) : null;
  queue = queue
    .then(() =>
      data
        ? Store.setItemAsync(key, data, options)
        : Store.deleteItemAsync(key, options),
    )
    .catch(() => {});
}
export async function cached(owner: string) {
  if (Platform.OS === "web" || !owner) return null;
  await queue;
  return restore(
    await Store.getItemAsync(key, options).catch(() => null),
    owner,
  );
}
