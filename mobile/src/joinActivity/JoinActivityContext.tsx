import { createContext, useCallback, useContext, useMemo, useRef, useState, type PropsWithChildren } from "react";
import type { Activity, JoinRequest, SendRequestResult } from "../prototype/PrototypeData";
import {
  UNKNOWN_MEMBER,
  fromFeedItem,
  fromIncomingRequest,
  fromOwnActivity,
  fromRequestActivity,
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
  /** The member's own requests, from GET /requests/sent. */
  sent: InboxState;
  /** What the server said about a post when a request was refused (duplicate, closed, ...). */
  outcomes: Record<string, SendRequestResult>;
  loadFeed: (query: FeedQuery) => void;
  loadMoreFeed: () => void;
  /** Loads a post that isn't cached yet; only the member's own posts can be read by id. */
  loadActivity: (activityId: string) => Promise<void>;
  sendRequest: (activityId: string, message: string) => Promise<SendOutcome>;
  loadIncoming: () => void;
  loadSent: () => void;
  /** Accepts or declines a request; resolves with an error message, or null on success. */
  respond: (requestId: string, accept: boolean) => Promise<string | null>;
  /** FR-26: withdraws a pending request; resolves with an error message, or null on success. */
  withdraw: (requestId: string) => Promise<string | null>;
  /** FR-27: cancels the match of an accepted request; resolves with an error message, or null. */
  cancelMatch: (request: JoinRequest) => Promise<string | null>;
  /** Whether the match of this request can still be cancelled (before the plan starts). */
  canCancelMatch: (request: JoinRequest) => boolean;
  /** After a block (FR-20): the member's posts and requests disappear at once. */
  hideMember: (memberId: string) => void;
  /** Loads the feed again with the current filters, e.g. after an unblock. */
  refreshFeed: () => void;
};

const JoinActivityContext = createContext<JoinActivityApi | null>(null);

type Outcomes = Record<string, SendRequestResult>;

function without(outcomes: Outcomes, drop: (id: string, outcome: SendRequestResult) => boolean): Outcomes {
  return Object.fromEntries(Object.entries(outcomes).filter(([id, outcome]) => !drop(id, outcome)));
}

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
  const [sent, setSent] = useState<InboxState>({ requests: [], status: "idle", error: null });
  const [outcomes, setOutcomes] = useState<Record<string, SendRequestResult>>({});

  const members = useRef(new Map<number, MemberSummary>());
  const feedQuery = useRef<FeedQuery>({});
  const nextCursor = useRef<string | null>(null);
  const feedPages = useRef(0);
  const feedLoad = useRef(0);
  const inboxLoad = useRef(0);
  const sentLoad = useRef(0);
  // Members blocked since the last unblock; the block list of the API adds the earlier ones.
  const hiddenMembers = useRef(new Set<string>());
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
      // Reloading the same feed, e.g. when coming back to it, keeps every page that was open.
      const pages = JSON.stringify(query) === JSON.stringify(feedQuery.current) ? feedPages.current : 1;
      feedQuery.current = query;
      setFeed((current) => ({ ...current, status: "loading", error: null, loadingMore: false }));
      const loadPages = async () => {
        let page = await service.getFeed(query);
        const items = [...page.items];
        let count = 1;
        while (count < pages && page.hasMore && page.nextCursor && load === feedLoad.current) {
          page = await service.getFeed({ ...query, cursor: page.nextCursor });
          items.push(...page.items);
          count++;
        }
        return { page, count, items: await withHosts(items) };
      };
      loadPages()
        .then(({ page, count, items }) => {
          if (load !== feedLoad.current) return;
          nextCursor.current = page.nextCursor;
          feedPages.current = count;
          remember(items);
          // A post that is back in the feed can be requested again, e.g. after its match was
          // cancelled ("closed") or its host unblocked the member ("not-found").
          setOutcomes((current) =>
            without(current, (id, outcome) => (outcome === "closed" || outcome === "not-found") && items.some((item) => item.id === id)),
          );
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
        feedPages.current++;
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
        // A list that was requested before this one was sent would miss it.
        sentLoad.current++;
        const request = fromSentRequest(body, me);
        setSent((current) => ({
          requests: [request, ...current.requests.filter((item) => item.id !== request.id)],
          status: "ready",
          error: null,
        }));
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
    // Without the block list the inbox still opens; blocks of this session are known anyway.
    const blockedIds = service.getBlockedMemberIds().catch(() => []);
    loadOwnActivities()
      .then(async (own) => {
        // One request for the whole inbox; a server without it is asked post by post.
        const inbox = await service.getInbox?.();
        if (inbox) return [inbox];
        return Promise.all(
          own.map((activity) =>
            service.getIncomingRequests(Number(activity.id)).catch((error: unknown) => {
              // A post removed meanwhile has no requests; it must not empty the whole inbox.
              if (toJoinActivityError(error).code === "not-found") return [];
              throw error;
            }),
          ),
        );
      })
      .then(async (lists) => {
        const blocked = new Set((await blockedIds).map(String));
        if (load !== inboxLoad.current) return;
        // FR-20: requests from blocked members stay hidden; the API still lists their old ones.
        const requests = lists
          .flat()
          .map(fromIncomingRequest)
          .filter((request) => !blocked.has(request.requesterId) && !hiddenMembers.current.has(request.requesterId));
        setIncoming({ requests, status: "ready", error: null });
      })
      .catch((error: unknown) => {
        if (load !== inboxLoad.current) return;
        setIncoming((current) => ({ ...current, status: "error", error: toJoinActivityError(error).message }));
      });
  }, [loadOwnActivities, service]);

  const loadSent = useCallback(() => {
    const load = ++sentLoad.current;
    setSent((current) => ({ ...current, status: "loading", error: null }));
    service
      .getSentRequests()
      .then((list) => {
        if (load !== sentLoad.current) return;
        const posts = new Map<string, Activity>();
        for (const body of list) {
          if (!body.activity) continue;
          const post = fromRequestActivity(body.activity, body.status, nowRef.current());
          // Of several requests for one post (declined, then accepted), the accepted one counts.
          if (!posts.has(post.id) || post.status === "matched") posts.set(post.id, post);
        }
        // The host may have changed the plan since it was seen in the feed, and "Tomorrow" may be
        // today by now, so the new details win. Only the note is missing in this answer.
        setActivities((current) => {
          const next = { ...current };
          for (const post of posts.values()) next[post.id] = { ...post, note: current[post.id]?.note ?? post.note };
          return next;
        });
        setSent({ requests: list.map((body) => fromSentRequest(body, me)), status: "ready", error: null });
        // The list says which posts have a pending request, so remembered "duplicate" answers are out of date.
        setOutcomes((current) => without(current, (_id, outcome) => outcome === "duplicate"));
      })
      .catch((error: unknown) => {
        if (load !== sentLoad.current) return;
        setSent((current) => ({ ...current, status: "error", error: toJoinActivityError(error).message }));
      });
  }, [me, service]);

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

  const withdraw = useCallback(
    async (requestId: string) => {
      try {
        await service.withdrawRequest(Number(requestId));
        // A list requested before the withdrawal would bring the request back, so it is dropped,
        // and the list is complete again.
        sentLoad.current++;
        setSent((current) => ({
          requests: current.requests.filter((request) => request.id !== requestId),
          status: "ready",
          error: null,
        }));
        return null;
      } catch (reason) {
        // Answered meanwhile: the list shows what happened instead.
        loadSent();
        return toJoinActivityError(reason).message;
      }
    },
    [loadSent, service],
  );

  const canCancelMatch = useCallback(
    (request: JoinRequest) =>
      request.status === "accepted" &&
      request.matchId !== undefined &&
      (request.startsAt === undefined || nowRef.current() < request.startsAt),
    [],
  );

  const cancelMatch = useCallback(
    async (request: JoinRequest) => {
      const reload = request.direction === "incoming" ? loadIncoming : loadSent;
      try {
        await service.cancelMatch(Number(request.matchId));
        // The post is open again (FR-27), so it can be requested once more.
        setOutcomes((current) => without(current, (id) => id === request.activityId));
        setActivities((current) =>
          current[request.activityId]
            ? { ...current, [request.activityId]: { ...current[request.activityId], status: "open" } }
            : current,
        );
        reload();
        return null;
      } catch (reason) {
        reload();
        return toJoinActivityError(reason).message;
      }
    },
    [loadIncoming, loadSent, service],
  );

  const hideMember = useCallback((memberId: string) => {
    hiddenMembers.current.add(memberId);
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
    hiddenMembers.current.clear();
    setOutcomes((current) => without(current, (_id, outcome) => outcome === "blocked"));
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
      loadSent,
      respond,
      withdraw,
      cancelMatch,
      canCancelMatch,
      hideMember,
      refreshFeed,
    }),
    [activities, cancelMatch, canCancelMatch, feed, hideMember, incoming, loadActivity, loadFeed, loadIncoming, loadMoreFeed, loadSent, meId, outcomes, refreshFeed, respond, sendRequest, sent, withdraw],
  );
  return <JoinActivityContext.Provider value={value}>{children}</JoinActivityContext.Provider>;
}

/** The API-backed Join Activity data, or null in demo mode (the screens then use the prototype data). */
export function useJoinActivityApi(): JoinActivityApi | null {
  return useContext(JoinActivityContext);
}
