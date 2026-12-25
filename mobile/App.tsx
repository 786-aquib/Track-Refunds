import { pickScreenshot, type Draft } from "./data";
import { readCSV } from "./data";
import { parseStatement, suggestions, type Credit } from "./statement";
import { Access, modes, RecoveryScreen } from "./Access";
import { recovery } from "./recovery";
import React, { useEffect, useState, useRef } from "react";
import {
  View,
  Text,
  ScrollView,
  Pressable,
  TextInput,
  Image,
  Modal,
  useWindowDimensions,
  ActivityIndicator,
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
  return (
    <Text
      style={{
        fontFamily: (
          {
            400: "Inter_400Regular",
            500: "Inter_500Medium",
            600: "Inter_600SemiBold",
            700: "Inter_700Bold",
          } as Record<number, string>
        )[w],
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
    Inter_400Regular,
    Inter_500Medium,
    Inter_600SemiBold,
    Inter_700Bold,
  });
  return (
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
  );
}
function Dashboard() {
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
  async function sync(email: string) {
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
      if (id === generation.current)
        note("Unable to load your account. Check the API connection.");
    } finally {
      if (id === generation.current) load(false);
    }
  }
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
        setTimeout(() => sync(email), 0);
      }
    });
    return () => data.subscription.unsubscribe();
  }, []);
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
          label="Import CSV"
          icon={<Upload size={17} color={ink} />}
          on={() => open("Import CSV")}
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
            {page !== "Profile" && periodButton}
            <Pressable
              accessibilityLabel="Overdue refunds"
              onPress={() => navigate("Refunds", "Overdue")}
            >
              <Bell color={ink} size={22} />
              {late.length > 0 && (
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
          <Pressable onPress={() => sync(user)}>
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
                    due: due || "",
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
                      Check each field. Only explicit due dates are filled in.
                      Saving creates a pending refund. Confirm received money
                      separately.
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
                            ? { ...r, received_paise: amount }
                            : r,
                        ),
                      );
                      show("");
                    })
                  }
                />
              </>
            )}
            {modal === "Import CSV" && (
              <>
                <Button
                  label="Bank statement"
                  on={() => open("Bank statement")}
                />
                <T c={gray}>Find payments against existing refunds.</T>
                <Button
                  soft
                  label="Expected refunds"
                  on={() => open("Import refunds")}
                />
                <T c={gray}>Add new refunds to track.</T>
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
            {!!message && <T c="#ab402f">{message}</T>}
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
  const [report, setReport] = useState<ReturnType<typeof parseStatement>>();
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
  return (
    <>
      {!report && (
        <>
          <T>
            Use Date, Description, Reference and Credit columns. Each credit
            needs a unique bank reference.
          </T>
          <T c={gray}>
            CSV up to 1 MB · 5,000 rows. Your file stays on this device. Only
            confirmed amounts, dates and bank references are saved
            {demo ? " in this demo session" : " to your account"}.
          </T>
        </>
      )}
      {report && (
        <T c={gray}>
          {report.entries.length} credits · {report.skipped} skipped ·{" "}
          {report.duplicates} duplicates
        </T>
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
                  disabled={busy}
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
              confirm={(r) => run(() => change(r, entry, true))}
            />
          )}
        </>
      )}
      <Button
        soft={!!report}
        disabled={busy}
        label="Choose CSV"
        on={() => read()}
      />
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
  entry,
  records,
  busy,
  confirm,
}: {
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
        Check the details first. Confirming adds to the received total. Skip
        payments you already recorded manually.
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
          <Button
            disabled={busy}
            label={"Confirm " + cash(entry.amount_paise)}
            on={() => confirm(r)}
          />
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
