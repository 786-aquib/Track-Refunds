import React, { useState } from "react";
import { Linking, Pressable, Text, View } from "react-native";
import { useTypography } from "./Typography";

export const site = "https://backsy-refunds.vercel.app";
export const contact = "aquibmahmood106@gmail.com";
export const removal =
  "mailto:" +
  contact +
  "?subject=" +
  encodeURIComponent("Backsy account deletion request") +
  "&body=" +
  encodeURIComponent(
    "Please delete my Backsy account and associated data. I am writing from my registered email address.",
  );
export const connections = "https://myaccount.google.com/connections";

export function PolicyLinks({
  removalLink = false,
}: {
  removalLink?: boolean;
}) {
  const { fonts } = useTypography();
  const [failed, fail] = useState("");
  const links = [
    ["Privacy policy", "/privacy"],
    ["Terms of service", "/terms"],
  ];
  if (removalLink) links.push(["Request account deletion", "/delete-account"]);
  return (
    <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 16 }}>
      {links.map(([label, path]) => (
        <Pressable
          key={path}
          accessibilityRole="link"
          onPress={() => {
            fail("");
            Linking.openURL(site + path).catch(() => fail(site + path));
          }}
          style={{ minHeight: 42, justifyContent: "center" }}
        >
          <Text
            style={{
              fontFamily: fonts[600],
              color: "#375c1b",
              textDecorationLine: "underline",
            }}
          >
            {label}
          </Text>
        </Pressable>
      ))}
      {!!failed && <Text selectable>Open {failed} in your browser.</Text>}
    </View>
  );
}
