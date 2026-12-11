import { CommonActions, StackRouter, type StackNavigationState } from "@react-navigation/native";
import { openTab } from "../../../mobile/src/navigation/openTab";

type State = StackNavigationState<Record<string, object | undefined>>;

/** Runs openTab on React Navigation's own stack rules and returns the open screens. */
function visit(start: string[], tabs: Parameters<typeof openTab>[1][]) {
  const router = StackRouter({});
  const options = { routeNames: ["Home", "ActivityFeed", "ActivityDetail", "Requests", "Profile"], routeParamList: {}, routeGetIdList: {} };
  let state = router.getRehydratedState({ routes: start.map((name) => ({ name })) }, options as never) as State;
  const navigate = (name: string, params?: object, extra?: { pop?: boolean }) => {
    state = router.getStateForAction(state, CommonActions.navigate({ name, params, ...extra }), options as never) as State;
  };
  for (const tab of tabs) openTab({ navigate } as never, tab);
  return state.routes.slice(0, state.index + 1).map((route) => route.name);
}

test("switching between tabs doesn't pile up copies of them", () => {
  expect(visit(["Home"], ["ActivityFeed", "Requests", "ActivityFeed", "Requests", "ActivityFeed"])).toEqual(["Home", "ActivityFeed"]);
  expect(visit(["Home"], ["ActivityFeed", "Requests", "Profile", "Home"])).toEqual(["Home"]);
});

test("a tab opened from a detail screen goes back to the open tab", () => {
  expect(visit(["Home", "ActivityFeed", "ActivityDetail"], ["ActivityFeed"])).toEqual(["Home", "ActivityFeed"]);
});
