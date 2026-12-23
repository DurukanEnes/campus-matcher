import { fireEvent, render, screen } from "@testing-library/react-native";
import { StyleSheet } from "react-native";
import { urgencyWords } from "../../../mobile/src/activities/urgency";
import { Button, Chip, Field, HangingQuote } from "../../../mobile/src/components/DesignSystem";
import { PrototypeProvider } from "../../../mobile/src/prototype/PrototypeData";
import RequestsScreen from "../../../mobile/src/screens/RequestsScreen";
import { easedGradient } from "../../../mobile/src/theme/gradients";
import { colors, typography } from "../../../mobile/src/theme/tokens";

const mockNavigate = jest.fn();

jest.mock("@react-navigation/native", () => ({
  useNavigation: () => ({ navigate: mockNavigate, goBack: jest.fn() }),
  useRoute: () => ({ params: { tab: "Incoming" } }),
  useFocusEffect: (effect: () => void) => jest.requireActual("react").useEffect(effect, [effect]),
}));

beforeEach(() => mockNavigate.mockClear());

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((at) => {
    const value = parseInt(hex.slice(at, at + 2), 16) / 255;
    return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(one: string, other: string): number {
  const [light, dark] = [luminance(one), luminance(other)].sort((a, b) => b - a);
  return (light + 0.05) / (dark + 0.05);
}

describe("password fields", () => {
  const field = <Field label="Password" value="campus123" onChangeText={() => undefined} placeholder="" secureTextEntry />;

  test("the eye shows the password and hides it again", async () => {
    await render(field);
    expect(screen.getByLabelText("Password").props.secureTextEntry).toBe(true);

    await fireEvent.press(screen.getByRole("button", { name: "Show password" }));
    expect(screen.getByLabelText("Password").props.secureTextEntry).toBe(false);

    await fireEvent.press(screen.getByRole("button", { name: "Hide password" }));
    expect(screen.getByLabelText("Password").props.secureTextEntry).toBe(true);
  });

  test("a shown password is not capitalized or corrected by the keyboard", async () => {
    await render(field);
    await fireEvent.press(screen.getByRole("button", { name: "Show password" }));
    expect(screen.getByLabelText("Password").props).toMatchObject({ autoCapitalize: "none", autoCorrect: false });
  });

  test("other fields have no eye", async () => {
    await render(<Field label="Your name" value="" onChangeText={() => undefined} placeholder="" />);
    expect(screen.queryByRole("button")).toBeNull();
  });
});

test("the avatar of a requester opens their profile, like the name", async () => {
  await render(
    <PrototypeProvider>
      <RequestsScreen />
    </PrototypeProvider>,
  );
  await fireEvent.press(screen.getByText("DA"));
  expect(mockNavigate).toHaveBeenCalledWith("MemberProfile", { memberId: "member-deniz" });
});

describe("urgency in words", () => {
  const at = (hours: number, minutes: number) => new Date(2026, 11, 24, hours, minutes);
  test.each([
    ["Today", "18:30–19:30", at(17, 50), "Starts in 40 min"],
    ["Today", "18:30–19:30", at(16, 0), "Starts in 2 h 30 min"],
    ["Today", "18:30–19:30", at(16, 30), "Starts in 2 h"],
    ["Today", "18:30–19:30", at(18, 30), "Happening now"],
    ["Today", "18:30–19:30", at(19, 30), null],
    ["Today", "18:30–19:30", at(12, 0), null],
    ["Tomorrow", "18:30–19:30", at(18, 0), null],
    ["Today", "not a time", at(18, 0), null],
  ])("%s %s", (date, time, now, words) => {
    expect(urgencyWords(date, time, now)).toBe(words);
  });
});

describe("design system", () => {
  test("a button label stays on one line", async () => {
    await render(<Button label="Report a member with a very long name" onPress={() => undefined} />);
    expect(screen.getByText(/^Report a member/).props.numberOfLines).toBe(1);
  });

  test("a busy button can't be pressed again and says it is busy", async () => {
    const onPress = jest.fn();
    await render(<Button label="Sending…" loading onPress={onPress} />);
    const button = screen.getByRole("button", { name: "Sending…" });
    await fireEvent.press(button);
    expect(onPress).not.toHaveBeenCalled();
    expect(button.props.accessibilityState).toMatchObject({ busy: true, disabled: true });
  });

  test("a chip is at least 44 points high", async () => {
    await render(<Chip label="Gym" onPress={() => undefined} />);
    expect(StyleSheet.flatten(screen.getByRole("button", { name: "Gym" }).props.style).minHeight).toBeGreaterThanOrEqual(44);
  });

  test("the focused field has a ring", async () => {
    await render(<Field label="Your name" value="" onChangeText={() => undefined} placeholder="" />);
    const ring = () => StyleSheet.flatten(screen.getByTestId("field-box").props.style).boxShadow;
    expect(ring()).toBeUndefined();
    await fireEvent(screen.getByLabelText("Your name"), "focus");
    expect(ring()).toBeTruthy();
    await fireEvent(screen.getByLabelText("Your name"), "blur");
    expect(ring()).toBeUndefined();
  });

  test("a hanging quote keeps its words together", async () => {
    await render(<HangingQuote style={{ color: colors.ink }}>See you there</HangingQuote>);
    expect(screen.getByText("See you there”")).toBeTruthy();
    expect(screen.getByText("“", { includeHiddenElements: true })).toBeTruthy();
  });

  test("small text is at least 12 points and readable on every light surface", () => {
    expect(typography.caption).toBeGreaterThanOrEqual(12);
    for (const surface of [colors.canvas, colors.surface, colors.primarySoft]) {
      expect(contrast(colors.muted, surface)).toBeGreaterThanOrEqual(4.5);
    }
    expect(contrast(colors.danger, colors.dangerSoft)).toBeGreaterThanOrEqual(4.5);
  });

  test("an eased gradient starts and ends slowly", () => {
    const stops = easedGradient("#000000", "#646464").match(/rgba\((\d+)/g)!.map((stop) => Number(stop.slice(5)));
    expect(stops[0]).toBe(0);
    expect(stops[stops.length - 1]).toBe(100);
    const steps = stops.slice(1).map((stop, index) => stop - stops[index]);
    expect(steps[0]).toBeLessThan(steps[Math.floor(steps.length / 2)]);
    expect(steps[steps.length - 1]).toBeLessThan(steps[Math.floor(steps.length / 2)]);
  });
});

