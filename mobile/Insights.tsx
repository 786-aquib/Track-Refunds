import React, { useState, useEffect, useRef } from "react";
import {
  ActivityIndicator,
  KeyboardAvoidingView,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  Text,
  TextInput,
  View,
} from "react-native";
import { ArrowUp, ChevronRight, MessagesSquare, X } from "lucide-react-native";
import { request, cash, dateLabel, type Refund } from "./data";
import { useTypography } from "./Typography";

type Month = { month: string; added: number; recovered: number };
type Merchant = {
  merchant: string;
  count: number;
  balance: number;
  average: number | null;
  eligible: number;
  score: number | null;
  on_time: number;
};
type Forecast = {
  id: string;
  merchant: string;
  balance: number;
  start: string | null;
  due: string | null;
  window: [string, string] | null;
  risk: string | null;
  n: number;
  passed: boolean;
};
type Report = {
  as_of: string;
  count: number;
  balance: number;
  received: number;
  overdue: number;
  closed: number;
  partial: number;
  average: number | null;
  unknown: number;
  merchants: Merchant[];
  trends: Month[];
  forecasts: Forecast[];
};
type Reply = {
  question: string;
  text: string;
  period?: string | null;
  intent?: string;
  context: string;
  via: string;
  tools?: string[];
  generated?: boolean;
  truncated?: boolean;
  items: {
    id: string;
    merchant: string;
    expected: number;
    balance: number;
    due: string | null;
  }[];
};
const green = "#08785a",
  ink = "#16352e",
  gray = "#526c66",
  mint = "#e0f6ec",
  orange = "#aa4728",
  line = "#e0ebe6";
const card = {
  backgroundColor: "white",
  borderRadius: 20,
  padding: 18,
  borderWidth: 1,
  borderColor: line,
  gap: 14,
};
const row = {
  flexDirection: "row",
  alignItems: "center",
  justifyContent: "space-between",
  gap: 8,
} as const;
const chip = {
  paddingVertical: 10,
  paddingHorizontal: 14,
  borderRadius: 18,
  backgroundColor: mint,
};
function Label({
  children,
  size = 14,
  color = ink,
  bold = false,
}: {
  children: React.ReactNode;
  size?: number;
  color?: string;
  bold?: boolean;
}) {
  const { fonts } = useTypography();
  return (
    <Text
      style={{
        color,
        fontSize: size,
        flexShrink: 1,
        fontFamily: size >= 22 ? "Inter_700Bold" : fonts[bold ? 700 : 500],
      }}
    >
      {children}
    </Text>
  );
}
function Bar({ ratio, color }: { ratio: number; color: string }) {
  return (
    <View
      style={{
        height: 7,
        borderRadius: 6,
        backgroundColor: "#eef4f1",
        overflow: "hidden",
      }}
    >
      <View
        style={{
          height: 7,
          borderRadius: 6,
          width: `${100 * ratio}%`,
          backgroundColor: color,
        }}
      />
    </View>
  );
}
function Trends({ months }: { months: Month[] }) {
  const [index, choose] = useState(5);
  const max = Math.max(
    1,
    ...months.flatMap((m) => [m.added, Math.abs(m.recovered)]),
  );
  const active = months[index];
  return (
    <View style={card}>
      <Label size={18} bold>
        Six-month activity
      </Label>
      <View style={{ ...row, justifyContent: "flex-start" }}>
        <Label color={gray} size={12}>
          ● Added
        </Label>
        <Label color={green} size={12}>
          ● Net received
        </Label>
      </View>
      <View style={row}>
        {months.map((m, i) => (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={
              m.month +
              " added " +
              cash(m.added) +
              " received " +
              cash(m.recovered)
            }
            key={m.month}
            onPress={() => choose(i)}
            style={{
              flex: 1,
              alignItems: "center",
              backgroundColor: index === i ? mint : "white",
              borderRadius: 10,
              paddingVertical: 9,
              gap: 7,
            }}
          >
            <View
              style={{
                height: 90,
                flexDirection: "row",
                gap: 3,
                alignItems: "flex-end",
              }}
            >
              {[m.added, m.recovered].map((v, k) => (
                <View
                  key={k}
                  style={{
                    width: 9,
                    borderRadius: 4,
                    backgroundColor: v < 0 ? orange : k ? green : "#90a9a1",
                    height: v ? Math.max(3, (90 * Math.abs(v)) / max) : 1,
                  }}
                />
              ))}
            </View>
            <Label size={11}>
              {new Date(m.month + "-01T12:00:00").toLocaleString("en-GB", {
                month: "short",
              })}
            </Label>
          </Pressable>
        ))}
      </View>
      <Label bold>
        {active.month} · {cash(active.added)} added
      </Label>
      <Label color={active.recovered < 0 ? orange : green}>
        {cash(active.recovered)} net received
      </Label>
      <Label color={gray} size={12}>
        Added uses the tracking date. Net received uses credit dates and manual
        adjustments. Orange marks a net decrease.
      </Label>
    </View>
  );
}

function Chat({
  demo,
  close,
  inspect,
}: {
  demo: boolean;
  close: () => void;
  inspect: (id: string) => void;
}) {
  const [turns, setTurns] = useState<Reply[]>([]);
  const [question, edit] = useState("");
  const [pending, wait] = useState("");
  const [ai, toggle] = useState(false);
  const [memory, remember] = useState<string[]>([]);
  const scroll = useRef<React.ComponentRef<typeof ScrollView>>(null);
  const ask = async (input: string) => {
    const text = input.trim();
    if (!text || pending) return;
    wait(text);
    edit("");
    try {
      const response = ai
        ? await request("/insights/agent", {
            demo,
            question: text,
            history: memory,
            focus: memory.length ? turns.at(-1)?.items[0]?.id : undefined,
          })
        : await request("/insights", {
            demo,
            question: text,
            period: turns.at(-1)?.period || "",
            previous: turns.at(-1)?.intent || "",
            context: turns.at(-1)?.context || "",
            gemini: false,
          });
      if (ai) remember((old) => [...old.slice(-4), text]);
      setTurns((old) => [...old.slice(-19), { ...response, question: text }]);
    } catch {
      setTurns((old) => [
        ...old,
        {
          question: text,
          text: "I couldn't load the ledger. Check your connection and retry.",
          via: "Offline",
          context: "",
          items: [],
        },
      ]);
      edit(text);
    } finally {
      wait("");
    }
  };
  return (
    <Modal
      visible
      animationType="slide"
      presentationStyle="pageSheet"
      onRequestClose={close}
    >
      <KeyboardAvoidingView
        behavior={Platform.OS === "ios" ? "padding" : undefined}
        style={{
          flex: 1,
          backgroundColor: "#f5f9f7",
          paddingTop: Platform.OS === "android" ? 34 : 0,
        }}
      >
        <View
          style={{
            flex: 1,
            width: "100%",
            maxWidth: 700,
            alignSelf: "center",
            padding: 18,
            gap: 12,
          }}
        >
          <View style={row}>
            <View style={{ flex: 1 }}>
              <Label size={19} bold>
                Ask RefundRadar
              </Label>
              <Label size={12} color={green}>
                {demo ? "Fictional sample" : "Your refunds"} · Read only
              </Label>
            </View>
            {!!turns.length && (
              <Pressable
                disabled={!!pending}
                onPress={() => {
                  setTurns([]);
                  remember([]);
                  edit("");
                }}
              >
                <Label size={13} color={green}>
                  Clear chat
                </Label>
              </Pressable>
            )}
            <Pressable
              accessibilityLabel="Close chat"
              onPress={close}
              style={{ padding: 10 }}
            >
              <X color={ink} />
            </Pressable>
          </View>
          <ScrollView
            ref={scroll}
            keyboardShouldPersistTaps="handled"
            contentContainerStyle={{ gap: 14, paddingBottom: 10 }}
            onContentSizeChange={() =>
              turns.length || pending
                ? scroll.current?.scrollToEnd({ animated: true })
                : scroll.current?.scrollTo({ y: 0, animated: false })
            }
          >
            <View style={card}>
              <Label>
                Ask about money you’re waiting for, a merchant or a recent
                credit. Chat clears when you close it.
              </Label>
              {!turns.length &&
                [
                  ...(ai
                    ? [
                        ...(demo
                          ? [
                              "Compare Amazon and Myntra over the last three months. Who should I follow up with first?",
                            ]
                          : []),
                        "Which refunds are overdue and how can I recover them?",
                        "Compare my monthly refund activity over three months.",
                      ]
                    : []),
                  "How much is stuck in refunds?",
                  "How much did I recover last month?",
                  "Which merchant delays my refunds most?",
                  "Which refunds should I follow up on today?",
                  "When will my refunds arrive?",
                  ...(demo ? ["Show Amazon refunds above ₹1,000"] : []),
                ].map((q) => (
                  <Pressable
                    key={q}
                    disabled={!!pending}
                    style={chip}
                    onPress={() => ask(q)}
                  >
                    <Label size={13} color={green}>
                      {q}
                    </Label>
                  </Pressable>
                ))}
            </View>
            {turns.map((t, n) => (
              <React.Fragment key={n}>
                <View
                  style={{
                    ...chip,
                    alignSelf: "flex-end",
                    maxWidth: "92%",
                    backgroundColor: green,
                  }}
                >
                  <Label color="white">{t.question}</Label>
                </View>
                <View style={card}>
                  <Label>{t.text}</Label>
                  {!!t.tools?.length && (
                    <View
                      style={{
                        gap: 5,
                        backgroundColor: mint,
                        padding: 11,
                        borderRadius: 12,
                      }}
                    >
                      <Label size={12} bold color={green}>
                        Evidence used
                      </Label>
                      {t.tools.map((tool, i) => (
                        <Label size={12} key={i}>
                          [E{i + 1}] {tool.replaceAll("_", " ")}
                        </Label>
                      ))}
                    </View>
                  )}
                  {t.items.map((i) => (
                    <Pressable
                      style={row}
                      key={i.id}
                      disabled={demo}
                      onPress={() => inspect(i.id)}
                    >
                      <View style={{ flex: 1 }}>
                        <Label bold>
                          {i.merchant} · {cash(i.expected)}
                        </Label>
                        <Label color={gray} size={12}>
                          {i.balance ? cash(i.balance) + " open" : "Settled"}
                          {i.due ? " · Due " + dateLabel(i.due) : ""}
                        </Label>
                      </View>
                      {!demo && <ChevronRight size={16} color={green} />}
                    </Pressable>
                  ))}
                  <Label color={gray} size={11}>
                    {t.generated ? "Gemini wording · verified figures" : t.via}{" "}
                    · {demo ? "Sample data" : "Refund ledger"}
                    {(t.truncated ?? t.items.length === 10)
                      ? " · First 10 results"
                      : ""}
                  </Label>
                </View>
              </React.Fragment>
            ))}
            {!!pending && (
              <>
                <Label>{pending}</Label>
                {ai && (
                  <Label color={gray} size={12}>
                    Checking your question against refund tools…
                  </Label>
                )}
                <ActivityIndicator color={green} />
              </>
            )}
          </ScrollView>
          <Pressable
            accessibilityRole="switch"
            accessibilityState={{ checked: ai }}
            disabled={!!pending}
            onPress={() => {
              remember([]);
              toggle((v) => !v);
            }}
          >
            <Label color={green} size={13} bold>
              {ai ? "✓ Gemini agent on" : "Gemini agent · Off"}
            </Label>
            <Label color={gray} size={11}>
              {ai
                ? "Sends this question, up to five prior agent questions and tool status to Gemini. Avoid private details."
                : "Local mode. Turning on shares agent questions and tool status with Gemini. Ledger rows stay local."}
            </Label>
          </Pressable>
          <View style={{ ...row, paddingBottom: 15 }}>
            <TextInput
              style={{
                flex: 1,
                backgroundColor: "white",
                borderRadius: 18,
                padding: 14,
                fontSize: 16,
                color: ink,
                borderColor: line,
                borderWidth: 1,
              }}
              accessibilityLabel="Refund question"
              placeholder="Ask about your refunds"
              placeholderTextColor={gray}
              value={question}
              onChangeText={edit}
              maxLength={300}
              editable={!pending}
              returnKeyType="send"
              onSubmitEditing={() => ask(question)}
            />
            <Pressable
              accessibilityLabel="Send question"
              disabled={!!pending || !question.trim()}
              style={{
                padding: 12,
                borderRadius: 28,
                backgroundColor: question.trim() ? green : "#b0c5bd",
              }}
              onPress={() => ask(question)}
            >
              <ArrowUp color="white" />
            </Pressable>
          </View>
        </View>
      </KeyboardAvoidingView>
    </Modal>
  );
}

export function Insights({
  records,
  detail,
}: {
  records: Refund[];
  detail: (r: Refund) => void;
}) {
  const [demo, sample] = useState(false);
  const [chat, open] = useState(false);
  const [retry, refresh] = useState(0);
  const [result, save] = useState<{ demo: boolean; report?: Report }>();
  const [all, expand] = useState(false);
  useEffect(() => {
    let active = true;
    request("/insights", { demo })
      .then((report) => {
        if (active) save({ demo, report });
      })
      .catch(() => {
        if (active) save({ demo });
      });
    return () => {
      active = false;
    };
  }, [demo, retry, records]);
  const r = result?.report;
  function inspect(id: string) {
    const record = records.find((item) => item.id === id);
    if (record && !demo) {
      open(false);
      detail(record);
    }
  }
  if (!result || result.demo !== demo)
    return <ActivityIndicator color={green} />;
  if (!r)
    return (
      <Pressable style={card} onPress={() => refresh((v) => v + 1)}>
        <Label>Insights unavailable. Tap to retry.</Label>
      </Pressable>
    );
  return (
    <>
      <View style={row}>
        <Label size={13} color={demo ? orange : gray}>
          {demo ? "Fictional sample" : "All time · IST"}
        </Label>
        <Pressable
          style={chip}
          onPress={() => {
            sample(!demo);
            expand(false);
          }}
        >
          <Label color={green} bold size={13}>
            {demo ? "My refunds" : "Try sample data"}
          </Label>
        </Pressable>
      </View>
      <Pressable
        accessibilityRole="button"
        onPress={() => open(true)}
        style={{ ...card, backgroundColor: green, ...row }}
      >
        <MessagesSquare color="white" />
        <View style={{ flex: 1, gap: 3 }}>
          <Label size={17} bold color="white">
            Ask RefundRadar
          </Label>
          <Label size={12} color="white">
            Which refunds need a follow-up?
          </Label>
        </View>
        <ChevronRight color="white" />
      </Pressable>
      {chat && <Chat demo={demo} close={() => open(false)} inspect={inspect} />}
      <View style={card}>
        <Label color={gray}>Outstanding · {r.count - r.closed} open</Label>
        <Label size={30} bold>
          {cash(r.balance)}
        </Label>
        <Label color={r.overdue ? orange : green}>
          {cash(r.overdue)} overdue
        </Label>
        <Bar
          color={green}
          ratio={r.received / Math.max(1, r.received + r.balance)}
        />
        <Label>
          {cash(r.received)} received · {r.count} refunds
        </Label>
        <View style={row}>
          {[
            [r.partial, "Partial"],
            [r.closed, "Settled"],
            [r.average === null ? "—" : r.average + "d", "Avg. time"],
          ].map(([value, name]) => (
            <View key={name} style={{ gap: 4, flex: 1 }}>
              <Label size={19} bold>
                {value}
              </Label>
              <Label color={gray} size={12}>
                {name}
              </Label>
            </View>
          ))}
        </View>
        <Label color={gray} size={12}>
          {r.count
            ? "Average uses full confirmations with known start and end dates."
            : "Add a refund or try sample data to explore the dashboard."}
        </Label>
      </View>
      {!!r.count && (
        <>
          <Trends months={r.trends} />
          {!!r.unknown && (
            <Label color={gray} size={12}>
              Undated confirmations are excluded from monthly totals.
            </Label>
          )}
          <View style={card}>
            <Label size={18} bold>
              Arrival estimates
            </Label>
            <Label size={12} color={gray}>
              Typical range from the middle half of past completion times. Delay
              risk compares those times with the current deadline.
            </Label>
            {!r.forecasts.length && <Label>All caught up.</Label>}
            {r.forecasts.slice(0, all ? undefined : 4).map((f) => (
              <Pressable
                key={f.id}
                disabled={demo}
                onPress={() => inspect(f.id)}
                style={{
                  gap: 5,
                  paddingVertical: 9,
                  borderTopColor: line,
                  borderTopWidth: 1,
                }}
              >
                <View style={row}>
                  <Label bold>{f.merchant}</Label>
                  <Label bold>{cash(f.balance)}</Label>
                </View>
                <Label color={gray} size={12}>
                  {f.due ? "Due " + dateLabel(f.due) : "No deadline"}
                </Label>
                {f.window ? (
                  <>
                    <Label color={f.passed ? orange : green} bold>
                      {f.passed ? "Window passed · " : ""}
                      {dateLabel(f.window[0])} – {dateLabel(f.window[1])}
                    </Label>
                    <Label size={12}>
                      {f.n} completed ·{" "}
                      {f.risk === "Overdue"
                        ? "Overdue"
                        : f.risk
                          ? f.risk + " delay risk"
                          : "Risk unavailable"}
                    </Label>
                  </>
                ) : (
                  <Label size={12} color={gray}>
                    {!f.start
                      ? "Start date missing"
                      : f.n < 5
                        ? f.n + " of 5 dated completions needed"
                        : "Start date is in the future"}
                  </Label>
                )}
              </Pressable>
            ))}
            {r.forecasts.length > 4 && (
              <Pressable onPress={() => expand(!all)}>
                <Label color={green} bold>
                  {all ? "Show less" : "Show all estimates"}
                </Label>
              </Pressable>
            )}
          </View>
          <View style={card}>
            <Label size={18} bold>
              Merchant reliability
            </Label>
            <Label color={gray} size={12}>
              Score = on-time percentage in your records. Open overdue refunds
              count as late. At least 3 known outcomes required.
            </Label>
            {r.merchants.map((m) => (
              <View key={m.merchant} style={{ gap: 7, paddingVertical: 7 }}>
                <View style={row}>
                  <Label bold>{m.merchant}</Label>
                  <Label
                    bold
                    color={
                      m.score === null ? gray : m.score >= 80 ? green : orange
                    }
                  >
                    {m.score === null ? "Not enough history" : m.score + "%"}
                  </Label>
                </View>
                <Label size={12} color={gray}>
                  {m.on_time}/{m.eligible} on time ·{" "}
                  {m.average === null ? "No average" : m.average + " days avg."}
                </Label>
                <Label size={13}>
                  {m.count} refunds · {cash(m.balance)} outstanding
                </Label>
                <Bar ratio={m.balance / Math.max(r.balance, 1)} color={green} />
              </View>
            ))}
            <Label color={gray} size={12}>
              Bars show each merchant’s share of your outstanding balance.
            </Label>
          </View>
        </>
      )}
    </>
  );
}
