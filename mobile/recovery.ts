import { publicDemo } from "./data";
import { Platform } from "react-native";
import { createClient } from "@supabase/supabase-js";

export const recoveryUrl =
  process.env.EXPO_PUBLIC_RECOVERY_URL ||
  "https://backsy-refunds.vercel.app/reset";

export function authMessage(error: unknown) {
  const code = (error as { code?: string })?.code;
  switch (code) {
    case "invalid_credentials":
      return "Email or password didn’t match. Use the exact email you registered with, including dots, or reset your password.";
    case "email_not_confirmed":
      return "Confirm your email using the link in your inbox, then sign in.";
    case "weak_password":
      return "Choose a stronger password. Use a unique mix of letters, numbers and symbols.";
    case "same_password":
      return "Choose a password different from your current one.";
    case "over_email_send_rate_limit":
      return "Backsy has reached its email limit. Check your inbox and spam for an earlier link. If none arrived, try again in about an hour.";
    case "email_address_not_authorized":
      return "Backsy can’t send email to this address yet. Contact Backsy support.";
    case "over_request_rate_limit":
      return "Too many requests. Wait a few minutes before trying again.";
    case "user_already_exists":
      return "Try signing in or resetting your password.";
    case "email_address_invalid":
      return "Check the email spelling and domain.";
    case "reauthentication_needed":
    case "session_not_found":
      return "Sign in again or request a new reset link.";
  }
  if (
    error instanceof Error &&
    /network|fetch|offline|timed out/i.test(error.message)
  )
    return "Unable to connect. Check your internet connection and try again.";
  return "We couldn’t complete that request. Please try again.";
}

// A recovery link must never replace a normal browser session.
function readRecovery() {
  if (publicDemo) return null;
  if (Platform.OS !== "web" || typeof window === "undefined") return null;
  const params = new URLSearchParams(window.location.hash.slice(1));
  if (params.get("type") !== "recovery" && !params.has("error")) return null;
  window.history.replaceState(null, "", window.location.pathname);
  const access_token = params.get("access_token");
  const refresh_token = params.get("refresh_token");
  if (!access_token || !refresh_token || params.has("error"))
    return Promise.resolve(null);
  const client = createClient(
    process.env.EXPO_PUBLIC_SUPABASE_URL!,
    process.env.EXPO_PUBLIC_SUPABASE_KEY!,
    {
      auth: {
        storageKey: "refundradar-recovery",
        persistSession: false,
        detectSessionInUrl: false,
        autoRefreshToken: false,
      },
    },
  ).auth;
  return client
    .setSession({ access_token, refresh_token })
    .then(({ data, error }) => (error || !data.session ? null : client))
    .catch(() => null);
}

export const recovery = readRecovery();
