import { PolicyLinks } from "./Privacy";
import { Progress, Notice } from "./Status";
import { useTypography } from "./Typography";
import React, { useState, useEffect } from "react";
import {
  View,
  Platform,
  TextInput,
  Pressable,
  Image,
  Text,
  ScrollView,
} from "react-native";
import { Eye, EyeOff } from "lucide-react-native";
import { auth } from "./data";
import { authMessage, recovery, recoveryUrl } from "./recovery";

export const modes = [
  "Sign in",
  "Create account",
  "Forgot password",
  "Change password",
  "Reset password",
] as const;
type Mode = (typeof modes)[number];
const green = "#3b710f",
  ink = "#161712";

function PasswordField({
  label,
  value,
  change,
  login,
}: {
  label: string;
  value: string;
  change: (s: string) => void;
  login: boolean;
}) {
  const fontFamily = useTypography().fonts[500];
  const [visible, toggle] = useState(false);
  const Icon = visible ? EyeOff : Eye;
  return (
    <View style={{ gap: 7 }}>
      <Text style={{ fontFamily, color: ink }}>{label}</Text>
      <View
        style={{
          flexDirection: "row",
          alignItems: "center",
          borderWidth: 1,
          borderColor: "#dbdfd6",
          borderRadius: 22,
        }}
      >
        <TextInput
          style={{ flex: 1, padding: 14, fontFamily, color: ink, fontSize: 16 }}
          accessibilityLabel={label}
          autoCapitalize="none"
          autoCorrect={false}
          autoComplete={login ? "current-password" : "new-password"}
          secureTextEntry={!visible}
          value={value}
          onChangeText={change}
          placeholder={login ? "Your password" : "At least 8 characters"}
          placeholderTextColor="#696e62"
        />
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={
            (visible ? "Hide " : "Show ") + label.toLowerCase()
          }
          onPress={() => toggle(!visible)}
          style={{ padding: 13 }}
        >
          <Icon size={20} color={green} />
        </Pressable>
      </View>
    </View>
  );
}

export function Access({
  initial,
  onTitle,
}: {
  initial: Mode;
  onTitle?: (title: Mode) => void;
}) {
  const [mode, setMode] = useState(initial);
  const { fonts } = useTypography();
  const fontFamily = fonts[500];
  const [email, setEmail] = useState(""),
    [password, setPassword] = useState(""),
    [confirm, setConfirm] = useState("");
  const [error, fail] = useState(""),
    [notice, notify] = useState(""),
    [busy, wait] = useState(false);
  const [valid, allow] = useState<boolean | null>(
    initial === "Reset password" ? null : true,
  );
  const changing = mode === "Reset password" || mode === "Change password";
  const forgot = mode === "Forgot password",
    login = mode === "Sign in";
  useEffect(() => {
    if (initial === "Reset password")
      recovery?.then((client) => allow(Boolean(client)));
  }, [initial]);
  function clear() {
    setPassword("");
    setConfirm("");
    fail("");
    notify("");
  }
  function switchTo(next: Mode) {
    clear();
    setMode(next);
    onTitle?.(next);
  }
  async function submit() {
    if (busy) return;
    fail("");
    notify("");
    const address = email.trim();
    if (!changing && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(address))
      return fail("Enter a valid email address.");
    if (!forgot && !password) return fail("Enter your password.");
    if (!login && !forgot && password.length < 8)
      return fail("Use at least 8 characters for your new password.");
    if (changing && password !== confirm)
      return fail("The two passwords don’t match.");
    wait(true);
    try {
      if (forgot) {
        if (!recoveryUrl.startsWith("https://") && Platform.OS !== "web")
          return fail("Password reset is unavailable in this beta.");
        const result = await auth.resetPasswordForEmail(address, {
          redirectTo: recoveryUrl,
        });
        if (result.error) throw result.error;
        switchTo("Sign in");
        notify("If this email is registered, a reset link is on its way.");
      } else if (changing) {
        const client = mode === "Reset password" ? await recovery : auth;
        if (!client) {
          allow(false);
          return;
        }
        const result = await client.updateUser({ password });
        if (result.error) throw result.error;
        clear();
        if (mode === "Reset password") {
          await client.signOut({ scope: "local" });
          allow(false);
        }
        notify(
          "Password updated. " +
            (mode === "Reset password"
              ? "Return to Backsy and sign in with your new password."
              : "You can close this window."),
        );
      } else {
        const result = login
          ? await auth.signInWithPassword({ email: address, password })
          : await auth.signUp({ email: address, password });
        if (result.error) throw result.error;
        if (!result.data.session) {
          switchTo("Sign in");
          notify(
            "Check your inbox for a confirmation link. Confirm your email before signing in.",
          );
        }
      }
    } catch (e) {
      fail(authMessage(e));
    } finally {
      wait(false);
    }
  }
  function link(title: Mode, label: string) {
    return (
      <Pressable
        disabled={busy}
        accessibilityRole="button"
        onPress={() => switchTo(title)}
        style={{ alignSelf: "center", padding: 6 }}
      >
        <Text style={{ color: green, fontFamily }}>{label}</Text>
      </Pressable>
    );
  }
  if (forgot && Platform.OS !== "web" && !recoveryUrl.startsWith("https://"))
    return (
      <View style={{ gap: 16 }}>
        <Text style={{ fontFamily, color: ink, lineHeight: 22 }}>
          Password reset isn’t available in this beta. If you’re signed in on
          another device, you can change your password in Profile.
        </Text>
        {link("Sign in", "Back to sign in")}
      </View>
    );
  if (valid === null) return <Progress label="Checking link…" />;
  if (!valid)
    return (
      <Text style={{ fontFamily, color: ink, lineHeight: 22 }}>
        {notice ||
          "This reset link is invalid or expired. Return to Sign in → Forgot password and request a new link."}
      </Text>
    );
  return (
    <View style={{ gap: 16 }}>
      <Text style={{ fontFamily, color: "#54584e", lineHeight: 21 }}>
        {forgot
          ? "Enter the email you registered with. We’ll send you a reset link."
          : changing
            ? "Choose a unique password you haven’t used elsewhere."
            : login
              ? "Use your registered email, including any dots."
              : "Save your refunds and access them across devices."}
      </Text>
      {!changing && (
        <View style={{ gap: 7 }}>
          <Text style={{ fontFamily, color: ink }}>Email</Text>
          <TextInput
            accessibilityLabel="Email"
            autoCapitalize="none"
            autoCorrect={false}
            autoComplete="email"
            keyboardType="email-address"
            style={{
              fontFamily,
              fontSize: 16,
              color: ink,
              padding: 14,
              borderWidth: 1,
              borderColor: "#dbdfd6",
              borderRadius: 22,
            }}
            placeholder="you@example.com"
            placeholderTextColor="#696e62"
            value={email}
            onChangeText={setEmail}
          />
        </View>
      )}
      {!forgot && (
        <PasswordField
          key={mode}
          label={changing ? "New password" : "Password"}
          value={password}
          change={setPassword}
          login={login}
        />
      )}
      {changing && (
        <PasswordField
          label="Confirm password"
          value={confirm}
          change={setConfirm}
          login={false}
        />
      )}
      {login && link("Forgot password", "Forgot password?")}
      {!!error && <Notice message={error} />}
      {!!notice && (
        <Text style={{ fontFamily, color: green, lineHeight: 21 }}>
          {notice}
        </Text>
      )}
      <Pressable
        disabled={busy}
        accessibilityRole="button"
        onPress={submit}
        style={{
          padding: 15,
          alignItems: "center",
          backgroundColor: "#b5fa66",
          borderRadius: 22,
        }}
      >
        {busy ? (
          <Progress
            label={
              login
                ? "Signing in…"
                : mode === "Create account"
                  ? "Creating account…"
                  : "Updating…"
            }
          />
        ) : (
          <Text style={{ color: ink, fontFamily: fonts[600] }}>
            {forgot ? "Send reset link" : changing ? "Update password" : mode}
          </Text>
        )}
      </Pressable>
      {mode === "Create account" && (
        <Text style={{ fontFamily, color: ink }}>
          By creating an account you agree to the terms of service. Connecting
          Gmail is optional.
        </Text>
      )}
      {!changing && !forgot && <PolicyLinks />}
      {!changing &&
        (login
          ? link("Create account", "Create account")
          : link("Sign in", "Back to sign in"))}
    </View>
  );
}

export function RecoveryScreen() {
  const { fonts } = useTypography();
  return (
    <ScrollView
      contentContainerStyle={{
        flexGrow: 1,
        padding: 18,
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <View
        style={{
          width: "100%",
          maxWidth: 430,
          backgroundColor: "white",
          borderRadius: 20,
          padding: 24,
          gap: 18,
        }}
      >
        <Image
          source={require("./assets/logo.png")}
          resizeMode="contain"
          style={{ width: 50, height: 50 }}
        />
        <Text style={{ color: ink, fontFamily: fonts[700], fontSize: 23 }}>
          Reset your Backsy password
        </Text>
        <Access initial="Reset password" />
      </View>
    </ScrollView>
  );
}
