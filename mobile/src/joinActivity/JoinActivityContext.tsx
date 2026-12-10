import { createContext, useCallback, useContext, useMemo, useRef, useState, type PropsWithChildren } from "react";
import type { Activity, JoinRequest, SendRequestResult } from "../prototype/PrototypeData";
import {
  UNKNOWN_MEMBER,
  fromFeedItem,
  fromIncomingRequest,
  fromOwnActivity,
  fromSentRequest,
  toJoinActivityError,
  type FeedItemBody,
  type FeedQuery,
  type JoinActivityService,
  type MemberSummary,
} from "./joinActivityService";

type LoadStatus = "idle" | "loading" | "ready" | "error";

export type FeedState = {
  items: Activity[];
  status: LoadStatus;
  error: string | null;
  hasMore: boolean;
  loadingMore: boolean;
};

export type InboxState = { requests: JoinRequest[]; status: LoadStatus; error: string | null };

export type SendOutcome = { result: SendRequestResult; error: string | null };

export type JoinActivityApi = {
  /** The signed-in member's id, as used in `Activity.hostId`. */
  meId: string;
  feed: FeedState;
  /** Every post seen so far, by id: feed posts and the member's own posts. */
  activities: Record<string, Activity>;
  incoming: InboxState;
  /** Requests sent in this session (the API has no list of sent requests yet). */
  sent: JoinRequest[];
  /** What the server said about a post when a request was refused (duplicate, closed, ...). */
  outcomes: Record<string, SendRequestResult>;
  loadFeed: (query: FeedQuery) => void;
  loadMoreFeed: () => void;
  /** Loads a post that isn't cached yet; only the member's own posts can be read by id. */
  loadActivity: (activityId: string) => Promise<void>;
  sendRequest: (activityId: string, message: string) => Promise<SendOutcome>;
  loadIncoming: () => void;
  /** Accepts or declines a request; resolves with an error message, or null on success. */
  respond: (requestId: string, accept: boolean) => Promise<string | null>;
  /** After a block (FR-20): the member's posts and requests disappear at once. */
  hideMember: (memberId: string) => void;
  /** Loads the feed again with the current filters, e.g. after an unblock. */
  refreshFeed: () => void;
};

const JoinActivityContext = createContext<JoinActivityApi | null>(null);

type Me = { id: number; name: string; department: string };

export function JoinActivityProvider({
  service,
  me,
  today,
  children,
}: PropsWithChildren<{ service: JoinActivityService; me: Me; today?: () => Date }>) {
  const meId = String(me.id);
  const now = today ?? (() => new Date());
  const [feed, setFeed] = useState<FeedState>({ items: [], status: "idle", error: null, hasMore: false, loadingMore: false });
  const [activities, setActivities] = useState<Record<string, Activity>>({});
  const [incoming, setIncoming] = useState<InboxState>({ requests: [], status: "idle", error: null });
  const [sent, setSent] = useState<JoinRequest[]>([]);
  const [outcomes, setOutcomes] = useState<Record<string, SendRequestResult>>({});

  const members = useRef(new Map<number, MemberSummary>());
  const feedQuery = useRef<FeedQuery>({});
  const nextCursor = useRef<string | null>(null);
  const feedLoad = useRef(0);
  const inboxLoad = useRef(0);
  const activitiesRef = useRef(activities);
  activitiesRef.current = activities;
  const nowRef = useRef(now);
  nowRef.current = now;

  const remember = useCallback((items: Activity[]) => {
    setActivities((current) => {
      const next = { ...current };
      for (const item of items) next[item.id] = item;
      return next;
    });
  }, []);

  /** Feed items with their hosts' names; a profile that can't be read shows "İTÜ member". */
  const withHosts = useCallback(
    async (items: FeedItemBody[]) => {
      for (const item of items) {
        if (item.owner_name !== undefined) {
          members.current.set(item.owner_id, { name: item.owner_name?.trim() || UNKNOWN_MEMBER.name, department: "" });
        }
      }
      const missing = [...new Set(items.map((item) => item.owner_id))].filter((id) => !members.current.has(id));
      await Promise.all(
        missing.map(async (id) => {
          const member = await service.getMember(id).catch(() => UNKNOWN_MEMBER);
          members.current.set(id, member);
        }),
      );
      return items.map((item) => fromFeedItem(item, members.current.get(item.owner_id), nowRef.current()));
    },
    [service],
  );

  const loadFeed = useCallback(
    (query: FeedQuery) => {
      const load = ++feedLoad.current;
      feedQuery.current = query;
      setFeed((current) => ({ ...current, status: "loading", error: null, loadingMore: false }));
      service
        .getFeed(query)
        .then(async (page) => {
          const items = await withHosts(page.items);
          if (load !== feedLoad.current) return;
          nextCursor.current = page.nextCursor;
          remember(items);
          setFeed({ items, status: "ready", error: null, hasMore: page.hasMore, loadingMore: false });
        })
        .catch((error: unknown) => {
          if (load !== feedLoad.current) return;
          setFeed((current) => ({ ...current, status: "error", error: toJoinActivityError(error).message }));
        });
    },
    [remember, service, withHosts],
  );

  const loadMoreFeed = useCallback(() => {
    const cursor = nextCursor.current;
    if (!cursor) return;
    const load = feedLoad.current;
    setFeed((current) => ({ ...current, loadingMore: true, error: null }));
    service
      .getFeed({ ...feedQuery.current, cursor })
      .then(async (page) => {
        const items = await withHosts(page.items);
        if (load !== feedLoad.current) return;
        nextCursor.current = page.nextCursor;
        remember(items);
        setFeed((current) => {
          const known = new Set(current.items.map((item) => item.id));
          return {
            items: [...current.items, ...items.filter((item) => !known.has(item.id))],
            status: "ready",
            error: null,
            hasMore: page.hasMore,
            loadingMore: false,
          };
        });
      })
      .catch((error: unknown) => {
        if (load !== feedLoad.current) return;
        setFeed((current) => ({ ...current, loadingMore: false, error: toJoinActivityError(error).message }));
      });
  }, [remember, service, withHosts]);

  const loadOwnActivities = useCallback(async () => {
    const own = (await service.getMyActivities()).map((body) =>
      fromOwnActivity(body, { id: meId, name: me.name }, nowRef.current()),
    );
    remember(own);
    return own;
  }, [me.name, meId, remember, service]);

  const loadActivity = useCallback(
    async (activityId: string) => {
      try {
        await loadOwnActivities();
      } catch {
        // The detail screen shows "Plan not found" when the post still isn't known.
      }
    },
    [loadOwnActivities],
  );

  const sendRequest = useCallback(
    async (activityId: string, message: string): Promise<SendOutcome> => {
      try {
        const body = await service.sendJoinRequest(Number(activityId), message);
        setSent((current) => [fromSentRequest(body, me), ...current]);
        return { result: "sent", error: null };
      } catch (reason) {
        const error = toJoinActivityError(reason);
        const code = error.code;
        if (code === "own-post" || code === "duplicate" || code === "closed" || code === "blocked" || code === "not-found") {
          setOutcomes((current) => ({ ...current, [activityId]: code }));
          return { result: code, error: null };
        }
        return { result: "sent", error: error.message };
      }
    },
    [me, service],
  );

  const loadIncoming = useCallback(() => {
    const load = ++inboxLoad.current;
    setIncoming((current) => ({ ...current, status: "loading", error: null }));
    loadOwnActivities()
      .then((own) => Promise.all(own.map((activity) => service.getIncomingRequests(Number(activity.id)))))
      .then((lists) => {
        if (load !== inboxLoad.current) return;
        setIncoming({ requests: lists.flat().map(fromIncomingRequest), status: "ready", error: null });
      })
      .catch((error: unknown) => {
        if (load !== inboxLoad.current) return;
        setIncoming((current) => ({ ...current, status: "error", error: toJoinActivityError(error).message }));
      });
  }, [loadOwnActivities, service]);

  const respond = useCallback(
    async (requestId: string, accept: boolean) => {
      try {
        if (accept) await service.acceptRequest(Number(requestId));
        else await service.rejectRequest(Number(requestId));
        // Accepting declines the other pending requests and closes the post, so read the inbox again.
        loadIncoming();
        return null;
      } catch (reason) {
        loadIncoming();
        return toJoinActivityError(reason).message;
      }
    },
    [loadIncoming, service],
  );

  const hideMember = useCallback((memberId: string) => {
    setFeed((current) => ({ ...current, items: current.items.filter((item) => item.hostId !== memberId) }));
    setIncoming((current) => ({
      ...current,
      requests: current.requests.filter((request) => request.requesterId !== memberId),
    }));
    const blocked = Object.values(activitiesRef.current).filter((item) => item.hostId === memberId);
    setOutcomes((current) => {
      const next = { ...current };
      for (const item of blocked) next[item.id] = "blocked";
      return next;
    });
  }, []);

  const refreshFeed = useCallback(() => {
    setOutcomes((current) => {
      const next: Record<string, SendRequestResult> = {};
      for (const [id, outcome] of Object.entries(current)) if (outcome !== "blocked") next[id] = outcome;
      return next;
    });
    loadFeed(feedQuery.current);
  }, [loadFeed]);

  const value = useMemo<JoinActivityApi>(
    () => ({
      meId,
      feed,
      activities,
      incoming,
      sent,
      outcomes,
      loadFeed,
      loadMoreFeed,
      loadActivity,
      sendRequest,
      loadIncoming,
      respond,
      hideMember,
      refreshFeed,
    }),
    [activities, feed, hideMember, incoming, loadActivity, loadFeed, loadIncoming, loadMoreFeed, meId, outcomes, refreshFeed, respond, sendRequest, sent],
  );
  return <JoinActivityContext.Provider value={value}>{children}</JoinActivityContext.Provider>;
}

/** The API-backed Join Activity data, or null in demo mode (the screens then use the prototype data). */
export function useJoinActivityApi(): JoinActivityApi | null {
  return useContext(JoinActivityContext);
}
