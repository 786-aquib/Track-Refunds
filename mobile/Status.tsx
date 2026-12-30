import React from "react";
import { ActivityIndicator, Image, Pressable, Text, View } from "react-native";
import { CloudOff, RotateCw } from "lucide-react-native";
import { useTypography } from "./Typography";
const ink = "#161712",
  lime = "#b5fa66";
export function Progress({ label = "Working…" }: { label?: string }) {
  const { fonts } = useTypography();
  return (
    <View
      accessibilityRole="progressbar"
      accessibilityLabel={label}
      style={{
        flexDirection: "row",
        alignItems: "center",
        justifyContent: "center",
        gap: 10,
      }}
    >
      <ActivityIndicator color="#376118" />
      <Text style={{ color: ink, fontFamily: fonts[600] }}>{label}</Text>
    </View>
  );
}
export function Notice({ message }: { message: string }) {
  const { fonts } = useTypography();
  return (
    <Text
      accessibilityRole="alert"
      style={{
        backgroundColor: "#fff0db",
        padding: 14,
        borderRadius: 16,
        borderLeftWidth: 4,
        borderLeftColor: "#fe9e29",
        color: "#673508",
        fontFamily: fonts[500],
        lineHeight: 21,
      }}
    >
      {message}
    </Text>
  );
}
export function Status({
  subject = "refunds",
  retry,
  exit,
  problem,
}: {
  subject?: string;
  retry?: () => void;
  exit?: () => void;
  problem?: string;
}) {
  const { fonts } = useTypography();
  const [slow, setSlow] = React.useState(false);
  React.useEffect(() => {
    if (retry || subject !== "refunds") return;
    const timer = setTimeout(() => setSlow(true), 6000);
    return () => clearTimeout(timer);
  }, [subject, retry]);
  return (
    <View
      style={{
        flexGrow: 1,
        justifyContent: "center",
        width: "100%",
        maxWidth: 470,
        alignSelf: "center",
        padding: 20,
        gap: 22,
      }}
    >
      <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
        <Image
          source={require("./assets/logo.png")}
          resizeMode="contain"
          style={{ width: 40, height: 36 }}
        />
        <Text style={{ fontFamily: fonts[700], color: ink, fontSize: 24 }}>
          Backsy
        </Text>
      </View>
      <View
        style={{
          backgroundColor: retry ? "#ffdfba" : lime,
          borderRadius: 30,
          padding: 24,
          gap: 18,
          overflow: "hidden",
        }}
      >
        <View
          style={{
            position: "absolute",
            right: -62,
            top: -53,
            width: 195,
            height: 195,
            borderRadius: 98,
            borderWidth: 36,
            borderColor: retry ? "#fe9e29" : "#9ae54a",
          }}
        />
        <View
          style={{
            width: 60,
            height: 60,
            borderRadius: 22,
            alignItems: "center",
            justifyContent: "center",
            backgroundColor: "#fafbf6",
          }}
        >
          {retry ? (
            <CloudOff color={ink} size={30} />
          ) : (
            <ActivityIndicator color={ink} size="large" />
          )}
        </View>
        <Text
          accessibilityRole="header"
          accessibilityLiveRegion="polite"
          style={{
            fontFamily: "Anton_400Regular",
            fontSize: 36,
            lineHeight: 44,
            color: ink,
          }}
        >
          {retry
            ? "COULDN’T LOAD\nYOUR " + subject.toUpperCase()
            : slow && subject === "refunds"
              ? "CONNECTING TO\nBACKSY…"
              : "LOADING YOUR\n" + subject.toUpperCase()}
        </Text>
      </View>
      {retry && (
        <Text
          accessibilityLiveRegion="polite"
          style={{
            color: "#494e43",
            fontFamily: fonts[500],
            fontSize: 16,
            lineHeight: 24,
          }}
        >
          {problem ||
            "Check your connection and try again. Your saved refunds haven’t changed."}
        </Text>
      )}
      {retry && (
        <Pressable
          accessibilityRole="button"
          onPress={retry}
          style={({ pressed }) => ({
            flexDirection: "row",
            alignItems: "center",
            justifyContent: "center",
            gap: 10,
            backgroundColor: lime,
            borderRadius: 28,
            minHeight: 52,
            opacity: pressed ? 0.7 : 1,
          })}
        >
          <RotateCw size={18} color={ink} />
          <Text style={{ fontFamily: fonts[700], color: ink }}>Try again</Text>
        </Pressable>
      )}
      {exit && (
        <Pressable
          accessibilityRole="button"
          style={{ alignItems: "center", padding: 14 }}
          onPress={exit}
        >
          <Text style={{ fontFamily: fonts[600], color: ink }}>Sign out</Text>
        </Pressable>
      )}
    </View>
  );
}
export class ScreenBoundary extends React.Component<{
  children: React.ReactNode;
}> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  render() {
    return this.state.failed ? (
      <Status
        subject="screen"
        problem="Something went wrong displaying this page. Try opening Backsy again."
        retry={() => this.setState({ failed: false })}
      />
    ) : (
      this.props.children
    );
  }
}
