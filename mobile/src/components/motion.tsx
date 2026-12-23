import { useEffect, useRef, useState, type PropsWithChildren, type ReactNode } from "react";
import {
  AccessibilityInfo,
  Animated,
  Easing,
  type LayoutChangeEvent,
  type StyleProp,
  StyleSheet,
  View,
  type ViewStyle,
} from "react-native";
import { colors, motion, radii, spacing } from "../theme/tokens";

// The motion of the app in one place. Everything moves only opacity and transform on the native
// thread, except ExpandingPanel (height) and the icon blur, and nothing blocks a tap.
// With "Reduce motion" on, the end state is shown at once.

const easeOut = Easing.out(Easing.cubic);

function useReducedMotion(): { current: boolean } {
  const reduced = useRef(false);
  useEffect(() => {
    let active = true;
    AccessibilityInfo.isReduceMotionEnabled()
      .then((value) => {
        if (active) reduced.current = value;
      })
      .catch(() => undefined);
    const subscription = AccessibilityInfo.addEventListener("reduceMotionChanged", (value) => {
      reduced.current = value;
    });
    return () => {
      active = false;
      subscription?.remove();
    };
  }, []);
  return reduced;
}

/** Pulse to confirm: grows a little and settles when `trigger` changes to a value, never on the first render. */
export function Pulse({ trigger, children, style }: PropsWithChildren<{ trigger: unknown; style?: StyleProp<ViewStyle> }>) {
  const reduced = useReducedMotion();
  const scale = useRef(new Animated.Value(1)).current;
  const previous = useRef(trigger);
  useEffect(() => {
    if (previous.current === trigger) return;
    previous.current = trigger;
    if (reduced.current || !trigger) return;
    scale.setValue(1);
    const animation = Animated.sequence([
      Animated.timing(scale, { toValue: 1.1, duration: motion.fast, easing: easeOut, useNativeDriver: true }),
      Animated.spring(scale, { toValue: 1, friction: 5, tension: 160, useNativeDriver: true }),
    ]);
    animation.start();
    return () => {
      animation.stop();
      scale.setValue(1);
    };
  }, [reduced, scale, trigger]);
  return <Animated.View style={[style, { transform: [{ scale }] }]}>{children}</Animated.View>;
}

/** Runs from 0 to 1 once, after the steps before it (stage the focus). */
function useEntrance(order: number): Animated.Value {
  const progress = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    let active = true;
    let animation: Animated.CompositeAnimation | undefined;
    AccessibilityInfo.isReduceMotionEnabled()
      .catch(() => false)
      .then((reduced) => {
        if (!active) return;
        if (reduced) {
          progress.setValue(1);
          return;
        }
        animation = Animated.timing(progress, {
          toValue: 1,
          duration: motion.enter,
          delay: order * motion.stagger,
          easing: easeOut,
          useNativeDriver: true,
        });
        animation.start();
      });
    return () => {
      active = false;
      animation?.stop();
      progress.setValue(1);
    };
  }, [order, progress]);
  return progress;
}

/**
 * Stage the focus: the parts of a screen arrive one after the other, the most important first.
 * The part fades as one group, so overlapping children don't show through each other.
 */
export function Stage({ order, children, style }: PropsWithChildren<{ order: number; style?: StyleProp<ViewStyle> }>) {
  const progress = useEntrance(order);
  return (
    <Animated.View
      needsOffscreenAlphaCompositing
      style={[
        style,
        { opacity: progress, transform: [{ translateY: progress.interpolate({ inputRange: [0, 1], outputRange: [12, 0] }) }] },
      ]}
    >
      {children}
    </Animated.View>
  );
}

/** Reveal with a mask: the text rises from behind an edge. `height` is how far it starts below. */
export function MaskReveal({ height, children }: PropsWithChildren<{ height: number }>) {
  const progress = useEntrance(0);
  return (
    <View style={styles.mask}>
      <Animated.View
        style={{ transform: [{ translateY: progress.interpolate({ inputRange: [0, 1], outputRange: [height, 0] }) }] }}
      >
        {children}
      </Animated.View>
    </View>
  );
}

/** Two icons in one place: one blurs and shrinks out while the other comes into focus. */
export function CrossfadeIcon({ active, on, off, size }: { active: boolean; on: ReactNode; off: ReactNode; size: number }) {
  const reduced = useReducedMotion();
  const progress = useRef(new Animated.Value(active ? 1 : 0)).current;
  useEffect(() => {
    const toValue = active ? 1 : 0;
    if (reduced.current) {
      progress.setValue(toValue);
      return;
    }
    // The blur can't run on the native thread; it is one small icon.
    const animation = Animated.timing(progress, { toValue, duration: motion.standard, easing: easeOut, useNativeDriver: false });
    animation.start();
    return () => animation.stop();
  }, [active, progress, reduced]);
  const layer = (shown: 0 | 1) => {
    const range = (hidden: number | string, visible: number | string) =>
      progress.interpolate({ inputRange: [0, 1], outputRange: (shown ? [hidden, visible] : [visible, hidden]) as string[] });
    return [
      styles.iconLayer,
      { opacity: range(0, 1), filter: range("blur(4px)", "blur(0px)"), transform: [{ scale: range(0.6, 1) }] },
    ] as unknown as StyleProp<ViewStyle>;
  };
  return (
    <View style={{ width: size, height: size }}>
      <Animated.View style={layer(0)}>{off}</Animated.View>
      <Animated.View style={layer(1)}>{on}</Animated.View>
    </View>
  );
}

/**
 * Expand the same element: the closed control grows into the panel in its own place, instead of
 * a new card replacing it.
 */
export function ExpandingPanel({ open, closed, children }: PropsWithChildren<{ open: boolean; closed: ReactNode }>) {
  const reduced = useReducedMotion();
  const height = useRef(new Animated.Value(0)).current;
  const closedHeight = useRef(0);
  /** closed: also when open but not measured yet; settled: the panel has its natural height again. */
  const [phase, setPhase] = useState<"closed" | "growing" | "settled">("closed");
  useEffect(() => {
    if (!open) setPhase("closed");
  }, [open]);
  const measured = (event: LayoutChangeEvent) => {
    if (phase !== "closed") return;
    const full = event.nativeEvent.layout.height;
    if (reduced.current || full <= closedHeight.current) {
      setPhase("settled");
      return;
    }
    height.setValue(closedHeight.current);
    setPhase("growing");
    Animated.timing(height, { toValue: full, duration: motion.standard, easing: easeOut, useNativeDriver: false }).start(
      ({ finished }) => {
        if (finished) setPhase("settled");
      },
    );
  };
  if (!open) {
    return (
      <View
        onLayout={(event) => {
          closedHeight.current = event.nativeEvent.layout.height;
        }}
      >
        {closed}
      </View>
    );
  }
  return (
    <Animated.View
      style={[styles.panel, phase === "growing" ? { height } : phase === "settled" ? null : { maxHeight: closedHeight.current || undefined }]}
    >
      <View onLayout={measured} style={styles.panelContent}>
        {children}
      </View>
    </Animated.View>
  );
}

/** Grey shapes in place of a card that is loading, so the wait has an answer at once. */
export function SkeletonCard() {
  const reduced = useReducedMotion();
  const opacity = useRef(new Animated.Value(1)).current;
  useEffect(() => {
    if (reduced.current) return;
    const animation = Animated.loop(
      Animated.sequence([
        Animated.timing(opacity, { toValue: 0.5, duration: motion.breathe, useNativeDriver: true }),
        Animated.timing(opacity, { toValue: 1, duration: motion.breathe, useNativeDriver: true }),
      ]),
    );
    animation.start();
    return () => animation.stop();
  }, [opacity, reduced]);
  return (
    <Animated.View
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
      needsOffscreenAlphaCompositing
      style={[styles.skeleton, { opacity }]}
    >
      <View style={styles.skeletonRow}>
        <View style={styles.skeletonIcon} />
        <View style={styles.skeletonLines}>
          <View style={[styles.skeletonLine, { width: "45%" }]} />
          <View style={[styles.skeletonLine, { width: "70%" }]} />
        </View>
      </View>
      <View style={[styles.skeletonLine, { width: "90%" }]} />
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  // The padding leaves room for the descenders of the last line.
  mask: { overflow: "hidden", paddingBottom: spacing.sm, marginBottom: -spacing.sm },
  iconLayer: { ...StyleSheet.absoluteFill, alignItems: "center", justifyContent: "center" },
  panel: { overflow: "hidden", borderRadius: radii.lg, borderWidth: 1, borderColor: colors.line, backgroundColor: colors.surface },
  panelContent: { gap: spacing.sm, padding: spacing.lg },
  skeleton: {
    gap: spacing.lg,
    marginBottom: spacing.md,
    padding: spacing.lg,
    borderRadius: radii.lg,
    borderWidth: 1,
    borderColor: colors.line,
    backgroundColor: colors.surface,
  },
  skeletonRow: { flexDirection: "row", alignItems: "center", gap: spacing.md },
  skeletonIcon: { width: 44, height: 44, borderRadius: radii.md, backgroundColor: colors.primarySoft },
  skeletonLines: { flex: 1, gap: spacing.sm },
  skeletonLine: { height: 12, borderRadius: radii.pill, backgroundColor: colors.primarySoft },
});
