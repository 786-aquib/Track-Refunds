export const gmailScheme = "com.aquibmahmood.backsy://gmail";
export function returnedPin(url: string, flow: string) {
  if (!/^[a-f0-9]{32}$/.test(flow)) return null;
  const prefix = gmailScheme + "#" + flow + ".";
  const code = url.slice(prefix.length);
  return url.startsWith(prefix) && /^\d{8}$/.test(code) ? code : null;
}
