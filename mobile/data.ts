import { bounded, readWithRecovery, TransientReadError } from "./deadline";
import { Platform } from "react-native";
import { createClient } from "@supabase/supabase-js";
import * as SecureStore from "expo-secure-store";
import * as Crypto from "expo-crypto";
import * as Picker from "expo-document-picker";
import { File } from "expo-file-system";
import Papa from "papaparse";

export const publicDemo =
  Platform.OS === "web" && process.env.EXPO_PUBLIC_DEMO === "true";
export const auth = createClient(
  process.env.EXPO_PUBLIC_SUPABASE_URL!,
  process.env.EXPO_PUBLIC_SUPABASE_KEY!,
  {
    global: {
      fetch: (input, init) =>
        bounded((signal) => fetch(input, { ...init, signal }), 15000),
    },
    auth: {
      detectSessionInUrl: false,
      persistSession: !publicDemo,
      autoRefreshToken: !publicDemo,
      storage:
        Platform.OS === "web"
          ? undefined
          : {
              getItem: SecureStore.getItemAsync,
              setItem: SecureStore.setItemAsync,
              removeItem: SecureStore.deleteItemAsync,
            },
    },
  },
).auth;
const api = (
  process.env.EXPO_PUBLIC_API_URL ||
  (Platform.OS === "web"
    ? "http://127.0.0.1:8000/api/v1"
    : "https://refundradar-api-utjy.onrender.com/api/v1")
).replace(/\/+$/, "");
let lastWarm = 0;
export function warmServer() {
  if (publicDemo || !api.startsWith("https://") || Date.now() - lastWarm < 60000) return;
  lastWarm = Date.now();
  void bounded(
    (signal) => fetch(new URL("/health", api).href, { signal }),
    60000,
  ).catch(() => {});
}
export function request(path: string, body?: object) {
  return bounded(
    (signal) => perform(path, body, signal),
    path === "/insights" || path === "/profile" ? 18000 : 60000,
  );
}
async function perform(
  path: string,
  body: object | undefined,
  signal: AbortSignal,
) {
  if (publicDemo) {
    const response = await fetch("/api/demo", {
      signal,
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ path, body: body || {} }),
    });
    if (!response.ok) throw Error("Could not load the sample. Please retry.");
    return response.json();
  }
  const { data, error: sessionError } = await auth.getSession();
  if (signal.aborted) throw new Error("Request cancelled.");
  if (sessionError?.name === "AuthRetryableFetchError")
    throw new TransientReadError("Could not refresh your session.");
  if (!data.session) throw Error("Please sign in again.");
  const recovery =
    path.startsWith("/recovery/") || path.startsWith("/insights");
  const gmail = path.startsWith("/gmail/");
  const statement = path.startsWith("/statements/");
  if (
    !/^https:\/\//.test(api) &&
    !/^http:\/\/(localhost|127\.0\.0\.1)(:|\/)/.test(api)
  )
    throw Error("Use HTTPS or localhost for financial data.");
  const res = await fetch(api + path, {
    signal,
    method:
      ((statement || gmail || path.startsWith("/whatsapp/") || path === "/push/device" || recovery) && body) ||
      path === "/extract" ||
      path === "/deadline"
        ? "POST"
        : body
          ? "PUT"
          : "GET",
    headers: {
      Authorization: "Bearer " + data.session.access_token,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  }).catch((error) => {
    if (signal.aborted) throw error;
    if (!body && path.startsWith("/refunds?"))
      throw new TransientReadError("Could not reach Backsy.");
    throw Error(
      body &&
        /^\/(refunds|accounts|transactions|gmail\/approve|profile)/.test(path)
        ? "Connection lost. Refresh and check your records before submitting again."
        : "Can’t reach Backsy. Check your connection and try again.",
    );
  });
  if (!body && path.startsWith("/refunds?") && [408, 500, 502, 503, 504].includes(res.status))
    throw new TransientReadError("Refund service temporarily unavailable.");
  if (res.status === 401)
    throw Error("Your session expired. Please sign in again.");
  if (
    (recovery ||
      gmail ||
      path.startsWith("/whatsapp/") ||
      path === "/push/device" ||
      statement ||
      path === "/extract" ||
      path === "/deadline") &&
    !res.ok
  ) {
    const problem = await res.json().catch(() => null);
    throw Error(
      typeof problem?.detail === "string"
        ? problem.detail
        : path.startsWith("/insights")
          ? "Unable to read refund insights. Please try again."
          : recovery
            ? "Could not prepare this follow-up. Check the refund and try again."
            : gmail
              ? "Could not sync Gmail. Please try again."
              : statement
                ? "Could not preview the statement. Check your file and connection."
                : path === "/deadline"
                  ? "Check the timeline and use YYYY-MM-DD dates."
                  : "Check your message or screenshot and try again.",
    );
  }
  if (res.status === 409) {
    const problem = await res.json();
    throw Error(problem.detail);
  }
  if (!res.ok)
    throw Error(
      "Could not complete this request. Check your connection and details. HTTP " +
        res.status,
    );
  return res.json();
}
export function loadRefunds(active: () => boolean = () => true) {
  return readWithRecovery(async (signal) => {
    const rows: Refund[] = [];
    while (true) {
      if (!active() || signal.aborted) throw new Error("Request cancelled.");
      const page = await perform(
        "/refunds?limit=200&offset=" + rows.length,
        undefined,
        signal,
      );
      rows.push(...page);
      if (page.length < 200) return rows;
    }
  }, active);
}
export type Refund = {
  gmail_received_at?: string | null;
  initiated_on?: string | null;
  milestones?: Record<string, string>;
  manual_log?: { day: string; delta: number }[];
  credits?: import("./statement").Credit[];
  id: string;
  merchant: string;
  expected_paise: number;
  received_paise: number;
  expected_by: string | null;
  created_at: string;
  reference: string | null;
};
export const cash = (n: number) =>
  "₹" +
  (n / 100).toLocaleString("en-IN", {
    minimumFractionDigits: n % 100 ? 2 : 0,
    maximumFractionDigits: 2,
  });
export const day = (offset = 0) =>
  new Date(Date.now() + 19800000 + offset * 86400000)
    .toISOString()
    .slice(0, 10);
export const dateLabel = (date: string | null) =>
  date
    ? new Date(date.slice(0, 10) + "T12:00:00").toLocaleDateString("en-GB", {
        day: "numeric",
        month: "short",
      })
    : "No due date";
export const remaining = (r: Refund) => r.expected_paise - r.received_paise;
export const overdue = (r: Refund) =>
  remaining(r) > 0 && !!r.expected_by && r.expected_by < day();
export const status = (r: Refund, today = day()) =>
  !remaining(r)
    ? "Received"
    : r.expected_by && r.expected_by < today
      ? "Overdue"
      : r.received_paise
        ? "Partial"
        : "Pending";
export function paise(value: string) {
  if (!/^\d+(\.\d{1,2})?$/.test(value.trim()))
    throw Error("Enter rupees with up to two decimal places.");
  const n = Math.round(Number(value) * 100);
  if (!Number.isSafeInteger(n)) throw Error("Amount is too large.");
  return n;
}
export function create(
  merchant: string,
  amount: string,
  due: string,
  reference: string,
  id = Crypto.randomUUID() as string,
): Refund {
  const expected = paise(amount);
  if (
    !merchant.trim() ||
    !expected ||
    merchant.length > 120 ||
    reference.length > 120
  )
    throw Error("Check the merchant, amount and reference.");
  if (
    due &&
    (!/^\d{4}-\d{2}-\d{2}$/.test(due) ||
      !Number.isFinite(Date.parse(due)) ||
      new Date(due).toISOString().slice(0, 10) !== due)
  )
    throw Error("Use a valid date in YYYY-MM-DD format.");
  return {
    merchant: merchant.trim(),
    expected_paise: expected,
    expected_by: due || null,
    reference: reference.trim() || null,
    id,
    received_paise: 0,
    created_at: new Date().toISOString(),
  };
}
export const samples: Refund[] = !publicDemo
  ? []
  : [
      ["Amazon", 2499, 2499, -1, "402-881"],
      ["Flipkart", 3499, 0, -3, "OD3291"],
      ["Myntra", 1299, 0, 4, "MYN-774"],
      ["Swiggy", 349, 349, -2, "SWG-119"],
      ["IRCTC", 1850, 1100, 3, "482190"],
      ["Zomato", 725, 0, 5, "ZOM-218"],
      ["MakeMyTrip", 2251, 0, -1, "MMT-048"],
      ["Blinkit", 476, 0, 6, "BL-112"],
      ["Ajio", 250, 0, 7, "AJ-443"],
      ["IKEA", 15252, 15252, -4, "IK-187"],
    ].map((row, i) => {
      const [merchant, amount, received, offset, reference] = row as [
        string,
        number,
        number,
        number,
        string,
      ];
      return {
        ...create(merchant, String(amount), day(offset), reference, String(i)),
        received_paise: received * 100,
        created_at: day(-i),
      };
    });
export async function readCSV() {
  const result = await Picker.getDocumentAsync({ type: "*/*" });
  if (result.canceled) return null;
  const asset = result.assets[0];
  if (!asset.name.toLowerCase().endsWith(".csv") || (asset.size || 0) > 1000000)
    throw Error("Choose a CSV under 1 MB.");
  return asset.file
    ? await asset.file.text()
    : await new File(asset.uri).text();
}
export async function pick() {
  const raw = await readCSV();
  if (raw === null) return [];
  const parsed = Papa.parse<Record<string, string>>(raw, {
    header: true,
    skipEmptyLines: "greedy",
    transformHeader: (h) => h.trim().toLowerCase(),
  });
  if (parsed.errors.length || !parsed.data.length || parsed.data.length > 100)
    throw Error("Check the CSV format. Include 1–100 rows.");
  return Promise.all(
    parsed.data.map(async (row) => {
      const refund = create(
        row.merchant || "",
        row.amount || "",
        row.expected_by || "",
        row.reference || "",
      );
      if (!refund.reference) throw Error("Each CSV row needs a reference.");
      const hash = await Crypto.digestStringAsync(
        Crypto.CryptoDigestAlgorithm.SHA256,
        JSON.stringify([refund.merchant, refund.reference]),
      );
      refund.id = hash.replace(
        /^(.{8})(.{4})(.{4})(.{4})(.{12}).*$/,
        "$1-$2-$3-$4-$5",
      );
      return refund;
    }),
  );
}

export async function pickScreenshot() {
  const result = await Picker.getDocumentAsync({
    type: ["image/jpeg", "image/png"],
    base64: false,
  });
  if (result.canceled) return null;
  const a = result.assets[0];
  if ((a.size || 0) > 4000000) throw Error("Choose a PNG or JPEG up to 4 MB.");
  if (!a.file) return { name: a.name, image: await new File(a.uri).base64() };
  return { name: a.name, image: await readBase64(a.file) };
}
async function readBase64(file: globalThis.File) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1]);
    reader.onerror = () => reject(Error("Could not read this file."));
    reader.readAsDataURL(file);
  });
}
export async function pickStatementPDF() {
  const result = await Picker.getDocumentAsync({
    type: "application/pdf",
    base64: false,
    copyToCacheDirectory: true,
  });
  if (result.canceled) return null;
  const asset = result.assets[0];
  if ((asset.size || 0) > 5000000) throw Error("Choose a PDF up to 5 MB.");
  const pdf = asset.file
    ? await readBase64(asset.file)
    : await new File(asset.uri).base64();
  return { name: asset.name, pdf };
}

export type Draft = {
  fallback?: boolean;
  merchant: string | null;
  amount: string | null;
  reference: string | null;
  due: string | null;
  status: string;
  timeline: string | null;
  initiated_on: string | null;
  estimated_due: string | null;
  category: string | null;
};
