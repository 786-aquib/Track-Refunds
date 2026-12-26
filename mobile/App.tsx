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
import {
  PlaypenSans_400Regular,
  PlaypenSans_500Medium,
  PlaypenSans_600SemiBold,
  PlaypenSans_700Bold,
} from "@expo-google-fonts/playpen-sans";
import { useReminders } from "./reminders";

import { parseStatement, suggestions, type Credit } from "./statement";
import { Access, modes, RecoveryScreen } from "./Access";
import { recovery } from "./recovery";
import React, { useCallback, useEffect, useState, useRef } from "react";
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
  ActivityIndicator,
  AppState,
  Linking,
} from "react-native";
import { SafeAreaProvider, SafeAreaView } from "react-native-safe-area-context";
import {
  useFonts,
  Inter_400Regular,
  Inter_500Medium,
  Inter_600SemiBold,
  Inter_700Bold,
} from "@expo-google-fonts/inter";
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
import Svg, {
  Circle,
  Path,
  Defs,
  LinearGradient,
  Stop,
} from "react-native-svg";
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

const green = "#08785a",
  ink = "#162f29",
  gray = "#61756f",
  line = "#e3ebe7",
  mint = "#def5ea";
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
  borderColor: "#d5dfdb",
  borderRadius: 12,
  color: ink,
};
const tones = {
  Received: ["#e1f6ec", green],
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
        backgroundColor: soft ? "white" : green,
        borderWidth: 1,
        borderColor: soft ? line : green,
        paddingHorizontal: 13,
        minHeight: 46,
        borderRadius: 13,
        opacity: pressed || disabled ? 0.65 : 1,
      })}
    >
      {icon}
      <T size={14} w={600} c={soft ? ink : "white"}>
        {label}
      </T>
    </Pressable>
  );
}
function Scan() {
  return (
    <View
      pointerEvents="none"
      style={{ position: "absolute", right: -38, top: -57 }}
    >
      <Svg width={252} height={252} viewBox="0 0 252 252">
        <Defs>
          <LinearGradient id="beam" x1="0" y1="1" x2="1" y2="0">
            <Stop offset="0" stopColor="#39bf8d" stopOpacity=".04" />
            <Stop offset="1" stopColor="#39bf8d" stopOpacity=".42" />
          </LinearGradient>
        </Defs>
        {[32, 57, 82, 107, 126].map((r) => (
          <Circle
            key={r}
            cx={126}
            cy={126}
            r={r}
            fill="none"
            stroke="#83ccb1"
            strokeOpacity=".48"
            strokeDasharray={r === 82 ? "3 4" : undefined}
          />
        ))}
        <Path d="M126 126L131 19 A107 107 0 0 1 220 75Z" fill="url(#beam)" />
        <Path d="M126 126L220 75" stroke="#40ae86" strokeWidth={1.6} />
        {[
          [126, 126],
          [76, 99],
          [152, 144],
          [174, 101],
        ].map(([x, y]) => (
          <Circle
            key={x}
            cx={x}
            cy={y}
            r={x === 126 ? 7 : 4}
            fill={green}
            stroke="#c3efdc"
            strokeWidth={2}
          />
        ))}
      </Svg>
    </View>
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
  const [fonts, error] = useFonts({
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
        <SafeAreaView style={{ flex: 1, backgroundColor: "#f6f9f7" }}>
          {fonts || error ? (
            recovery ? (
              <RecoveryScreen />
            ) : (
              <Dashboard />
            )
          ) : (
            <ActivityIndicator />
          )}
        </SafeAreaView>
      </SafeAreaProvider>
    </Typography>
  );
}
function Dashboard() {
  const { handwritten, choose } = useTypography();
  const { width } = useWindowDimensions(),
    wide = width >= 930;
  const [page, go] = useState("Home"),
    [modal, show] = useState(""),
    [filter, setFilter] = useState("All"),
    [query, search] = useState("");
  const [records, set] = useState<Refund[]>(samples),
    [selected, select] = useState<Refund>(),
    [batch, preview] = useState<Refund[]>([]);
  const [user, login] = useState(""),
    [name, setName] = useState("Aquib"),
    [busy, wait] = useState(false),
    [message, note] = useState(""),
    [loading, load] = useState(true);
  const [fields, edit] = useState<Record<string, string>>({}),
    [period, periodSet] = useState("All time");
  const [owner, setOwner] = useState("");
  const [failed, setFailed] = useState(false);
  const alerts = useReminders(owner, records, loading || failed);
  const scroll = useRef<React.ComponentRef<typeof ScrollView>>(null),
    generation = useRef(0);
  function open(title: string, values: Record<string, string> = {}) {
    note("");
    edit(values);
    show(title);
  }
  function navigate(title: string, choice = "All") {
    go(title);
    setFilter(choice);
    search("");
    show("");
    note("");
    scroll.current?.scrollTo({ y: 0 });
  }
  const sync = useCallback(async (email: string, account: string) => {
    setOwner(account);
    setFailed(false);
    const id = ++generation.current;
    login(email);
    navigate("Home");
    periodSet("All time");
    select(undefined);
    preview([]);
    edit({});
    setName(email ? email.split("@")[0] : "Aquib");
    set(email ? [] : samples);
    load(Boolean(email));
    if (!email) return;
    try {
      const [rows, profile] = await Promise.all([
        loadRefunds(),
        request("/profile"),
      ]);
      if (generation.current === id) {
        set(rows);
        if (profile.display_name) setName(profile.display_name);
      }
    } catch {
      if (id === generation.current) setFailed(true);
      if (id === generation.current)
        note("Unable to load your account. Check the API connection.");
    } finally {
      if (id === generation.current) load(false);
    }
  }, []);
  useEffect(() => {
    let activeUser: string | undefined;
    const { data } = auth.onAuthStateChange((event, session) => {
      if (
        event === "INITIAL_SESSION" ||
        event === "SIGNED_OUT" ||
        (event === "SIGNED_IN" && session?.user.id !== activeUser)
      ) {
        activeUser = session?.user.id;
        const email = session?.user.email || "";
        const account = activeUser || "";
        setTimeout(() => sync(email, account), 0);
      }
    });
    return () => data.subscription.unsubscribe();
  }, [sync]);
  useEffect(() => {
    if (!owner || loading || failed || busy) return;
    let current = true;
    const listener = AppState.addEventListener("change", async (state) => {
      if (state !== "active") return;
      try {
        const latest = await loadRefunds();
        if (current) set(latest);
      } catch {
        // Preserve the last known schedule when the API is offline.
      }
    });
    return () => {
      current = false;
      listener.remove();
    };
  }, [owner, loading, failed, busy]);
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
  const visible = records.filter(
    (r) =>
      period === "All time" || r.created_at.slice(0, 7) === day().slice(0, 7),
  );
  const late = visible.filter(overdue);
  const total = (rows: Refund[], get = remaining) =>
    rows.reduce((sum, r) => sum + get(r), 0);
  const stats = [
    ["Received", total(visible, (r) => r.received_paise), green],
    ["Pending", total(visible) - total(late), "#e9ac3f"],
    ["Overdue", total(late), "#e37666"],
  ] as const;
  const filtered = visible.filter(
    (r) =>
      (filter === "All" || status(r) === filter) &&
      (r.merchant + " " + (r.reference || ""))
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  const [packet, setPacket] = useState<Packet>();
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
  async function save(rows: Refund[]) {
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
        await request("/refunds/" + r.id, {
          merchant,
          expected_paise,
          reference,
          expected_by,
          initiated_on: r.initiated_on,
        });
      set((prev) => (prev.some((x) => x.id === r.id) ? prev : [r, ...prev]));
    }
    periodSet("All time");
    navigate("Refunds");
  }
  const nav = (p: string, i: number) => {
    const Icon = icons[i],
      active = p === page;
    return (
      <Pressable
        key={p}
        onPress={() => navigate(p)}
        style={{
          ...row,
          flexDirection: wide ? "row" : "column",
          padding: wide ? 14 : 4,
          gap: wide ? 12 : 4,
          backgroundColor: active && wide ? mint : "transparent",
          borderRadius: 12,
        }}
      >
        <Icon size={21} color={active ? green : gray} />
        <T size={wide ? 15 : 11} w={600} c={active ? green : gray}>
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
        source={require("./assets/icon.png")}
        style={{ width: 34, height: 34, borderRadius: 10 }}
      />
      <T w={700} size={20}>
        RefundRadar
      </T>
    </View>
  );
  const periodButton = (
    <Pressable
      onPress={() => open("Time period")}
      style={{
        ...row,
        gap: 6,
        padding: 9,
        backgroundColor: "white",
        borderRadius: 10,
        borderWidth: 1,
        borderColor: line,
      }}
    >
      <CalendarDays size={15} color={gray} />
      <T size={12}>{period}</T>
    </Pressable>
  );
  const hero = (
    <View
      style={{
        ...card,
        overflow: "hidden",
        backgroundColor: "#e2f6ec",
        borderColor: "#cdebdc",
        padding: wide ? 26 : 19,
        gap: 6,
      }}
    >
      <Scan />
      <T c="#376557" w={600}>
        Outstanding refunds
      </T>
      <T size={wide ? 43 : 36} w={700}>
        {cash(total(visible))}
      </T>
      <T size={13} c={gray}>
        Across {visible.filter(remaining).length} refunds
      </T>
      <View
        style={{
          ...row,
          gap: 3,
          marginTop: 21,
          marginBottom: 11,
          height: 7,
          backgroundColor: "#cce6db",
          borderRadius: 10,
          overflow: "hidden",
        }}
      >
        {stats.map(
          ([label, value, color]) =>
            value > 0 && (
              <View
                key={label}
                style={{ flex: value, height: 7, backgroundColor: color }}
              />
            ),
        )}
      </View>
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
              <T c="#49685e" size={12}>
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
  );
  const actions = (
    <View style={{ ...row, gap: 10 }}>
      <View style={{ flex: 1 }}>
        <Button
          soft
          label="Import"
          icon={<Upload size={17} color={ink} />}
          on={() => open("Import")}
        />
      </View>
      <View style={{ flex: 1 }}>
        <Button
          label="Add refund"
          icon={<Plus size={18} color="white" />}
          on={() => open("Add refund")}
        />
      </View>
    </View>
  );
  const alert =
    late.length > 0 ? (
      <Pressable
        onPress={() => navigate("Refunds", "Overdue")}
        style={{
          ...row,
          padding: 15,
          gap: 11,
          backgroundColor: "#fff3e9",
          borderRadius: 15,
        }}
      >
        <Clock3 size={21} color="#ae501f" />
        <View style={{ flex: 1, gap: 4 }}>
          <T size={14} w={600} c="#843916">
            {late.length} overdue {late.length === 1 ? "refund" : "refunds"}
          </T>
          <T size={12} c="#98502d">
            {cash(total(late))} past the expected date
          </T>
        </View>
        <ChevronRight size={18} color="#ae501f" />
      </Pressable>
    ) : null;
  const list = (
    <View style={card}>
      {page === "Home" && (
        <View style={{ ...between, marginBottom: 8 }}>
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
        <View style={{ paddingVertical: 26, gap: 10, alignItems: "center" }}>
          <ReceiptText color={green} />
          <T>
            {records.length
              ? "No matching refunds"
              : "Add your first expected refund"}
          </T>
        </View>
      )}
      {filtered.slice(0, page === "Home" ? 5 : undefined).map((r, i) => {
        const s = status(r),
          [bg, fg] = tones[s];
        return (
          <Pressable
            key={r.id}
            onPress={() => detail(r)}
            style={({ pressed }) => ({
              ...row,
              gap: 12,
              paddingVertical: 14,
              borderTopWidth: i ? 1 : 0,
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
                {dateLabel(r.created_at)}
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
    </View>
  );
  const sessionButton = (
    <Button
      label={user ? "Sign out" : "Sign in"}
      soft
      on={() =>
        user
          ? run(async () => {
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
          paddingBottom: 40,
        }}
      >
        {!wide && (
          <View style={between}>
            {brand}
            {!user && (
              <Pressable onPress={() => open("Sign in")}>
                <T c={green} w={600} size={13}>
                  Demo · Sign in
                </T>
              </Pressable>
            )}
          </View>
        )}
        <View style={between}>
          <View style={{ ...row, gap: 10, flex: 1 }}>
            {!wide && avatar}
            <View style={{ flex: 1 }}>
              <T w={700} size={wide ? 28 : 19}>
                {page === "Home" ? "Hello, " + name : page}
              </T>
            </View>
          </View>
          <View style={{ ...row, gap: 12 }}>
            {page !== "Profile" &&
              (page !== "Insights" || !owner) &&
              periodButton}
            <Pressable
              accessibilityLabel="Notification centre"
              onPress={() => open("Notifications")}
            >
              <Bell color={ink} size={22} />
              {records.some(
                (r) =>
                  remaining(r) > 0 && r.expected_by && r.expected_by <= day(),
              ) && (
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
        {!modal && message && (
          <Pressable onPress={() => sync(user, owner)}>
            <T c="#b14236">{message} Tap to reload.</T>
          </Pressable>
        )}
        {loading ? (
          <ActivityIndicator color={green} />
        ) : page === "Home" ? (
          <View style={{ flexDirection: wide ? "row" : "column", gap: 18 }}>
            <View style={{ flex: wide ? 1 : undefined, gap: 16 }}>
              {hero}
              {alert}
              {actions}
            </View>
            <View style={{ flex: wide ? 1 : undefined }}>{list}</View>
          </View>
        ) : page === "Refunds" ? (
          <>
            {actions}
            <TextInput
              style={{ ...input, backgroundColor: "white" }}
              value={query}
              onChangeText={search}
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
                  onPress={() => setFilter(s)}
                  style={{
                    backgroundColor: filter === s ? green : "white",
                    borderRadius: 24,
                    padding: 11,
                  }}
                >
                  <T size={13} c={filter === s ? "white" : gray}>
                    {s}
                  </T>
                </Pressable>
              ))}
            </ScrollView>
            {list}
          </>
        ) : page === "Insights" && owner ? (
          <Insights key={owner} records={records} detail={detail} />
        ) : page === "Insights" ? (
          <>
            {hero}
            <View style={{ ...card, gap: 16 }}>
              <T size={18} w={700}>
                Outstanding by merchant
              </T>
              {Array.from(
                new Set(visible.filter(remaining).map((r) => r.merchant)),
              ).map((m) => {
                const amount = total(visible.filter((r) => r.merchant === m));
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
                          width: ((100 * amount) / total(visible) +
                            "%") as `${number}%`,
                        }}
                      />
                    </View>
                  </View>
                );
              })}
              {!total(visible) && <T>All caught up.</T>}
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
            {sessionButton}
          </View>
        )}
      </ScrollView>
      {!wide && (
        <View
          style={{
            ...between,
            backgroundColor: "white",
            paddingHorizontal: 18,
            paddingVertical: 9,
            borderTopWidth: 1,
            borderColor: line,
          }}
        >
          {pages.slice(0, 2).map(nav)}
          <Pressable
            accessibilityLabel="Add refund"
            onPress={() => open("Add refund")}
            style={{ backgroundColor: green, borderRadius: 16, padding: 12 }}
          >
            <Plus color="white" />
          </Pressable>
          {pages.slice(2).map((p, i) => nav(p, i + 2))}
        </View>
      )}
      <Modal
        transparent
        visible={!!modal}
        onRequestClose={() => {
          if (!busy) show("");
        }}
      >
        <View
          style={{
            flex: 1,
            backgroundColor: "#112e2866",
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
                    <T>Sign in to enable reminders for your refunds.</T>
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
                      {!!message && <T c="#ab402f">{message}</T>}
                    </>
                  )}
                </View>
                {user && (
                  <Button
                    label="Try a sample recovery"
                    soft
                    disabled={busy}
                    on={() => startRecovery("sample")}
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
                      Sign in to extract details from a screenshot or message.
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
                {selected.credits?.map((c) => (
                  <View key={c.bank_reference} style={{ gap: 6 }}>
                    <T>
                      {c.posted_on} · {c.bank_reference}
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
            {modal === "Gmail discovery" && (
              <GmailReview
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
                    summary: ["Gmail", item.status, item.timeline]
                      .filter(Boolean)
                      .join(" · "),
                  })
                }
              />
            )}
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
                demo={!user}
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
              <T c="#ab402f">{message}</T>
            )}
            {busy && <ActivityIndicator color={green} />}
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
          Preview sends this PDF and its optional password to the RefundRadar
          server for in-memory parsing. No statement is sent to Gemini.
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
          <Button
            soft
            label={busy ? "Loading…" : "Try sample PDF"}
            disabled={busy}
            on={() =>
              run(async () => {
                const sample = await request("/statements/sample");
                setReport(sample);
                move(0);
              })
            }
          />
          <T w={700} size={16}>
            CSV statement
          </T>
        </>
      )}
      {!report && demo && (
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
              Local model unavailable. Using reference and merchant rules.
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
                  Linked to {owner.merchant} · {cash(remaining(owner))}{" "}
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
            Optional matching sends just this credit to the RefundRadar server
            for local vector search.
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
      ) : (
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
        Use local extraction for personal refunds. Gemini sends your message or
        image to Google. Use only synthetic examples with the free tier.
      </T>
      <Button
        label={busy ? "Reading…" : "Extract locally"}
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
  const sections: [string, Refund[]][] = [
    ["Action required", pending.filter((r) => r.expected_by! <= day())],
    ["Upcoming", pending.filter((r) => r.expected_by! > day())],
    ["Activity", records.filter((r) => r.received_paise > 0)],
  ];
  return (
    <>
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
  records,
  busy,
  run,
  approved,
  review,
}: {
  records: Refund[];
  busy: boolean;
  run: (task: () => Promise<void>) => void;
  approved: (id: string) => Promise<void>;
  review: (item: MailItem) => void;
}) {
  const [report, setReport] = useState<MailReport>();
  const [problem, setProblem] = useState("");
  const [disconnect, ask] = useState(false);
  const [page, setPage] = useState(0);
  const [pin, setPin] = useState("");
  const [pending, setPending] = useState(false);
  const [ranked, setRanked] = useState<Ranked[]>([]);
  const sequence = useRef(0);
  async function refresh() {
    const id = ++sequence.current;
    try {
      const next: MailReport = await request("/gmail/status");
      if (id !== sequence.current) return;
      setReport(next);
      if (next.connected && next.items.some((x) => x.kind === "credit")) {
        const results = await request("/gmail/matches");
        if (id !== sequence.current) return;
        setRanked(results);
      } else setRanked([]);
      if (next.connected) setPending(false);
      setProblem("");
    } catch {
      if (id === sequence.current)
        setProblem("Could not check Gmail. Check the API and try again.");
    }
  }
  useEffect(() => {
    const initial = setTimeout(refresh, 0);
    const listener = AppState.addEventListener("change", (s) => {
      if (s === "active") refresh();
    });
    const timer = setInterval(
      () => {
        if (
          AppState.currentState === "active" &&
          (pending || report?.monitoring)
        )
          refresh();
      },
      pending ? 4000 : 60000,
    );
    return () => {
      listener.remove();
      clearInterval(timer);
      clearTimeout(initial);
    };
  }, [pending, report?.monitoring]);
  function action(path: string, body: object = {}) {
    run(async () => {
      try {
        await request("/gmail/" + path, body);
        ask(false);
        setPage(0);
      } finally {
        await refresh();
      }
    });
  }
  if (!report)
    return (
      <>
        {problem ? (
          <>
            <T>{problem}</T>
            <Button label="Retry" on={refresh} />
          </>
        ) : (
          <ActivityIndicator />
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
          Connect Gmail, then scan the last 30 days for refund notices and
          possible bank credits.
        </T>
        <T c={gray}>
          Google grants read access across the mailbox. RefundRadar searches
          matching mail only. Your Mac processes the messages without Gemini.
          The server stores encrypted review details and access credentials,
          with no email bodies.
        </T>
        <T c={gray}>
          Review each suggestion before saving. RefundRadar cannot send, change
          or delete your emails.
        </T>
        {!report.configured ? (
          <T>Google OAuth is not configured on the API server.</T>
        ) : (
          <Button
            disabled={busy}
            label={pending ? "Restart Google sign-in" : "Connect Gmail"}
            on={() =>
              run(async () => {
                const tab =
                  Platform.OS === "web"
                    ? window.open("about:blank", "_blank")
                    : null;
                if (tab) tab.opener = null;
                let url;
                try {
                  ({ url } = await request("/gmail/connect", {}));
                } catch (e) {
                  tab?.close();
                  throw e;
                }
                setPin("");
                setPending(true);
                if (tab) tab.location.replace(url);
                else await Linking.openURL(url);
              })
            }
          />
        )}
        {pending && (
          <>
            <T>
              Complete consent in the browser and return here. Only connect an
              account you own.
            </T>
            <TextInput
              accessibilityLabel="Google pairing code"
              placeholder="8-digit code from browser"
              keyboardType="number-pad"
              maxLength={8}
              value={pin}
              onChangeText={setPin}
              style={{
                padding: 14,
                borderRadius: 12,
                borderWidth: 1,
                borderColor: gray,
                fontSize: 17,
              }}
            />
            <Button
              disabled={busy || pin.length !== 8}
              label="Confirm connection"
              on={() => action("pair", { code: pin })}
            />
          </>
        )}
        {!!problem && <T>{problem}</T>}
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
          To revoke Google’s grant as well, remove RefundRadar in your Google
          Account connections.
        </T>
        <Button
          disabled={busy}
          label="Disconnect and clear review"
          on={() => action("disconnect")}
        />
        <Button soft disabled={busy} label="Cancel" on={() => ask(false)} />
      </>
    );
  const items = report.items.filter((m) =>
    m.kind === "credit"
      ? !records.some((r) =>
          r.credits?.some((c) => c.bank_reference === m.reference),
        )
      : !records.some(
          (r) =>
            r.id === m.id ||
            (!!m.reference &&
              r.merchant.toLowerCase() === m.merchant.toLowerCase() &&
              r.reference?.toLowerCase() === m.reference.toLowerCase()),
        ),
  );
  const groups = new Map<
    string,
    { item: MailItem; match: Ranked["matches"][number] }[]
  >();
  for (const row of ranked) {
    const item = items.find((x) => x.id === row.id);
    if (!item) continue;
    for (const match of row.matches) {
      const group = groups.get(match.id) || [];
      group.push({ item, match });
      groups.set(match.id, group);
    }
  }
  const current = Math.min(page, Math.max(0, Math.ceil(items.length / 5) - 1));
  return (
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
      {!!(problem || report.problem) && (
        <T c="#ab402f">{problem || report.problem}</T>
      )}
      {report.synced_at && !items.length && (
        <T>
          No new suggestions. Some formats or messages without clear amounts may
          be missed.
        </T>
      )}
      <SampleMatch />
      {items.length > 0 && (
        <T c={gray}>
          Verify credits against your bank before confirming. Scores rank the
          evidence, not the probability of payment. Skip anything already
          entered manually.
        </T>
      )}
      {Array.from(groups, ([id, rows]) => {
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
                    await refresh();
                    throw err;
                  }
                })
              }
            />
          </View>
        );
      })}
      {!!items.length && <T w={700}>Individual messages</T>}
      {items.slice(current * 5, current * 5 + 5).map((item) => {
        const credit = {
          posted_on: item.date,
          bank_reference: item.reference,
          amount_paise: paise(item.amount),
        };
        return (
          <View key={item.id} style={{ ...card, padding: 14, gap: 9 }}>
            <T c={gray} size={12}>
              {item.kind === "credit" ? "Possible credit" : "Refund notice"} ·{" "}
              {item.date}
            </T>
            <T w={700} size={18}>
              {item.merchant || "Unknown merchant"} ·{" "}
              {cash(credit.amount_paise)}
            </T>
            <T size={12}>
              {item.sender} {item.reference && " · " + item.reference}
            </T>
            {item.kind === "refund" ? (
              <>
                <T c={gray}>
                  {item.timeline || item.status}
                  {item.due && " · Due " + item.due}
                </T>
                <Button
                  label="Review refund"
                  disabled={busy}
                  on={() => review(item)}
                />
              </>
            ) : (
              <T c={gray}>
                {ranked.find((x) => x.id === item.id)?.matches.length
                  ? "See suggested refunds above."
                  : "No suitable refund found yet."}
              </T>
            )}
            <Button
              soft
              disabled={busy}
              label="Dismiss"
              on={() => action("dismiss", { id: item.id })}
            />
          </View>
        );
      })}
      {items.length > 5 && (
        <View style={between}>
          <Button
            soft
            disabled={!current || busy}
            label="Previous"
            on={() => setPage(current - 1)}
          />
          <T>
            {current + 1} / {Math.ceil(items.length / 5)}
          </T>
          <Button
            soft
            disabled={(current + 1) * 5 >= items.length || busy}
            label="Next"
            on={() => setPage(current + 1)}
          />
        </View>
      )}
      <Button
        soft
        disabled={busy}
        label="Disconnect Gmail"
        on={() => ask(true)}
      />
    </>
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
              {cash(paise(x.item.amount))} · {dateLabel(x.item.date)}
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

function SampleMatch() {
  const [stage, setStage] = useState<"closed" | "preview" | "saved">("closed");
  const [ids, setIds] = useState<string[]>([]);
  if (stage === "closed")
    return (
      <Button
        soft
        label="Try a sample split refund"
        on={() => setStage("preview")}
      />
    );
  const target: Refund = {
    id: "example",
    reference: "DEMO-402",
    merchant: "Amazon",
    created_at: day(-6),
    initiated_on: day(-6),
    expected_by: day(1),
    expected_paise: 249900,
    received_paise: 0,
    milestones: { "Payment successful": day(-10), "Return requested": day(-8) },
  };
  const rows = ["1000", "1499"].map((amount, n) => ({
    item: {
      id: String(n),
      kind: "credit" as const,
      date: day(n * 3 - 4),
      reference: "SAMPLE-0" + n,
      merchant: "Amazon",
      sender: "bank.example",
      amount,
      due: "",
      start: "",
      status: "",
      timeline: "",
    },
    match: { id: target.id, reason: "Merchant", strong: true, score: 83 },
  }));
  const credits = rows
    .filter((x) => ids.includes(x.item.id))
    .map(({ item }) => ({
      amount_paise: paise(item.amount),
      bank_reference: item.reference,
      posted_on: item.date,
      source: "Sample",
    }));
  return (
    <View style={{ gap: 10 }}>
      <T c={green} w={700}>
        Sample only · nothing is saved
      </T>
      {stage === "preview" ? (
        <CreditGroup
          target={target}
          rows={rows}
          busy={false}
          approve={(picked) => {
            setIds(picked);
            setStage("saved");
          }}
        />
      ) : (
        <Lifecycle
          r={{
            ...target,
            credits,
            received_paise: credits.reduce((s, c) => s + c.amount_paise, 0),
          }}
          canSearch={false}
          busy={false}
          run={() => {}}
          update={() => {}}
        />
      )}
      <Button soft label="Close sample" on={() => setStage("closed")} />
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
      <T size={12} c={gray}>
        Optional AI rewrite shares only the refund stage and delay category with
        Gemini. Your text and transaction details stay local.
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
