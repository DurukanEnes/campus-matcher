export type RootStackParamList = {
  Welcome: undefined;
  Register: undefined;
  VerifyEmail: { email: string };
  Login: undefined;
  Home: undefined;
  ActivityFeed: undefined;
  ActivityDetail: { activityId: string };
  CreateActivity: { activityId?: string } | undefined;
  Requests: { tab?: "Incoming" | "Sent" } | undefined;
  /** chatId comes with a message notification, before the requests are loaded. */
  Chat: { requestId: string; chatId?: string };
  Report: { activityId?: string; memberId?: string } | undefined;
  MemberProfile: { memberId: string };
  Profile: undefined;
  EditProfile: undefined;
  Safety: undefined;
  AdminReports: undefined;
};
