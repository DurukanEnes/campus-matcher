export type RootStackParamList = {
  Welcome: undefined;
  Register: undefined;
  /** The password typed on the previous screen; the API checks it together with the code. */
  VerifyEmail: { email: string; password: string };
  /** After a password reset (FR-24) the address is filled in and the change is confirmed. */
  Login: { email?: string; passwordReset?: boolean } | undefined;
  ForgotPassword: { email?: string } | undefined;
  ResetPassword: { email: string };
  Home: undefined;
  ActivityFeed: undefined;
  ActivityDetail: { activityId: string };
  CreateActivity: { activityId?: string } | undefined;
  /** activityId: the post a notification is about; the member's own post opens the Incoming tab. */
  Requests: { tab?: "Incoming" | "Sent"; activityId?: string } | undefined;
  /** chatId comes with a message notification, before the requests are loaded. */
  Chat: { requestId: string; chatId?: string };
  Report: { activityId?: string; memberId?: string } | undefined;
  MemberProfile: { memberId: string };
  Profile: undefined;
  EditProfile: undefined;
  DeleteAccount: undefined;
  Safety: undefined;
  AdminReports: undefined;
};
