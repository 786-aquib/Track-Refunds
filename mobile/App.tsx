import { releaseInfo } from "./releaseInfo";
import { bankStatus, pendingMail, homeQueue, mailTime } from "./homeMail";
import { weeklyActivity } from "./weekly";
import { returnedPin } from "./gmailReturn";
import { PolicyLinks, removal, connections, contact } from "./Privacy";
import { remember, cached, configurePreview, previewEnabled } from "./cache";
import type { Snapshot } from "./snapshot";
import { Status, Progress, Notice, ScreenBoundary } from "./Status";
import { useFonts } from "expo-font";
import { StatusBar } from "expo-status-bar";
import { summarize } from "./ledgerSummary";
import { Anton_400Regular } from "@expo-google-fonts/anton";
import { ReceiptArt, Rise } from "./Motion";
import { publicDemo, warmServer } from "./data";
import { Insights } from "./Insights";
import {
  loadPacket,
  action as followupAction,
  exportPacket,
  shareDraft,
  type Packet,
} from "./followup";
import { timeline } from "./timeline";
import { Typography, useTypography } from "./Typography";
import { PlaypenSans_400Regular } from "@expo-google-fonts/playpen-sans/400Regular";
import { PlaypenSans_500Medium } from "@expo-google-fonts/playpen-sans/500Medium";
import { PlaypenSans_600SemiBold } from "@expo-google-fonts/playpen-sans/600SemiBold";
import { PlaypenSans_700Bold } from "@expo-google-fonts/playpen-sans/700Bold";
import { useRemoteAlerts } from "./push";
import { useReminders } from "./reminders";

import { parseStatement, suggestions, type Credit } from "./statement";
import { Access, modes, RecoveryScreen } from "./Access";
import { recovery } from "./recovery";
import React, {
  useMemo,
  useCallback,
  useEffect,
  useState,
  useRef,
} from "react";
import {
  View,
  Text,
  ScrollView,
  Pressable,
  Platform,
  TextInput,
  Image,
  Modal,
  useWindowDimensions,
  KeyboardAvoidingView,
  AppState,
  Linking,
} from "react-native";
import { SafeAreaProvider, SafeAreaView } from "react-native-safe-area-context";
import { Inter_400Regular } from "@expo-google-fonts/inter/400Regular";
import { Inter_500Medium } from "@expo-google-fonts/inter/500Medium";
import { Inter_600SemiBold } from "@expo-google-fonts/inter/600SemiBold";
import { Inter_700Bold } from "@expo-google-fonts/inter/700Bold";
import {
  House,
  ReceiptText,
  ChartNoAxesColumn,
  UserRound,
  Plus,
  ChevronRight,
  Upload,
  Clock3,
  Bell,
  X,
  Check,
  CalendarDays,
} from "lucide-react-native";
import Svg, { Path } from "react-native-svg";
import {
  auth,
  pickScreenshot,
  type Draft,
  readCSV,
  pickStatementPDF,
  request,
  loadRefunds,
  samples,
  Refund,
  remaining,
  status,
  overdue,
  cash,
  day,
  dateLabel,
  paise,
  create,
  pick,
} from "./data";

const green = "#3b710f",
  ink = "#161712",
  gray = "#54584e",
  line = "#dbdfd6",
  mint = "#e5f9ca";
const row = { flexDirection: "row", alignItems: "center" } as const;
const between = { ...row, justifyContent: "space-between" } as const;
const card = {
  backgroundColor: "white",
  borderWidth: 1,
  borderColor: line,
  borderRadius: 20,
  padding: 20,
};
const input = {
  fontFamily: "Inter_400Regular",
  fontSize: 15,
  padding: 13,
  borderWidth: 1,
  borderColor: "#dbdfd6",
  borderRadius: 12,
  color: ink,
};
const tones = {
  Received: ["#e5f9ca", green],
  Overdue: ["#ffebe8", "#bc4337"],
  Pending: ["#fff4d9", "#916007"],
  Partial: ["#e8efff", "#3a62ac"],
};
const pages = ["Home", "Refunds", "Insights", "Profile"];
const icons = [House, ReceiptText, ChartNoAxesColumn, UserRound];
function T({
  children,
  size = 14,
  c = ink,
  w = 500,
}: {
  children: React.ReactNode;
  size?: number;
  c?: string;
  w?: number;
}) {
  const { fonts } = useTypography();
  return (
    <Text
      style={{
        fontFamily:
          typeof children === "string" && children.startsWith("₹")
            ? "Inter_600SemiBold"
            : fonts[w],
        fontSize: size,
        color: c,
        letterSpacing: size > 20 ? -1 : 0,
      }}
    >
      {children}
    </Text>
  );
}
function Button({
  label,
  on,
  soft = false,
  icon,
  disabled = false,
}: {
  label: string;
  on: () => void;
  soft?: boolean;
  icon?: React.ReactNode;
  disabled?: boolean;
}) {
  return (
    <Pressable
      disabled={disabled}
      accessibilityRole="button"
      onPress={on}
      style={({ pressed }) => ({
        ...row,
        justifyContent: "center",
        gap: 7,
        backgroundColor: soft ? "white" : "#b5fa66",
        borderWidth: 1,
        borderColor: soft ? line : "#b5fa66",
        paddingHorizontal: 13,
        minHeight: 46,
        borderRadius: 30,
        transform: [{ scale: pressed ? 0.96 : 1 }],
        opacity: pressed || disabled ? 0.65 : 1,
      })}
    >
      {icon}
      <T size={14} w={600} c={ink}>
        {label}
      </T>
    </Pressable>
  );
}
function Merchant({ name }: { name: string }) {
  const colors: Record<string, string[]> = {
    Amazon: ["#fff4df", "#242e3d"],
    Flipkart: ["#e8f1ff", "#2463d7"],
    Myntra: ["#ffe9f0", "#e33770"],
    Swiggy: ["#fff0de", "#ec6305"],
    IRCTC: ["#e9eeff", "#354998"],
  };
  const [bg, color] = colors[name] || [mint, green];
  return (
    <View
      style={{
        width: 44,
        height: 44,
        borderRadius: 14,
        alignItems: "center",
        justifyContent: "center",
        backgroundColor: bg,
      }}
    >
      <T size={name === "Amazon" ? 26 : 19} c={color} w={700}>
        {name === "Amazon"
          ? "a"
          : name === "IRCTC"
            ? "IR"
            : name[0].toUpperCase()}
      </T>
      {name === "Amazon" && (
        <View style={{ position: "absolute", bottom: 5 }}>
          <Svg width={23} height={7}>
            <Path
              d="M1 1 Q11 9 22 1"
              stroke="#ff9400"
              strokeWidth={2}
              fill="none"
            />
          </Svg>
        </View>
      )}
    </View>
  );
}
export default function App() {
  useFonts({
    Anton_400Regular,
    PlaypenSans_400Regular,
    PlaypenSans_500Medium,
    PlaypenSans_600SemiBold,
    PlaypenSans_700Bold,
    Inter_400Regular,
    Inter_500Medium,
    Inter_600SemiBold,
    Inter_700Bold,
  });
  return (
    <Typography>
      <SafeAreaProvider>
        <StatusBar style="dark" />
        <SafeAreaView style={{ flex: 1, backgroundColor: "#fafbf6" }}>
          <ScreenBoundary>
            {recovery ? <RecoveryScreen /> : <Dashboard />}
          </ScreenBoundary>
        </SafeAreaView>
      </SafeAreaProvider>
    </Typography>
  );
}
function whatsappEntry() {
  return Platform.OS === "web" && typeof window !== "undefined" &&
    new URLSearchParams(window.location.search).get("whatsapp") === "1";
}

function WhatsAppSetup({ gmail }: { gmail: () => void }) {
  const [state, setState] = useState<{ linked: boolean; available: boolean; expires?: string }>();
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  async function update(action: "status" | "pair" | "disconnect") {
    setBusy(true);
    setError("");
    try {
      if (action === "pair") {
        const result = await request("/whatsapp/pair", {
          phone: phone.replace(/[+ ()-]/g, ""), consent: true,
        });
        setCode(result.code);
        setPhone("");
      } else {
        if (action === "disconnect") await request("/whatsapp/disconnect", {});
        const result = await request("/whatsapp/status");
        if (result.linked || action === "disconnect") setCode("");
        setState(result);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to reach WhatsApp settings.");
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    let active = true;
    request("/whatsapp/status").then(result => {
      if (active) setState(result);
    }).catch(() => {
      if (active) setError("Could not check the connection. Try again.");
    }).finally(() => { if (active) setBusy(false); });
    return () => { active = false; };
  }, []);
  useEffect(() => {
    if (!code) return;
    const timer = setTimeout(() => setCode(""), 600000);
    return () => clearTimeout(timer);
  }, [code]);
  return (
    <View style={{ ...card, padding: 18, gap: 12 }}>
      <T size={20} w={700}>WhatsApp · Private pilot</T>
      {!!error && <T c="#ab402f">{error}</T>}
      {!state ? (
        <Button disabled={busy} label={busy ? "Checking connection…" : "Retry"} on={() => void update("status")} />
      ) : state.linked ? (
        <>
          <T>Connected until {mailTime(state.expires)}. Send Pending, Bank Amazon or Stop in your chat.</T>
          <Button soft disabled={busy} label="Disconnect WhatsApp" on={() => void update("disconnect")} />
        </>
      ) : !state.available ? (
        <T>WhatsApp testing is not available yet. You can still set up Gmail.</T>
      ) : code ? (
        <>
          <T>Send this exact line in your original Backsy chat within 10 minutes. Never share it with another person.</T>
          <Text selectable style={{ fontSize: 17, fontWeight: "700", color: green }}>LINK {code}</Text>
          <Button disabled={busy} label="Check connection" on={() => void update("status")} />
          <Button soft disabled={busy} label="Cancel code" on={() => void update("disconnect")} />
        </>
      ) : (
        <>
          <T>Use your own WhatsApp number with country code. Connecting allows Backsy to send merchant names, amounts, due dates and bank match status, including Gmail-derived details, through Meta for 7 days. Anyone with chat access can see replies and add pending refunds.</T>
          <T size={13} c={gray}>Only send redacted examples. Never share bank details or OTPs. Disconnect here or send Stop.</T>
          <TextInput accessibilityLabel="WhatsApp number with country code" keyboardType="phone-pad"
            placeholder="+91 …" style={{ color: ink, padding: 13, borderRadius: 16, borderWidth: 1, borderColor: line }}
            value={phone} maxLength={24} onChangeText={setPhone} />
          <Button disabled={busy || !/^[1-9][0-9]{7,14}$/.test(phone.replace(/[+ ()-]/g, ""))}
            label="Allow sharing and get link code" on={() => void update("pair")} />
        </>
      )}
      <Button soft label="Set up or manage Gmail" on={gmail} />
    </View>
  );
}

function Dashboard() {
  const { handwritten, choose } = useTypography();
  const { width } = useWindowDimensions(),
    wide = width >= 930;
  const [limit, setLimit] = useState(30);
  const [page, go] = useState("Home"),
    [modal, show] = useState(""),
    [filter, setFilter] = useState("All"),
    [query, search] = useState("");
  const [records, set] = useState<Refund[]>(samples),
    [selected, select] = useState<Refund>(),
    [batch, preview] = useState<Refund[]>([]);
  const [user, login] = useState(""),
    [name, setName] = useState(publicDemo ? "Aquib" : ""),
    [busy, wait] = useState(false),
    [message, note] = useState(""),
    [loading, load] = useState(!publicDemo);
  const [fields, edit] = useState<Record<string, string>>({}),
    [period, periodSet] = useState("All time");
  const [owner, setOwner] = useState("");
  const [enablePreview, displayPreference] = useState<boolean | null>(null);
  const [restoreAttempt, retryRestore] = useState(0);
  const [restoreFailed, setRestoreFailed] = useState(false);
  const [saved, showSaved] = useState<Snapshot | null>(null);
  const [stale, setStale] = useState(false);
  const [failed, setFailed] = useState(false);
  const remote = useRemoteAlerts(publicDemo ? "" : owner);
  const alerts = useReminders(owner, records, loading || failed);
  const scroll = useRef<React.ComponentRef<typeof ScrollView>>(null),
    generation = useRef(0);
  const [events, setEvents] = useState<AutoEvent[]>([]);
  const [activityError, activityProblem] = useState("");
  const [lastPage, endList] = useState(false);
  const requestId = useRef(0);
  const refreshActivity = useCallback(async (offset = 0) => {
    const version = generation.current;
    const call = ++requestId.current;
    try {
      const page: AutoEvent[] = await request("/gmail/activity?offset=" + offset);
      if (generation.current !== version || call !== requestId.current) return;
      endList(page.length < 20);
      setEvents((prev) => offset
        ? [...prev, ...page.filter((e) => !prev.some((x) => x.id === e.id))]
        : page);
      activityProblem("");
    } catch {
      if (generation.current === version && call === requestId.current)
        activityProblem("Automatic updates are unavailable. Retry shortly.");
    }
  }, []);
  const refreshLedger = useCallback(async () => {
    const version = generation.current;
    const rows = await loadRefunds();
    if (version === generation.current) {
      set(rows);
      setStale(false);
      void refreshActivity();
    }
  }, [refreshActivity]);
  useEffect(() => {
    if (!owner || loading || failed || publicDemo) return;
    const initial = setTimeout(() => void refreshActivity(), 0);
    const listener = AppState.addEventListener("change", (state) => {
      if (state === "active") void refreshActivity();
    });
    return () => { clearTimeout(initial); listener.remove(); };
  }, [owner, loading, failed, refreshActivity]);
  function open(title: string, values: Record<string, string> = {}) {
    note("");
    edit(values);
    show(title);
  }
  function navigate(title: string, choice = "All") {
    go(title);
    setFilter(choice);
    setLimit(30);
    search("");
    show("");
    note("");
    scroll.current?.scrollTo({ y: 0 });
  }
  const [packet, setPacket] = useState<Packet>();
  const sync = useCallback(async (email: string, account: string) => {
    setOwner(account);
    setEvents([]);
    activityProblem("");
    endList(false);
    setStale(false);
    showSaved((prev) => (prev?.owner === account ? prev : null));
    setFailed(false);
    note("");
    const id = ++generation.current;
    login(email);
    navigate("Home");
    periodSet("All time");
    select(undefined);
    preview([]);
    edit({});
    setName(email ? email.split("@")[0] : publicDemo ? "Aquib" : "");
    setPacket(undefined);
    set(publicDemo ? samples : []);
    load(Boolean(email));
    if (!email) return;
    let acceptCache = true;
    const ledger = loadRefunds(() => generation.current === id);
    void cached(account).then((value) => {
      if (generation.current === id && acceptCache) showSaved(value);
    });
    void request("/profile")
      .then((profile) => {
        if (generation.current === id && profile.display_name)
          setName((current) =>
            current === email.split("@")[0] ? profile.display_name : current,
          );
      })
      .catch(() => {});
    try {
      const rows = await ledger;
      acceptCache = false;
      if (id === generation.current) {
        set(rows);
        showSaved(null);
      }
    } catch {
      if (id === generation.current) setFailed(true);
    } finally {
      if (id === generation.current) load(false);
    }
  }, []);
  useEffect(() => {
    if (publicDemo) return;
    const version = generation;
    warmServer();
    const restoreTimer = setTimeout(() => setRestoreFailed(true), 20000);
    let activeUser: string | undefined;
    let pending: ReturnType<typeof setTimeout> | undefined;
    function refresh(state: string) {
      if (state === "active") auth.startAutoRefresh();
      else auth.stopAutoRefresh();
    }
    const lifecycle =
      Platform.OS === "web"
        ? undefined
        : AppState.addEventListener("change", refresh);
    if (lifecycle) refresh(AppState.currentState ?? "active");
    const { data } = auth.onAuthStateChange((event, session) => {
      if (
        (event === "INITIAL_SESSION" && activeUser === undefined) ||
        event === "SIGNED_OUT" ||
        (event === "SIGNED_IN" && session?.user.id !== activeUser)
      ) {
        clearTimeout(restoreTimer);
        setRestoreFailed(false);
        if (event === "SIGNED_OUT" || !session) remember("");
        activeUser = session?.user.id;
        const email = session?.user.email || "";
        const account = activeUser || "";
        clearTimeout(pending);
        pending = setTimeout(() => sync(email, account), 0);
      }
    });
    return () => {
      version.current++;
      clearTimeout(pending);
      clearTimeout(restoreTimer);
      lifecycle?.remove();
      if (lifecycle) auth.stopAutoRefresh();
      data.subscription.unsubscribe();
    };
  }, [sync, restoreAttempt]);
  useEffect(() => {
    if (owner && !loading && !failed && !stale) remember(owner, records);
  }, [owner, loading, failed, records, stale]);
  // Refresh in place on resume. Browser online/pageshow can arrive alongside
  // AppState, so share one refresh and never clear a usable ledger on retry.
  const reconnect = useRef<() => void>(() => {});
  useEffect(() => {
    if (!owner || loading || busy || publicDemo) return;
    let current = true;
    let running = false;
    const version = generation.current;
    const valid = () => current && version === generation.current;
    async function refresh() {
      if (!valid() || running) return;
      running = true;
      try {
        if (failed) {
          await sync(user, owner);
          return;
        }
        const latest = await loadRefunds(valid);
        if (valid()) {
          set(latest);
          setStale(false);
        }
      } catch {
        if (valid()) setStale(true);
      } finally {
        running = false;
      }
    }
    reconnect.current = refresh;
    const listener = AppState.addEventListener("change", (state) => {
      if (state === "active") void refresh();
    });
    const restored = (event: PageTransitionEvent) => {
      if (event.persisted) void refresh();
    };
    if (Platform.OS === "web") {
      window.addEventListener("online", refresh);
      window.addEventListener("pageshow", restored);
    }
    return () => {
      current = false;
      listener.remove();
      if (Platform.OS === "web") {
        window.removeEventListener("online", refresh);
        window.removeEventListener("pageshow", restored);
      }
    };
  }, [owner, user, loading, failed, busy, sync]);
  async function run(fn: () => Promise<void>) {
    if (busy) return;
    wait(true);
    note("");
    try {
      await fn();
    } catch (e) {
      note(e instanceof Error ? e.message : "Please try again.");
    } finally {
      wait(false);
    }
  }
  async function changeCredit(
    r: Refund,
    { bank_reference, posted_on, amount_paise }: Credit,
    linked: boolean,
  ) {
    const credit = { bank_reference, posted_on, amount_paise };
    const version = generation.current;
    let updated: Refund[];
    if (user) {
      await request("/refunds/" + r.id + "/credit", {
        ...credit,
        prior_received: r.received_paise,
        linked,
      });
      updated = await loadRefunds();
    } else {
      const credits = r.credits || [];
      updated = records.map((item) =>
        item.id !== r.id
          ? item
          : {
              ...r,
              credits: linked
                ? [...credits, credit]
                : credits.filter((c) => c.bank_reference !== bank_reference),
              received_paise:
                r.received_paise + (linked ? amount_paise : -amount_paise),
            },
      );
    }
    if (version !== generation.current) return;
    set(updated);
    if (modal === "Refund details") {
      const current = updated.find((item) => item.id === r.id);
      select(current);
      if (current) edit({ credited: String(current.received_paise / 100) });
      else show("");
    }
  }
  const today = day();
  const {
    visible,
    merchants,
    outstanding,
    received,
    lateAmount,
    lateCount,
    openCount,
  } = useMemo(
    () => summarize(records, period, today),
    [records, period, today],
  );
  const stats = [
    ["Received", received, green],
    ["Pending", outstanding - lateAmount, "#fe9e29"],
    ["Overdue", lateAmount, "#e37666"],
  ] as const;
  const filtered = useMemo(() => {
    if (filter === "All" && !query) return visible;
    const term = query.toLowerCase();
    return visible.filter(
      (r) =>
        (filter === "All" || status(r, today) === filter) &&
        (!term ||
          (r.merchant + " " + (r.reference || ""))
            .toLowerCase()
            .includes(term)),
    );
  }, [filter, query, visible, today]);
  function startRecovery(id: string) {
    const session = generation.current;
    run(async () => {
      const result = await loadPacket(id);
      if (session !== generation.current) return;
      setPacket(result);
      open("Recovery assistant", { id });
    });
  }
  const detail = (r: Refund) => {
    select(r);
    open("Refund details", { credited: String(r.received_paise / 100) });
  };
  const field = (key: string, label: string, placeholder: string) => (
    <View style={{ gap: 7 }}>
      <T size={13} w={600}>
        {label}
      </T>
      <TextInput
        accessibilityLabel={label}
        autoCapitalize="none"

        value={fields[key] || ""}
        onChangeText={(v) => edit((prev) => ({ ...prev, [key]: v }))}
        placeholder={placeholder}
        placeholderTextColor="#849590"
        style={input}
      />
    </View>
  );
  async function save(rows: Refund[], stayHome = false) {
    const version = generation.current;
    const unique = new Map(records.map((r) => [r.id, r]));
    for (const r of rows) {
      const prior = unique.get(r.id);
      if (
        prior &&
        (prior.expected_paise !== r.expected_paise ||
          prior.expected_by !== r.expected_by)
      )
        throw Error("A reference has conflicting amounts or dates.");
      unique.set(r.id, prior || r);
    }
    for (const r of rows) {
      const { merchant, expected_paise, reference, expected_by } = r;
      if (user)
        await request("/refunds/" + r.id + (r.gmail_received_at ? "?from_gmail=true" : ""), {
          merchant,
          expected_paise,
          reference,
          expected_by,
          initiated_on: r.initiated_on,
        });
      if (version !== generation.current) return;
      set((prev) => (prev.some((x) => x.id === r.id) ? prev : [r, ...prev]));
    }
    periodSet("All time");
    if (!stayHome) navigate("Refunds");
  }
  const nav = (p: string, i: number) => {
    const Icon = icons[i],
      active = p === page;
    return (
      <Pressable
        key={p}
        accessibilityRole="tab"
        accessibilityState={{ selected: active }}
        onPress={() => navigate(p)}
        style={({ pressed }) => ({
          transform: [{ scale: pressed ? 0.94 : 1 }],
          ...row,
          flexDirection: wide ? "row" : "column",
          flex: wide ? undefined : 1,
          padding: wide ? 14 : 7,
          gap: wide ? 12 : 4,
          backgroundColor: active ? "#b5fa66" : "transparent",
          borderRadius: 26,
        })}
      >
        <Icon size={21} color={active ? ink : wide ? gray : "#fafbf6"} />
        <T
          size={wide ? 15 : 10}
          w={600}
          c={active ? ink : wide ? gray : "#fafbf6"}
        >
          {p}
        </T>
      </Pressable>
    );
  };
  const avatar = (
    <Pressable
      onPress={() => navigate("Profile")}
      style={{
        width: 42,
        height: 42,
        backgroundColor: mint,
        borderRadius: 24,
        justifyContent: "center",
        alignItems: "center",
      }}
    >
      <T c={green} w={700}>
        {name.slice(0, 2).toUpperCase()}
      </T>
    </Pressable>
  );
  const brand = (
    <View style={{ ...row, gap: 8 }}>
      <Image
        source={require("./assets/logo.png")}
        resizeMode="contain"
        style={{ width: 34, height: 34 }}
      />
      <T w={700} size={20}>
        Backsy
      </T>
    </View>
  );
  const periodButton = (
    <Pressable
      onPress={() => open("Time period")}
      style={{
        ...row,
        gap: 6,
        padding: 10,
        backgroundColor: "white",
        borderRadius: 28,
        borderWidth: 1,
        borderColor: line,
      }}
    >
      <CalendarDays size={15} color={gray} />
      <T size={12}>{period}</T>
    </Pressable>
  );
  const gmailPanel = (
    <GmailReview
      key={owner}
      home={!modal}
      track={(item) => run(async () => {
        const row = create(item.merchant, item.amount, item.due, item.reference, item.id);
        await save([{ ...row, initiated_on: item.start || null,
          gmail_received_at: item.received_at_ms ? new Date(item.received_at_ms).toISOString() : null,
        }], true);
      })}
      manage={() => open("Gmail discovery")}
      refreshLedger={refreshLedger}
      activity={() => { open("Notifications"); void refreshActivity(); }}
      manual={() => open("Read refund")}
      records={records}
      busy={busy}
      run={run}
      approved={async (id) => {
        const version = generation.current;
        const latest = await loadRefunds();
        if (version !== generation.current) return;
        set(latest);
        const r = latest.find((x) => x.id === id);
        if (r) {
          select(r);
          open("Refund details", {
            credited: String(r.received_paise / 100),
          });
        }
      }}
      review={(item) =>
        open("Review refund", {
          id: item.id,
          merchant: item.merchant,
          amount: item.amount,
          due: item.due,
          reference: item.reference,
          timeline: item.timeline,
          start: item.start,
          mailReceived: item.received_at_ms ? new Date(item.received_at_ms).toISOString() : "",
          summary: ["Gmail", mailTime(item.received_at_ms), item.timeline]
            .filter(Boolean)
            .join(" · "),
        })
      }
    />
  );
  const recentUpdate = events.find((event) => !event.read_at && !event.undone_at);
  const hero = (
    <>
      <View
        style={{
          ...card,
          padding: 0,
          borderWidth: 0,
          borderRadius: 26,
          overflow: "hidden",
        }}
      >
        <View
          style={{
            backgroundColor: "#b5fa66",
            padding: 20,
            minHeight: 138,
            justifyContent: "center",
            gap: 4,
          }}
        >
          <ReceiptArt />
          <View style={{ marginRight: 99, gap: 3 }}>
            <T size={13} w={600}>
              Outstanding refunds
            </T>
            <Text
              numberOfLines={1}
              adjustsFontSizeToFit
              style={{
                fontFamily: "Inter_700Bold",
                fontSize: wide ? 46 : 38,
                letterSpacing: -1.7,
                color: ink,
              }}
            >
              {cash(outstanding)}
            </Text>
            <T size={13} c="#345411">
              {openCount} open {openCount === 1 ? "refund" : "refunds"}
            </T>
          </View>
        </View>
        <View style={{ padding: 17 }}>
          <View style={between}>
            {stats.map(([label, value, color]) => (
              <View key={label} style={{ gap: 6 }}>
                <View style={{ ...row, gap: 5 }}>
                  <View
                    style={{
                      width: 7,
                      height: 7,
                      borderRadius: 5,
                      backgroundColor: color,
                    }}
                  />
                  <T c="#54584e" size={12}>
                    {label}
                  </T>
                </View>
                <T w={700} size={wide ? 20 : 16}>
                  {cash(value)}
                </T>
              </View>
            ))}
          </View>
        </View>
      </View>
    </>
  );
  const actions = (
    <View style={{ ...row, gap: 10 }}>
      <View style={{ flex: 1 }}>
        <Button
          soft
          label={publicDemo ? "Statement" : "Import"}
          icon={<Upload size={17} color={ink} />}
          on={() => open(publicDemo ? "Bank statement" : "Import")}
        />
      </View>
      <View style={{ flex: 1 }}>
        <Button
          label="Add refund"
          icon={<Plus size={18} color={ink} />}
          on={() => open("Add refund")}
        />
      </View>
    </View>
  );
  const alert =
    lateCount > 0 ? (
      <Pressable
        onPress={() => navigate("Refunds", "Overdue")}
        style={{
          ...row,
          padding: 15,
          gap: 11,
          backgroundColor: "#ffdfbd",
          borderRadius: 15,
        }}
      >
        <Clock3 size={21} color="#ae501f" />
        <View style={{ flex: 1, gap: 4 }}>
          <T size={14} w={600} c="#843916">
            {lateCount} overdue {lateCount === 1 ? "refund" : "refunds"}
          </T>
          <T size={12} c="#98502d">
            {cash(lateAmount)} past the expected date
          </T>
        </View>
        <ChevronRight size={18} color="#ae501f" />
      </Pressable>
    ) : null;
  const list = (
    <View style={{ gap: 10 }}>
      {page === "Home" && (
        <View style={{ ...between, marginBottom: 2 }}>
          <T size={18} w={700}>
            Recent refunds
          </T>
          <Pressable onPress={() => navigate("Refunds")}>
            <T c={green} w={600}>
              View all
            </T>
          </Pressable>
        </View>
      )}
      {!filtered.length && (
        <View
          style={{
            backgroundColor: "white",
            borderRadius: 22,
            paddingVertical: 26,
            gap: 10,
            alignItems: "center",
          }}
        >
          <View
            style={{
              backgroundColor: "#f0f2ea",
              borderRadius: 25,
              padding: 12,
            }}
          >
            <ReceiptText color={green} />
          </View>
          <T w={700} size={17}>
            {records.length ? "No matching refunds" : "No refunds yet"}
          </T>
          <T c={gray} size={13}>
            {records.length
              ? "Try a different filter or time period."
              : "Track a return from request to payment."}
          </T>
          {!records.length && (
            <Pressable
              accessibilityRole="button"
              onPress={() => open("Add refund")}
              style={{ ...row, gap: 5, padding: 10 }}
            >
              <Plus size={16} color={green} />
              <T c={green} w={700}>
                Track your first refund
              </T>
            </Pressable>
          )}
        </View>
      )}
      {filtered.slice(0, page === "Home" ? 5 : limit).map((r) => {
        const s = status(r, today),
          [bg, fg] = tones[s];
        return (
          <Pressable
            key={r.id}
            onPress={() => detail(r)}
            style={({ pressed }) => ({
              ...row,
              gap: 12,
              paddingVertical: 14,
              paddingHorizontal: 15,
              borderRadius: 20,
              backgroundColor: "white",
              transform: [{ scale: pressed ? 0.97 : 1 }],
              borderColor: line,
              opacity: pressed ? 0.5 : 1,
            })}
          >
            <Merchant name={r.merchant} />
            <View style={{ flex: 1, gap: 5 }}>
              <T w={600} size={15}>
                {r.merchant}
              </T>
              <T c={gray} size={12}>
                {r.gmail_received_at
                  ? "Gmail · " + mailTime(r.gmail_received_at)
                  : "Added " + new Date(r.created_at).toLocaleDateString("en-GB", { day: "numeric", month: "short" })}
                {r.reference ? "  ·  #" + r.reference : ""}
              </T>
            </View>
            <View style={{ alignItems: "flex-end", gap: 4 }}>
              <T w={700} size={15}>
                {cash(r.expected_paise)}
              </T>
              <View
                style={{
                  paddingVertical: 4,
                  paddingHorizontal: 9,
                  backgroundColor: bg,
                  borderRadius: 15,
                }}
              >
                <T size={11} c={fg} w={600}>
                  {s}
                </T>
              </View>
            </View>
          </Pressable>
        );
      })}
      {page === "Refunds" && filtered.length > limit && (
        <Button
          soft
          label="Show more refunds"
          on={() => setLimit((n) => n + 30)}
        />
      )}
    </View>
  );
  if (restoreFailed && !owner && loading)
    return (
      <Status
        subject="account"
        retry={() => {
          setRestoreFailed(false);
          retryRestore((n) => n + 1);
        }}
      />
    );
  if (owner && saved?.owner === owner && (loading || failed))
    return (
      <ScrollView
        contentContainerStyle={{
          flexGrow: 1,
          padding: 20,
          gap: 18,
          justifyContent: "center",
        }}
      >
        <View style={row}>
          <Image
            source={require("./assets/logo.png")}
            resizeMode="contain"
            style={{ width: 45, height: 40 }}
          />
          <T w={700} size={24}>
            Backsy
          </T>
        </View>
        <View style={{ ...card, backgroundColor: "#b5fa66", gap: 12 }}>
          <ReceiptArt />
          <T w={600}>Outstanding refunds</T>
          <View style={{ marginRight: 98 }}>
            <T w={700} size={30}>
              {cash(saved.outstanding)}
            </T>
          </View>
          <T>{saved.openCount} open</T>
        </View>
        <View style={{ ...card, gap: 8 }}>
          <T w={700}>Received · {cash(saved.received)}</T>
          <T c={gray} size={13}>
            Saved {new Date(saved.at).toLocaleString()} · Read only
          </T>
        </View>
        {loading ? (
          <Progress label="Refreshing refunds…" />
        ) : (
          <>
            <Notice message="Can’t refresh right now. These totals may have changed." />
            <Button label="Try again" on={() => sync(user, owner)} />
            <Button
              label="Sign out"
              soft
              disabled={busy}
              on={() =>
                run(async () => {
                  await remote.signOut();
                  const { error } = await auth.signOut({ scope: "local" });
                  if (error) throw error;
                })
              }
            />
            {!!message && <Notice message={message} />}
          </>
        )}
      </ScrollView>
    );
  if (loading) return <Status key={owner || "account"} subject={owner ? "refunds" : "account"} />;
  if (!publicDemo && !owner) return <AccountWelcome />;
  if (failed)
    return (
      <ScrollView contentContainerStyle={{ flexGrow: 1 }}>
        <Status
          retry={() => sync(user, owner)}
          exit={() =>
            run(async () => {
              await remote.signOut();
              const { error } = await auth.signOut({ scope: "local" });
              if (error) throw error;
            })
          }
        />
        {!!message && <Notice message={message} />}
      </ScrollView>
    );
  const sessionButton = publicDemo ? (
    <Button soft label="Try recovery" on={() => startRecovery("sample")} />
  ) : (
    <Button
      label={user ? "Sign out" : "Sign in"}
      soft
      on={() =>
        user
          ? run(async () => {
              await remote.signOut();
              const { error } = await auth.signOut({ scope: "local" });
              if (error) throw error;
            })
          : open("Sign in")
      }
    />
  );
  return (
    <View style={{ flex: 1, flexDirection: wide ? "row" : "column" }}>
      {wide && (
        <View
          style={{
            width: 232,
            backgroundColor: "white",
            borderRightWidth: 1,
            borderColor: line,
            padding: 22,
            paddingTop: 34,
            gap: 7,
          }}
        >
          {brand}
          <View style={{ height: 32 }} />
          {pages.map(nav)}
          <View style={{ flex: 1 }} />
          {!user && (
            <T c={gray} size={12}>
              Demo · sample data
            </T>
          )}
          {sessionButton}
        </View>
      )}
      <ScrollView
        ref={scroll}
        contentContainerStyle={{
          width: "100%",
          alignSelf: "center",
          maxWidth: 1200,
          padding: wide ? 36 : 17,
          gap: 18,
          paddingBottom: 28,
        }}
      >
        {!publicDemo && owner && !stale && whatsappEntry() && (
            <WhatsAppSetup key={owner} gmail={() => open("Gmail discovery")} />
          )}
        {publicDemo && (
          <T c={green} size={13}>
            Public demo · Use fictional details only. Changes reset on reload.
            Insights uses a separate sample.
          </T>
        )}
        {!wide && (
          <View style={between}>
            {brand}
            {user && avatar}
            {!user && (
              <Pressable
                onPress={() =>
                  publicDemo ? startRecovery("sample") : open("Sign in")
                }
              >
                <T c={green} w={600} size={13}>
                  {publicDemo ? "Try recovery" : "Sign in"}
                </T>
              </Pressable>
            )}
          </View>
        )}
        <View style={between}>
          <View style={{ ...row, gap: 10, flex: 1 }}>
            <Text
              adjustsFontSizeToFit
              numberOfLines={1}
              style={{
                flex: 1,
                fontFamily: "Anton_400Regular",
                fontSize: wide ? 44 : 30,
                color: ink,
              }}
            >
              {page === "Home" ? "YOUR REFUNDS" : page.toUpperCase()}
            </Text>
          </View>
          <View style={{ ...row, gap: 12 }}>
            {page !== "Profile" &&
              (page !== "Insights" || (!owner && !publicDemo)) &&
              periodButton}
            <Pressable
              accessibilityLabel="Notification centre"
              onPress={() => {
                open("Notifications");
                if (owner) void refreshActivity();
              }}
            >
              <Bell color={ink} size={22} />
              {(events.some((e) => !e.read_at) || records.some(
                (r) =>
                  remaining(r) > 0 && r.expected_by && r.expected_by <= day(),
              )) && (
                <View
                  style={{
                    position: "absolute",
                    top: 0,
                    right: 1,
                    width: 8,
                    height: 8,
                    borderRadius: 6,
                    backgroundColor: "#df6556",
                  }}
                />
              )}
            </Pressable>
            {wide && avatar}
          </View>
        </View>
        {stale && !modal && (
          <Pressable
            accessibilityRole="button"
            onPress={() => reconnect.current()}
          >
            <Notice message="Couldn’t refresh. Showing earlier data. Tap to reconnect." />
          </Pressable>
        )}
        {!modal && message && (
          <Pressable onPress={() => { note(""); reconnect.current(); }}>
            <Notice message={message + " Tap to refresh."} />
          </Pressable>
        )}
        <Rise key={page}>
          {page === "Home" ? (
            <View style={{ flexDirection: wide ? "row" : "column", gap: 18 }}>
              <View style={{ flex: wide ? 1 : undefined, gap: 16 }}>
                {hero}
                {recentUpdate && (
                  <Pressable accessibilityRole="button"
                    onPress={() => { open("Notifications"); void refreshActivity(); }}
                    style={{ ...card, backgroundColor: mint, padding: 14, gap: 5 }}>
                    {!!recentUpdate.gmail_received_at && (
                      <T size={12} c={gray}>Email received · {mailTime(recentUpdate.gmail_received_at)}</T>
                    )}
                    <T w={700}>{recentUpdate.merchant} · {cash(recentUpdate.amount_paise)}</T>
                    <T c={green}>
                      {recentUpdate.kind === "created" ? "Refund added" :
                        recentUpdate.kind === "partial" ? "Partial payment received" : "Paid in full"} · View activity or undo
                    </T>
                  </Pressable>
                )}
                {!!user && !!owner && !publicDemo && !modal && !stale && gmailPanel}
                {alert}
                {actions}
              </View>
              <View style={{ flex: wide ? 1 : undefined }}>{list}</View>
            </View>
          ) : page === "Refunds" ? (
            <>
              {actions}
              <TextInput
                style={{ ...input, borderRadius: 30, backgroundColor: "white" }}
                value={query}
                onChangeText={(text) => {
                  search(text);
                  setLimit(30);
                }}
                placeholder="Search merchant or reference"
                placeholderTextColor={gray}
              />
              <ScrollView
                horizontal
                showsHorizontalScrollIndicator={false}
                contentContainerStyle={{ gap: 6 }}
              >
                {["All", ...Object.keys(tones)].map((s) => (
                  <Pressable
                    key={s}
                    onPress={() => {
                      setFilter(s);
                      setLimit(30);
                    }}
                    style={{
                      backgroundColor: filter === s ? "#b5fa66" : "white",
                      borderRadius: 24,
                      padding: 11,
                    }}
                  >
                    <T size={13} c={filter === s ? ink : gray}>
                      {s}
                    </T>
                  </Pressable>
                ))}
              </ScrollView>
              {list}
            </>
          ) : page === "Insights" && (owner || publicDemo) ? (
            <Insights key={owner} records={records} detail={detail} />
          ) : page === "Insights" ? (
            <>
              {hero}
              <View style={{ ...card, gap: 16 }}>
                <T size={18} w={700}>
                  Outstanding by merchant
                </T>
                {Array.from(merchants, ([m, amount]) => {
                  return (
                    <View key={m} style={{ gap: 8 }}>
                      <View style={between}>
                        <T>{m}</T>
                        <T w={600}>{cash(amount)}</T>
                      </View>
                      <View
                        style={{
                          height: 7,
                          borderRadius: 8,
                          backgroundColor: mint,
                        }}
                      >
                        <View
                          style={{
                            height: 7,
                            borderRadius: 8,
                            backgroundColor: green,
                            width: ((100 * amount) / outstanding +
                              "%") as `${number}%`,
                          }}
                        />
                      </View>
                    </View>
                  );
                })}
                {!outstanding && <T>All caught up.</T>}
              </View>
            </>
          ) : (
            <View style={{ ...card, gap: 18 }}>
              {avatar}
              <T size={21} w={700}>
                {name}
              </T>
              <T c={gray}>
                {user ||
                  "Demo mode · Changes last until you reload. Use fictional data only."}
              </T>
              <View style={{ gap: 9 }}>
                <T w={600}>App font</T>
                <View style={{ ...row, gap: 8 }}>
                  {[true, false].map((hand) => (
                    <Pressable
                      key={String(hand)}
                      accessibilityRole="radio"
                      accessibilityState={{ checked: handwritten === hand }}
                      onPress={() => choose(hand)}
                      style={{
                        flex: 1,
                        alignItems: "center",
                        paddingVertical: 12,
                        borderRadius: 12,
                        borderWidth: 1,
                        borderColor: handwritten === hand ? green : line,
                        backgroundColor: handwritten === hand ? mint : "white",
                      }}
                    >
                      <Text
                        style={{
                          fontFamily: hand
                            ? "PlaypenSans_500Medium"
                            : "Inter_500Medium",
                          fontSize: 15,
                          color: handwritten === hand ? green : ink,
                        }}
                      >
                        {hand ? "Playpen Sans" : "Inter"}
                      </Text>
                    </Pressable>
                  ))}
                </View>
              </View>
              {user && (
                <Button
                  soft
                  label="Gmail discovery"
                  on={() => open("Gmail discovery")}
                />
              )}
              {user && (
                <Button
                  label="Edit profile"
                  on={() => open("Edit profile", { name })}
                />
              )}
              {user && (
                <Button
                  soft
                  label="Change password"
                  on={() => open("Change password")}
                />
              )}
              {user && (
                <Button
                  label="Privacy & data"
                  soft
                  on={() => {
                    open("Privacy & data");
                    void previewEnabled()
                      .then(displayPreference)
                      .catch(() => displayPreference(null));
                  }}
                />
              )}
              {sessionButton}
              {releaseInfo && <T size={12} c={gray}>{releaseInfo}</T>}
            </View>
          )}
        </Rise>
      </ScrollView>
      {!wide && (
        <View
          style={{
            ...between,
            backgroundColor: "#18171c",
            padding: 7,
            marginHorizontal: 12,
            marginBottom: 8,
            borderRadius: 34,
            boxShadow: "0 8px 22px #11111122",
          }}
        >
          {pages.slice(0, 2).map(nav)}
          <Pressable
            accessibilityLabel="Add refund"
            onPress={() => open("Add refund")}
            style={({ pressed }) => ({
              backgroundColor: "#fe9e29",
              borderRadius: 28,
              padding: 11,
              transform: [{ scale: pressed ? 0.94 : 1 }],
            })}
          >
            <Plus color={ink} />
          </Pressable>
          {pages.slice(2).map((p, i) => nav(p, i + 2))}
        </View>
      )}
      <Modal
        transparent
        animationType="fade"
        visible={!!modal}
        onRequestClose={() => {
          if (!busy) show("");
        }}
      >
        <View
          style={{
            flex: 1,
            backgroundColor: "#15141988",
            justifyContent: "center",
            padding: 16,
          }}
        >
          <ScrollView
            keyboardShouldPersistTaps="handled"
            automaticallyAdjustKeyboardInsets
            style={{
              flexGrow: 0,
              backgroundColor: "white",
              borderRadius: 24,
              width: "100%",
              maxWidth: 440,
              alignSelf: "center",
              maxHeight: "90%",
            }}
            contentContainerStyle={{ padding: 24, gap: 17 }}
          >
            <View style={between}>
              <T size={21} w={700}>
                {modal}
              </T>
              <Pressable
                accessibilityLabel="Close"
                disabled={busy}
                onPress={() => show("")}
              >
                <X color={gray} />
              </Pressable>
            </View>
            {modal === "Recovery assistant" && packet && (
              <FollowUp
                packet={packet}
                id={fields.id}
                busy={busy}
                run={run}
                back={() => {
                  if (packet.demo) open("Notifications");
                  else if (selected) detail(selected);
                }}
              />
            )}
            {modal === "Notifications" && (
              <>
                <View style={{ ...card, backgroundColor: mint, gap: 9 }}>
                  <T w={700} size={16}>
                    Deadline reminders
                  </T>
                  {!owner ? (
                    <T>
                      {publicDemo
                        ? "Reminders are off in the demo."
                        : "Sign in to enable reminders for your refunds."}
                    </T>
                  ) : !alerts.native ? (
                    <T>Open the mobile app to schedule device alerts.</T>
                  ) : (
                    <>
                      <T size={13}>
                        At 10 am IST, one day before, on the due date and 2 and
                        7 days later. Alerts show merchant and balance on this
                        device.
                      </T>
                      {alerts.enabled && (
                        <T c={green}>
                          {alerts.count} upcoming alerts · up to 60 scheduled
                        </T>
                      )}
                      {!!alerts.error && (
                        <>
                          <T c="#ab402f">{alerts.error}</T>
                          <Button soft label="Retry sync" on={alerts.retry} />
                        </>
                      )}
                      <Button
                        label={
                          alerts.enabled
                            ? "Turn off reminders"
                            : "Enable reminders"
                        }
                        soft={alerts.enabled}
                        disabled={busy || loading || failed}
                        on={() => run(alerts.toggle)}
                      />
                      {remote.available && (
                        <>
                          <T w={700}>Gmail activity alerts</T>
                          <T size={13}>
                            Get a private alert for new scan results. Enable Gmail
                            monitoring for background scans. Expo, Apple or Google
                            deliver the alert without refund details.
                          </T>
                          {!!remote.problem && <T c="#ab402f">{remote.problem}</T>}
                          <Button
                            label={remote.enabled ? "Turn off Gmail alerts" : "Enable Gmail alerts"}
                            soft={remote.enabled}
                            disabled={busy || loading || failed}
                            on={() => run(remote.toggle)}
                          />
                        </>
                      )}
                    </>
                  )}
                </View>
                {!!message && <Notice message={message} />}
                {owner && (
                  <AutoActivity
                    key={owner}
                    entries={events}
                    error={activityError}
                    busy={busy}
                    lastPage={lastPage}
                    more={() => void refreshActivity(events.length)}
                    reload={() => void refreshActivity()}
                    change={(id, action) => run(async () => {
                      const version = generation.current;
                      await request("/gmail/activity/" + id + "/" + action, {});
                      if (version !== generation.current) return;
                      if (action === "undo") await refreshLedger();
                      else await refreshActivity();
                    })}
                  />
                )}
                <Inbox records={records} detail={detail} />
              </>
            )}
            {modal === "Time period" &&
              ["All time", "This month"].map((p) => (
                <Pressable
                  style={between}
                  key={p}
                  onPress={() => {
                    periodSet(p);
                    show("");
                  }}
                >
                  <T>{p}</T>
                  {p === period && <Check color={green} />}
                </Pressable>
              ))}
            {modal === "Read refund" && (
              <ReadRefund
                busy={busy}
                run={run}
                clear={() => note("")}
                review={(draft) => {
                  const {
                    merchant,
                    amount,
                    due,
                    reference,
                    status,
                    timeline,
                    category,
                  } = draft;
                  open("Review refund", {
                    merchant: merchant || "",
                    amount: amount || "",
                    due: due || draft.estimated_due || "",
                    timeline: timeline || "",
                    start: draft.initiated_on || "",
                    estimate: draft.estimated_due || "",
                    assumed: draft.initiated_on ? "" : "yes",
                    reference: reference || "",
                    summary: [
                      draft.fallback
                        ? "Gemini unavailable. Read without AI"
                        : null,
                      category,
                      timeline,
                      status !== "unknown" ? status : null,
                    ]
                      .filter(Boolean)
                      .join(" · "),
                  });
                }}
              />
            )}
            {(modal === "Add refund" || modal === "Review refund") && (
              <>
                {modal === "Add refund" ? (
                  user ? (
                    <Button
                      soft
                      disabled={busy}
                      label="Read screenshot or message"
                      on={() => open("Read refund")}
                    />
                  ) : (
                    <T c={gray}>
                      {publicDemo
                        ? "Enter a fictional refund."
                        : "Sign in to extract details from a screenshot or message."}
                    </T>
                  )
                ) : (
                  <>
                    <T c={green} w={600}>
                      {fields.summary || "Extracted details"}
                    </T>
                    <T c={gray}>
                      Check each field and confirm the deadline. Saving creates
                      a pending refund. Confirm received money separately.
                    </T>
                    {records.some(
                      (r) =>
                        r.merchant.toLowerCase() ===
                          fields.merchant.trim().toLowerCase() &&
                        ((fields.reference.trim() &&
                          r.reference?.toLowerCase() ===
                            fields.reference.trim().toLowerCase()) ||
                          r.expected_paise ===
                            Math.round(Number(fields.amount) * 100)),
                    ) && (
                      <T c="#ab402f">
                        Possible duplicate. Check your existing refunds before
                        saving.
                      </T>
                    )}
                  </>
                )}
                {field("merchant", "Merchant", "Amazon")}
                {field("amount", "Expected amount (₹)", "499.00")}
                {user && (
                  <>
                    {fields.estimate && fields.due === fields.estimate && (
                      <T c={green}>
                        Estimated deadline · {fields.estimate} ·{" "}
                        {fields.assumed
                          ? "counted from today"
                          : "from initiation"}
                        . Check the date below.
                      </T>
                    )}
                    <Button
                      soft
                      label={
                        fields.calculate
                          ? "Hide calculator"
                          : "Calculate deadline"
                      }
                      on={() =>
                        edit({
                          ...fields,
                          calculate: fields.calculate ? "" : "yes",
                          start: fields.start || day(),
                        })
                      }
                    />
                    {fields.calculate && (
                      <View style={{ ...card, gap: 10, padding: 14 }}>
                        <T size={13} c={gray}>
                          Count from the next day. Business days skip weekends
                          and Indian public holidays. Add local bank closures if
                          needed. Ranges use the last day.
                        </T>
                        {field("start", "Initiated on", "YYYY-MM-DD")}
                        {field(
                          "timeline",
                          "Refund timeline",
                          "5-7 business days",
                        )}
                        {field(
                          "state",
                          "State code (optional)",
                          "MH, KA or DL",
                        )}
                        {field(
                          "closures",
                          "Extra closures (optional)",
                          "2027-01-01, 2027-01-04",
                        )}
                        <Button
                          disabled={busy}
                          label="Use calculated date"
                          on={() =>
                            run(async () => {
                              const { due } = await request("/deadline", {
                                start: fields.start,
                                timeline: fields.timeline || "",
                                state: fields.state || "",
                                closures: (fields.closures || "")
                                  .split(",")
                                  .map((d) => d.trim())
                                  .filter(Boolean),
                              });
                              edit((prev) => ({
                                ...prev,
                                due,
                                estimate: due,
                                calculate: "",
                                assumed: "",
                              }));
                            })
                          }
                        />
                      </View>
                    )}
                  </>
                )}
                {!fields.calculate &&
                  field("start", "Initiated on (optional)", "YYYY-MM-DD")}
                {field("due", "Expected date (optional)", "YYYY-MM-DD")}
                {field(
                  "reference",
                  "Order reference (optional)",
                  "Order or refund ID",
                )}
                <Button
                  disabled={busy}
                  label="Save refund"
                  on={() =>
                    run(async () => {
                      const r = create(
                        fields.merchant || "",
                        fields.amount || "",
                        fields.due || "",
                        fields.reference || "",
                        fields.id,
                      );
                      if (
                        modal === "Review refund" &&
                        r.reference &&
                        records.some(
                          (x) =>
                            x.merchant.toLowerCase() ===
                              r.merchant.toLowerCase() &&
                            x.reference?.toLowerCase() ===
                              r.reference?.toLowerCase(),
                        )
                      )
                        throw Error(
                          "You already track this merchant and reference.",
                        );
                      if (fields.start) {
                        if (
                          !/^\d{4}-\d{2}-\d{2}$/.test(fields.start) ||
                          !Number.isFinite(Date.parse(fields.start)) ||
                          new Date(fields.start).toISOString().slice(0, 10) !==
                            fields.start ||
                          fields.start > day() ||
                          (r.expected_by && r.expected_by < fields.start)
                        )
                          throw Error(
                            "Check the initiation date. Use YYYY-MM-DD, on or before today and the deadline.",
                          );
                        r.initiated_on = fields.start;
                      }
                      if (fields.mailReceived) r.gmail_received_at = fields.mailReceived;
                      edit({ ...fields, id: r.id });
                      await save([r]);
                    })
                  }
                />
              </>
            )}
            {modal === "Refund details" && selected && (
              <>
                <View style={{ ...row, gap: 12 }}>
                  <Merchant name={selected.merchant} />
                  <View style={{ flex: 1 }}>
                    <T size={17} w={600}>
                      {selected.merchant}
                    </T>
                    <T c={gray}>{selected.reference || "No reference"}</T>
                  </View>
                </View>
                <T size={32} w={700}>
                  {cash(selected.expected_paise)}
                </T>
                {!!selected.gmail_received_at && (
                  <T c={gray}>Email received · {mailTime(selected.gmail_received_at)}</T>
                )}
                {[
                  ["Status", status(selected)],
                  ["Expected by", dateLabel(selected.expected_by)],
                  ["Received", cash(selected.received_paise)],
                  ["Outstanding", cash(remaining(selected))],
                ].map(([label, value]) => (
                  <View key={label} style={between}>
                    <T c={gray}>{label}</T>
                    <T w={600}>{value}</T>
                  </View>
                ))}
                {!!user && overdue(selected) && (
                  <Button
                    label="Draft refund complaint"
                    disabled={busy}
                    on={() => startRecovery(selected.id)}
                  />
                )}
                <Lifecycle
                  key={selected.id}
                  r={selected}
                  canSearch={!!user}
                  busy={busy}
                  run={run}
                  update={(r) => {
                    select(r);
                    set((prev) => prev.map((x) => (x.id === r.id ? r : x)));
                  }}
                />
                <View style={{ ...card, padding: 16, gap: 6 }}>
                  <T w={700} size={17}>Bank confirmation</T>
                  <T w={600}>{bankStatus(selected).label}</T>
                  <T size={13} c={gray}>
                    Matched by bank email · {cash(bankStatus(selected).matched)} of {cash(selected.expected_paise)}
                  </T>
                  <T size={12} c={gray}>
                    Merchant emails report a refund. Check your statement if a bank email is missing.
                  </T>
                </View>
                {selected.credits?.map((c) => (
                  <View key={c.bank_reference} style={{ gap: 6 }}>
                    <T>
                      {c.gmail_received_at ? (c.bank_email_match ? "Bank match · " : "Reviewed email · ") + mailTime(c.gmail_received_at) : "Linked credit · " + c.posted_on} · {c.bank_reference}
                    </T>
                    <Button
                      soft
                      disabled={busy}
                      label={"Unlink " + cash(c.amount_paise)}
                      on={() => run(() => changeCredit(selected, c, false))}
                    />
                  </View>
                ))}
                {field("credited", "Total received so far (₹)", "0")}
                <T c={gray} size={12}>
                  Use the total credited to your account, including any earlier
                  partial refunds. This is a manual confirmation.
                </T>
                <Button
                  label="Save confirmation"
                  disabled={busy}
                  on={() =>
                    run(async () => {
                      const amount = paise(fields.credited);
                      if (
                        amount <
                        (selected.credits || []).reduce(
                          (sum, c) => sum + c.amount_paise,
                          0,
                        )
                      )
                        throw Error(
                          "Unlink statement credits before reducing the total below them.",
                        );
                      if (amount > selected.expected_paise)
                        throw Error("The total exceeds this refund.");
                      if (user)
                        await request(
                          "/refunds/" + selected.id + "/confirmation",
                          { received_paise: amount },
                        );
                      set((prev) =>
                        prev.map((r) =>
                          r.id === selected.id
                            ? {
                                ...r,
                                received_paise: amount,
                                manual_log:
                                  amount === r.received_paise
                                    ? r.manual_log
                                    : [
                                        ...(r.manual_log || []),
                                        {
                                          day: day(),
                                          delta: amount - r.received_paise,
                                        },
                                      ],
                              }
                            : r,
                        ),
                      );
                      show("");
                    })
                  }
                />
              </>
            )}
            {modal === "WhatsApp settings" && !publicDemo && !!owner && !stale && (
              <WhatsAppSetup key={owner} gmail={() => open("Gmail discovery")} />
            )}
            {modal === "Privacy & data" && (
              <>
                <T w={700} size={19}>
                  Your data, your choice
                </T>
                {!publicDemo && !!owner && !stale && (
                  <Button soft label="WhatsApp settings" on={() => open("WhatsApp settings")} />
                )}
                <T c={gray}>
                  Gmail is optional. Clear suggestions, pause automatic scans or
                  disconnect without removing saved refunds.
                </T>
                <Button
                  label="Manage Gmail"
                  soft
                  on={() => open("Gmail discovery")}
                />
                {Platform.OS !== "web" && (
                  <>
                    <T w={700}>Dashboard preview</T>
                    <T c={gray}>
                      Keep totals and an open refund count in secure storage on
                      this device. Previews expire after 24 hours. Turning this
                      off removes the saved preview.
                    </T>
                    {enablePreview === null ? (
                      <T>Preview setting unavailable</T>
                    ) : (
                      <Button
                        soft
                        disabled={busy}
                        label={
                          enablePreview
                            ? "Turn off and clear preview"
                            : "Enable saved preview"
                        }
                        on={() =>
                          run(async () => {
                            await configurePreview(!enablePreview);
                            if (!enablePreview && !stale)
                              remember(owner, records);
                            displayPreference(!enablePreview);
                          })
                        }
                      />
                    )}
                  </>
                )}
                <T w={700}>Account and support</T>
                <PolicyLinks />
                <Button
                  soft
                  label="Google Account connections"
                  on={() =>
                    run(async () => {
                      await Linking.openURL(connections);
                    })
                  }
                />
                <Button
                  soft
                  label="Request account deletion"
                  on={() => open("Request account deletion")}
                />
              </>
            )}
            {modal === "Request account deletion" && (
              <>
                <T w={700} size={19}>
                  Delete your Backsy account
                </T>
                <T>
                  This requests permanent removal of your login, profile,
                  refunds, credits, transactions, Gmail connection and review
                  data. Your Google account and original emails stay intact.
                </T>
                <T c={gray}>
                  Send a request from your registered email. Support will verify
                  ownership before removal. Opening the draft does not send it
                  or delete anything.
                </T>
                <T w={600}>{contact}</T>
                <T c={gray}>
                  Never include passwords, PINs or statements. Disconnect Gmail
                  now to stop scans immediately.
                </T>
                <Button
                  label="Open email draft"
                  on={() =>
                    run(async () => {
                      await Linking.openURL(removal);
                    })
                  }
                />
                <Button
                  soft
                  label="Manage Gmail"
                  on={() => open("Gmail discovery")}
                />
                <Button soft label="Cancel" on={() => open("Privacy & data")} />
              </>
            )}
            {modal === "Gmail discovery" && gmailPanel}
            {modal === "Import" && (
              <>
                {user && (
                  <>
                    <Button
                      soft
                      label="Gmail discovery"
                      on={() => open("Gmail discovery")}
                    />
                    <T c={gray}>
                      Review refund and credit emails from the last 30 days.
                    </T>
                  </>
                )}
                <Button
                  label="Bank statement"
                  on={() => open("Bank statement")}
                />
                <T c={gray}>
                  Match credits from a PDF or CSV against existing refunds.
                </T>
                <Button
                  soft
                  label="Expected refunds"
                  on={() => open("Import refunds")}
                />
                <T c={gray}>Add new refunds from a CSV.</T>
              </>
            )}
            {modal === "Bank statement" && (
              <StatementReview
                records={records}
                demo={publicDemo}
                busy={busy}
                run={run}
                change={changeCredit}
                clear={() => note("")}
              />
            )}
            {modal === "Import refunds" && (
              <>
                <T c={gray}>
                  Choose a CSV of expected refunds with these columns. Use a
                  unique reference per merchant. Up to 100 rows, 1 MB.
                </T>
                <View
                  style={{
                    padding: 14,
                    backgroundColor: mint,
                    borderRadius: 12,
                    gap: 8,
                  }}
                >
                  <T size={12}>merchant,amount,expected_by,reference</T>
                  <T size={12}>Amazon,499,2026-12-30,AMZ-42</T>
                </View>
                <Button
                  label="Choose CSV"
                  disabled={busy}
                  on={() =>
                    run(async () => {
                      const rows = await pick();
                      if (rows.length) {
                        preview(rows);
                        open("Review import");
                      }
                    })
                  }
                />
              </>
            )}
            {modal === "Review import" && (
              <>
                <T>{batch.length} entries · identical references are merged</T>
                {batch.map((r, i) => (
                  <View style={between} key={i}>
                    <T>{r.merchant}</T>
                    <T>{cash(r.expected_paise)}</T>
                  </View>
                ))}
                <Button
                  disabled={busy}
                  label="Import refunds"
                  on={() => run(() => save(batch))}
                />
              </>
            )}
            {modal === "Edit profile" && (
              <>
                {field("name", "Display name", "Your name")}
                <Button
                  label="Save"
                  on={() =>
                    run(async () => {
                      const profile = await request("/profile", {
                        display_name: fields.name,
                      });
                      setName(profile.display_name);
                      show("");
                    })
                  }
                />
              </>
            )}
            {modes.some((mode) => mode === modal) && (
              <Access
                initial={modal as (typeof modes)[number]}
                onTitle={show}
              />
            )}
            {!!message && modal !== "Notifications" && (
              <Notice message={message} />
            )}
            {busy && <Progress />}
          </ScrollView>
        </View>
      </Modal>
    </View>
  );
}

function StatementReview({
  records,
  demo,
  busy,
  run,
  change,
  clear,
}: {
  records: Refund[];
  demo: boolean;
  busy: boolean;
  run: (fn: () => Promise<void>) => void;
  change: (r: Refund, c: Credit, linked: boolean) => Promise<void>;
  clear: () => void;
}) {
  const [report, setReport] = useState<
    ReturnType<typeof parseStatement> & {
      sample?: boolean;
      invalid?: number;
      unsupported?: number[];
      semantic?: boolean;
    }
  >();
  const [document, selectPDF] = useState<{ name: string; pdf: string } | null>(
    null,
  );
  const [password, setPassword] = useState("");
  const [expanded, expand] = useState(false);
  function previewPDF() {
    if (!document) return;
    run(async () => {
      try {
        const report = await request("/statements/pdf", {
          pdf: document.pdf,
          password,
        });
        setReport(report);
        selectPDF(null);
        move(0);
      } finally {
        setPassword("");
      }
    });
  }
  const [index, move] = useState(0);
  const entry = report?.entries[index];
  const owner =
    entry &&
    records.find((r) =>
      r.credits?.some((c) => c.bank_reference === entry.bank_reference),
    );
  const prior = owner?.credits?.find(
    (c) => c.bank_reference === entry?.bank_reference,
  );
  function read(sample = false) {
    run(async () => {
      const raw = sample
        ? "Date,Description,Reference,Credit,Debit\n2026-12-10,Flipkart OD3291,TX100,1000,\n2026-12-11,Myntra,TX101,1299,\n2026-12-12,Salary,TX102,50000,\n2026-12-13,Coffee,TX103,,100"
        : await readCSV();
      if (raw === null) return;
      setReport(parseStatement(raw));
      move(0);
    });
  }
  if (document)
    return (
      <>
        <T w={700}>{document.name}</T>
        <T c={gray}>
          Preview sends this PDF and its optional password to the Backsy server
          for in-memory parsing. No statement is sent to Gemini.
        </T>
        <TextInput
          accessibilityLabel="PDF password"
          autoCapitalize="none"
          autoCorrect={false}
          secureTextEntry
          autoComplete="off"
          placeholder="PDF password (if required)"
          placeholderTextColor={gray}
          style={input}
          value={password}
          editable={!busy}
          onChangeText={setPassword}
        />
        <Button
          label={busy ? "Reading statement…" : "Preview credits"}
          on={previewPDF}
          disabled={busy}
        />
        <Button
          soft
          label="Choose another file"
          disabled={busy}
          on={() => {
            clear();
            setPassword("");
            selectPDF(null);
          }}
        />
      </>
    );
  const linked =
    report?.entries.filter((e) =>
      records.some((r) =>
        r.credits?.some(
          (c) =>
            c.bank_reference === e.bank_reference &&
            c.amount_paise === e.amount_paise &&
            c.posted_on === e.posted_on,
        ),
      ),
    ) || [];
  const matchedIds = new Set<string>();
  const suggested =
    report?.entries.filter((e) => {
      if (linked.includes(e)) return false;
      const options = suggestions(e, records);
      for (const option of options) matchedIds.add(option.refund.id);
      return options.length > 0;
    }) || [];
  const noSuggestion = records.filter(
    (r) =>
      remaining(r) > 0 &&
      !matchedIds.has(r.id) &&
      !r.credits?.some((c) =>
        linked.some((e) => e.bank_reference === c.bank_reference),
      ),
  );
  return (
    <>
      {!report && !demo && (
        <>
          <T w={700} size={16}>
            PDF statement
          </T>
          <T c={gray}>
            Text-based INR statements up to 5 MB and 40 pages. Scans are
            unsupported. Password-protected files are welcome.
          </T>
          <Button
            label="Choose PDF"
            disabled={busy}
            on={() => run(async () => selectPDF(await pickStatementPDF()))}
          />
          <T w={700} size={16}>
            CSV statement
          </T>
        </>
      )}
      {!report && demo && !publicDemo && (
        <T c={green}>Sign in for PDF statements and intelligent matching.</T>
      )}
      {!report && (
        <>
          <T>
            Use Date, Description, Reference and Credit columns. Each credit
            needs a unique bank reference.
          </T>
          <T c={gray}>
            CSV up to 1 MB · 5,000 rows. Parsed on this device. Only confirmed
            amounts, dates and bank references are saved
            {demo ? " in this demo session" : " to your account"}.
          </T>
        </>
      )}
      {report?.sample && (
        <T c={green} w={600}>
          Sample PDF · Read-only preview against your refunds
        </T>
      )}
      {report && (
        <T c={gray}>
          {report.entries.length}{" "}
          {report.entries.length === 1 ? "credit" : "credits"} ·{" "}
          {report.skipped} skipped · {report.duplicates}{" "}
          {report.duplicates === 1 ? "duplicate" : "duplicates"}
        </T>
      )}
      {report && (
        <>
          <View style={{ ...card, padding: 14, backgroundColor: mint, gap: 6 }}>
            <T w={700}>
              {linked.length} linked ·{" "}
              {cash(linked.reduce((n, e) => n + e.amount_paise, 0))} confirmed
            </T>
            <T>
              {suggested.length} suggested ·{" "}
              {report.entries.length - linked.length - suggested.length} to
              check
            </T>
            <T size={12} c={gray}>
              Only linked credits count. Check all amounts and dates against
              your statement.
            </T>
          </View>
          {!!noSuggestion.length && (
            <>
              <Button
                soft
                label={
                  (expanded ? "Hide" : "Show") +
                  " refunds without a match (" +
                  noSuggestion.length +
                  ")"
                }
                on={() => expand(!expanded)}
              />
              {expanded && (
                <View style={{ gap: 9 }}>
                  <T c={gray} size={12}>
                    These open refunds have no linked or suggested credit in
                    this file. The payment may fall outside the statement
                    period.
                  </T>
                  {noSuggestion.map((r) => (
                    <View key={r.id} style={between}>
                      <View style={{ flex: 1 }}>
                        <T>{r.merchant}</T>
                        <T c={gray} size={12}>
                          {r.reference || dateLabel(r.expected_by)}
                        </T>
                      </View>
                      <T w={600}>{cash(remaining(r))}</T>
                    </View>
                  ))}
                </View>
              )}
            </>
          )}
          {!!report.invalid && (
            <T c="#ab402f">
              {report.invalid} {report.invalid === 1 ? "row" : "rows"} could not
              be read. Review the original or import CSV.
            </T>
          )}
          {!!report.unsupported?.length && (
            <T c="#ab402f">
              No supported table on pages {report.unsupported.join(", ")}.
            </T>
          )}
          {report.semantic === false && (
            <T c={gray}>
              Matching model unavailable. Using reference and merchant rules.
            </T>
          )}
          {suggested.some((e) => e !== entry) && (
            <Button
              soft
              disabled={busy}
              label="Next suggestion"
              on={() => {
                clear();
                move(
                  report.entries.indexOf(
                    suggested.find((e) => report.entries.indexOf(e) > index) ||
                      suggested[0],
                  ),
                );
              }}
            />
          )}
        </>
      )}
      {entry && (
        <>
          <View style={between}>
            <Button
              soft
              disabled={busy || !index}
              label="Previous"
              on={() => {
                clear();
                move(index - 1);
              }}
            />
            <T>
              {index + 1} / {report!.entries.length}
            </T>
            <Button
              soft
              disabled={busy || index + 1 === report!.entries.length}
              label="Next"
              on={() => {
                clear();
                move(index + 1);
              }}
            />
          </View>
          <T size={28} w={700}>
            {cash(entry.amount_paise)}
          </T>
          <T>{entry.description}</T>
          <T c={gray}>
            {entry.posted_on} · {entry.bank_reference}
          </T>
          {owner && prior ? (
            prior.amount_paise !== entry.amount_paise ||
            prior.posted_on !== entry.posted_on ? (
              <T>
                This reference is already linked to a different payment. Check
                your statement.
              </T>
            ) : (
              <>
                <T c={green} w={700}>
                  Linked to {owner.merchant} · {cash(remaining(owner))}
                  outstanding
                </T>
                <Button
                  soft
                  disabled={busy || report?.sample}
                  label="Undo link"
                  on={() => run(() => change(owner, entry, false))}
                />
              </>
            )
          ) : (
            <Matches
              entry={entry}
              records={records}
              busy={busy}
              previewOnly={report?.sample}
              confirm={(r) => run(() => change(r, entry, true))}
            />
          )}
        </>
      )}
      {!demo && report && entry && !entry.matches && !owner && (
        <>
          <T c={gray} size={12}>
            Optional matching sends just this credit to the Backsy server for
            vector search on the server.
          </T>
          <Button
            soft
            disabled={busy}
            label="Find similar merchants"
            on={() =>
              run(async () => {
                const response = await request("/statements/match", entry);
                setReport({
                  ...report,
                  semantic: response.semantic,
                  entries: report.entries.map((e, i) =>
                    i === index ? response.entries[0] : e,
                  ),
                });
              })
            }
          />
        </>
      )}
      {report ? (
        <Button
          soft
          disabled={busy}
          label="New statement"
          on={() => {
            clear();
            setReport(undefined);
            expand(false);
            move(0);
          }}
        />
      ) : publicDemo ? null : (
        <Button
          soft={!demo}
          disabled={busy}
          label="Choose CSV"
          on={() => read()}
        />
      )}
      {demo && (
        <Button
          soft
          disabled={busy}
          label="Try sample statement"
          on={() => read(true)}
        />
      )}
    </>
  );
}
function Matches({
  previewOnly,
  entry,
  records,
  busy,
  confirm,
}: {
  previewOnly?: boolean;
  entry: import("./statement").Entry;
  records: Refund[];
  busy: boolean;
  confirm: (r: Refund) => void;
}) {
  const matches = suggestions(entry, records);
  if (!matches.length)
    return (
      <T>
        No matching merchant or reference with enough outstanding. This credit
        will stay unlinked.
      </T>
    );
  return (
    <>
      <T c={gray}>
        {previewOnly
          ? "This is a sample suggestion. Your balance will not change."
          : "Check the details first. Confirming adds to the received total. Skip payments you already recorded manually."}
      </T>
      {matches.map(({ refund: r, reason }) => (
        <View
          key={r.id}
          style={{
            gap: 7,
            borderTopWidth: 1,
            borderColor: line,
            paddingTop: 12,
          }}
        >
          <T w={700}>
            {r.merchant} · {r.reference}
          </T>
          <T c={gray}>{reason}</T>
          <T>
            {cash(remaining(r))} outstanding →{" "}
            {cash(remaining(r) - entry.amount_paise)} left
          </T>
          {!previewOnly && (
            <Button
              disabled={busy}
              label={"Confirm " + cash(entry.amount_paise)}
              on={() => confirm(r)}
            />
          )}
        </View>
      ))}
    </>
  );
}

function ReadRefund({
  busy,
  run,
  clear,
  review,
}: {
  busy: boolean;
  run: (fn: () => Promise<void>) => void;
  clear: () => void;
  review: (draft: Draft) => void;
}) {
  const [text, write] = useState("");
  const [photo, choose] = useState<{ name: string; image: string } | null>(
    null,
  );
  const active = useRef(true);
  useEffect(() => {
    active.current = true;
    return () => {
      active.current = false;
    };
  }, []);
  function extract(gemini: boolean) {
    run(async () => {
      const result: Draft = await request(
        "/extract",
        photo ? { image: photo.image, gemini } : { text: text.trim(), gemini },
      );
      if (active.current) review(result);
    });
  }
  return (
    <>
      <T w={600}>One refund per message</T>
      <T c={gray}>
        Crop out account numbers, OTPs and other personal details before
        sharing.
      </T>
      {photo ? (
        <>
          <T>{photo.name}</T>
          <Button
            soft
            disabled={busy}
            label="Remove screenshot"
            on={() => {
              choose(null);
              clear();
            }}
          />
        </>
      ) : (
        <>
          <TextInput
            accessibilityLabel="Refund message"
            multiline
            editable={!busy}
            value={text}
            maxLength={12000}
            placeholder="Paste a refund SMS or email here"
            placeholderTextColor="#849590"
            style={{ ...input, height: 125, textAlignVertical: "top" }}
            onChangeText={(v) => {
              clear();
              write(v);
            }}
          />
          {!text.trim() && (
            <Button
              soft
              disabled={busy}
              label="Choose screenshot from Files"
              on={() => run(async () => choose(await pickScreenshot()))}
            />
          )}
        </>
      )}
      <T size={12} c={gray}>
        Backsy’s server reads your upload. Gemini sends your message or image to
        Google. Use only synthetic examples with the free tier.
      </T>
      <Button
        label={busy ? "Reading…" : "Read without Gemini"}
        disabled={busy || (!photo && !text.trim())}
        on={() => extract(false)}
      />
      <Button
        soft
        label="Extract with Gemini"
        disabled={busy || (!photo && !text.trim())}
        on={() => extract(true)}
      />
    </>
  );
}

type AutoEvent = {
  gmail_received_at?: string | null;
  id: string;
  refund_id: string;
  kind: "created" | "partial" | "completed";
  merchant: string;
  amount_paise: number;
  balance_paise: number;
  created_at: string;
  read_at: string | null;
  undone_at: string | null;
};

function AutoActivity({
  entries, error, busy, change, more, reload, lastPage,
}: {
  entries: AutoEvent[];
  lastPage: boolean;
  error: string;
  busy: boolean;
  change: (id: string, action: "read" | "undo") => void;
  more: () => void;
  reload: () => void;
}) {
  const [confirming, confirm] = useState("");
  const [limit, expand] = useState(4);
  if (!entries.length && !error) return null;
  return (
    <View style={{ gap: 10 }}>
      <T w={700} size={17}>Automatic updates</T>
      {!!error && (
        <>
          <T c="#ab402f">{error}</T>
          <Button soft label="Refresh activity" on={reload} />
        </>
      )}
      {entries.slice(0, limit).map((e) => {
        const created = e.kind === "created";
        const headline = created ? "Refund added" :
          e.kind === "partial" ? "Partial credit" : "Refund completed";
        return (
          <View key={e.id} style={{ ...card, gap: 8, padding: 16,
            backgroundColor: e.read_at ? "white" : mint }}>
            <View style={between}>
              <T w={700} c={green} size={13}>
                {e.undone_at ? "Undone" : headline}
              </T>
              <T size={12} c={gray}>{e.gmail_received_at ? "Gmail · " + mailTime(e.gmail_received_at) : "Recorded " + new Date(e.created_at).toLocaleDateString()}</T>
            </View>
            <T w={700} size={18}>{e.merchant} · {cash(e.amount_paise)}</T>
            <T c={gray} size={13}>
              {created ? "Merchant notice with an order ID" :
                "Bank credit matched by merchant and order ID"}
              {!e.undone_at && !created ? " · " + cash(e.balance_paise) + " left at the time" : ""}
            </T>
            {e.undone_at ? (
              <T size={13}>Reversed on {new Date(e.undone_at).toLocaleDateString()}</T>
            ) : confirming === e.id ? (
              <>
                <T>{created ? "Remove this automatically added refund?" :
                  "Unlink this credit and restore the outstanding amount?"}</T>
                <Button disabled={busy} label="Confirm undo" on={() => {
                  confirm("");
                  change(e.id, "undo");
                }} />
                <Button disabled={busy} soft label="Cancel" on={() => confirm("")} />
              </>
            ) : (
              <View style={{ ...row, gap: 8, flexWrap: "wrap" }}>
                {!e.read_at && <Button disabled={busy} soft label="Mark read" on={() => change(e.id, "read")} />}
                <Button disabled={busy} soft label="Undo" on={() => confirm(e.id)} />
              </View>
            )}
          </View>
        );
      })}
      {(limit < entries.length || !lastPage) && (
        <Button disabled={busy} soft label="Show older updates" on={() => {
          if (limit >= entries.length) more();
          expand(limit + 4);
        }} />
      )}
    </View>
  );
}

function Inbox({
  records,
  detail,
}: {
  records: Refund[];
  detail: (r: Refund) => void;
}) {
  const pending = records
    .filter((r) => remaining(r) > 0 && r.expected_by)
    .sort((a, b) => a.expected_by!.localeCompare(b.expected_by!));
  const week = weeklyActivity(records, day(-6), day());
  const sections: [string, Refund[]][] = [
    ["Action required", pending.filter((r) => r.expected_by! <= day())],
    ["Upcoming", pending.filter((r) => r.expected_by! > day())],
    ["Activity", records.filter((r) => r.received_paise > 0)],
  ];
  return (
    <>
      <View style={{ ...card, padding: 16, gap: 6 }}>
        <T w={700} size={16}>Last 7 days</T>
        <T size={22} w={700}>{cash(week.received)}</T>
        <T size={13} c={gray}>
          Net credits and adjustments across {week.count} {week.count === 1 ? "refund" : "refunds"}
        </T>
      </View>
      {sections.map(([label, items]) => (
        <View key={label} style={{ gap: 10 }}>
          <T w={700} size={16}>
            {label} · {items.length}
          </T>
          {!items.length && (
            <T c={gray} size={13}>
              Nothing here yet
            </T>
          )}
          {items.map((r) => {
            const activity = label === "Activity";
            const days = r.expected_by
              ? Math.round(
                  (Date.parse(day()) - Date.parse(r.expected_by)) / 86400000,
                )
              : 0;
            const caption = activity
              ? remaining(r)
                ? "Partial payment"
                : "Received"
              : days > 0
                ? days + "d overdue"
                : days === 0
                  ? "Due today"
                  : "Due " + dateLabel(r.expected_by);
            return (
              <Pressable
                key={r.id}
                accessibilityRole="button"
                onPress={() => detail(r)}
                style={{
                  ...between,
                  gap: 8,
                  paddingVertical: 10,
                  borderBottomWidth: 1,
                  borderColor: line,
                }}
              >
                <View style={{ flex: 1, gap: 4 }}>
                  <T w={600}>{r.merchant}</T>
                  <T size={12} c={!activity && days > 0 ? "#ab402f" : gray}>
                    {caption}
                    {!activity && days >= 7 ? " · Contact merchant" : ""}
                  </T>
                </View>
                <T w={600} c={activity ? green : ink}>
                  {cash(activity ? r.received_paise : remaining(r))}
                </T>
                <ChevronRight color={gray} size={15} />
              </Pressable>
            );
          })}
        </View>
      ))}
    </>
  );
}

type MailItem = {
  review_notice?: boolean;
  received_at_ms?: number;
  due_estimated?: boolean;
  explicit_start?: boolean;
  id: string;
  kind: "refund" | "credit";
  merchant: string;
  amount: string;
  reference: string;
  date: string;
  sender: string;
  due: string;
  timeline: string;
  start: string;
  status: string;
};
type MailReport = {
  incomplete?: MailItem[];
  automation?: boolean;
  unread_updates?: number;
  reconnect?: boolean;
  configured: boolean;
  connected: boolean;
  address: string;
  monitoring: boolean;
  items: MailItem[];
  problem?: string;
  count: number;
  more: boolean;
  synced_at: string | null;
};

function GmailReview({
  track,
  home,
  manage,
  refreshLedger,
  activity,
  manual,
  records,
  busy,
  run,
  approved,
  review,
}: {
  records: Refund[];
  busy: boolean;
  run: (task: () => Promise<void>) => void;
  track: (item: MailItem) => void;
  home: boolean;
  manage: () => void;
  refreshLedger: () => Promise<void>;
  activity: () => void;
  manual: () => void;
  approved: (id: string) => Promise<void>;
  review: (item: MailItem) => void;
}) {
  const [report, setReport] = useState<MailReport>();
  const [confirmAuto, explain] = useState(false);
  const synced = useRef<string | null>(null);
  const [problem, setProblem] = useState("");
  const [disconnect, ask] = useState(false);
  const [clearing, confirmClear] = useState(false);
  const [page, setPage] = useState(0);
  const [pin, setPin] = useState("");
  const [pending, setPending] = useState(false);
  const [ranked, setRanked] = useState<Ranked[]>([]);
  const sequence = useRef(0);
  const matchKey = useRef("");
  const refresh = useCallback(async () => {
    const id = ++sequence.current;
    try {
      const next: MailReport = await request("/gmail/status");
      if (id !== sequence.current) return;
      if (!next.connected || next.synced_at !== synced.current) {
        matchKey.current = "";
        setRanked([]);
      }
      setReport(next);
      if (next.automation && next.synced_at && next.synced_at !== synced.current) {
        await refreshLedger();
        if (id !== sequence.current) return;
      }
      synced.current = next.synced_at;
      if (!home && next.connected && !next.automation && next.items.some((x) => x.kind === "credit")) {
        const key = next.items.map((item) => item.id).join(",");
        if (!home || key !== matchKey.current) {
          const results = await request("/gmail/matches");
          if (id !== sequence.current) return;
          matchKey.current = key;
          setRanked(results);
        }
      } else {
        matchKey.current = "";
        setRanked([]);
      }

      setProblem("");
    } catch {
      if (id === sequence.current)
        setProblem("Could not check Gmail. Check the API and try again.");
    }
  }, [home, refreshLedger]);
  useEffect(() => {
    const initial = setTimeout(refresh, 0);
    const listener = AppState.addEventListener("change", (s) => {
      if (s === "active") refresh();
    });
    const timer = setInterval(
      () => {
        if (
          AppState.currentState === "active" &&
          (!pending && report?.monitoring)
        )
          refresh();
      },
      60000,
    );
    return () => {
      listener.remove();
      clearInterval(timer);
      clearTimeout(initial);
    };
  }, [pending, report?.monitoring, refresh]);
  function action(path: string, body: object = {}) {
    run(async () => {
      try {
        await request("/gmail/" + path, body);
        explain(false);
        ask(false);
        confirmClear(false);
        if (path === "clear" || path === "disconnect") {
          sequence.current += 1;
          setReport(undefined);
          setRanked([]);
          setPin("");
          setPending(false);
        }
        setPage(0);
      } finally {
        await refresh();
      }
    });
  }
  const fallback = (
    <View style={{ gap: 10 }}>
      <T w={700}>Use a single email</T>
      <T c={gray}>
        Paste a refund notice or choose a screenshot. No Gmail connection
        needed.
      </T>
      <Button
        soft
        disabled={busy}
        label="Read email or screenshot"
        on={manual}
      />
    </View>
  );
  const [autoCheck, setAutoCheck] = useState(false);
  const [phase, setPhase] = useState("");
  const [fallbackCode, showCode] = useState(false);
  const stop = useRef<() => void>(() => {});
  const pairing = useRef(false);
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      sequence.current += 1;
      stop.current();
    };
  }, []);

  async function complete(code: string, channel?: BroadcastChannel) {
    if (!mounted.current || pairing.current || !/^\d{8}$/.test(code)) return;
    pairing.current = true;
    setProblem("");
    setPhase("Connecting Gmail…");
    try {
      await request("/gmail/pair", { code });
      if (!mounted.current) return;
      if (channel) {
        try { channel.postMessage("paired"); } catch { /* Tab already closed. */ }
      }
      setPending(false);
      setPin("");
      setPhase("Checking the last 30 days…");
      await request("/gmail/scan", {});
      if (mounted.current && autoCheck && !report?.connected) {
        await request("/gmail/monitor", { enabled: true });
      }
    } catch (e) {
      if (!mounted.current) return;
      await refresh();
      setProblem(e instanceof Error ? e.message : "Try connecting again.");
      return;
    } finally {
      stop.current();
      setPending(false);
      setPhase("");
      pairing.current = false;
    }
    if (mounted.current) await refresh();
  }

  function begin() {
    if (busy || pairing.current) return;
    stop.current();
    setPending(false);
    setPin("");
    showCode(false);
    setProblem("");
    const web = Platform.OS === "web";
    const tab = web ? window.open("about:blank", "_blank") : null;
    if (web && !tab) {
      setProblem("Allow pop-ups for Backsy, then try again.");
      return;
    }
    if (tab) tab.opener = null;
    let stopped = false;
    let channel: BroadcastChannel | undefined;
    let listener: { remove: () => void } | undefined;
    let expiry: ReturnType<typeof setTimeout> | undefined;
    stop.current = () => {
      stopped = true;
      channel?.close();
      listener?.remove();
      clearTimeout(expiry);
    };
    run(async () => {
      try {
        const { url, flow } = await request("/gmail/connect", {
          platform: web ? "web" : "native",
          reconnect: !!report?.connected,
        });
        if (stopped) { tab?.close(); return; }
        if (flow && web && typeof BroadcastChannel !== "undefined") {
          channel = new BroadcastChannel("backsy-" + flow);
          channel.onmessage = ({ data }) => {
            if (!stopped && typeof data === "string") void complete(data, channel);
          };
        } else if (flow && !web) {
          listener = Linking.addEventListener("url", ({ url }) => {
            const code = returnedPin(url, flow);
            if (code && !stopped) void complete(code);
          });
        } else showCode(true);
        setPending(true);
        expiry = setTimeout(() => {
          if (stopped || pairing.current) return;
          stop.current();
          setPending(false);
          setProblem("Connection expired. Try again.");
        }, 600000);
        if (tab) tab.location.replace(url);
        else await Linking.openURL(url);
      } catch (error) {
        tab?.close();
        stop.current();
        setPending(false);
        throw error;
      }
    });
  }

  const connection = (
    <>
      {!pending && !report?.connected && (
        <Pressable
          accessibilityRole="checkbox"
          accessibilityState={{ checked: autoCheck }}
          onPress={() => setAutoCheck(!autoCheck)}
          style={{ ...card, padding: 14, gap: 4 }}
        >
          <T w={700}>{autoCheck ? "☑" : "☐"} Check for new refunds automatically</T>
          <T size={13} c={gray}>Optional. About every 15 minutes while the server is awake, even after sign-out. Pause anytime.</T>
        </Pressable>
      )}
      <Button
        disabled={busy}
        on={begin}
        label={pending ? "Restart Google sign-in" : report?.connected
          ? "Reconnect Gmail" : "Connect Gmail · Test users"}
      />
      {pending && (
        <>
          <T>Finish in Google. Backsy will check the last 30 days when you return.</T>
          {!fallbackCode ? (
            <Button soft label="Enter a code instead" on={() => showCode(true)} />
          ) : (
            <>
              <TextInput accessibilityLabel="Google pairing code" placeholder="8-digit code from browser"
                keyboardType="number-pad" maxLength={8} value={pin} onChangeText={setPin}
                style={{ padding: 14, borderRadius: 12, borderWidth: 1, borderColor: gray, fontSize: 17 }} />
              <Button disabled={busy || !/^\d{8}$/.test(pin)} label="Confirm connection" on={() => void complete(pin)} />
            </>
          )}
          <Button soft label="Cancel" on={() => { stop.current(); setPending(false); setPin(""); }} />
        </>
      )}
    </>
  );
  if (home && !report) return problem ? (
    <Button soft label="Retry Gmail updates" on={refresh} />
  ) : null;
  if (home && !report?.connected) return null;
  if (home && report?.reconnect) return <Button soft label="Reconnect Gmail" on={manage} />;
  if (phase) return <Progress label={phase} />;
  if (!report)
    return (
      <>
        {fallback}
        {problem ? (
          <>
            <T>{problem}</T>
            <Button label="Retry" on={refresh} />
          </>
        ) : (
          <Progress label="Connecting…" />
        )}
      </>
    );
  if (!report.connected)
    return (
      <>
        <T size={19} w={700}>
          Find refunds in your inbox
        </T>
        <T>
          Connect Gmail to automatically check the last 30 days for refund notices and
          possible bank credits.
        </T>
        <T c={gray}>
          Google grants read access across the mailbox. Backsy searches matching
          mail only. Backsy’s server processes matching mail without Gemini. The
          server stores encrypted review details and access credentials, with no
          email bodies.
        </T>
        <T c={gray}>
          Review each suggestion before saving. Backsy cannot send, change or
          delete your emails.
        </T>
        <T c={gray}>
          Monitoring is off by default. You can pause it, erase review data or
          disconnect at any time. Suggestions cover up to 30 days.
        </T>
        <PolicyLinks />
        {fallback}
        {!report.configured ? (
          <T>
            Inbox sync is unavailable. You can still import individual emails.
          </T>
        ) : (
          connection
        )}
        {!!problem && <T>{problem}</T>}
      </>
    );
  if ((report.reconnect || pending) && !disconnect)
    return (
      <>
        <T>Reconnect {report.address} to resume scans. Your saved refunds stay in place.</T>
        {connection}
        {!!problem && <T>{problem}</T>}
        {!pending && <Button soft label="Disconnect Gmail" on={() => ask(true)} />}
      </>
    );
  if (clearing)
    return (
      <>
        <T w={700} size={18}>
          Clear Gmail review data?
        </T>
        <T>
          This removes suggestions and the list of checked messages. Monitoring
          will pause and automatic updates will turn off. Gmail stays connected
          and saved refunds stay intact. A
          future scan can find these messages again.
        </T>
        <Button
          disabled={busy}
          label="Clear and pause"
          on={() => action("clear")}
        />
        <Button
          disabled={busy}
          soft
          label="Cancel"
          on={() => confirmClear(false)}
        />
      </>
    );
  if (disconnect)
    return (
      <>
        <T>
          Stop monitoring and remove this server’s Gmail credentials and review
          results? Your saved refunds and emails will stay intact.
        </T>
        <T c={gray}>
          To revoke Google’s grant as well, remove RefundRadar (the original
          OAuth name) in your Google Account connections.
        </T>
        <Button
          disabled={busy}
          label="Disconnect and clear review"
          on={() => action("disconnect")}
        />
        <Button soft disabled={busy} label="Cancel" on={() => ask(false)} />
      </>
    );
  const items = pendingMail(
    report.items.filter((item) => (!(home || report.automation) || item.review_notice) && item.merchant && item.amount && item.received_at_ms), records,
  );
  const groups = new Map<
    string,
    { item: MailItem; match: Ranked["matches"][number] }[]
  >();
  for (const row of ranked) {
    const item = items.find((x) => x.id === row.id);
    if (!item) continue;
    for (const match of row.matches) {
      if (!records.some((r) => r.id === match.id && remaining(r) > 0) &&
          !items.some((i) => i.kind === "refund" && i.amount && i.merchant && i.id === match.id)) continue;
      const group = groups.get(match.id) || [];
      group.push({ item, match });
      groups.set(match.id, group);
    }
  }
  const queue = homeQueue(items, groups);
  const pages = home ? queue.length : Math.ceil(items.length / 5);
  const current = Math.min(page, Math.max(0, pages - 1));
  const focus = queue[current];
  const visible = home ? items.filter((item) => item.id === focus?.message)
    : items.slice(current * 5, current * 5 + 5);
  const setup = report.monitoring && report.automation === false;
  if (home && !queue.length && !setup && !problem && !report.problem && !report.more) return null;
  return (
    <View style={{ gap: 10 }}>
      {home ? (
        <View style={{ gap: 8 }}>
          <View style={between}>
            <T size={17} w={700}>{queue.length ? "From Gmail" : "Gmail updates"}</T>
            <Pressable accessibilityRole="button" disabled={busy} onPress={manage}>
              <T c={green} w={600}>Manage</T>
            </Pressable>
          </View>
          {!!(problem || report.problem) && <Button soft label="Retry Gmail updates" on={refresh} />}
          {report.more && <Button soft disabled={busy} label="Scan remaining messages" on={() => action("scan")} />}
          {setup && (confirmAuto ? (
            <View style={{ ...card, padding: 14, gap: 10 }}>
              <T w={700}>Track verified emails automatically?</T>
              <T size={13}>Future scans can add verified merchant refund notices. Verified bank credits with a matching order and merchant can mark refunds partially or fully paid. Check your bank. Undo changes in Notifications.</T>
              <Button disabled={busy} label="Enable automatic updates" on={() => action("automation", { enabled: true })} />
              <Button soft disabled={busy} label="Keep manual review" on={() => explain(false)} />
            </View>
          ) : (
            <Pressable accessibilityRole="button" disabled={busy} onPress={() => explain(true)}
              style={{ ...between, backgroundColor: mint, borderRadius: 16, padding: 13 }}>
              <T c={green} w={600} size={13}>Set up automatic refund tracking</T>
              <ChevronRight size={16} color={green} />
            </Pressable>
          ))}
          {!!focus?.group && <T size={13} c={gray}>Check the credit against your bank before confirming.</T>}
        </View>
      ) : (
        <>
      <View style={{ ...card, backgroundColor: mint, gap: 6, padding: 14 }}>
        <T w={700}>{report.address}</T>
        <T>
          {report.synced_at
            ? "Last scan · " + new Date(report.synced_at).toLocaleString()
            : "Ready for the first scan"}
        </T>
        <T c={gray}>
          {report.count} messages checked · {items.length} to review
        </T>
      </View>
      <Button
        disabled={busy}
        label={
          busy
            ? "Working…"
            : report.more
              ? "Scan next 100 emails"
              : "Scan last 30 days"
        }
        on={() => action("scan")}
      />
      <T c={gray} size={12}>
        Up to 100 new matching messages per scan. Background scans run every 15
        minutes while the server is running, even when signed out.
      </T>
      <Button
        soft
        disabled={busy}
        label={
          report.monitoring ? "Pause monitoring" : "Enable 15-minute monitoring"
        }
        on={() => action("monitor", { enabled: !report.monitoring })}
      />
      {typeof report.automation === "boolean" && (
        <View style={{ ...card, padding: 16, gap: 10 }}>
          <T w={700} size={17}>Automatic updates · {report.automation ? "On" : "Off"}</T>
          <T size={13} c={gray}>
            Add new refund notices and link partial or full credits on each scan.
            Some notices need your confirmation before tracking begins.
          </T>
          {confirmAuto && !report.automation ? (
            <>
              <T size={13}>
                Merchant notices and selected bank messages qualify only when sender checks pass. Credits need an exact
                order ID, merchant and unused bank reference. Email can be wrong.
                Check your bank and undo changes in Notifications. No money moves.
              </T>
              <Button disabled={busy} label="Enable automatic updates"
                on={() => action("automation", { enabled: true })} />
              <Button disabled={busy} soft label="Keep manual review" on={() => explain(false)} />
            </>
          ) : (
            <Button disabled={busy} soft={report.automation}
              label={report.automation ? "Turn off automatic updates" : "Set up automatic updates"}
              on={() => report.automation ? action("automation", { enabled: false }) : explain(true)} />
          )}
          {!!report.unread_updates && (
            <T c={green} w={700}>
              {report.unread_updates} unread {report.unread_updates === 1 ? "update" : "updates"}
            </T>
          )}
          <Button soft disabled={busy} label="View activity and undo" on={activity} />
        </View>
      )}
      {!!(problem || report.problem) && (
        <T c="#ab402f">{problem || report.problem}</T>
      )}
      {report.synced_at && !items.length && (
        <T>
          {report.automation ? "Verified updates appear in your refunds and activity history."
            : "No new confirmed notices. Emails without clear refund details are skipped."}
        </T>
      )}

      {items.length > 0 && (
        <T c={gray}>
          Verify credits against your bank before confirming. Scores rank the
          evidence, not the probability of payment. Skip anything already
          entered manually.
        </T>
      )}
        </>
      )}
      {Array.from(groups, ([id, rows]) => {
        if (home && id !== focus?.group) return null;
        const saved = records.find((r) => r.id === id);
        const notice = items.find((i) => i.id === id && i.kind === "refund");
        if (!saved && !notice) return null;
        const target = saved || {
          id,
          merchant: notice!.merchant,
          expected_paise: paise(notice!.amount),
          received_paise: 0,
          expected_by: notice!.due,
          initiated_on: notice!.start,
          created_at: notice!.date,
          reference: notice!.reference,
        };
        return (
          <View key={id} style={{ gap: 6 }}>
            <T w={700}>
              {saved
                ? "Match to saved refund"
                : "New refund · save with selected credits"}
            </T>
            {notice && <T c={gray}>Refund email · {mailTime(notice.received_at_ms)}</T>}
            <CreditGroup
              target={target}
              rows={rows}
              busy={busy}
              approve={(credits) =>
                run(async () => {
                  try {
                    await request("/gmail/approve", {
                      refund_id: id,
                      new: !saved,
                      prior_received: target.received_paise,
                      credits,
                    });
                    await approved(id);
                  } catch (err) {
                    matchKey.current = "";
                    await refresh();
                    throw err;
                  }
                })
              }
            />
          </View>
        );
      })}
      {!home && !!items.length && <T w={700}>Individual messages</T>}
      {visible.map((item) => {
        const quick = home && item.kind === "refund" && !!item.merchant && !!item.amount && !!item.reference;
        return (
          <View key={item.id} style={{ ...card, padding: 14, gap: 9 }}>
            <View style={between}>
              <T c={gray} size={12}>
                {item.kind === "credit" ? "Possible credit" : item.review_notice ? "Unverified sender · Check order" : "Refund notice"}
              </T>
              {home && (
                <Pressable accessibilityRole="button" disabled={busy} hitSlop={8}
                  onPress={() => action("dismiss", { id: item.id })}>
                  <T c={gray} size={13}>Dismiss</T>
                </Pressable>
              )}
            </View>
            <T w={700} size={18}>
              {item.merchant} ·{" "}
              {item.amount ? cash(paise(item.amount)) : "Check amount"}
            </T>
            <T size={12}>
              Email received · {mailTime(item.received_at_ms)}{"\n"}
              {item.sender} {item.reference && " · " + item.reference}
            </T>
            {item.kind === "refund" ? (
              <>
                <T c={gray}>
                  {item.explicit_start ? "Initiated " + dateLabel(item.start) : "Refund reported"}
                  {item.due && (item.due_estimated ? " · Estimated by " : " · Due ") + dateLabel(item.due)}
                </T>
                <View style={{ flexDirection: "row", gap: 8 }}>
                  {quick && (
                    <View style={{ flex: 1 }}>
                      <Button label="Track refund" disabled={busy} on={() => track(item)} />
                    </View>
                  )}
                  <View style={{ flex: 1 }}>
                    <Button soft={quick} label={home ? "Review details" : "Review refund"}
                      disabled={busy} on={() => review(item)} />
                  </View>
                </View>
              </>
            ) : (
              <T c={gray}>
                {!home && ranked.find((x) => x.id === item.id)?.matches.length
                  ? "See suggested refunds above."
                  : "No suitable refund found yet."}
              </T>
            )}
            {!home && (
              <Button soft disabled={busy} label="Dismiss"
                on={() => action("dismiss", { id: item.id })} />
            )}
          </View>
        );
      })}
      {pages > 1 && (
        <View style={between}>
          <Button
            soft
            disabled={!current || busy}
            label="Previous"
            on={() => setPage(current - 1)}
          />
          <T>
            {current + 1} / {pages}
          </T>
          <Button
            soft
            disabled={current + 1 >= pages || busy}
            label="Next"
            on={() => setPage(current + 1)}
          />
        </View>
      )}
      {!home && <>
      <T c={gray}>
        Suggestions and checked message IDs cover a rolling 30 days. Clearing
        them pauses monitoring.
      </T>
      <Button
        soft
        disabled={busy}
        label="Clear Gmail review data"
        on={() => confirmClear(true)}
      />
      <Button
        soft
        disabled={busy}
        label="Google Account connections"
        on={() =>
          run(async () => {
            await Linking.openURL(connections);
          })
        }
      />
      <Button
        soft
        disabled={busy}
        label="Disconnect Gmail"
        on={() => ask(true)}
      />
      </>}
    </View>
  );
}

function Lifecycle({
  r,
  canSearch,
  busy,
  run,
  update,
}: {
  r: Refund;
  canSearch: boolean;
  busy: boolean;
  run: (fn: () => Promise<void>) => void;
  update: (r: Refund) => void;
}) {
  const [preview, setPreview] = useState<Record<string, string>>();
  const events = timeline(r);
  return (
    <View style={{ ...card, padding: 16, gap: 12 }}>
      <T w={700} size={18}>
        Transaction timeline
      </T>
      <View
        style={{
          backgroundColor: mint,
          borderRadius: 5,
          height: 6,
          overflow: "hidden",
        }}
      >
        <View
          style={{
            height: 6,
            backgroundColor: green,
            width: `${(100 * r.received_paise) / r.expected_paise}%`,
          }}
        />
      </View>
      {events.map((e, n) => (
        <View key={n} style={{ flexDirection: "row", gap: 12 }}>
          <View style={{ width: 12, alignItems: "center" }}>
            <View
              style={{
                marginTop: 5,
                width: 10,
                height: 10,
                borderRadius: 5,
                backgroundColor: e.label === "Expected by" ? gray : green,
              }}
            />
            <View
              style={{
                flex: 1,
                width: 2,
                backgroundColor: mint,
                marginBottom: -12,
              }}
            />
          </View>
          <View style={{ flex: 1, gap: 3 }}>
            <T c={gray} size={12}>
              {e.date ? dateLabel(e.date) : "Undated"}
            </T>
            <T w={700}>
              {e.label}
              {e.delta !== undefined ? " · " + cash(e.delta) : ""}
            </T>
            <T c={gray} size={12}>
              {e.detail}
            </T>
          </View>
        </View>
      ))}
      <T c={green} w={700}>
        {remaining(r) ? cash(remaining(r)) + " outstanding" : "Fully refunded"}
      </T>
      {canSearch && r.reference && (
        <>
          <T c={gray} size={12}>
            Check the last 30 days of Gmail for this order ID. Review payment
            and return dates before adding them.
          </T>
          <Button
            disabled={busy}
            soft
            label="Find order history in Gmail"
            on={() =>
              run(async () =>
                setPreview(await request("/gmail/history/" + r.id, {})),
              )
            }
          />
          {preview &&
            (Object.keys(preview).length ? (
              <>
                {Object.entries(preview).map(([k, v]) => (
                  <T key={k}>
                    {k} · {dateLabel(v)}
                  </T>
                ))}
                <Button
                  disabled={busy}
                  label="Add these dates"
                  on={() =>
                    run(async () => {
                      const result = await request("/gmail/history/" + r.id, {
                        confirm: preview,
                      });
                      update({
                        ...r,
                        milestones: { ...r.milestones, ...result },
                      });
                      setPreview(undefined);
                    })
                  }
                />
              </>
            ) : (
              <T c={gray}>No matching order or return notices found.</T>
            ))}
        </>
      )}
    </View>
  );
}

type Ranked = {
  id: string;
  matches: { id: string; reason: string; score: number; strong: boolean }[];
};
function CreditGroup({
  target,
  rows,
  busy,
  approve,
}: {
  target: Refund;
  rows: { item: MailItem; match: Ranked["matches"][number] }[];
  busy: boolean;
  approve: (ids: string[]) => void;
}) {
  const [changes, toggle] = useState<Record<string, boolean>>({});
  const auto =
    rows
      .filter((x) => x.match.strong)
      .reduce((n, x) => n + paise(x.item.amount), 0) <= remaining(target);
  const selected = rows.filter(
    (x) =>
      changes[x.item.id] ??
      (auto &&
        x.match.strong &&
        target.received_paise ===
          (target.credits || []).reduce((sum, c) => sum + c.amount_paise, 0)),
  );
  const sum = selected.reduce((n, x) => n + paise(x.item.amount), 0);
  const left = remaining(target) - sum;
  const duplicate =
    new Set(selected.map((x) => x.item.reference.toUpperCase())).size !==
    selected.length;
  return (
    <View style={{ ...card, padding: 16, gap: 10 }}>
      <T w={700} size={18}>
        {target.merchant} · {cash(target.expected_paise)}
      </T>
      <T c={gray}>
        {target.reference || "No order ID"} ·{" "}
        {target.initiated_on ? dateLabel(target.initiated_on) : "Saved refund"}
      </T>
      <T>
        {cash(remaining(target))} open
        {target.expected_by ? " · Due " + dateLabel(target.expected_by) : ""}
      </T>
      {rows.map((x) => {
        const active = selected.includes(x);
        return (
          <Pressable
            accessibilityRole="checkbox"
            accessibilityState={{ checked: active }}
            disabled={busy}
            key={x.item.id}
            onPress={() =>
              toggle((prev) => ({ ...prev, [x.item.id]: !active }))
            }
            style={{
              backgroundColor: active ? mint : "#f4f5f5",
              padding: 12,
              gap: 4,
              borderRadius: 12,
            }}
          >
            <T w={700}>
              {active ? "✓  " : "○  "}
              {cash(paise(x.item.amount))} · Email received {mailTime(x.item.received_at_ms)}
            </T>
            <T size={12}>
              {x.item.sender} · {x.item.reference}
            </T>
            <T size={12} c={x.match.strong ? green : "#994222"}>
              {x.match.strong ? "Strong match" : "Check manually"} ·{" "}
              {x.match.reason} · {x.match.score}/100
            </T>
          </Pressable>
        );
      })}
      <T w={600} c={duplicate || left < 0 ? "#994222" : green}>
        {duplicate
          ? "Select each bank reference only once."
          : left < 0
            ? "Selected credits exceed the balance."
            : left
              ? cash(left) + " would remain"
              : "Would fully settle this refund"}
      </T>
      <Button
        disabled={busy || !sum || left < 0 || duplicate}
        label={
          sum ? "Confirm " + cash(sum) + " received" : "Select verified credits"
        }
        on={() => approve(selected.map((x) => x.item.id))}
      />
    </View>
  );
}

function FollowUp({
  id,
  packet: p,
  busy,
  run,
  back,
}: {
  id: string;
  packet: Packet;
  busy: boolean;
  run: (task: () => Promise<void>) => void;
  back: () => void;
}) {
  const [subject, setSubject] = useState(p.subject);
  const [body, setBody] = useState(p.intro);
  const [ask, setAsk] = useState(p.ask);
  const [notice, setNotice] = useState("");
  const [events, expand] = useState(false);
  const [ai, setAI] = useState("");
  const input = {
    fontSize: 15,
    lineHeight: 22,
    borderWidth: 1,
    borderColor: "#d6e3dd",
    borderRadius: 12,
    padding: 12,
    color: ink,
  };
  return (
    <>
      <View style={{ ...card, backgroundColor: mint, padding: 16, gap: 7 }}>
        {p.demo && (
          <T w={700} c={green}>
            SAMPLE · FICTIONAL RECORD
          </T>
        )}
        <T size={17} w={700}>
          {p.merchant}
        </T>
        <T size={27} w={700} c={green}>
          {cash(p.balance)}
        </T>
        <T w={600}>
          {p.days} {p.days === 1 ? "day" : "days"} overdue · Due{" "}
          {dateLabel(p.due)}
        </T>
        <T size={13}>
          {cash(p.received)} confirmed of {cash(p.expected)}
        </T>
      </View>
      <T c={gray}>
        Check your latest bank statement before contacting support. Only
        confirmed credits are counted here.
      </T>
      <Button
        soft
        disabled={busy}
        label={
          events
            ? "Hide recorded events"
            : "Review evidence · " + p.events.length + " events"
        }
        on={() => expand(!events)}
      />
      {events &&
        p.events.map((e, i) => (
          <View key={i} style={{ gap: 3 }}>
            <T size={12} c={gray}>
              {e.day ? dateLabel(e.day) : "Date unknown"}
            </T>
            <T w={700}>{e.label}</T>
            <T>{e.detail}</T>
          </View>
        ))}
      <T size={18} w={700}>
        Your message
      </T>
      <TextInput
        accessibilityLabel="Subject"
        style={input}
        value={subject}
        editable={!busy}
        onChangeText={setSubject}
      />
      <TextInput
        accessibilityLabel="Refund details in message"
        style={{ ...input, minHeight: 155, textAlignVertical: "top" }}
        multiline
        value={body}
        editable={!busy}
        onChangeText={setBody}
      />
      <TextInput
        accessibilityLabel="Request to support"
        style={{ ...input, minHeight: 135, textAlignVertical: "top" }}
        multiline
        value={ask}
        editable={!busy}
        onChangeText={setAsk}
      />
      {!publicDemo && (
        <>
          <T size={12} c={gray}>
            Optional AI rewrite shares only the refund stage and delay category
            with Gemini. Your text and transaction details stay local.
          </T>
          <Button
            soft
            disabled={busy}
            label="Suggest wording with Gemini"
            on={() =>
              run(async () => {
                setNotice("");
                setAI("");
                const result = await followupAction(id, p, "rewrite");
                if (result.ask) setAI(result.ask);
                else
                  setNotice(
                    "Gemini could not provide a usable suggestion. Your draft is unchanged.",
                  );
              })
            }
          />
        </>
      )}
      {ai !== "" && (
        <View style={{ ...card, padding: 14, gap: 10 }}>
          <T w={700}>Suggested request</T>
          <T>{ai}</T>
          <Button
            label="Use this wording"
            on={() => {
              setAsk(ai);
              setAI("");
            }}
          />
          <Button soft label="Keep my wording" on={() => setAI("")} />
        </View>
      )}
      {!!notice && <T c={green}>{notice}</T>}
      <Button
        disabled={busy || !subject.trim() || !ask.trim() || !body.trim()}
        label={Platform.OS === "web" ? "Copy draft" : "Share or copy draft"}
        on={() =>
          run(async () => {
            await shareDraft(
              id,
              p,
              subject,
              body + "\n\n" + ask + "\n\nThank you.",
            );
            if (Platform.OS === "web") setNotice("Draft copied.");
          })
        }
      />
      <T size={18} w={700}>
        Evidence summary
      </T>
      <T c={gray}>
        The PDF includes the recorded amounts, merchant, order reference and
        timeline. It excludes your draft and masks bank references.
      </T>
      <Button
        soft
        disabled={busy}
        label={
          Platform.OS === "web"
            ? "Download evidence PDF"
            : "Save or share evidence PDF"
        }
        on={() => run(() => exportPacket(id, p))}
      />
      <T size={18} w={700}>
        Next steps
      </T>
      <T>
        1. Use the support channel in the merchant’s app or your original order
        confirmation. Keep the case number.
      </T>
      <T>
        {p.days >= 7
          ? "2. Ask the refunds team to review the delay and give you a written update."
          : "2. Ask for an expected credit date and follow up if it passes."}
      </T>
      <T>
        3. If the merchant confirms payment, request a trace reference and check
        it with your bank.
      </T>
      <T size={12} c={gray}>
        Nothing is sent automatically. Copy your edits before leaving this
        screen.
      </T>
      <Button
        soft
        disabled={busy}
        label={p.demo ? "Back to notifications" : "Back to refund"}
        on={back}
      />
    </>
  );
}

function AccountWelcome() {
  const [title, setTitle] = useState("Sign in");
  return (
    <KeyboardAvoidingView
      style={{ flex: 1 }}
      behavior={Platform.OS === "ios" ? "padding" : undefined}
    >
      <ScrollView
        keyboardShouldPersistTaps="handled"
        contentContainerStyle={{
          flexGrow: 1,
          justifyContent: "center",
          padding: 22,
        }}
      >
        <View
          style={{ alignSelf: "center", width: "100%", maxWidth: 440, gap: 22 }}
        >
          <View style={{ ...row, gap: 9 }}>
            <Image
              source={require("./assets/logo.png")}
              resizeMode="contain"
              style={{ width: 42, height: 38 }}
            />
            <T size={26} w={700}>
              Backsy
            </T>
          </View>
          <View
            style={{
              backgroundColor: "#b5fa66",
              borderRadius: 28,
              padding: 22,
              overflow: "hidden",
            }}
          >
            <View
              style={{
                position: "absolute",
                right: -91,
                bottom: -76,
                width: 210,
                height: 210,
                borderRadius: 105,
                borderWidth: 38,
                borderColor: "#fe9e29",
              }}
            />
            <Text
              style={{
                fontFamily: "Anton_400Regular",
                fontSize: 39,
                lineHeight: 47,
                color: ink,
              }}
            >
              {whatsappEntry() ? "CONNECT YOUR\nWHATSAPP." : "YOUR REFUNDS.\nONE PLACE."}
            </Text>
          </View>
          <View style={{ gap: 10 }}>
            <T size={24} w={700}>
              {title}
            </T>
            {whatsappEntry() && <T c={gray}>Sign in or create a Backsy account to connect your chat. Gmail is optional.</T>}
            <Access initial="Sign in" onTitle={setTitle} />
          </View>
        </View>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
