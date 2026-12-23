import { AxiosError, AxiosHeaders, type AxiosResponse } from "axios";
import {
  ActivityApiError,
  createActivityService,
  toActivityApiError,
  type OwnActivityBody,
} from "../../../mobile/src/activities/activityService";

const post: OwnActivityBody = {
  id: 7,
  category: "Library",
  venue: { id: 1, name: "Mustafa İnan Merkez Kütüphanesi" },
  planned_date: "2026-12-10",
  start_time: "19:00:00",
  end_time: "23:00:00",
  note: null,
  status: "OPEN",
};

function fakeClient() {
  return {
    get: jest.fn(),
    post: jest.fn(),
    patch: jest.fn(),
    delete: jest.fn(),
  };
}

function apiError(status: number, data: unknown): AxiosError {
  const headers = new AxiosHeaders();
  const response = { status, data, headers, statusText: "", config: { headers } } as AxiosResponse;
  return new AxiosError("Request failed", "ERR_BAD_REQUEST", undefined, undefined, response);
}

function errorOf(status: number, code: string, message = "Server message.") {
  return toActivityApiError(apiError(status, { detail: { code, message } }));
}

describe("activity service", () => {
  test("loads the venues of a category from the venue list", async () => {
    const client = fakeClient();
    client.get.mockResolvedValue({ data: [{ id: 15, name: "Merkez Spor Salonu", category: "Gym" }] });

    const venues = await createActivityService(client).getVenues("Gym");

    expect(client.get).toHaveBeenCalledWith("/venues/", { params: { category: "Gym" } });
    expect(venues).toEqual([{ id: 15, name: "Merkez Spor Salonu" }]);
  });

  test("creates a post with the API field names", async () => {
    const client = fakeClient();
    client.post.mockResolvedValue({ data: post });

    const created = await createActivityService(client).create({
      category: "Library",
      venueId: 1,
      date: "2026-12-10",
      start: "19:00",
      end: "23:00",
      note: "  Exam week  ",
    });

    expect(client.post).toHaveBeenCalledWith("/activities", {
      category: "Library",
      venue_id: 1,
      planned_date: "2026-12-10",
      start_time: "19:00",
      end_time: "23:00",
      note: "Exam week",
    });
    expect(created).toEqual(post);
  });

  test("a blank note is sent as no note", async () => {
    const client = fakeClient();
    client.post.mockResolvedValue({ data: post });

    await createActivityService(client).create({
      category: "Library",
      venueId: 1,
      date: "2026-12-10",
      start: "19:00",
      end: "23:00",
      note: "   ",
    });

    expect(client.post.mock.calls[0][1].note).toBeNull();
  });

  test("lists and reads the member's own posts", async () => {
    const client = fakeClient();
    client.get.mockResolvedValueOnce({ data: [post] }).mockResolvedValueOnce({ data: post });
    const service = createActivityService(client);

    expect(await service.listMine()).toEqual([post]);
    expect(await service.get(7)).toEqual(post);
    expect(client.get).toHaveBeenNthCalledWith(1, "/activities/mine");
    expect(client.get).toHaveBeenNthCalledWith(2, "/activities/7");
  });

  test("an edit sends only the fields that changed", async () => {
    const client = fakeClient();
    client.patch.mockResolvedValue({ data: post });

    await createActivityService(client).update(7, { note: "" });
    await createActivityService(client).update(7, { venueId: 2, start: "20:00" });

    expect(client.patch).toHaveBeenNthCalledWith(1, "/activities/7", { note: null });
    expect(client.patch).toHaveBeenNthCalledWith(2, "/activities/7", { venue_id: 2, start_time: "20:00" });
  });

  test("deletes a post", async () => {
    const client = fakeClient();
    client.delete.mockResolvedValue({ data: undefined });

    await createActivityService(client).remove(7);

    expect(client.delete).toHaveBeenCalledWith("/activities/7");
  });

  test("a refused request becomes an ActivityApiError", async () => {
    const client = fakeClient();
    client.post.mockRejectedValue(apiError(409, { detail: { code: "OVERLAPPING_POST", message: "x" } }));

    await expect(
      createActivityService(client).create({ category: "Gym", venueId: 15, date: "2026-12-10", start: "19:00", end: "20:00", note: "" }),
    ).rejects.toMatchObject({ code: "OVERLAPPING_POST" });
  });
});

describe("activity errors", () => {
  test("a venue problem belongs to the venue field", () => {
    expect(errorOf(422, "UNKNOWN_VENUE")).toMatchObject({ field: "venue", message: "Choose a venue from the list." });
    expect(errorOf(422, "VENUE_CATEGORY_MISMATCH")).toMatchObject({
      field: "venue",
      message: "This venue does not belong to the chosen category.",
    });
  });

  test("a time window problem belongs to the start or end field", () => {
    expect(errorOf(422, "START_IN_PAST")).toMatchObject({
      field: "start",
      message: "The start time has already passed. Choose a time from now on.",
    });
    expect(errorOf(422, "PAST_WINDOW")).toMatchObject({ field: "end" });
    expect(errorOf(422, "INVALID_WINDOW")).toMatchObject({ field: "end", message: "The end time must be after the start time." });
    expect(errorOf(422, "CROSSES_MIDNIGHT")).toMatchObject({
      field: "end",
      message: "The activity must end by 23:59 of the planned day.",
    });
  });

  test("FR-35: an overlap is explained with the API's message, which names the other post", () => {
    const message = "You already have an open post in this time window: Main Library, 19:00-21:00 (post 7). Change the time or edit that post.";
    const refused = apiError(409, { detail: { code: "OVERLAPPING_POST", message } });

    expect(toActivityApiError(refused)).toMatchObject({ code: "OVERLAPPING_POST", message });
  });

  test("other refusals are shown for the whole form", () => {
    expect(errorOf(409, "OVERLAPPING_POST", "")).toMatchObject({
      field: undefined,
      message: "You already have an open plan in this time window.",
    });
    expect(errorOf(409, "POST_NOT_OPEN")).toMatchObject({
      field: undefined,
      message: "This plan is already matched, so it can't be changed or deleted.",
    });
    expect(errorOf(404, "POST_NOT_FOUND")).toMatchObject({ message: "This plan has ended or was removed." });
  });

  test("an ended session, a lost connection, and unknown answers have their own messages", () => {
    expect(errorOf(401, "INVALID_TOKEN")).toMatchObject({ code: "SESSION_EXPIRED", message: "Your session has ended. Sign in again." });
    expect(toActivityApiError(new AxiosError("Network Error", "ERR_NETWORK"))).toMatchObject({
      code: "NETWORK",
      message: "Can’t reach CampusMatcher. Check your connection and try again.",
    });
    expect(toActivityApiError(apiError(422, { detail: [{ loc: ["body", "note"], msg: "too long" }] }))).toMatchObject({
      code: "INVALID_POST",
      message: "Check the details and try again.",
    });
    expect(toActivityApiError(apiError(500, "oops"))).toMatchObject({ code: "UNKNOWN", message: "Something went wrong. Try again." });
    expect(toActivityApiError(new Error("boom"))).toBeInstanceOf(ActivityApiError);
  });
});
