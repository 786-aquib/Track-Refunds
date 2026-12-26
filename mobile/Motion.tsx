import React, { useEffect, useState } from "react";
import { AccessibilityInfo, Animated, Easing } from "react-native";
import Svg, { Path, Rect, Circle } from "react-native-svg";

function useMotion(duration: number) {
  const [progress] = useState(() => new Animated.Value(1));
  useEffect(() => {
    let active = true;
    const finish = () => {
      progress.stopAnimation();
      progress.setValue(1);
    };
    const sub = AccessibilityInfo.addEventListener(
      "reduceMotionChanged",
      finish,
    );
    AccessibilityInfo.isReduceMotionEnabled()
      .then((reduced) => {
        if (!active || reduced) return;
        progress.setValue(0);
        Animated.timing(progress, {
          toValue: 1,
          duration,
          easing: Easing.out(Easing.cubic),
          useNativeDriver: true,
        }).start();
      })
      .catch(finish);
    return () => {
      active = false;
      sub.remove();
      progress.stopAnimation();
    };
  }, [duration, progress]);
  return progress;
}

export function Rise({ children }: { children: React.ReactNode }) {
  const step = useMotion(320);
  return (
    <Animated.View
      style={{
        gap: 18,
        opacity: step,
        transform: [
          {
            translateY: step.interpolate({
              inputRange: [0, 1],
              outputRange: [14, 0],
            }),
          },
        ],
      }}
    >
      {children}
    </Animated.View>
  );
}

export function ReceiptArt() {
  const p = useMotion(580);
  return (
    <Animated.View
      pointerEvents="none"
      style={{
        position: "absolute",
        right: 0,
        top: 3,
        transform: [
          {
            rotate: p.interpolate({
              inputRange: [0, 0.7, 1],
              outputRange: ["-12deg", "5deg", "0deg"],
            }),
          },
          {
            scale: p.interpolate({
              inputRange: [0, 0.7, 1],
              outputRange: [0.7, 1.04, 1],
            }),
          },
        ],
      }}
    >
      <Svg width={125} height={125} viewBox="0 0 130 130">
        <Rect
          x={24}
          y={28}
          width={75}
          height={86}
          rx={13}
          fill="#161712"
          transform="rotate(-12 61 71)"
        />
        <Rect
          x={25}
          y={22}
          width={75}
          height={86}
          rx={13}
          fill="#fe9e29"
          stroke="#161712"
          strokeWidth={2}
          transform="rotate(-12 61 71)"
        />
        <Path
          d="M52 11L111 25 91 112 84 104 74 108 68 100 58 104 52 96 42 100 34 93Z"
          fill="#fffef7"
          stroke="#161712"
          strokeWidth={2}
          strokeLinejoin="round"
        />
        <Path
          d="M62 30l32 7M59 41l21 5M49 83l30 7"
          stroke="#161712"
          strokeWidth={3}
          strokeLinecap="round"
        />
        <Circle
          cx={69}
          cy={64}
          r={16}
          fill="#b5fa66"
          stroke="#161712"
          strokeWidth={2}
        />
        <Path
          d="M61 63l6 7 11-11"
          stroke="#161712"
          fill="none"
          strokeWidth={3}
          strokeLinecap="round"
        />
        <Path
          d="M18 5Q18 18 6 19Q18 20 18 33Q19 20 31 19Q19 18 18 5 M112 84Q112 94 102 95Q112 96 112 106Q113 96 123 95Q113 94 112 84"
          fill="#161712"
        />
      </Svg>
    </Animated.View>
  );
}
