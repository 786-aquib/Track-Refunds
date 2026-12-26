import { Platform, Share } from "react-native";
import { File, Paths } from "expo-file-system";

import * as Sharing from "expo-sharing";
import { request } from "./data";

export type Packet = {
  demo: boolean;
  merchant: string;
  reference: string;
  expected: number;
  received: number;
  balance: number;
  days: number;
  due: string;
  subject: string;
  intro: string;
  ask: string;
  version: string;
  events: { day: string; label: string; detail: string }[];
};
export const loadPacket = (id: string): Promise<Packet> =>
  request("/recovery/" + id);
export const action = (
  id: string,
  p: Packet,
  kind: "rewrite" | "pdf" | "check",
) => request("/recovery/" + id + "/" + kind, { version: p.version });
export async function shareDraft(
  id: string,
  p: Packet,
  title: string,
  body: string,
) {
  await action(id, p, "check");
  const message = title.trim() + "\n\n" + body.trim();
  if (Platform.OS === "web") return navigator.clipboard.writeText(message);
  await Share.share(
    { message, title: title.trim() },
    { subject: title.trim() },
  );
}
export async function exportPacket(id: string, p: Packet) {
  const { pdf } = await action(id, p, "pdf");
  const name = (p.demo ? "sample-" : "") + "refund-summary.pdf";
  if (Platform.OS === "web") {
    const bytes = Uint8Array.from(atob(pdf), (c) => c.charCodeAt(0));
    const url = URL.createObjectURL(
      new Blob([bytes], { type: "application/pdf" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
    return;
  }
  if (!(await Sharing.isAvailableAsync()))
    throw Error("Sharing is unavailable on this device.");
  const file = new File(
    Paths.cache,
    name.replace(".pdf", "-" + p.version.slice(0, 6) + ".pdf"),
  );
  try {
    file.create();
    await file.write(pdf, { encoding: "base64" });
    await Sharing.shareAsync(file.uri, {
      mimeType: "application/pdf",
      UTI: "com.adobe.pdf",
      dialogTitle: "Save or share refund summary",
    });
  } finally {
    if (file.exists) file.delete();
  }
}
