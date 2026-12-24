# Software Engineering — Test Specification Appendices

Companion of [TestSpec.md](TestSpec.md), version 1.0, 2026-12-23. The lists in Appendices A–C were generated from the result files (JUnit XML, Jest JSON) of the runs on `main` at `fa2d741`. A parametrized test has one row for each value, shown in square brackets.

| Appendix | Content |
|---|---|
| A | Every unit test |
| B | Every integration and end-to-end test |
| C | Every security and staging test |
| D | Black box results and evidence |
| E | Boundary values and supplementary checks |
| F | Manual test procedures |
| G | Traceability from requirements to tests |

---

## Appendix A — Unit Tests

RUN-01 is the backend run and RUN-02 the mobile run of 2026-12-23.

### [tests/unit/test_auth_security.py](../tests/unit/test_auth_security.py)

16 cases. Source under test: `passwords`, `tokens`, `config`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-001 | `test_password_is_stored_as_salted_bcrypt_hash` | RUN-01 | Passed |
| UNIT-002 | `test_wrong_password_does_not_verify` | RUN-01 | Passed |
| UNIT-003 | `test_password_longer_than_72_bytes_is_refused` | RUN-01 | Passed |
| UNIT-004 | `test_non_bcrypt_hash_does_not_verify` | RUN-01 | Passed |
| UNIT-005 | `test_access_token_round_trip` | RUN-01 | Passed |
| UNIT-006 | `test_access_token_expires_after_15_minutes` | RUN-01 | Passed |
| UNIT-007 | `test_invalid_access_tokens_are_rejected[garbage]` | RUN-01 | Passed |
| UNIT-008 | `test_invalid_access_tokens_are_rejected[wrong-secret]` | RUN-01 | Passed |
| UNIT-009 | `test_invalid_access_tokens_are_rejected[alg-none]` | RUN-01 | Passed |
| UNIT-010 | `test_invalid_access_tokens_are_rejected[wrong-type]` | RUN-01 | Passed |
| UNIT-011 | `test_invalid_access_tokens_are_rejected[issuer]` | RUN-01 | Passed |
| UNIT-012 | `test_invalid_access_tokens_are_rejected[no-session]` | RUN-01 | Passed |
| UNIT-013 | `test_invalid_access_tokens_are_rejected[bad-subject]` | RUN-01 | Passed |
| UNIT-014 | `test_tampered_token_is_rejected` | RUN-01 | Passed |
| UNIT-015 | `test_missing_or_short_secret_is_a_configuration_error` | RUN-01 | Passed |
| UNIT-016 | `test_refresh_tokens_are_random_and_hashed` | RUN-01 | Passed |

### [tests/unit/test_chat_access.py](../tests/unit/test_chat_access.py)

10 cases. Source under test: `chat/access`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-017 | `test_both_members_of_a_live_match_can_read_and_write` | RUN-01 | Passed |
| UNIT-018 | `test_a_block_in_either_direction_closes_the_chat_for_both[owner]` | RUN-01 | Passed |
| UNIT-019 | `test_a_block_in_either_direction_closes_the_chat_for_both[requester]` | RUN-01 | Passed |
| UNIT-020 | `test_a_cancelled_match_makes_the_chat_read_only` | RUN-01 | Passed |
| UNIT-021 | `test_a_post_that_is_not_matched_is_read_only` | RUN-01 | Passed |
| UNIT-022 | `test_a_suspended_partner_makes_the_chat_read_only` | RUN-01 | Passed |
| UNIT-023 | `test_a_permanent_suspension_has_no_access` | RUN-01 | Passed |
| UNIT-024 | `test_an_expired_suspension_counts_as_ended_like_at_login` | RUN-01 | Passed |
| UNIT-025 | `test_a_member_who_is_not_verified_has_no_access` | RUN-01 | Passed |
| UNIT-026 | `test_the_not_a_participant_rule_comes_before_the_block_rule` | RUN-01 | Passed |

### [tests/unit/test_chat_manager.py](../tests/unit/test_chat_manager.py)

6 cases. Source under test: `chat/manager`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-027 | `test_frames_go_to_the_other_connections_of_the_same_chat_only` | RUN-01 | Passed |
| UNIT-028 | `test_is_online_follows_connect_and_disconnect` | RUN-01 | Passed |
| UNIT-029 | `test_a_broken_connection_is_dropped_and_the_others_still_get_the_frame` | RUN-01 | Passed |
| UNIT-030 | `test_activity_ended_is_sent_and_closes_the_chat` | RUN-01 | Passed |
| UNIT-031 | `test_threadsafe_notification_without_a_running_loop_is_a_no_op` | RUN-01 | Passed |
| UNIT-032 | `test_a_connection_that_fails_the_session_check_is_closed_without_the_frame` | RUN-01 | Passed |

### [tests/unit/test_chat_service.py](../tests/unit/test_chat_service.py)

13 cases. Source under test: `chat/service`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-033 | `test_save_message_stores_a_new_message` | RUN-01 | Passed |
| UNIT-034 | `test_resending_the_same_client_message_id_stores_it_once` | RUN-01 | Passed |
| UNIT-035 | `test_the_same_client_message_id_from_the_other_member_is_a_new_message` | RUN-01 | Passed |
| UNIT-036 | `test_messages_without_a_client_id_never_collide` | RUN-01 | Passed |
| UNIT-037 | `test_the_database_rejects_a_duplicate_even_without_the_service` | RUN-01 | Passed |
| UNIT-038 | `test_save_message_for_a_deleted_chat_raises` | RUN-01 | Passed |
| UNIT-039 | `test_list_messages_is_ordered_and_supports_after_id_and_limit` | RUN-01 | Passed |
| UNIT-040 | `test_list_messages_only_returns_the_given_chat` | RUN-01 | Passed |
| UNIT-041 | `test_participants_are_the_post_owner_and_the_requester` | RUN-01 | Passed |
| UNIT-042 | `test_access_baseline_for_the_two_members` | RUN-01 | Passed |
| UNIT-043 | `test_access_baseline_refuses_a_third_member` | RUN-01 | Passed |
| UNIT-044 | `test_access_baseline_for_a_missing_chat_is_none` | RUN-01 | Passed |
| UNIT-045 | `test_access_baseline_refuses_a_suspended_member` | RUN-01 | Passed |

### [tests/unit/test_end_of_day_cleanup.py](../tests/unit/test_end_of_day_cleanup.py)

15 cases. Source under test: `cleanup`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-046 | `test_nothing_to_delete_returns_zero` | RUN-01 | Passed |
| UNIT-047 | `test_todays_post_is_deleted_and_later_posts_are_kept` | RUN-01 | Passed |
| UNIT-048 | `test_requests_match_chat_and_messages_go_with_the_post` | RUN-01 | Passed |
| UNIT-049 | `test_missed_days_are_deleted_on_the_next_run` | RUN-01 | Passed |
| UNIT-050 | `test_report_evidence_survives_the_run` | RUN-01 | Passed |
| UNIT-051 | `test_end_of_day_run_keeps_the_evidence_of_a_fresh_report` | RUN-01 | Passed |
| UNIT-052 | `test_evidence_older_than_seven_days_is_deleted_but_the_report_stays` | RUN-01 | Passed |
| UNIT-053 | `test_evidence_purge_is_idempotent_and_ignores_old_reports_without_evidence` | RUN-01 | Passed |
| UNIT-054 | `test_a_failing_purge_does_not_stop_run_once` | RUN-01 | Passed |
| UNIT-055 | `test_run_is_idempotent` | RUN-01 | Passed |
| UNIT-056 | `test_one_failing_post_does_not_block_the_rest` | RUN-01 | Passed |
| UNIT-057 | `test_seconds_until_next_run_targets_2359_istanbul` | RUN-01 | Passed |
| UNIT-058 | `test_run_once_never_raises_when_the_database_is_unreachable` | RUN-01 | Passed |
| UNIT-059 | `test_scheduler_catches_up_first_then_runs_at_2359` | RUN-01 | Passed |
| UNIT-060 | `test_run_once_still_deletes_posts_when_the_evidence_purge_fails` | RUN-01 | Passed |

### [tests/unit/test_mailer.py](../tests/unit/test_mailer.py)

7 cases. Source under test: `auth/mailer`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-061 | `test_console_backend_sends_nothing` | RUN-01 | Passed |
| UNIT-062 | `test_brevo_request` | RUN-01 | Passed |
| UNIT-063 | `test_brevo_without_settings_fails[BREVO_API_KEY]` | RUN-01 | Passed |
| UNIT-064 | `test_brevo_without_settings_fails[EMAIL_SENDER]` | RUN-01 | Passed |
| UNIT-065 | `test_brevo_refusal_fails` | RUN-01 | Passed |
| UNIT-066 | `test_brevo_unreachable_fails` | RUN-01 | Passed |
| UNIT-067 | `test_unknown_backend_fails` | RUN-01 | Passed |

### [tests/unit/test_notification_service.py](../tests/unit/test_notification_service.py)

7 cases. Source under test: `notifications/service`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-068 | `test_register_token_creates_row` | RUN-01 | Passed |
| UNIT-069 | `test_register_same_token_is_upsert_and_moves_owner` | RUN-01 | Passed |
| UNIT-070 | `test_unregister_only_removes_own_token` | RUN-01 | Passed |
| UNIT-071 | `test_send_reaches_all_devices_and_sets_last_used` | RUN-01 | Passed |
| UNIT-072 | `test_send_without_tokens_is_noop` | RUN-01 | Passed |
| UNIT-073 | `test_invalid_token_is_deleted` | RUN-01 | Passed |
| UNIT-074 | `test_fcm_failure_does_not_raise_and_keeps_token` | RUN-01 | Passed |

### [tests/unit/test_pg_guard.py](../tests/unit/test_pg_guard.py)

52 cases. Source under test: `tests/pg_support`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-075 | `test_a_local_marked_style_url_is_accepted` | RUN-01 | Passed |
| UNIT-076 | `test_hosts_that_are_not_this_machine_are_refused[postgresql://u:p@ep-cool-123.eu-central-1.aws.neon.tech/cm_it_run]` | RUN-01 | Passed |
| UNIT-077 | `test_hosts_that_are_not_this_machine_are_refused[postgresql://u:p@dpg-abc.frankfurt-postgres.render.com:55432/cm_it_run]` | RUN-01 | Passed |
| UNIT-078 | `test_hosts_that_are_not_this_machine_are_refused[postgresql://u:p@db:55432/cm_it_run]` | RUN-01 | Passed |
| UNIT-079 | `test_hosts_that_are_not_this_machine_are_refused[postgresql://u:p@10.0.0.5:55432/cm_it_run]` | RUN-01 | Passed |
| UNIT-080 | `test_hosts_that_are_not_this_machine_are_refused[postgresql://u:p@/cm_it_run]` | RUN-01 | Passed |
| UNIT-081 | `test_the_development_port_is_refused[postgresql://u:p@localhost/cm_it_run]` | RUN-01 | Passed |
| UNIT-082 | `test_the_development_port_is_refused[postgresql://u:p@localhost:5432/cm_it_run]` | RUN-01 | Passed |
| UNIT-083 | `test_database_names_without_the_purpose_prefix_are_refused[campusmatcher]` | RUN-01 | Passed |
| UNIT-084 | `test_database_names_without_the_purpose_prefix_are_refused[postgres]` | RUN-01 | Passed |
| UNIT-085 | `test_database_names_without_the_purpose_prefix_are_refused[cm_it]` | RUN-01 | Passed |
| UNIT-086 | `test_database_names_without_the_purpose_prefix_are_refused[cm_mig_run]` | RUN-01 | Passed |
| UNIT-087 | `test_database_names_without_the_purpose_prefix_are_refused[staging_cm_it_x]` | RUN-01 | Passed |
| UNIT-088 | `test_a_migration_database_is_not_accepted_for_the_integration_tests_and_back` | RUN-01 | Passed |
| UNIT-089 | `test_query_parameters_that_could_change_the_destination_are_refused[host=ep-cool-123.neon.tech]` | RUN-01 | Passed |
| UNIT-090 | `test_query_parameters_that_could_change_the_destination_are_refused[hostaddr=203.0.113.9]` | RUN-01 | Passed |
| UNIT-091 | `test_query_parameters_that_could_change_the_destination_are_refused[port=5432]` | RUN-01 | Passed |
| UNIT-092 | `test_query_parameters_that_could_change_the_destination_are_refused[dbname=campusmatcher]` | RUN-01 | Passed |
| UNIT-093 | `test_query_parameters_that_could_change_the_destination_are_refused[service=staging]` | RUN-01 | Passed |
| UNIT-094 | `test_query_parameters_that_could_change_the_destination_are_refused[options=-c%20search_path%3Dpublic]` | RUN-01 | Passed |
| UNIT-095 | `test_query_parameters_that_could_change_the_destination_are_refused[sslmode=require]` | RUN-01 | Passed |
| UNIT-096 | `test_several_hosts_in_one_url_are_refused` | RUN-01 | Passed |
| UNIT-097 | `test_non_postgresql_and_unparseable_urls_are_refused` | RUN-01 | Passed |
| UNIT-098 | `test_the_database_named_by_database_url_is_refused` | RUN-01 | Passed |
| UNIT-099 | `test_driver_is_rewritten_like_the_application_does` | RUN-01 | Passed |
| UNIT-100 | `test_the_marker_is_required` | RUN-01 | Passed |
| UNIT-101 | `test_the_connected_database_must_be_the_expected_one` | RUN-01 | Passed |
| UNIT-102 | `test_the_marker_is_checked_on_the_same_connection_right_before_drop_schema` | RUN-01 | Passed |
| UNIT-103 | `test_nothing_is_dropped_when_the_marker_is_missing` | RUN-01 | Passed |
| UNIT-104 | `test_reset_refuses_an_unsafe_url_before_connecting` | RUN-01 | Passed |
| UNIT-105 | `test_an_empty_query_or_a_fragment_is_refused_too[?]` | RUN-01 | Passed |
| UNIT-106 | `test_an_empty_query_or_a_fragment_is_refused_too[#frag]` | RUN-01 | Passed |
| UNIT-107 | `test_an_empty_query_or_a_fragment_is_refused_too[?a=b#c]` | RUN-01 | Passed |
| UNIT-108 | `test_the_three_loopback_spellings_count_as_the_same_database_url[postgresql://x:y@localhost:55432/cm_it_run]` | RUN-01 | Passed |
| UNIT-109 | `test_the_three_loopback_spellings_count_as_the_same_database_url[postgresql://x:y@127.0.0.1:55432/cm_it_run]` | RUN-01 | Passed |
| UNIT-110 | `test_the_three_loopback_spellings_count_as_the_same_database_url[postgresql+psycopg://x:y@[::1]:55432/cm_it_run]` | RUN-01 | Passed |
| UNIT-111 | `test_guarded_url_returns_none_when_the_variable_is_not_set` | RUN-01 | Passed |
| UNIT-112 | `test_an_unsafe_url_stops_the_session_before_any_engine_is_created[postgresql://u:p@ep-example.neon.tech/cm_it_run]` | RUN-01 | Passed |
| UNIT-113 | `test_an_unsafe_url_stops_the_session_before_any_engine_is_created[postgresql://u:p@localhost:5432/campusmatcher]` | RUN-01 | Passed |
| UNIT-114 | `test_an_unsafe_url_stops_the_session_before_any_engine_is_created[postgresql://u:p@localhost:55432/cm_it_run?host=elsewhere]` | RUN-01 | Passed |
| UNIT-115 | `test_an_unsafe_url_stops_the_session_before_any_engine_is_created[postgresql://u:p@localhost:55432/not_a_test_database]` | RUN-01 | Passed |
| UNIT-116 | `test_a_database_without_the_marker_stops_the_session_and_closes_the_engine` | RUN-01 | Passed |
| UNIT-117 | `test_an_unreachable_database_stops_the_session_without_leaking_the_url` | RUN-01 | Passed |
| UNIT-118 | `test_a_marked_database_is_accepted_and_every_connection_has_timeouts` | RUN-01 | Passed |
| UNIT-119 | `test_alembic_refuses_an_unsafe_url_before_starting_a_process` | RUN-01 | Passed |
| UNIT-120 | `test_alembic_gets_the_url_only_in_its_own_process_and_a_timeout` | RUN-01 | Passed |
| UNIT-121 | `test_truncate_checks_the_marker_then_sets_the_lock_timeout_then_truncates` | RUN-01 | Passed |
| UNIT-122 | `test_truncate_does_nothing_when_the_marker_is_gone` | RUN-01 | Passed |
| UNIT-123 | `test_reset_sets_the_lock_timeout_between_the_marker_check_and_the_drop` | RUN-01 | Passed |
| UNIT-124 | `test_the_session_engine_is_built_only_after_the_guard_and_the_reset` | RUN-01 | Passed |
| UNIT-125 | `test_a_failed_migration_stops_the_session` | RUN-01 | Passed |
| UNIT-126 | `test_the_fixture_switch_is_off_without_the_variable` | RUN-01 | Passed |

### [tests/unit/test_post_rules.py](../tests/unit/test_post_rules.py)

18 cases. Source under test: `validate_window`, `windows_overlap`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-127 | `test_valid_window_today_is_accepted` | RUN-01 | Passed |
| UNIT-128 | `test_window_starting_right_now_is_accepted` | RUN-01 | Passed |
| UNIT-129 | `test_window_on_a_later_day_is_accepted` | RUN-01 | Passed |
| UNIT-130 | `test_latest_end_is_2359` | RUN-01 | Passed |
| UNIT-131 | `test_date_in_the_past_is_rejected` | RUN-01 | Passed |
| UNIT-132 | `test_window_that_already_ended_is_rejected` | RUN-01 | Passed |
| UNIT-133 | `test_start_in_the_past_is_rejected_even_if_end_is_later` | RUN-01 | Passed |
| UNIT-134 | `test_end_equal_to_start_is_rejected` | RUN-01 | Passed |
| UNIT-135 | `test_end_before_start_is_rejected` | RUN-01 | Passed |
| UNIT-136 | `test_window_crossing_midnight_is_rejected_with_its_own_code[start0-end0]` | RUN-01 | Passed |
| UNIT-137 | `test_window_crossing_midnight_is_rejected_with_its_own_code[start1-end1]` | RUN-01 | Passed |
| UNIT-138 | `test_seconds_are_ignored_for_the_start_check` | RUN-01 | Passed |
| UNIT-139 | `test_error_message_explains_the_problem` | RUN-01 | Passed |
| UNIT-140 | `test_overlap_detection` | RUN-01 | Passed |
| UNIT-141 | `test_window_ending_at_2359_is_accepted` | RUN-01 | Passed |
| UNIT-142 | `test_windows_that_cannot_end_by_2359_are_rejected[start0-end0-CROSSES_MIDNIGHT]` | RUN-01 | Passed |
| UNIT-143 | `test_windows_that_cannot_end_by_2359_are_rejected[start1-end1-CROSSES_MIDNIGHT]` | RUN-01 | Passed |
| UNIT-144 | `test_windows_that_cannot_end_by_2359_are_rejected[start2-end2-INVALID_WINDOW]` | RUN-01 | Passed |

### [tests/unit/test_rate_limit.py](../tests/unit/test_rate_limit.py)

15 cases. Source under test: `auth/rate_limit`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-145 | `test_limiter_allows_the_limit_then_refuses` | RUN-01 | Passed |
| UNIT-146 | `test_window_slides` | RUN-01 | Passed |
| UNIT-147 | `test_refused_requests_do_not_extend_the_wait` | RUN-01 | Passed |
| UNIT-148 | `test_clients_are_counted_separately` | RUN-01 | Passed |
| UNIT-149 | `test_idle_clients_are_dropped_when_many_are_tracked` | RUN-01 | Passed |
| UNIT-150 | `test_request_over_the_limit_gets_429` | RUN-01 | Passed |
| UNIT-151 | `test_health_check_is_not_limited` | RUN-01 | Passed |
| UNIT-152 | `test_signed_in_members_are_counted_by_user` | RUN-01 | Passed |
| UNIT-153 | `test_client_key_uses_the_user_of_a_valid_token` | RUN-01 | Passed |
| UNIT-154 | `test_on_render_the_address_comes_from_the_proxy_header[True-ip:203.0.113.7]` | RUN-01 | Passed |
| UNIT-155 | `test_on_render_the_address_comes_from_the_proxy_header[False-ip:1.2.3.4]` | RUN-01 | Passed |
| UNIT-156 | `test_on_render_without_the_proxy_header_the_connection_address_counts` | RUN-01 | Passed |
| UNIT-157 | `test_client_key_falls_back_to_the_address[Bearer not-a-token]` | RUN-01 | Passed |
| UNIT-158 | `test_client_key_falls_back_to_the_address[Basic abc]` | RUN-01 | Passed |
| UNIT-159 | `test_client_key_falls_back_to_the_address[Bearer ]` | RUN-01 | Passed |

### [tests/unit/test_staging_support.py](../tests/unit/test_staging_support.py)

32 cases. Source under test: `tests/staging` helpers.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-160 | `test_nothing_runs_without_a_base_url` | RUN-01 | Passed |
| UNIT-161 | `test_nothing_runs_without_the_explicit_approval[None]` | RUN-01 | Passed |
| UNIT-162 | `test_nothing_runs_without_the_explicit_approval[]` | RUN-01 | Passed |
| UNIT-163 | `test_nothing_runs_without_the_explicit_approval[true]` | RUN-01 | Passed |
| UNIT-164 | `test_nothing_runs_without_the_explicit_approval[1]` | RUN-01 | Passed |
| UNIT-165 | `test_nothing_runs_without_the_explicit_approval[YES]` | RUN-01 | Passed |
| UNIT-166 | `test_nothing_runs_without_the_explicit_approval[no]` | RUN-01 | Passed |
| UNIT-167 | `test_the_listed_host_is_accepted_and_paced` | RUN-01 | Passed |
| UNIT-168 | `test_other_targets_are_refused[https://campusmatcher-api.onrender.com]` | RUN-01 | Passed |
| UNIT-169 | `test_other_targets_are_refused[https://example.com]` | RUN-01 | Passed |
| UNIT-170 | `test_other_targets_are_refused[https://campusmatcher-api-staging.onrender.com.evil.example]` | RUN-01 | Passed |
| UNIT-171 | `test_other_targets_are_refused[https://user:pw@campusmatcher-api-staging.onrender.com]` | RUN-01 | Passed |
| UNIT-172 | `test_other_targets_are_refused[https://campusmatcher-api-staging.onrender.com/path]` | RUN-01 | Passed |
| UNIT-173 | `test_other_targets_are_refused[https://campusmatcher-api-staging.onrender.com?host=elsewhere]` | RUN-01 | Passed |
| UNIT-174 | `test_other_targets_are_refused[http://campusmatcher-api-staging.onrender.com]` | RUN-01 | Passed |
| UNIT-175 | `test_other_targets_are_refused[http://127.0.0.1:8001]` | RUN-01 | Passed |
| UNIT-176 | `test_a_loopback_rehearsal_needs_the_host_to_be_listed_and_may_use_http` | RUN-01 | Passed |
| UNIT-177 | `test_accounts_come_only_from_complete_pairs_in_the_environment` | RUN-01 | Passed |
| UNIT-178 | `test_creating_the_client_makes_no_request` | RUN-01 | Passed |
| UNIT-179 | `test_requests_are_paced` | RUN-01 | Passed |
| UNIT-180 | `test_without_the_flag_nothing_runs_even_when_every_variable_is_set` | RUN-01 | Passed |
| UNIT-181 | `test_the_flag_alone_is_not_enough_without_the_approval_variable` | RUN-01 | Passed |
| UNIT-182 | `test_the_flag_is_a_known_option_of_the_suite` | RUN-01 | Passed |
| UNIT-183 | `test_unpaced_requests_do_not_wait_and_pacing_resumes` | RUN-01 | Passed |
| UNIT-184 | `test_the_client_ignores_proxy_variables_of_the_shell` | RUN-01 | Passed |
| UNIT-185 | `test_the_feed_is_read_page_by_page_until_the_post_is_found` | RUN-01 | Passed |
| UNIT-186 | `test_describe_never_includes_the_body` | RUN-01 | Passed |
| UNIT-187 | `test_scrub_removes_tokens_passwords_codes_and_addresses` | RUN-01 | Passed |
| UNIT-188 | `test_values_registered_at_run_time_are_scrubbed_too` | RUN-01 | Passed |
| UNIT-189 | `test_secrets_of_collects_tokens_passwords_and_accounts` | RUN-01 | Passed |
| UNIT-190 | `test_the_report_hook_scrubs_failure_text_and_captured_output_but_not_skip_reasons` | RUN-01 | Passed |
| UNIT-191 | `test_the_report_hook_scrubs_passwords_even_when_a_fixture_failed_before_any_helper_existed` | RUN-01 | Passed |

### [tests/unit/mobile/AccountScreens.test.tsx](../tests/unit/mobile/AccountScreens.test.tsx)

27 cases. Source under test: `AccountScreens`, `AuthScreens`, `apiAuthService`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-192 | `API auth service › requests a reset code and sets the new password` | RUN-02 | Passed |
| UNIT-193 | `API auth service › deletes the account with the password as confirmation` | RUN-02 | Passed |
| UNIT-194 | `API auth service › maps the login lock, the rate limit, and the deletion errors` | RUN-02 | Passed |
| UNIT-195 | `demo auth service › a reset code sets a new password; the old one stops working` | RUN-02 | Passed |
| UNIT-196 | `demo auth service › the reset follows the password rule and the code limits` | RUN-02 | Passed |
| UNIT-197 | `demo auth service › an unknown address gets the same answer, so accounts are not revealed` | RUN-02 | Passed |
| UNIT-198 | `demo auth service › five failed logins lock the login for 15 minutes` | RUN-02 | Passed |
| UNIT-199 | `demo auth service › a password reset lifts the login lock` | RUN-02 | Passed |
| UNIT-200 | `demo auth service › an account is deleted only with its password` | RUN-02 | Passed |
| UNIT-201 | `login screen › links to the password reset with the typed address` | RUN-02 | Passed |
| UNIT-202 | `login screen › explains the login lock and offers a password reset` | RUN-02 | Passed |
| UNIT-203 | `login screen › after a reset it says so and fills in the address` | RUN-02 | Passed |
| UNIT-204 | `login screen › too many requests get a clear message` | RUN-02 | Passed |
| UNIT-205 | `the registration form shows the password rule before it is broken` | RUN-02 | Passed |
| UNIT-206 | `forgot password screen › asks for an İTÜ address` | RUN-02 | Passed |
| UNIT-207 | `forgot password screen › sends a code and opens the reset screen` | RUN-02 | Passed |
| UNIT-208 | `forgot password screen › says how long to wait when codes are limited` | RUN-02 | Passed |
| UNIT-209 | `reset password screen › shows where the code went and the password rule` | RUN-02 | Passed |
| UNIT-210 | `reset password screen › checks the code and the password before sending` | RUN-02 | Passed |
| UNIT-211 | `reset password screen › a wrong code is explained` | RUN-02 | Passed |
| UNIT-212 | `reset password screen › a new password goes back to the login` | RUN-02 | Passed |
| UNIT-213 | `reset password screen › a new code can be requested` | RUN-02 | Passed |
| UNIT-214 | `delete account screen › says what is deleted and that it cannot be undone` | RUN-02 | Passed |
| UNIT-215 | `delete account screen › asks for the password` | RUN-02 | Passed |
| UNIT-216 | `delete account screen › a wrong password keeps the account` | RUN-02 | Passed |
| UNIT-217 | `delete account screen › a deleted account is signed out` | RUN-02 | Passed |
| UNIT-218 | `delete account screen › a deletion that fails keeps the member signed in and explains why` | RUN-02 | Passed |

### [tests/unit/mobile/ActivityDetailScreen.test.tsx](../tests/unit/mobile/ActivityDetailScreen.test.tsx)

5 cases. Source under test: `ActivityDetailScreen`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-219 | `shows the post details and the host` | RUN-02 | Passed |
| UNIT-220 | `US-08: sends a join request with a message and blocks a second request` | RUN-02 | Passed |
| UNIT-221 | `does not send a request with an empty message` | RUN-02 | Passed |
| UNIT-222 | `FR-13: the owner cannot request their own post` | RUN-02 | Passed |
| UNIT-223 | `shows a not-found state for an unknown post` | RUN-02 | Passed |

### [tests/unit/mobile/ActivityFeedScreen.test.tsx](../tests/unit/mobile/ActivityFeedScreen.test.tsx)

7 cases. Source under test: `ActivityFeedScreen`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-224 | `filterFeed › US-07: filtering by Library and after 18:00 shows only the evening library post` | RUN-02 | Passed |
| UNIT-225 | `filterFeed › each hour range matches on the start hour of the time window` | RUN-02 | Passed |
| UNIT-226 | `filterFeed › FR-10: own posts and matched posts are hidden, and the order is kept` | RUN-02 | Passed |
| UNIT-227 | `filterFeed › FR-12: the venue filter is case-insensitive and combines with category` | RUN-02 | Passed |
| UNIT-228 | `ActivityFeedScreen › shows other members' open posts and narrows them with combined filters` | RUN-02 | Passed |
| UNIT-229 | `ActivityFeedScreen › shows an empty state when nothing matches and clears all filters` | RUN-02 | Passed |
| UNIT-230 | `ActivityFeedScreen › opening a post navigates to its detail screen` | RUN-02 | Passed |

### [tests/unit/mobile/activityService.test.ts](../tests/unit/mobile/activityService.test.ts)

11 cases. Source under test: `activityService`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-231 | `activity service › loads the venues of a category from the venue list` | RUN-02 | Passed |
| UNIT-232 | `activity service › creates a post with the API field names` | RUN-02 | Passed |
| UNIT-233 | `activity service › a blank note is sent as no note` | RUN-02 | Passed |
| UNIT-234 | `activity service › lists and reads the member's own posts` | RUN-02 | Passed |
| UNIT-235 | `activity service › an edit sends only the fields that changed` | RUN-02 | Passed |
| UNIT-236 | `activity service › deletes a post` | RUN-02 | Passed |
| UNIT-237 | `activity service › a refused request becomes an ActivityApiError` | RUN-02 | Passed |
| UNIT-238 | `activity errors › a venue problem belongs to the venue field` | RUN-02 | Passed |
| UNIT-239 | `activity errors › a time window problem belongs to the start or end field` | RUN-02 | Passed |
| UNIT-240 | `activity errors › other refusals are shown for the whole form` | RUN-02 | Passed |
| UNIT-241 | `activity errors › an ended session, a lost connection, and unknown answers have their own messages` | RUN-02 | Passed |

### [tests/unit/mobile/apiAuthService.test.ts](../tests/unit/mobile/apiAuthService.test.ts)

24 cases. Source under test: `apiAuthService`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-242 | `register › sends the API field names and returns the normalized e-mail` | RUN-02 | Passed |
| UNIT-243 | `register › a 409 EMAIL_TAKEN answer becomes an AuthError with that code` | RUN-02 | Passed |
| UNIT-244 | `register › a 400 INVALID_EMAIL_DOMAIN answer becomes an AuthError with that code` | RUN-02 | Passed |
| UNIT-245 | `register › a 400 WEAK_PASSWORD answer becomes an AuthError with that code` | RUN-02 | Passed |
| UNIT-246 | `register › a 503 EMAIL_UNAVAILABLE answer becomes an AuthError with that code` | RUN-02 | Passed |
| UNIT-247 | `verifyEmail and login › verification returns a session with both tokens and the expiry time` | RUN-02 | Passed |
| UNIT-248 | `verifyEmail and login › login sends the credentials and returns a session` | RUN-02 | Passed |
| UNIT-249 | `verifyEmail and login › a member without a display name is shown with the e-mail address` | RUN-02 | Passed |
| UNIT-250 | `verifyEmail and login › a 401 INVALID_CREDENTIALS login answer keeps its code` | RUN-02 | Passed |
| UNIT-251 | `verifyEmail and login › a 403 EMAIL_NOT_VERIFIED login answer keeps its code` | RUN-02 | Passed |
| UNIT-252 | `verifyEmail and login › a 403 ACCOUNT_SUSPENDED login answer keeps its code` | RUN-02 | Passed |
| UNIT-253 | `verifyEmail and login › a INVALID_CODE verification answer keeps its code` | RUN-02 | Passed |
| UNIT-254 | `verifyEmail and login › a CODE_EXPIRED verification answer keeps its code` | RUN-02 | Passed |
| UNIT-255 | `verifyEmail and login › a TOO_MANY_ATTEMPTS verification answer keeps its code` | RUN-02 | Passed |
| UNIT-256 | `resendCode › posts the address` | RUN-02 | Passed |
| UNIT-257 | `resendCode › a rate limit keeps the waiting time from Retry-After` | RUN-02 | Passed |
| UNIT-258 | `refresh and logout › refresh sends the refresh token and returns the new pair` | RUN-02 | Passed |
| UNIT-259 | `refresh and logout › any 401 on refresh means the session has ended` | RUN-02 | Passed |
| UNIT-260 | `refresh and logout › a suspended account cannot refresh` | RUN-02 | Passed |
| UNIT-261 | `refresh and logout › logout posts the refresh token` | RUN-02 | Passed |
| UNIT-262 | `refresh and logout › logout never fails, even without a connection` | RUN-02 | Passed |
| UNIT-263 | `other failures › no answer from the server is a network error` | RUN-02 | Passed |
| UNIT-264 | `other failures › an unknown error code becomes UNKNOWN` | RUN-02 | Passed |
| UNIT-265 | `other failures › a validation answer (422) without a code becomes UNKNOWN` | RUN-02 | Passed |

### [tests/unit/mobile/ApiClient.test.ts](../tests/unit/mobile/ApiClient.test.ts)

11 cases. Source under test: `api/client`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-266 | `API Client Configuration › uses the configured API base URL` | RUN-02 | Passed |
| UNIT-267 | `API Client Configuration › sets request timeout to 60 seconds, so a sleeping server can wake up` | RUN-02 | Passed |
| UNIT-268 | `Authorization header (WBS-2.3b) › no header is sent while signed out` | RUN-02 | Passed |
| UNIT-269 | `Authorization header (WBS-2.3b) › the current access token is sent as a bearer token` | RUN-02 | Passed |
| UNIT-270 | `Authorization header (WBS-2.3b) › a header set by the caller is not replaced` | RUN-02 | Passed |
| UNIT-271 | `a refused access token (WBS-2.3b) › renews the session and sends the request again with the new token` | RUN-02 | Passed |
| UNIT-272 | `a refused access token (WBS-2.3b) › a token set by the caller is renewed too` | RUN-02 | Passed |
| UNIT-273 | `a refused access token (WBS-2.3b) › an ended session gives the original error` | RUN-02 | Passed |
| UNIT-274 | `a refused access token (WBS-2.3b) › tries once: a new token that is refused too gives the error` | RUN-02 | Passed |
| UNIT-275 | `a refused access token (WBS-2.3b) › a wrong password and the /auth/ calls do not renew the session` | RUN-02 | Passed |
| UNIT-276 | `a refused access token (WBS-2.3b) › a request sent without a token is not renewed` | RUN-02 | Passed |

### [tests/unit/mobile/AppNavigator.test.tsx](../tests/unit/mobile/AppNavigator.test.tsx)

3 cases. Source under test: `AppNavigator`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-277 | `a signed-out member starts on the Welcome screen` | RUN-02 | Passed |
| UNIT-278 | `a member with a stored session opens straight on Home (FR-03)` | RUN-02 | Passed |
| UNIT-279 | `signing out returns to the Welcome screen` | RUN-02 | Passed |

### [tests/unit/mobile/AuthScreens.test.tsx](../tests/unit/mobile/AuthScreens.test.tsx)

23 cases. Source under test: `AuthScreens`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-280 | `RegisterScreen › rejects a non-İTÜ address and explains why` | RUN-02 | Passed |
| UNIT-281 | `RegisterScreen › shows an error for every missing field` | RUN-02 | Passed |
| UNIT-282 | `RegisterScreen › rejects a weak password and explains the rule` | RUN-02 | Passed |
| UNIT-283 | `RegisterScreen › an İTÜ address continues to verification with the normalized e-mail` | RUN-02 | Passed |
| UNIT-284 | `RegisterScreen › when the code e-mail cannot be sent, the member is asked to try again later` | RUN-02 | Passed |
| UNIT-285 | `RegisterScreen › an address that already has an account is rejected` | RUN-02 | Passed |
| UNIT-286 | `VerifyEmailScreen › shows the address the code was sent to` | RUN-02 | Passed |
| UNIT-287 | `VerifyEmailScreen › the correct code signs the member in and opens Home` | RUN-02 | Passed |
| UNIT-288 | `VerifyEmailScreen › an address that was registered again with another password asks to register once more` | RUN-02 | Passed |
| UNIT-289 | `VerifyEmailScreen › a code that is not six digits is rejected before sending` | RUN-02 | Passed |
| UNIT-290 | `VerifyEmailScreen › a wrong code is rejected` | RUN-02 | Passed |
| UNIT-291 | `VerifyEmailScreen › an expired code is rejected and a new code is offered` | RUN-02 | Passed |
| UNIT-292 | `VerifyEmailScreen › after 5 wrong codes the member has to request a new code` | RUN-02 | Passed |
| UNIT-293 | `VerifyEmailScreen › a code requested too early says how long to wait` | RUN-02 | Passed |
| UNIT-294 | `VerifyEmailScreen › a resent code replaces the old one` | RUN-02 | Passed |
| UNIT-295 | `LoginScreen › a verified member logs in and opens Home` | RUN-02 | Passed |
| UNIT-296 | `LoginScreen › a wrong password is rejected with an error message` | RUN-02 | Passed |
| UNIT-297 | `LoginScreen › empty fields are rejected before sending` | RUN-02 | Passed |
| UNIT-298 | `LoginScreen › an unverified account is sent to verification` | RUN-02 | Passed |
| UNIT-299 | `LoginScreen › a suspended account is told why it cannot log in` | RUN-02 | Passed |
| UNIT-300 | `LoginScreen › without a connection the member is asked to check it` | RUN-02 | Passed |
| UNIT-301 | `LoginScreen › the demo note is shown only in demo mode` | RUN-02 | Passed |
| UNIT-302 | `LoginScreen › the button is disabled while the request is pending` | RUN-02 | Passed |

### [tests/unit/mobile/AuthSession.test.tsx](../tests/unit/mobile/AuthSession.test.tsx)

14 cases. Source under test: `AuthContext`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-303 | `restoring the session at launch (FR-03) › without a stored session the member is signed out` | RUN-02 | Passed |
| UNIT-304 | `restoring the session at launch (FR-03) › a stored refresh token signs the member in again and the rotated token is saved` | RUN-02 | Passed |
| UNIT-305 | `restoring the session at launch (FR-03) › an ended session is removed from the device` | RUN-02 | Passed |
| UNIT-306 | `restoring the session at launch (FR-03) › a suspended account is removed from the device` | RUN-02 | Passed |
| UNIT-307 | `restoring the session at launch (FR-03) › without a connection the stored session is kept for the next launch` | RUN-02 | Passed |
| UNIT-308 | `signing in and out › signIn keeps the session and stores only the refresh token and the user` | RUN-02 | Passed |
| UNIT-309 | `signing in and out › signOut ends the session on the server and removes it from the device` | RUN-02 | Passed |
| UNIT-310 | `keeping the access token fresh › the access token is refreshed a minute before it expires` | RUN-02 | Passed |
| UNIT-311 | `keeping the access token fresh › when the refresh token has ended, the member is signed out` | RUN-02 | Passed |
| UNIT-312 | `API requests carry the access token › the Authorization header is added while signed in and removed after sign-out` | RUN-02 | Passed |
| UNIT-313 | `an access token the server refuses › is refreshed at once and the request goes through` | RUN-02 | Passed |
| UNIT-314 | `an access token the server refuses › a session the server has ended signs the member out` | RUN-02 | Passed |
| UNIT-315 | `an access token the server refuses › several refused calls refresh once` | RUN-02 | Passed |
| UNIT-316 | `sign-out tasks › run with the ending access token before the logout, and a failing one does not stop it` | RUN-02 | Passed |

### [tests/unit/mobile/authValidation.test.ts](../tests/unit/mobile/authValidation.test.ts)

13 cases. Source under test: `auth/validation`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-317 | `isItuEmail › accepts student and staff addresses in the itu.edu.tr domain` | RUN-02 | Passed |
| UNIT-318 | `isItuEmail › rejects other domains and look-alike domains` | RUN-02 | Passed |
| UNIT-319 | `validateRegistration › returns no errors for a valid registration` | RUN-02 | Passed |
| UNIT-320 | `validateRegistration › requires a display name` | RUN-02 | Passed |
| UNIT-321 | `validateRegistration › explains that only @itu.edu.tr addresses can register` | RUN-02 | Passed |
| UNIT-322 | `validateRegistration › rejects the weak password "abc12" and explains the rule` | RUN-02 | Passed |
| UNIT-323 | `validateRegistration › rejects the weak password "abcdefgh" and explains the rule` | RUN-02 | Passed |
| UNIT-324 | `validateRegistration › rejects the weak password "12345678" and explains the rule` | RUN-02 | Passed |
| UNIT-325 | `validateRegistration › accepts a password with 8 characters, a letter, and a digit` | RUN-02 | Passed |
| UNIT-326 | `validateLogin › requires an İTÜ e-mail and a password` | RUN-02 | Passed |
| UNIT-327 | `validateLogin › returns no errors for filled fields` | RUN-02 | Passed |
| UNIT-328 | `validateVerificationCode › accepts exactly six digits` | RUN-02 | Passed |
| UNIT-329 | `validateVerificationCode › rejects codes that are not six digits` | RUN-02 | Passed |

### [tests/unit/mobile/BugFixes.test.tsx](../tests/unit/mobile/BugFixes.test.tsx)

23 cases. Source under test: Profile, feed, requests, search.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-330 | `the profile belongs to the signed-in member › the previous member's profile is gone while the new one loads` | RUN-02 | Passed |
| UNIT-331 | `the profile belongs to the signed-in member › a failed load shows the error, not the previous member` | RUN-02 | Passed |
| UNIT-332 | `the profile belongs to the signed-in member › a save that ends after the account changed doesn't come back` | RUN-02 | Passed |
| UNIT-333 | `FR-20: a refused request doesn't reveal that the host blocked the member` | RUN-02 | Passed |
| UNIT-334 | `searching inan finds Mustafa İnan Merkez Kütüphanesi` | RUN-02 | Passed |
| UNIT-335 | `searching İNAN finds Mustafa İnan Merkez Kütüphanesi` | RUN-02 | Passed |
| UNIT-336 | `searching kutuphane finds Mustafa İnan Merkez Kütüphanesi` | RUN-02 | Passed |
| UNIT-337 | `searching itü finds İTÜ Yemekhane` | RUN-02 | Passed |
| UNIT-338 | `searching insaat finds İnşaat Fakültesi` | RUN-02 | Passed |
| UNIT-339 | `searching isik finds Işık Salonu` | RUN-02 | Passed |
| UNIT-340 | `a notification switches the open Requests screen to its tab` | RUN-02 | Passed |
| UNIT-341 | `a faculty without a department › is filled in on the edit form and not sent when it wasn't changed` | RUN-02 | Passed |
| UNIT-342 | `a faculty without a department › can be cleared` | RUN-02 | Passed |
| UNIT-343 | `the request inbox when one post fails › a removed post doesn't hide the other requests` | RUN-02 | Passed |
| UNIT-344 | `the request inbox when one post fails › a lost connection is still reported` | RUN-02 | Passed |
| UNIT-345 | `lists stay up to date › a new-request notification reloads the Incoming tab that is already open` | RUN-02 | Passed |
| UNIT-346 | `lists stay up to date › coming back to the requests or the feed loads them again` | RUN-02 | Passed |
| UNIT-347 | `lists stay up to date › coming back to the feed keeps the pages that were open` | RUN-02 | Passed |
| UNIT-348 | `lists stay up to date › the venue search finds a post on a page that isn't loaded yet` | RUN-02 | Passed |
| UNIT-349 | `lists stay up to date › a failed page stops the venue search instead of repeating it` | RUN-02 | Passed |
| UNIT-350 | `lists stay up to date › FR-20: a blocked member's old requests don't come back with a reload` | RUN-02 | Passed |
| UNIT-351 | `answering a suspended member's request says why it failed` | RUN-02 | Passed |
| UNIT-352 | `a join request message can't be longer than the API allows` | RUN-02 | Passed |

### [tests/unit/mobile/ChatApi.test.tsx](../tests/unit/mobile/ChatApi.test.tsx)

30 cases. Source under test: `chatService`, `ChatScreen`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-353 | `chat service › the socket address follows the API address, with WSS for HTTPS` | RUN-02 | Passed |
| UNIT-354 | `chat service › reads the chat status and the messages after the last one seen` | RUN-02 | Passed |
| UNIT-355 | `chat service › maps API errors to chat errors` | RUN-02 | Passed |
| UNIT-356 | `chat connection › loads the history, then authenticates with the first frame` | RUN-02 | Passed |
| UNIT-357 | `chat connection › a sent message waits for its ack` | RUN-02 | Passed |
| UNIT-358 | `chat connection › refuses an empty or too long message` | RUN-02 | Passed |
| UNIT-359 | `chat connection › shows the partner's messages once` | RUN-02 | Passed |
| UNIT-360 | `chat connection › reconnects after a lost connection, resends what was not acknowledged, and catches up` | RUN-02 | Passed |
| UNIT-361 | `chat connection › a message stored before the connection was lost is not shown twice` | RUN-02 | Passed |
| UNIT-362 | `chat connection › the end of the activity closes the chat for good` | RUN-02 | Passed |
| UNIT-363 | `chat connection › a deleted chat counts as ended and a chat without access as unavailable` | RUN-02 | Passed |
| UNIT-364 | `chat connection › a read-only chat keeps its history but takes no messages` | RUN-02 | Passed |
| UNIT-365 | `chat connection › becomes read-only when the server refuses a message` | RUN-02 | Passed |
| UNIT-366 | `chat connection › becomes read-only at once when the server says so (a cancel or a decline)` | RUN-02 | Passed |
| UNIT-367 | `chat connection › a refused token renews the session before the next try` | RUN-02 | Passed |
| UNIT-368 | `chat connection › a lost connection reconnects without renewing the session` | RUN-02 | Passed |
| UNIT-369 | `chat connection › leaving the screen while the session is renewed does not reconnect` | RUN-02 | Passed |
| UNIT-370 | `chat connection › a chat that no longer exists ends before connecting` | RUN-02 | Passed |
| UNIT-371 | `chat connection › a failed first load can be tried again` | RUN-02 | Passed |
| UNIT-372 | `chat connection › leaving the screen closes the socket and stops reconnecting` | RUN-02 | Passed |
| UNIT-373 | `chat screen with the API › shows the stored messages of the request's chat` | RUN-02 | Passed |
| UNIT-374 | `chat screen with the API › a sent message goes through the socket` | RUN-02 | Passed |
| UNIT-375 | `chat screen with the API › a chat made read-only while open reads the request again to say why` | RUN-02 | Passed |
| UNIT-376 | `chat screen with the API › the chat id of a notification is used before the requests are loaded` | RUN-02 | Passed |
| UNIT-377 | `chat screen with the API › shows the ended state when the activity is deleted at 23:59` | RUN-02 | Passed |
| UNIT-378 | `chat screen with the API › a request that is gone shows the ended state` | RUN-02 | Passed |
| UNIT-379 | `chat screen with the API › a cancelled match is read-only` | RUN-02 | Passed |
| UNIT-380 | `chat screen with the API › a chat the server made read-only says so` | RUN-02 | Passed |
| UNIT-381 | `chat screen with the API › tells the member while it reconnects` | RUN-02 | Passed |
| UNIT-382 | `a message notification opens its chat directly` | RUN-02 | Passed |

### [tests/unit/mobile/ChatScreen.test.tsx](../tests/unit/mobile/ChatScreen.test.tsx)

9 cases. Source under test: `ChatScreen`, `chatRules`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-383 | `the chat starts with the join request message from the requester` | RUN-02 | Passed |
| UNIT-384 | `a sent message appears with its time and the input is cleared` | RUN-02 | Passed |
| UNIT-385 | `the message input moves up with the keyboard` | RUN-02 | Passed |
| UNIT-386 | `an empty message cannot be sent` | RUN-02 | Passed |
| UNIT-387 | `a message longer than the limit is not sent` | RUN-02 | Passed |
| UNIT-388 | `each join request has its own chat, even for the same post` | RUN-02 | Passed |
| UNIT-389 | `a matched chat stays open and shows that the members are matched` | RUN-02 | Passed |
| UNIT-390 | `the chat of a declined request is read-only` | RUN-02 | Passed |
| UNIT-391 | `a chat whose activity was deleted shows that the activity has ended` | RUN-02 | Passed |

### [tests/unit/mobile/CreateActivityScreen.test.tsx](../tests/unit/mobile/CreateActivityScreen.test.tsx)

9 cases. Source under test: `CreateActivityScreen`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-392 | `a library activity for today appears in the member's own posts on Home` | RUN-02 | Passed |
| UNIT-393 | `a post for a later day keeps the date label and the note` | RUN-02 | Passed |
| UNIT-394 | `only the venues of the selected category can be chosen` | RUN-02 | Passed |
| UNIT-395 | `a post without a venue is not published` | RUN-02 | Passed |
| UNIT-396 | `a window whose end is before its start is not published` | RUN-02 | Passed |
| UNIT-397 | `a window that crosses midnight is not published` | RUN-02 | Passed |
| UNIT-398 | `a window that has already passed today is not published` | RUN-02 | Passed |
| UNIT-399 | `a window that started earlier today is not published` | RUN-02 | Passed |
| UNIT-400 | `the preview shows the chosen details` | RUN-02 | Passed |

### [tests/unit/mobile/HomeScreen.test.tsx](../tests/unit/mobile/HomeScreen.test.tsx)

4 cases. Source under test: `HomeScreen`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-401 | `shows the app name` | RUN-02 | Passed |
| UNIT-402 | `shows today's date` | RUN-02 | Passed |
| UNIT-403 | `Add Activity opens the Add Activity flow` | RUN-02 | Passed |
| UNIT-404 | `Join Activity opens the activity feed` | RUN-02 | Passed |

### [tests/unit/mobile/JoinActivityApi.test.tsx](../tests/unit/mobile/JoinActivityApi.test.tsx)

47 cases. Source under test: `joinActivity`, feed, requests.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-405 | `feed (FR-10 to FR-12) › shows other members' open posts with their hosts' names` | RUN-02 | Passed |
| UNIT-406 | `feed (FR-10 to FR-12) › category and hour filters are sent to the API` | RUN-02 | Passed |
| UNIT-407 | `feed (FR-10 to FR-12) › the venue search narrows the loaded posts` | RUN-02 | Passed |
| UNIT-408 | `feed (FR-10 to FR-12) › loads the next page with the cursor` | RUN-02 | Passed |
| UNIT-409 | `feed (FR-10 to FR-12) › shows an error with a retry when the feed can't be loaded` | RUN-02 | Passed |
| UNIT-410 | `feed (FR-10 to FR-12) › a host whose profile can't be read is shown as an İTÜ member` | RUN-02 | Passed |
| UNIT-411 | `join requests (FR-13) › sending a request posts the message and lists it under Sent` | RUN-02 | Passed |
| UNIT-412 | `join requests (FR-13) › a request the server already has shows the 'Request sent' state` | RUN-02 | Passed |
| UNIT-413 | `join requests (FR-13) › a post matched in the meantime can no longer be requested` | RUN-02 | Passed |
| UNIT-414 | `join requests (FR-13) › a network error keeps the message so it can be sent again` | RUN-02 | Passed |
| UNIT-415 | `join requests (FR-13) › the member's own post opens from their post list` | RUN-02 | Passed |
| UNIT-416 | `join requests (FR-13) › an unknown post shows 'Plan not found'` | RUN-02 | Passed |
| UNIT-417 | `sent requests and changed statuses › the Sent tab lists earlier requests with their status when the app reopens` | RUN-02 | Passed |
| UNIT-418 | `sent requests and changed statuses › no plan details are made up when the API doesn't send them` | RUN-02 | Passed |
| UNIT-419 | `sent requests and changed statuses › a failed Sent list can be loaded again` | RUN-02 | Passed |
| UNIT-420 | `sent requests and changed statuses › a cancelled match doesn't crash the owner's inbox` | RUN-02 | Passed |
| UNIT-421 | `sent requests and changed statuses › a member can ask again after REJECTED` | RUN-02 | Passed |
| UNIT-422 | `sent requests and changed statuses › a member can ask again after CANCELLED` | RUN-02 | Passed |
| UNIT-423 | `sent requests and changed statuses › a pending request sent before the app reopened still blocks a second one` | RUN-02 | Passed |
| UNIT-424 | `opening the activity chat (WBS-6.2b) › a PENDING request opens its chat from the Sent tab` | RUN-02 | Passed |
| UNIT-425 | `opening the activity chat (WBS-6.2b) › a ACCEPTED request opens its chat from the Sent tab` | RUN-02 | Passed |
| UNIT-426 | `opening the activity chat (WBS-6.2b) › a REJECTED request opens its chat from the Sent tab` | RUN-02 | Passed |
| UNIT-427 | `opening the activity chat (WBS-6.2b) › a CANCELLED request opens its chat from the Sent tab` | RUN-02 | Passed |
| UNIT-428 | `opening the activity chat (WBS-6.2b) › the owner opens a pending request's chat before answering` | RUN-02 | Passed |
| UNIT-429 | `opening the activity chat (WBS-6.2b) › a request without a chat shows no chat button` | RUN-02 | Passed |
| UNIT-430 | `request inbox (FR-14, FR-15) › the owner sees each request with its message and requester` | RUN-02 | Passed |
| UNIT-431 | `request inbox (FR-14, FR-15) › accepting one request declines the other and closes the post` | RUN-02 | Passed |
| UNIT-432 | `request inbox (FR-14, FR-15) › declining a request leaves the other one pending` | RUN-02 | Passed |
| UNIT-433 | `request inbox (FR-14, FR-15) › a failed answer shows the reason and reloads the inbox` | RUN-02 | Passed |
| UNIT-434 | `request inbox (FR-14, FR-15) › declining a request does not open its chat` | RUN-02 | Passed |
| UNIT-435 | `request inbox (FR-14, FR-15) › an owner with no requests sees the empty inbox` | RUN-02 | Passed |
| UNIT-436 | `WBS-5.3b done: a member finds a post with filters, sends a request, and the owner accepts it` | RUN-02 | Passed |
| UNIT-437 | `changing plans (FR-26, FR-27, US-17) › a requester withdraws a pending request after confirming` | RUN-02 | Passed |
| UNIT-438 | `changing plans (FR-26, FR-27, US-17) › withdrawing the last request while the list reloads doesn't leave it loading` | RUN-02 | Passed |
| UNIT-439 | `changing plans (FR-26, FR-27, US-17) › a request answered meanwhile can't be withdrawn, and the list shows the answer` | RUN-02 | Passed |
| UNIT-440 | `changing plans (FR-26, FR-27, US-17) › the owner cancels a match: the requester is told and the post opens again` | RUN-02 | Passed |
| UNIT-441 | `changing plans (FR-26, FR-27, US-17) › the requester cancels a match and can ask to join the open post again` | RUN-02 | Passed |
| UNIT-442 | `changing plans (FR-26, FR-27, US-17) › the notification of a cancelled match opens Incoming for the owner and Sent for the requester` | RUN-02 | Passed |
| UNIT-443 | `changing plans (FR-26, FR-27, US-17) › a match can't be cancelled once the plan has started` | RUN-02 | Passed |
| UNIT-444 | `changing plans (FR-26, FR-27, US-17) › a refused cancellation shows the reason and reloads the list` | RUN-02 | Passed |
| UNIT-445 | `API client › sends the feed filters and the cursor as query parameters` | RUN-02 | Passed |
| UNIT-446 | `API client › uses the join request endpoints` | RUN-02 | Passed |
| UNIT-447 | `API client › uses the withdraw and cancel endpoints` | RUN-02 | Passed |
| UNIT-448 | `API client › reads a host's name from their public profile` | RUN-02 | Passed |
| UNIT-449 | `API client › maps the API's error codes` | RUN-02 | Passed |
| UNIT-450 | `mapping › dates and time windows read like the prototype` | RUN-02 | Passed |
| UNIT-451 | `mapping › a feed item becomes a card with the host's initials` | RUN-02 | Passed |

### [tests/unit/mobile/mockAuthService.test.ts](../tests/unit/mobile/mockAuthService.test.ts)

12 cases. Source under test: `mockAuthService`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-452 | `registration with a non-İTÜ address is rejected` | RUN-02 | Passed |
| UNIT-453 | `an account cannot log in before it is verified` | RUN-02 | Passed |
| UNIT-454 | `the correct code activates the account and returns a session` | RUN-02 | Passed |
| UNIT-455 | `registration with a weak password is rejected` | RUN-02 | Passed |
| UNIT-456 | `a code older than 10 minutes is rejected` | RUN-02 | Passed |
| UNIT-457 | `a code is still valid just before 10 minutes` | RUN-02 | Passed |
| UNIT-458 | `after 5 wrong attempts even the correct code is rejected until a new code is sent` | RUN-02 | Passed |
| UNIT-459 | `a wrong code is rejected` | RUN-02 | Passed |
| UNIT-460 | `a newly requested code replaces the old one` | RUN-02 | Passed |
| UNIT-461 | `an e-mail cannot be registered twice` | RUN-02 | Passed |
| UNIT-462 | `the seeded demo member can log in and a wrong password is rejected` | RUN-02 | Passed |
| UNIT-463 | `the code works only with the password the member registered with` | RUN-02 | Passed |

### [tests/unit/mobile/ModerationApi.test.tsx](../tests/unit/mobile/ModerationApi.test.tsx)

38 cases. Source under test: `moderationService`, `ModerationScreens`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-464 | `blocking (US-12, FR-20, FR-30) › blocking from a member profile hides their posts and lists them in the block list` | RUN-02 | Passed |
| UNIT-465 | `blocking (US-12, FR-20, FR-30) › cancelling the confirmation does not block` | RUN-02 | Passed |
| UNIT-466 | `blocking (US-12, FR-20, FR-30) › the block list shows blocked members and unblocks them` | RUN-02 | Passed |
| UNIT-467 | `blocking (US-12, FR-20, FR-30) › a profile that can't be loaded offers a retry` | RUN-02 | Passed |
| UNIT-468 | `blocking (US-12, FR-20, FR-30) › the member's own and unknown profiles are unavailable` | RUN-02 | Passed |
| UNIT-469 | `blocking (US-12, FR-20, FR-30) › the requester's name in the inbox opens their profile` | RUN-02 | Passed |
| UNIT-470 | `reporting (US-13, FR-21) › a member report sends the reason and details` | RUN-02 | Passed |
| UNIT-471 | `reporting (US-13, FR-21) › a post report names the post from the feed and sends its id` | RUN-02 | Passed |
| UNIT-472 | `reporting (US-13, FR-21) › the post detail opens the report form for the post` | RUN-02 | Passed |
| UNIT-473 | `reporting (US-13, FR-21) › an error keeps the form open with the reason` | RUN-02 | Passed |
| UNIT-474 | `reporting (US-13, FR-21) › members cannot report themselves` | RUN-02 | Passed |
| UNIT-475 | `admin review (US-14, FR-22, FR-23) › a member without the administrator role cannot open the report list` | RUN-02 | Passed |
| UNIT-476 | `admin review (US-14, FR-22, FR-23) › the administrator sees open reports with their details` | RUN-02 | Passed |
| UNIT-477 | `admin review (US-14, FR-22, FR-23) › suspending a reported member resolves the report` | RUN-02 | Passed |
| UNIT-478 | `admin review (US-14, FR-22, FR-23) › FR-22: 1 day can be chosen on Android, where an alert shows three buttons at most` | RUN-02 | Passed |
| UNIT-479 | `admin review (US-14, FR-22, FR-23) › FR-22: 7 days can be chosen on Android, where an alert shows three buttons at most` | RUN-02 | Passed |
| UNIT-480 | `admin review (US-14, FR-22, FR-23) › FR-22: Permanently can be chosen on Android, where an alert shows three buttons at most` | RUN-02 | Passed |
| UNIT-481 | `admin review (US-14, FR-22, FR-23) › a slow answer for the open tab doesn't replace the handled list` | RUN-02 | Passed |
| UNIT-482 | `admin review (US-14, FR-22, FR-23) › an action that ends after a tab switch reloads the tab that is open` | RUN-02 | Passed |
| UNIT-483 | `admin review (US-14, FR-22, FR-23) › FR-29: the administrator sees the evidence saved with the report` | RUN-02 | Passed |
| UNIT-484 | `admin review (US-14, FR-22, FR-23) › a handled report says that its evidence was deleted` | RUN-02 | Passed |
| UNIT-485 | `admin review (US-14, FR-22, FR-23) › evidence that couldn't be loaded can be loaded again` | RUN-02 | Passed |
| UNIT-486 | `admin review (US-14, FR-22, FR-23) › FR-22: the administrator lifts a suspension after confirming` | RUN-02 | Passed |
| UNIT-487 | `admin review (US-14, FR-22, FR-23) › a permanent suspension says so, and a suspension lifted meanwhile is explained` | RUN-02 | Passed |
| UNIT-488 | `admin review (US-14, FR-22, FR-23) › cancelling a suspension changes nothing` | RUN-02 | Passed |
| UNIT-489 | `admin review (US-14, FR-22, FR-23) › dismissing a report closes it without suspending the member` | RUN-02 | Passed |
| UNIT-490 | `admin review (US-14, FR-22, FR-23) › a report of a deleted account can be dismissed but not suspended` | RUN-02 | Passed |
| UNIT-491 | `admin review (US-14, FR-22, FR-23) › an already handled report shows the reason and reloads` | RUN-02 | Passed |
| UNIT-492 | `admin review (US-14, FR-22, FR-23) › the profile shows 'Review reports' from the session role, without the prototype switch` | RUN-02 | Passed |
| UNIT-493 | `WBS-8.2b done: a member reports a post and an administrator suspends its host from the app` | RUN-02 | Passed |
| UNIT-494 | `API client › uses the block, report, and admin endpoints` | RUN-02 | Passed |
| UNIT-495 | `API client › reads a member's profile with the block state` | RUN-02 | Passed |
| UNIT-496 | `API client › maps the API's error codes` | RUN-02 | Passed |
| UNIT-497 | `mapping › a report reads like the prototype's report` | RUN-02 | Passed |
| UNIT-498 | `mapping › a suspension shows its end, or that it is permanent` | RUN-02 | Passed |
| UNIT-499 | `mapping › the evidence names who wrote each message; none means it was deleted` | RUN-02 | Passed |
| UNIT-500 | `mapping › FR-25: a report of a deleted account keeps its evidence and names the account as deleted` | RUN-02 | Passed |
| UNIT-501 | `mapping › the request body leaves out empty details` | RUN-02 | Passed |

### [tests/unit/mobile/ModerationScreens.test.tsx](../tests/unit/mobile/ModerationScreens.test.tsx)

14 cases. Source under test: `ModerationScreens`, `ReportScreen`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-502 | `blocking (US-12, FR-20) › blocking from a member profile hides their posts and lists them in the block list` | RUN-02 | Passed |
| UNIT-503 | `blocking (US-12, FR-20) › cancelling the confirmation does not block` | RUN-02 | Passed |
| UNIT-504 | `blocking (US-12, FR-20) › a blocked member's post cannot be requested` | RUN-02 | Passed |
| UNIT-505 | `blocking (US-12, FR-20) › join requests from a blocked member leave the inbox` | RUN-02 | Passed |
| UNIT-506 | `blocking (US-12, FR-20) › the member profile opens the report form for that member` | RUN-02 | Passed |
| UNIT-507 | `reporting (US-13, FR-21) › a member report with a reason appears in the administrator's report list` | RUN-02 | Passed |
| UNIT-508 | `reporting (US-13, FR-21) › a post report names the post and its host` | RUN-02 | Passed |
| UNIT-509 | `reporting (US-13, FR-21) › members cannot report themselves` | RUN-02 | Passed |
| UNIT-510 | `reporting (US-13, FR-21) › a report needs a member or a post as its target` | RUN-02 | Passed |
| UNIT-511 | `admin review (US-14, FR-22, FR-23) › a member without the administrator role cannot open the report list` | RUN-02 | Passed |
| UNIT-512 | `admin review (US-14, FR-22, FR-23) › suspending a reported member hides their posts and marks the report handled` | RUN-02 | Passed |
| UNIT-513 | `admin review (US-14, FR-22, FR-23) › cancelling a suspension changes nothing` | RUN-02 | Passed |
| UNIT-514 | `admin review (US-14, FR-22, FR-23) › dismissing a report closes it without suspending the member` | RUN-02 | Passed |
| UNIT-515 | `admin review (US-14, FR-22, FR-23) › shows an empty state when every report is handled` | RUN-02 | Passed |

### [tests/unit/mobile/notifications.test.tsx](../tests/unit/mobile/notifications.test.tsx)

19 cases. Source under test: `routing`, `registration`, `hooks`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-516 | `routeForNotification › a new join request opens the owner's incoming requests` | RUN-02 | Passed |
| UNIT-517 | `routeForNotification › a request response opens the requester's sent requests` | RUN-02 | Passed |
| UNIT-518 | `routeForNotification › a request response names its post, so a cancelled match of an own post opens Incoming` | RUN-02 | Passed |
| UNIT-519 | `routeForNotification › a new message opens the chat of its join request` | RUN-02 | Passed |
| UNIT-520 | `routeForNotification › a message without a request opens the request inbox` | RUN-02 | Passed |
| UNIT-521 | `routeForNotification › test and unknown notifications open nothing` | RUN-02 | Passed |
| UNIT-522 | `registerForPushNotifications › creates the Android channel before asking and sends the token with its platform` | RUN-02 | Passed |
| UNIT-523 | `registerForPushNotifications › hands over the token once the backend has stored it` | RUN-02 | Passed |
| UNIT-524 | `registerForPushNotifications › sends IOS as the platform on iOS and skips the Android channel` | RUN-02 | Passed |
| UNIT-525 | `registerForPushNotifications › does nothing on a simulator or emulator` | RUN-02 | Passed |
| UNIT-526 | `registerForPushNotifications › stops when the member denies the permission` | RUN-02 | Passed |
| UNIT-527 | `registerForPushNotifications › reports a failure instead of throwing, for example in Expo Go` | RUN-02 | Passed |
| UNIT-528 | `registerForPushNotifications › reports a failure when the backend rejects the token` | RUN-02 | Passed |
| UNIT-529 | `useNotificationNavigation › opens the related screen when a notification is tapped` | RUN-02 | Passed |
| UNIT-530 | `useNotificationNavigation › opens the screen of the notification that started the app` | RUN-02 | Passed |
| UNIT-531 | `useNotificationNavigation › ignores taps on notifications without a screen and stops listening on unmount` | RUN-02 | Passed |
| UNIT-532 | `usePushRegistration › registers once after the member signs in` | RUN-02 | Passed |
| UNIT-533 | `removeTokenAtSignOut › removes the token with the ending session at the next sign-out, once` | RUN-02 | Passed |
| UNIT-534 | `removeTokenAtSignOut › can be cancelled` | RUN-02 | Passed |

### [tests/unit/mobile/openTab.test.ts](../tests/unit/mobile/openTab.test.ts)

2 cases. Source under test: `openTab`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-535 | `switching between tabs doesn't pile up copies of them` | RUN-02 | Passed |
| UNIT-536 | `a tab opened from a detail screen goes back to the open tab` | RUN-02 | Passed |

### [tests/unit/mobile/OwnPostsApi.test.tsx](../tests/unit/mobile/OwnPostsApi.test.tsx)

19 cases. Source under test: `HomeScreen`, `CreateActivityScreen`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-537 | `Home with the API › lists the member's own open and matched posts, not the sample ones` | RUN-02 | Passed |
| UNIT-538 | `Home with the API › the posts are read once when Home is shown` | RUN-02 | Passed |
| UNIT-539 | `Home with the API › an own post opens in the edit form` | RUN-02 | Passed |
| UNIT-540 | `Home with the API › a list that can't be loaded can be loaded again` | RUN-02 | Passed |
| UNIT-541 | `Home with the API › with no posts, Home invites the member to add one` | RUN-02 | Passed |
| UNIT-542 | `Add Activity with the API › the venues come from the İTÜ venue list of the chosen category` | RUN-02 | Passed |
| UNIT-543 | `Add Activity with the API › a published post is sent to the API and the member goes back to Home` | RUN-02 | Passed |
| UNIT-544 | `Add Activity with the API › the form still checks the time window before sending` | RUN-02 | Passed |
| UNIT-545 | `Add Activity with the API › a time problem found by the server is shown at the time field` | RUN-02 | Passed |
| UNIT-546 | `Add Activity with the API › an overlapping post is refused with a message for the whole form` | RUN-02 | Passed |
| UNIT-547 | `Add Activity with the API › venues that can't be loaded can be loaded again` | RUN-02 | Passed |
| UNIT-548 | `Editing an own post › opens with the post's details` | RUN-02 | Passed |
| UNIT-549 | `Editing an own post › a note can be changed while the activity is under way; only the note is sent` | RUN-02 | Passed |
| UNIT-550 | `Editing an own post › a new time window and venue are sent together` | RUN-02 | Passed |
| UNIT-551 | `Editing an own post › a post is deleted only after the member confirms` | RUN-02 | Passed |
| UNIT-552 | `Editing an own post › a matched post can't be changed` | RUN-02 | Passed |
| UNIT-553 | `Editing an own post › FR-28: a matched post can be deleted after a confirmation that the match is cancelled` | RUN-02 | Passed |
| UNIT-554 | `Editing an own post › a failed deletion of a matched post shows the reason and stays` | RUN-02 | Passed |
| UNIT-555 | `Editing an own post › a post that no longer exists says so` | RUN-02 | Passed |

### [tests/unit/mobile/Page.test.tsx](../tests/unit/mobile/Page.test.tsx)

2 cases. Source under test: `DesignSystem`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-556 | `a page that avoids the keyboard wraps the whole safe area` | RUN-02 | Passed |
| UNIT-557 | `a normal page has no keyboard avoider` | RUN-02 | Passed |

### [tests/unit/mobile/postRules.test.ts](../tests/unit/mobile/postRules.test.ts)

16 cases. Source under test: `postRules`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-558 | `parseTime › reads 24-hour times as minutes after midnight` | RUN-02 | Passed |
| UNIT-559 | `parseTime › rejects times that are not valid HH:MM` | RUN-02 | Passed |
| UNIT-560 | `validatePost › accepts a library activity today from 19:00 to 23:00` | RUN-02 | Passed |
| UNIT-561 | `validatePost › requires a venue from the predefined list of the category` | RUN-02 | Passed |
| UNIT-562 | `validatePost › explains the time format` | RUN-02 | Passed |
| UNIT-563 | `validatePost › rejects a window whose end is not after its start` | RUN-02 | Passed |
| UNIT-564 | `validatePost › rejects a window that crosses midnight` | RUN-02 | Passed |
| UNIT-565 | `validatePost › allows a window that ends at 23:59` | RUN-02 | Passed |
| UNIT-566 | `validatePost › rejects a window that has already passed` | RUN-02 | Passed |
| UNIT-567 | `validatePost › rejects a window that has already started` | RUN-02 | Passed |
| UNIT-568 | `validatePost › accepts a window that starts now` | RUN-02 | Passed |
| UNIT-569 | `validatePost › accepts a window that starts in the current minute` | RUN-02 | Passed |
| UNIT-570 | `validatePost › accepts an early window on a later day` | RUN-02 | Passed |
| UNIT-571 | `dates › offers today and the next six days` | RUN-02 | Passed |
| UNIT-572 | `dates › labels a date relative to today` | RUN-02 | Passed |
| UNIT-573 | `maps the start time to the feed period` | RUN-02 | Passed |

### [tests/unit/mobile/ProfileScreens.test.tsx](../tests/unit/mobile/ProfileScreens.test.tsx)

17 cases. Source under test: `ProfileScreens`, `profileService`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-574 | `Sign out ends the session on the server and on the device (FR-03)` | RUN-02 | Passed |
| UNIT-575 | `demo mode: profile edits and selected activity preferences appear on the profile screen` | RUN-02 | Passed |
| UNIT-576 | `with the profile API (WBS-3.2b) › loads the member's profile with their access token` | RUN-02 | Passed |
| UNIT-577 | `with the profile API (WBS-3.2b) › saves only the changed fields and shows them again after the app reopens` | RUN-02 | Passed |
| UNIT-578 | `with the profile API (WBS-3.2b) › shows a loading state, then a retry when the profile can't be loaded` | RUN-02 | Passed |
| UNIT-579 | `with the profile API (WBS-3.2b) › an empty name is caught before anything is sent` | RUN-02 | Passed |
| UNIT-580 | `with the profile API (WBS-3.2b) › an expired session keeps the form open with a message` | RUN-02 | Passed |
| UNIT-581 | `with the profile API (WBS-3.2b) › too many requests in a minute are explained instead of a generic error` | RUN-02 | Passed |
| UNIT-582 | `with the profile API (WBS-3.2b) › the server's DISPLAY_NAME_REQUIRED error is shown on the name field` | RUN-02 | Passed |
| UNIT-583 | `with the profile API (WBS-3.2b) › saving with no changes goes back without a request` | RUN-02 | Passed |
| UNIT-584 | `with the profile API (WBS-3.2b) › the saved name reaches screens that still use sample data` | RUN-02 | Passed |
| UNIT-585 | `profile helpers › parseInterests trims, drops empty items and repeats ignoring case` | RUN-02 | Passed |
| UNIT-586 | `profile helpers › toProfileUpdate uses the API field names and clears an empty department` | RUN-02 | Passed |
| UNIT-587 | `profile helpers › profileChanges keeps only what changed` | RUN-02 | Passed |
| UNIT-588 | `profile helpers › validateProfileForm applies the API's limits` | RUN-02 | Passed |
| UNIT-589 | `profile helpers › the API is only used with a real access token` | RUN-02 | Passed |
| UNIT-590 | `profile helpers › a missing token fails as an expired session without calling the API` | RUN-02 | Passed |

### [tests/unit/mobile/PrototypeData.test.tsx](../tests/unit/mobile/PrototypeData.test.tsx)

2 cases. Source under test: `PrototypeData`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-591 | `publishing an activity adds it to the shared prototype feed` | RUN-02 | Passed |
| UNIT-592 | `accepting a request marks its activity as matched` | RUN-02 | Passed |

### [tests/unit/mobile/PushNotifications.test.tsx](../tests/unit/mobile/PushNotifications.test.tsx)

2 cases. Source under test: `PushNotifications`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-593 | `a tapped notification opens its screen for a signed-in member` | RUN-02 | Passed |
| UNIT-594 | `after sign-out a tapped notification doesn't open a member's screen` | RUN-02 | Passed |

### [tests/unit/mobile/RequestsScreen.test.tsx](../tests/unit/mobile/RequestsScreen.test.tsx)

8 cases. Source under test: `RequestsScreen`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-595 | `FR-14: the owner sees each incoming request with its message and requester profile` | RUN-02 | Passed |
| UNIT-596 | `US-09: accepting one request opens the chat and declines the other pending request` | RUN-02 | Passed |
| UNIT-597 | `declining a request leaves the other request pending` | RUN-02 | Passed |
| UNIT-598 | `opens on the Sent tab when asked and shows an empty state` | RUN-02 | Passed |
| UNIT-599 | `a request sent from a post detail appears in the Sent tab as pending` | RUN-02 | Passed |
| UNIT-600 | `checkJoinRequest (FR-13) › allows a request to another member's open post` | RUN-02 | Passed |
| UNIT-601 | `checkJoinRequest (FR-13) › rejects own, matched, missing, and already-requested posts` | RUN-02 | Passed |
| UNIT-602 | `checkJoinRequest (FR-13) › a declined request does not block a new one` | RUN-02 | Passed |

### [tests/unit/mobile/ScanFindings.test.tsx](../tests/unit/mobile/ScanFindings.test.tsx)

10 cases. Source under test: Chat, requests, limits, push.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-603 | `a sent request shows the plan as it is now, not as the feed showed it` | RUN-02 | Passed |
| UNIT-604 | `a post that comes back to the feed after an unblock can be requested again` | RUN-02 | Passed |
| UNIT-605 | `the inbox is one request, and an older server is asked post by post` | RUN-02 | Passed |
| UNIT-606 | `in the background the chat has no socket, so the server sends push notifications` | RUN-02 | Passed |
| UNIT-607 | `a chat left in the background while it loads connects only when the app is back` | RUN-02 | Passed |
| UNIT-608 | `a message the read-only chat did not take is named, unless it was stored after all` | RUN-02 | Passed |
| UNIT-609 | `the chat screen follows the app state, and a draft stays in its own chat` | RUN-02 | Passed |
| UNIT-610 | `a handled notification tap is forgotten, so the next sign-in does not open it again` | RUN-02 | Passed |
| UNIT-611 | `the note field stops at the length the API accepts` | RUN-02 | Passed |
| UNIT-612 | `limits are explained` | RUN-02 | Passed |

### [tests/unit/mobile/sessionStore.test.ts](../tests/unit/mobile/sessionStore.test.ts)

6 cases. Source under test: `sessionStore`.

| ID | Test | Run | Status |
|---|---|---|---|
| UNIT-613 | `a saved session is read back after a restart` | RUN-02 | Passed |
| UNIT-614 | `only the refresh token and the user are written to secure storage` | RUN-02 | Passed |
| UNIT-615 | `clear removes the session` | RUN-02 | Passed |
| UNIT-616 | `a damaged value is treated as no session and removed` | RUN-02 | Passed |
| UNIT-617 | `a value without a refresh token is treated as no session` | RUN-02 | Passed |
| UNIT-618 | `a storage failure does not break the app` | RUN-02 | Passed |

---

## Appendix B — Integration and End-to-End Tests

RUN-03 used SQLite, RUN-04 PostgreSQL 16.16, and RUN-05 the PostgreSQL migration database. Cases with only RUN-04 or RUN-05 need PostgreSQL.

### [tests/integration/test_account_deletion_api.py](../tests/integration/test_account_deletion_api.py)

7 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-001 | `test_delete_requester_cancels_match_and_revokes_session` | RUN-03, RUN-04 | Passed |
| IT-002 | `test_delete_owner_notifies_requester_and_removes_post` | RUN-03, RUN-04 | Passed |
| IT-003 | `test_wrong_password_does_not_delete_data` | RUN-03, RUN-04 | Passed |
| IT-004 | `test_an_open_report_survives_both_accounts_and_can_still_be_handled` | RUN-03, RUN-04 | Passed |
| IT-005 | `test_handled_reports_are_deleted_with_the_account` | RUN-03, RUN-04 | Passed |
| IT-006 | `test_suspension_cancels_started_match[owner]` | RUN-03, RUN-04 | Passed |
| IT-007 | `test_suspension_cancels_started_match[requester]` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_activities_api.py](../tests/integration/test_activities_api.py)

43 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-008 | `test_every_endpoint_requires_authentication[post-/activities]` | RUN-03, RUN-04 | Passed |
| IT-009 | `test_every_endpoint_requires_authentication[get-/activities/mine]` | RUN-03, RUN-04 | Passed |
| IT-010 | `test_every_endpoint_requires_authentication[get-/activities/1]` | RUN-03, RUN-04 | Passed |
| IT-011 | `test_every_endpoint_requires_authentication[patch-/activities/1]` | RUN-03, RUN-04 | Passed |
| IT-012 | `test_every_endpoint_requires_authentication[delete-/activities/1]` | RUN-03, RUN-04 | Passed |
| IT-013 | `test_create_post` | RUN-03, RUN-04 | Passed |
| IT-014 | `test_note_is_optional` | RUN-03, RUN-04 | Passed |
| IT-015 | `test_blank_note_is_stored_as_empty` | RUN-03, RUN-04 | Passed |
| IT-016 | `test_too_long_note_is_422` | RUN-03, RUN-04 | Passed |
| IT-017 | `test_unknown_category_is_422` | RUN-03, RUN-04 | Passed |
| IT-018 | `test_category_outside_the_post_categories_is_rejected` | RUN-03, RUN-04 | Passed |
| IT-019 | `test_unknown_venue_is_422` | RUN-03, RUN-04 | Passed |
| IT-020 | `test_venue_of_another_category_is_422` | RUN-03, RUN-04 | Passed |
| IT-021 | `test_invalid_windows_are_rejected_with_a_reason[overrides0-PAST_WINDOW]` | RUN-03, RUN-04 | Passed |
| IT-022 | `test_invalid_windows_are_rejected_with_a_reason[overrides1-PAST_WINDOW]` | RUN-03, RUN-04 | Passed |
| IT-023 | `test_invalid_windows_are_rejected_with_a_reason[overrides2-START_IN_PAST]` | RUN-03, RUN-04 | Passed |
| IT-024 | `test_invalid_windows_are_rejected_with_a_reason[overrides3-INVALID_WINDOW]` | RUN-03, RUN-04 | Passed |
| IT-025 | `test_invalid_windows_are_rejected_with_a_reason[overrides4-INVALID_WINDOW]` | RUN-03, RUN-04 | Passed |
| IT-026 | `test_invalid_windows_are_rejected_with_a_reason[overrides5-CROSSES_MIDNIGHT]` | RUN-03, RUN-04 | Passed |
| IT-027 | `test_malformed_time_is_422` | RUN-03, RUN-04 | Passed |
| IT-028 | `test_overlapping_open_post_of_the_same_user_is_409` | RUN-03, RUN-04 | Passed |
| IT-029 | `test_touching_windows_are_allowed` | RUN-03, RUN-04 | Passed |
| IT-030 | `test_same_window_on_another_day_is_allowed` | RUN-03, RUN-04 | Passed |
| IT-031 | `test_another_users_post_does_not_count_as_overlap` | RUN-03, RUN-04 | Passed |
| IT-032 | `test_closed_post_does_not_count_as_overlap` | RUN-03, RUN-04 | Passed |
| IT-033 | `test_list_own_posts_only_in_time_order` | RUN-03, RUN-04 | Passed |
| IT-034 | `test_get_own_post` | RUN-03, RUN-04 | Passed |
| IT-035 | `test_get_unknown_post_is_404` | RUN-03, RUN-04 | Passed |
| IT-036 | `test_another_users_post_is_404_not_403` | RUN-03, RUN-04 | Passed |
| IT-037 | `test_edit_changes_only_the_given_fields` | RUN-03, RUN-04 | Passed |
| IT-038 | `test_edit_can_clear_the_note` | RUN-03, RUN-04 | Passed |
| IT-039 | `test_edit_can_change_category_and_venue_together` | RUN-03, RUN-04 | Passed |
| IT-040 | `test_edit_revalidates_the_time_window` | RUN-03, RUN-04 | Passed |
| IT-041 | `test_edit_does_not_conflict_with_the_post_itself` | RUN-03, RUN-04 | Passed |
| IT-042 | `test_edit_into_an_overlap_is_409` | RUN-03, RUN-04 | Passed |
| IT-043 | `test_note_edit_is_allowed_while_the_window_is_running` | RUN-03, RUN-04 | Passed |
| IT-044 | `test_only_open_posts_can_be_edited[MATCHED]` | RUN-03, RUN-04 | Passed |
| IT-045 | `test_only_open_posts_can_be_edited[CLOSED]` | RUN-03, RUN-04 | Passed |
| IT-046 | `test_empty_edit_is_422` | RUN-03, RUN-04 | Passed |
| IT-047 | `test_delete_open_post_removes_its_pending_requests` | RUN-03, RUN-04 | Passed |
| IT-048 | `test_closed_posts_can_be_deleted[MATCHED]` | RUN-03, RUN-04 | Passed |
| IT-049 | `test_closed_posts_can_be_deleted[CLOSED]` | RUN-03, RUN-04 | Passed |
| IT-050 | `test_overlap_message_names_the_other_post` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_activity_feed_api.py](../tests/integration/test_activity_feed_api.py)

14 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-051 | `test_feed_requires_authentication` | RUN-03, RUN-04 | Passed |
| IT-052 | `test_feed_lists_other_members_open_unexpired_posts_newest_first` | RUN-03, RUN-04 | Passed |
| IT-053 | `test_feed_combines_category_venue_and_hour_filters` | RUN-03, RUN-04 | Passed |
| IT-054 | `test_feed_hides_posts_between_members_blocked_in_either_direction[True]` | RUN-03, RUN-04 | Passed |
| IT-055 | `test_feed_hides_posts_between_members_blocked_in_either_direction[False]` | RUN-03, RUN-04 | Passed |
| IT-056 | `test_feed_cursor_pagination_without_duplicates_or_missing_posts` | RUN-03, RUN-04 | Passed |
| IT-057 | `test_feed_rejects_invalid_hour_range` | RUN-03, RUN-04 | Passed |
| IT-058 | `test_feed_rejects_unknown_category` | RUN-03, RUN-04 | Passed |
| IT-059 | `test_feed_rejects_unknown_venue` | RUN-03, RUN-04 | Passed |
| IT-060 | `test_feed_accepts_to_24` | RUN-03, RUN-04 | Passed |
| IT-061 | `test_feed_rejects_invalid_cursor` | RUN-03, RUN-04 | Passed |
| IT-062 | `test_feed_query_returns_filtered_items_without_http_client` | RUN-03, RUN-04 | Passed |
| IT-063 | `test_feed_query_hides_own_closed_expired_and_blocked_posts[True]` | RUN-03, RUN-04 | Passed |
| IT-064 | `test_feed_query_hides_own_closed_expired_and_blocked_posts[False]` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_admin_command.py](../tests/integration/test_admin_command.py)

13 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-065 | `test_promoted_member_can_open_the_administrator_functions` | RUN-03, RUN-04 | Passed |
| IT-066 | `test_command_prints_the_result` | RUN-03, RUN-04 | Passed |
| IT-067 | `test_email_is_matched_like_at_login` | RUN-03, RUN-04 | Passed |
| IT-068 | `test_an_administrator_stays_one` | RUN-03, RUN-04 | Passed |
| IT-069 | `test_unknown_account_is_refused` | RUN-03, RUN-04 | Passed |
| IT-070 | `test_unverified_or_suspended_account_is_refused[PENDING-None-not verified]` | RUN-03, RUN-04 | Passed |
| IT-071 | `test_unverified_or_suspended_account_is_refused[SUSPENDED-None-suspended]` | RUN-03, RUN-04 | Passed |
| IT-072 | `test_unverified_or_suspended_account_is_refused[SUSPENDED-suspended_until2-suspended]` | RUN-03, RUN-04 | Passed |
| IT-073 | `test_member_whose_suspension_ended_can_be_promoted` | RUN-03, RUN-04 | Passed |
| IT-074 | `test_promote_raises_without_changing_anything` | RUN-03, RUN-04 | Passed |
| IT-075 | `test_bad_usage_exits_with_2[argv0]` | RUN-03, RUN-04 | Passed |
| IT-076 | `test_bad_usage_exits_with_2[argv1]` | RUN-03, RUN-04 | Passed |
| IT-077 | `test_bad_usage_exits_with_2[argv2]` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_app_lifespan.py](../tests/integration/test_app_lifespan.py)

1 case.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-078 | `test_app_starts_and_stops_the_end_of_day_scheduler` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_auth_api.py](../tests/integration/test_auth_api.py)

31 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-079 | `test_login_returns_tokens_and_user` | RUN-03, RUN-04 | Passed |
| IT-080 | `test_login_ignores_email_case_and_spaces` | RUN-03, RUN-04 | Passed |
| IT-081 | `test_wrong_password_and_unknown_email_get_the_same_answer` | RUN-03, RUN-04 | Passed |
| IT-082 | `test_unverified_account_cannot_log_in` | RUN-03, RUN-04 | Passed |
| IT-083 | `test_suspended_account_cannot_log_in` | RUN-03, RUN-04 | Passed |
| IT-084 | `test_suspended_account_with_wrong_password_reveals_nothing` | RUN-03, RUN-04 | Passed |
| IT-085 | `test_login_validates_the_body` | RUN-03, RUN-04 | Passed |
| IT-086 | `test_missing_token_is_rejected` | RUN-03, RUN-04 | Passed |
| IT-087 | `test_malformed_authorization_header_is_rejected[Basic dXNlcjpwYXNz]` | RUN-03, RUN-04 | Passed |
| IT-088 | `test_malformed_authorization_header_is_rejected[Bearer]` | RUN-03, RUN-04 | Passed |
| IT-089 | `test_malformed_authorization_header_is_rejected[Bearer not-a-jwt]` | RUN-03, RUN-04 | Passed |
| IT-090 | `test_malformed_authorization_header_is_rejected[not-a-jwt]` | RUN-03, RUN-04 | Passed |
| IT-091 | `test_expired_token_is_rejected` | RUN-03, RUN-04 | Passed |
| IT-092 | `test_token_of_a_logged_out_session_is_rejected` | RUN-03, RUN-04 | Passed |
| IT-093 | `test_token_for_another_users_session_is_rejected` | RUN-03, RUN-04 | Passed |
| IT-094 | `test_suspended_member_is_signed_out_at_once` | RUN-03, RUN-04 | Passed |
| IT-095 | `test_refresh_rotates_the_token_pair` | RUN-03, RUN-04 | Passed |
| IT-096 | `test_unknown_refresh_token_is_rejected` | RUN-03, RUN-04 | Passed |
| IT-097 | `test_refresh_token_expires_after_30_days` | RUN-03, RUN-04 | Passed |
| IT-098 | `test_refresh_of_a_suspended_member_ends_the_session` | RUN-03, RUN-04 | Passed |
| IT-099 | `test_logout_ends_only_this_device` | RUN-03, RUN-04 | Passed |
| IT-100 | `test_logout_with_unknown_token_is_still_204` | RUN-03, RUN-04 | Passed |
| IT-101 | `test_revoke_all_sessions_signs_out_every_device` | RUN-03, RUN-04 | Passed |
| IT-102 | `test_revoke_all_sessions_removes_the_devices_push_tokens` | RUN-03, RUN-04 | Passed |
| IT-103 | `test_refresh_token_is_not_stored_in_plain_text` | RUN-03, RUN-04 | Passed |
| IT-104 | `test_admin_endpoint_rejects_missing_token` | RUN-03, RUN-04 | Passed |
| IT-105 | `test_admin_endpoint_rejects_member_token` | RUN-03, RUN-04 | Passed |
| IT-106 | `test_admin_endpoint_rejects_expired_admin_token` | RUN-03, RUN-04 | Passed |
| IT-107 | `test_admin_can_use_admin_and_member_endpoints` | RUN-03, RUN-04 | Passed |
| IT-108 | `test_member_can_use_member_endpoints` | RUN-03, RUN-04 | Passed |
| IT-109 | `test_role_comes_from_the_database_not_the_token` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_chat_history_api.py](../tests/integration/test_chat_history_api.py)

7 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-110 | `test_history_starts_with_the_join_request_message` | RUN-03, RUN-04 | Passed |
| IT-111 | `test_history_supports_catching_up_after_a_message_id` | RUN-03, RUN-04 | Passed |
| IT-112 | `test_a_third_member_cannot_read_the_chat` | RUN-03, RUN-04 | Passed |
| IT-113 | `test_an_unknown_chat_is_404` | RUN-03, RUN-04 | Passed |
| IT-114 | `test_history_requires_a_token` | RUN-03, RUN-04 | Passed |
| IT-115 | `test_history_uses_the_access_seam` | RUN-03, RUN-04 | Passed |
| IT-116 | `test_history_validates_the_paging_parameters` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_chat_ws.py](../tests/integration/test_chat_ws.py)

57 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-117 | `test_a_message_reaches_the_other_member_in_real_time` | RUN-03, RUN-04 | Passed |
| IT-118 | `test_both_members_can_talk_back_and_forth` | RUN-03, RUN-04 | Passed |
| IT-119 | `test_messages_of_another_chat_are_not_delivered` | RUN-03, RUN-04 | Passed |
| IT-120 | `test_no_first_frame_within_the_timeout_closes_the_socket` | RUN-03, RUN-04 | Passed |
| IT-121 | `test_a_wrong_first_frame_or_token_closes_the_socket[frame0]` | RUN-03, RUN-04 | Passed |
| IT-122 | `test_a_wrong_first_frame_or_token_closes_the_socket[frame1]` | RUN-03, RUN-04 | Passed |
| IT-123 | `test_a_wrong_first_frame_or_token_closes_the_socket[frame2]` | RUN-03, RUN-04 | Passed |
| IT-124 | `test_a_wrong_first_frame_or_token_closes_the_socket[frame3]` | RUN-03, RUN-04 | Passed |
| IT-125 | `test_a_wrong_first_frame_or_token_closes_the_socket[frame4]` | RUN-03, RUN-04 | Passed |
| IT-126 | `test_a_first_frame_that_is_not_json_closes_the_socket` | RUN-03, RUN-04 | Passed |
| IT-127 | `test_a_suspended_member_cannot_authenticate` | RUN-03, RUN-04 | Passed |
| IT-128 | `test_the_token_is_not_accepted_in_the_url` | RUN-03, RUN-04 | Passed |
| IT-129 | `test_a_third_member_is_refused` | RUN-03, RUN-04 | Passed |
| IT-130 | `test_an_unknown_chat_is_refused` | RUN-03, RUN-04 | Passed |
| IT-131 | `test_access_is_asked_again_before_every_message` | RUN-03, RUN-04 | Passed |
| IT-132 | `test_a_chat_deleted_while_connected_closes_the_socket` | RUN-03, RUN-04 | Passed |
| IT-133 | `test_an_invalid_frame_gets_an_error_and_the_socket_stays_open[frame0]` | RUN-03, RUN-04 | Passed |
| IT-134 | `test_an_invalid_frame_gets_an_error_and_the_socket_stays_open[frame1]` | RUN-03, RUN-04 | Passed |
| IT-135 | `test_an_invalid_frame_gets_an_error_and_the_socket_stays_open[frame2]` | RUN-03, RUN-04 | Passed |
| IT-136 | `test_an_invalid_frame_gets_an_error_and_the_socket_stays_open[frame3]` | RUN-03, RUN-04 | Passed |
| IT-137 | `test_an_invalid_frame_gets_an_error_and_the_socket_stays_open[frame4]` | RUN-03, RUN-04 | Passed |
| IT-138 | `test_an_invalid_frame_gets_an_error_and_the_socket_stays_open[frame5]` | RUN-03, RUN-04 | Passed |
| IT-139 | `test_an_invalid_frame_gets_an_error_and_the_socket_stays_open[frame6]` | RUN-03, RUN-04 | Passed |
| IT-140 | `test_an_invalid_frame_gets_an_error_and_the_socket_stays_open[frame7]` | RUN-03, RUN-04 | Passed |
| IT-141 | `test_a_frame_that_is_not_json_gets_an_error` | RUN-03, RUN-04 | Passed |
| IT-142 | `test_a_resent_message_is_stored_once_and_not_delivered_twice` | RUN-03, RUN-04 | Passed |
| IT-143 | `test_a_resend_after_a_reconnect_is_stored_once` | RUN-03, RUN-04 | Passed |
| IT-144 | `test_an_offline_partner_gets_a_push_without_the_text_and_reads_the_history` | RUN-03, RUN-04 | Passed |
| IT-145 | `test_a_failing_push_does_not_break_the_chat` | RUN-03, RUN-04 | Passed |
| IT-146 | `test_open_chats_are_told_that_the_activity_ended` | RUN-03, RUN-04 | Passed |
| IT-147 | `test_a_deleted_chat_cannot_be_opened_again` | RUN-03, RUN-04 | Passed |
| IT-148 | `test_a_chat_exists_before_and_after_the_owner_accepts_a_request` | RUN-03, RUN-04 | Passed |
| IT-149 | `test_a_pending_request_has_a_writable_chat` | RUN-03, RUN-04 | Passed |
| IT-150 | `test_a_member_who_loses_access_while_connected_cannot_send_or_receive` | RUN-03, RUN-04 | Passed |
| IT-151 | `test_a_cancelled_match_is_read_only_over_the_socket_and_the_api` | RUN-03, RUN-04 | Passed |
| IT-152 | `test_a_suspended_partner_stops_the_other_member_from_writing` | RUN-03, RUN-04 | Passed |
| IT-153 | `test_chat_status_for_a_live_match_and_for_outsiders` | RUN-03, RUN-04 | Passed |
| IT-154 | `test_a_block_does_not_reveal_itself_in_the_status_answer` | RUN-03, RUN-04 | Passed |
| IT-155 | `test_after_logout_any_frame_closes_the_socket[frame0]` | RUN-03, RUN-04 | Passed |
| IT-156 | `test_after_logout_any_frame_closes_the_socket[frame1]` | RUN-03, RUN-04 | Passed |
| IT-157 | `test_after_logout_a_new_message_is_not_delivered_and_the_socket_is_closed` | RUN-03, RUN-04 | Passed |
| IT-158 | `test_logout_on_one_device_leaves_the_other_device_connected` | RUN-03, RUN-04 | Passed |
| IT-159 | `test_a_password_reset_closes_the_sockets_of_every_device` | RUN-03, RUN-04 | Passed |
| IT-160 | `test_a_token_refresh_keeps_the_socket_working` | RUN-03, RUN-04 | Passed |
| IT-161 | `test_a_resend_after_logout_does_not_return_the_stored_message` | RUN-03, RUN-04 | Passed |
| IT-162 | `test_a_session_that_ends_while_a_message_is_saved_gets_no_ack` | RUN-03, RUN-04 | Passed |
| IT-163 | `test_nothing_is_stored_when_the_sender_cannot_be_checked` | RUN-03, RUN-04 | Passed |
| IT-164 | `test_nothing_is_delivered_when_the_receiver_cannot_be_checked` | RUN-03, RUN-04 | Passed |
| IT-165 | `test_a_cancelled_match_makes_the_open_chat_read_only_at_once` | RUN-03, RUN-04 | Passed |
| IT-166 | `test_a_declined_request_makes_its_open_chat_read_only` | RUN-03, RUN-04 | Passed |
| IT-167 | `test_accepting_one_request_tells_only_the_declined_chats` | RUN-03, RUN-04 | Passed |
| IT-168 | `test_a_withdrawn_request_closes_the_owners_open_chat` | RUN-03, RUN-04 | Passed |
| IT-169 | `test_a_deleted_post_closes_the_partners_open_chat` | RUN-03, RUN-04 | Passed |
| IT-170 | `test_a_deleted_account_closes_the_partners_open_chat` | RUN-03, RUN-04 | Passed |
| IT-171 | `test_a_block_closes_the_open_chat_of_both_members` | RUN-03, RUN-04 | Passed |
| IT-172 | `test_a_suspension_closes_the_suspended_members_chat_and_tells_the_partner` | RUN-03, RUN-04 | Passed |
| IT-173 | `test_a_session_past_its_end_closes_the_socket` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_device_token_api.py](../tests/integration/test_device_token_api.py)

7 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-174 | `test_requires_authentication` | RUN-03, RUN-04 | Passed |
| IT-175 | `test_invalid_token_is_rejected` | RUN-03, RUN-04 | Passed |
| IT-176 | `test_register_token` | RUN-03, RUN-04 | Passed |
| IT-177 | `test_invalid_platform_is_422` | RUN-03, RUN-04 | Passed |
| IT-178 | `test_delete_token` | RUN-03, RUN-04 | Passed |
| IT-179 | `test_only_an_administrator_can_send_a_test_notification` | RUN-03, RUN-04 | Passed |
| IT-180 | `test_send_test_notification` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_error_body.py](../tests/integration/test_error_body.py)

6 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-181 | `test_a_wrong_body_names_the_field_but_not_the_value[missing]` | RUN-03, RUN-04 | Passed |
| IT-182 | `test_a_wrong_body_names_the_field_but_not_the_value[too-long]` | RUN-03, RUN-04 | Passed |
| IT-183 | `test_a_body_that_is_not_json` | RUN-03, RUN-04 | Passed |
| IT-184 | `test_the_contract_describes_the_error_body` | RUN-03, RUN-04 | Passed |
| IT-185 | `test_an_unknown_venue_category_answers_like_the_feed` | RUN-03, RUN-04 | Passed |
| IT-186 | `test_venues_work_without_the_last_slash` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_join_requests_api.py](../tests/integration/test_join_requests_api.py)

27 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-187 | `test_a_post_cannot_be_joined_after_its_window_ended[running]` | RUN-03, RUN-04 | Passed |
| IT-188 | `test_a_post_cannot_be_joined_after_its_window_ended[ended]` | RUN-03, RUN-04 | Passed |
| IT-189 | `test_create_request_succeeds_and_notifies_owner` | RUN-03, RUN-04 | Passed |
| IT-190 | `test_create_request_rejects_missing_or_not_open_activity[OPEN-999-404-ACTIVITY_NOT_FOUND]` | RUN-03, RUN-04 | Passed |
| IT-191 | `test_create_request_rejects_missing_or_not_open_activity[MATCHED-None-409-ACTIVITY_NOT_OPEN]` | RUN-03, RUN-04 | Passed |
| IT-192 | `test_create_request_rejects_own_activity` | RUN-03, RUN-04 | Passed |
| IT-193 | `test_create_request_validates_message[   ]` | RUN-03, RUN-04 | Passed |
| IT-194 | `test_create_request_validates_message[message1]` | RUN-03, RUN-04 | Passed |
| IT-195 | `test_create_request_rejects_duplicate` | RUN-03, RUN-04 | Passed |
| IT-196 | `test_create_request_rejects_blocks_in_either_direction[True]` | RUN-03, RUN-04 | Passed |
| IT-197 | `test_create_request_rejects_blocks_in_either_direction[False]` | RUN-03, RUN-04 | Passed |
| IT-198 | `test_create_request_requires_authentication` | RUN-03, RUN-04 | Passed |
| IT-199 | `test_notification_failure_does_not_undo_created_request` | RUN-03, RUN-04 | Passed |
| IT-200 | `test_owner_can_get_incoming_requests_with_requester_profile` | RUN-03, RUN-04 | Passed |
| IT-201 | `test_non_owner_cannot_get_incoming_requests` | RUN-03, RUN-04 | Passed |
| IT-202 | `test_get_incoming_requests_rejects_missing_activity` | RUN-03, RUN-04 | Passed |
| IT-203 | `test_accept_request_creates_match_chat_and_initial_message` | RUN-03, RUN-04 | Passed |
| IT-204 | `test_accept_notification_failure_does_not_undo_match` | RUN-03, RUN-04 | Passed |
| IT-205 | `test_non_owner_cannot_accept_request` | RUN-03, RUN-04 | Passed |
| IT-206 | `test_processed_request_cannot_be_decided_again[accept]` | RUN-03, RUN-04 | Passed |
| IT-207 | `test_processed_request_cannot_be_decided_again[reject]` | RUN-03, RUN-04 | Passed |
| IT-208 | `test_blocked_or_inactive_requester_cannot_be_accepted[SUSPENDED]` | RUN-03, RUN-04 | Passed |
| IT-209 | `test_blocked_requester_cannot_be_accepted` | RUN-03, RUN-04 | Passed |
| IT-210 | `test_conflicting_acceptance_does_not_create_duplicate_match` | RUN-03, RUN-04 | Passed |
| IT-211 | `test_reject_request_keeps_activity_open_without_match_or_chat` | RUN-03, RUN-04 | Passed |
| IT-212 | `test_reject_notification_failure_does_not_undo_rejection` | RUN-03, RUN-04 | Passed |
| IT-213 | `test_non_owner_cannot_reject_request` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_login_lock_api.py](../tests/integration/test_login_lock_api.py)

10 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-214 | `test_sixth_attempt_is_locked_even_with_the_right_password` | RUN-03, RUN-04 | Passed |
| IT-215 | `test_four_failures_do_not_lock` | RUN-03, RUN-04 | Passed |
| IT-216 | `test_successful_login_clears_the_failures` | RUN-03, RUN-04 | Passed |
| IT-217 | `test_lock_ends_15_minutes_after_the_first_counted_failure` | RUN-03, RUN-04 | Passed |
| IT-218 | `test_failures_older_than_15_minutes_do_not_count` | RUN-03, RUN-04 | Passed |
| IT-219 | `test_unknown_address_is_locked_the_same_way` | RUN-03, RUN-04 | Passed |
| IT-220 | `test_lock_ignores_email_case` | RUN-03, RUN-04 | Passed |
| IT-221 | `test_lock_is_per_address` | RUN-03, RUN-04 | Passed |
| IT-222 | `test_locked_login_records_no_further_failures` | RUN-03, RUN-04 | Passed |
| IT-223 | `test_old_security_records_are_deleted_by_the_nightly_run` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_match_cancellation_api.py](../tests/integration/test_match_cancellation_api.py)

4 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-224 | `test_cancel_match_reopens_post_and_keeps_chat_read_only[owner]` | RUN-03, RUN-04 | Passed |
| IT-225 | `test_cancel_match_reopens_post_and_keeps_chat_read_only[requester]` | RUN-03, RUN-04 | Passed |
| IT-226 | `test_cancel_requires_participant_and_before_start` | RUN-03, RUN-04 | Passed |
| IT-227 | `test_delete_matched_post_notifies_and_deletes_chat` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_moderation_api.py](../tests/integration/test_moderation_api.py)

51 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-228 | `test_block_list_and_unblock` | RUN-03, RUN-04 | Passed |
| IT-229 | `test_cannot_block_yourself_or_an_unknown_member` | RUN-03, RUN-04 | Passed |
| IT-230 | `test_blocks_need_a_token` | RUN-03, RUN-04 | Passed |
| IT-231 | `test_block_declines_pending_requests_in_both_directions` | RUN-03, RUN-04 | Passed |
| IT-232 | `test_block_cancels_a_match_and_deletes_its_chat` | RUN-03, RUN-04 | Passed |
| IT-233 | `test_block_by_the_requester_also_cancels_the_match` | RUN-03, RUN-04 | Passed |
| IT-234 | `test_unblock_does_not_restore_requests_or_chats` | RUN-03, RUN-04 | Passed |
| IT-235 | `test_blocked_members_do_not_see_each_others_posts` | RUN-03, RUN-04 | Passed |
| IT-236 | `test_blocked_member_cannot_open_the_blockers_profile` | RUN-03, RUN-04 | Passed |
| IT-237 | `test_shared_block_check_works_in_both_directions` | RUN-03, RUN-04 | Passed |
| IT-238 | `test_report_a_member` | RUN-03, RUN-04 | Passed |
| IT-239 | `test_report_a_post_reports_its_owner` | RUN-03, RUN-04 | Passed |
| IT-240 | `test_cannot_report_yourself_or_your_own_post` | RUN-03, RUN-04 | Passed |
| IT-241 | `test_report_of_an_unknown_member_or_post` | RUN-03, RUN-04 | Passed |
| IT-242 | `test_invalid_reports_are_rejected[no-target]` | RUN-03, RUN-04 | Passed |
| IT-243 | `test_invalid_reports_are_rejected[unknown-reason]` | RUN-03, RUN-04 | Passed |
| IT-244 | `test_invalid_reports_are_rejected[long-details]` | RUN-03, RUN-04 | Passed |
| IT-245 | `test_invalid_reports_are_rejected[extra-field]` | RUN-03, RUN-04 | Passed |
| IT-246 | `test_report_saves_post_profile_and_messages_without_the_email` | RUN-03, RUN-04 | Passed |
| IT-247 | `test_member_report_without_a_chat_has_empty_messages_and_no_post` | RUN-03, RUN-04 | Passed |
| IT-248 | `test_report_evidence_includes_request_chat_without_a_match[PENDING]` | RUN-03, RUN-04 | Passed |
| IT-249 | `test_report_evidence_includes_request_chat_without_a_match[REJECTED]` | RUN-03, RUN-04 | Passed |
| IT-250 | `test_report_evidence_includes_request_chat_without_a_match[CANCELLED]` | RUN-03, RUN-04 | Passed |
| IT-251 | `test_evidence_outlives_the_end_of_day_deletion` | RUN-03, RUN-04 | Passed |
| IT-252 | `test_only_admins_read_evidence` | RUN-03, RUN-04 | Passed |
| IT-253 | `test_handling_a_report_deletes_its_evidence[dismiss]` | RUN-03, RUN-04 | Passed |
| IT-254 | `test_handling_a_report_deletes_its_evidence[suspend]` | RUN-03, RUN-04 | Passed |
| IT-255 | `test_admin_does_not_see_evidence_after_seven_days_even_before_the_job_ran` | RUN-03, RUN-04 | Passed |
| IT-256 | `test_report_without_evidence_still_works` | RUN-03, RUN-04 | Passed |
| IT-257 | `test_block_chat_deletion_and_rematch_do_not_change_the_saved_evidence` | RUN-03, RUN-04 | Passed |
| IT-258 | `test_admin_endpoints_are_for_administrators_only[get-/admin/reports-None]` | RUN-03, RUN-04 | Passed |
| IT-259 | `test_admin_endpoints_are_for_administrators_only[get-/admin/reports/1-None]` | RUN-03, RUN-04 | Passed |
| IT-260 | `test_admin_endpoints_are_for_administrators_only[post-/admin/reports/1/dismiss-None]` | RUN-03, RUN-04 | Passed |
| IT-261 | `test_admin_endpoints_are_for_administrators_only[post-/admin/reports/1/suspend-body3]` | RUN-03, RUN-04 | Passed |
| IT-262 | `test_admin_endpoints_are_for_administrators_only[post-/admin/users/1/suspend-body4]` | RUN-03, RUN-04 | Passed |
| IT-263 | `test_admin_endpoints_are_for_administrators_only[post-/admin/users/1/lift-suspension-None]` | RUN-03, RUN-04 | Passed |
| IT-264 | `test_admin_lists_open_reports_oldest_first` | RUN-03, RUN-04 | Passed |
| IT-265 | `test_the_report_list_needs_the_same_number_of_queries_for_every_length` | RUN-03, RUN-04 | Passed |
| IT-266 | `test_admin_sees_report_details_with_profile_and_earlier_reports` | RUN-03, RUN-04 | Passed |
| IT-267 | `test_report_of_a_deleted_post_keeps_its_member` | RUN-03, RUN-04 | Passed |
| IT-268 | `test_admin_dismisses_a_report` | RUN-03, RUN-04 | Passed |
| IT-269 | `test_suspend_a_reported_member_for_7_days` | RUN-03, RUN-04 | Passed |
| IT-270 | `test_suspension_of_1_day_ends_automatically` | RUN-03, RUN-04 | Passed |
| IT-271 | `test_permanent_suspension_does_not_end` | RUN-03, RUN-04 | Passed |
| IT-272 | `test_admin_lifts_a_suspension_early` | RUN-03, RUN-04 | Passed |
| IT-273 | `test_expired_suspension_cannot_be_lifted_again` | RUN-03, RUN-04 | Passed |
| IT-274 | `test_administrators_cannot_be_suspended` | RUN-03, RUN-04 | Passed |
| IT-275 | `test_invalid_suspension_is_rejected[body0]` | RUN-03, RUN-04 | Passed |
| IT-276 | `test_invalid_suspension_is_rejected[body1]` | RUN-03, RUN-04 | Passed |
| IT-277 | `test_invalid_suspension_is_rejected[body2]` | RUN-03, RUN-04 | Passed |
| IT-278 | `test_suspend_from_a_handled_report_is_refused` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_password_reset_api.py](../tests/integration/test_password_reset_api.py)

16 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-279 | `test_reset_sets_the_new_password` | RUN-03, RUN-04 | Passed |
| IT-280 | `test_reset_signs_out_every_device` | RUN-03, RUN-04 | Passed |
| IT-281 | `test_reset_lifts_the_login_lock` | RUN-03, RUN-04 | Passed |
| IT-282 | `test_request_reveals_nothing_and_sends_nothing[unknown]` | RUN-03, RUN-04 | Passed |
| IT-283 | `test_request_reveals_nothing_and_sends_nothing[unverified]` | RUN-03, RUN-04 | Passed |
| IT-284 | `test_request_reveals_nothing_and_sends_nothing[suspended]` | RUN-03, RUN-04 | Passed |
| IT-285 | `test_member_whose_suspension_ended_can_reset` | RUN-03, RUN-04 | Passed |
| IT-286 | `test_weak_new_password_is_refused_without_using_an_attempt` | RUN-03, RUN-04 | Passed |
| IT-287 | `test_wrong_code_is_rejected_and_the_password_stays` | RUN-03, RUN-04 | Passed |
| IT-288 | `test_code_is_rejected_after_5_wrong_attempts` | RUN-03, RUN-04 | Passed |
| IT-289 | `test_code_cannot_be_used_twice` | RUN-03, RUN-04 | Passed |
| IT-290 | `test_code_expires_after_10_minutes` | RUN-03, RUN-04 | Passed |
| IT-291 | `test_code_limits_of_verification_apply` | RUN-03, RUN-04 | Passed |
| IT-292 | `test_verification_code_of_an_unverified_account_cannot_reset` | RUN-03, RUN-04 | Passed |
| IT-293 | `test_email_service_down_answers_503` | RUN-03, RUN-04 | Passed |
| IT-294 | `test_reset_email_names_the_purpose` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_pg_support_postgresql.py](../tests/integration/test_pg_support_postgresql.py)

2 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-295 | `test_every_connection_of_the_test_engine_has_the_timeouts` | RUN-04 | Passed |
| IT-296 | `test_a_truncate_blocked_by_another_connection_fails_fast_instead_of_hanging` | RUN-04 | Passed |

### [tests/integration/test_postgresql_migration.py](../tests/integration/test_postgresql_migration.py)

1 case.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-297 | `test_request_chat_migration_on_postgresql` | RUN-05 | Passed |

### [tests/integration/test_postgresql_migration_head.py](../tests/integration/test_postgresql_migration_head.py)

10 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-298 | `test_the_history_has_exactly_one_head_and_no_gap` | RUN-03, RUN-05 | Passed |
| IT-299 | `test_upgrade_to_head_on_an_empty_database_builds_the_schema_of_the_models` | RUN-05 | Passed |
| IT-300 | `test_the_migrations_and_the_models_do_not_drift_apart` | RUN-05 | Passed |
| IT-301 | `test_every_revision_can_be_applied_one_at_a_time` | RUN-05 | Passed |
| IT-302 | `test_the_head_downgrades_to_the_request_chat_revision_and_back` | RUN-05 | Passed |
| IT-303 | `test_the_request_chat_migration_refuses_to_be_undone_and_changes_nothing` | RUN-05 | Passed |
| IT-304 | `test_the_older_migrations_can_be_undone_completely` | RUN-05 | Passed |
| IT-305 | `test_the_head_schema_has_the_login_failure_table_with_its_server_default_and_index` | RUN-05 | Passed |
| IT-306 | `test_the_venue_catalog_seed_is_idempotent` | RUN-05 | Passed |
| IT-307 | `test_the_whole_chain_renders_as_sql_without_a_connection_to_apply_it` | RUN-05 | Passed |

### [tests/integration/test_profile_api.py](../tests/integration/test_profile_api.py)

31 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-308 | `test_new_member_sees_the_registration_name_and_empty_fields` | RUN-03, RUN-04 | Passed |
| IT-309 | `test_profile_needs_a_token` | RUN-03, RUN-04 | Passed |
| IT-310 | `test_update_is_saved_and_shown_again` | RUN-03, RUN-04 | Passed |
| IT-311 | `test_only_the_sent_fields_change` | RUN-03, RUN-04 | Passed |
| IT-312 | `test_faculty_and_department_can_be_cleared[None]` | RUN-03, RUN-04 | Passed |
| IT-313 | `test_faculty_and_department_can_be_cleared[]` | RUN-03, RUN-04 | Passed |
| IT-314 | `test_values_are_trimmed_and_interests_deduplicated` | RUN-03, RUN-04 | Passed |
| IT-315 | `test_interests_and_preferences_can_be_emptied` | RUN-03, RUN-04 | Passed |
| IT-316 | `test_invalid_changes_are_rejected_and_nothing_is_saved[empty-name]` | RUN-03, RUN-04 | Passed |
| IT-317 | `test_invalid_changes_are_rejected_and_nothing_is_saved[blank-name]` | RUN-03, RUN-04 | Passed |
| IT-318 | `test_invalid_changes_are_rejected_and_nothing_is_saved[null-name]` | RUN-03, RUN-04 | Passed |
| IT-319 | `test_invalid_changes_are_rejected_and_nothing_is_saved[long-name]` | RUN-03, RUN-04 | Passed |
| IT-320 | `test_invalid_changes_are_rejected_and_nothing_is_saved[long-faculty]` | RUN-03, RUN-04 | Passed |
| IT-321 | `test_invalid_changes_are_rejected_and_nothing_is_saved[null-interests]` | RUN-03, RUN-04 | Passed |
| IT-322 | `test_invalid_changes_are_rejected_and_nothing_is_saved[empty-interest]` | RUN-03, RUN-04 | Passed |
| IT-323 | `test_invalid_changes_are_rejected_and_nothing_is_saved[long-interest]` | RUN-03, RUN-04 | Passed |
| IT-324 | `test_invalid_changes_are_rejected_and_nothing_is_saved[11-interests]` | RUN-03, RUN-04 | Passed |
| IT-325 | `test_invalid_changes_are_rejected_and_nothing_is_saved[interests-as-text]` | RUN-03, RUN-04 | Passed |
| IT-326 | `test_invalid_changes_are_rejected_and_nothing_is_saved[null-preferences]` | RUN-03, RUN-04 | Passed |
| IT-327 | `test_invalid_changes_are_rejected_and_nothing_is_saved[unknown-preference]` | RUN-03, RUN-04 | Passed |
| IT-328 | `test_invalid_changes_are_rejected_and_nothing_is_saved[email]` | RUN-03, RUN-04 | Passed |
| IT-329 | `test_invalid_changes_are_rejected_and_nothing_is_saved[role]` | RUN-03, RUN-04 | Passed |
| IT-330 | `test_unknown_category_is_rejected` | RUN-03, RUN-04 | Passed |
| IT-331 | `test_member_without_a_profile_row_can_create_one` | RUN-03, RUN-04 | Passed |
| IT-332 | `test_new_name_is_shown_at_login` | RUN-03, RUN-04 | Passed |
| IT-333 | `test_members_change_only_their_own_profile` | RUN-03, RUN-04 | Passed |
| IT-334 | `test_member_sees_another_members_profile_without_email` | RUN-03, RUN-04 | Passed |
| IT-335 | `test_unverified_or_suspended_members_are_not_shown[PENDING]` | RUN-03, RUN-04 | Passed |
| IT-336 | `test_unverified_or_suspended_members_are_not_shown[SUSPENDED]` | RUN-03, RUN-04 | Passed |
| IT-337 | `test_a_member_whose_suspension_is_over_is_shown_before_they_log_in_again` | RUN-03, RUN-04 | Passed |
| IT-338 | `test_unknown_member_is_not_found` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_registration_api.py](../tests/integration/test_registration_api.py)

41 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-339 | `test_register_creates_an_unverified_member_and_sends_a_code` | RUN-03, RUN-04 | Passed |
| IT-340 | `test_non_itu_address_is_rejected[zeynep@gmail.com]` | RUN-03, RUN-04 | Passed |
| IT-341 | `test_non_itu_address_is_rejected[zeynep@itu.edu.tr.evil.com]` | RUN-03, RUN-04 | Passed |
| IT-342 | `test_non_itu_address_is_rejected[zeynep@ogr.itu.edu.tr]` | RUN-03, RUN-04 | Passed |
| IT-343 | `test_non_itu_address_is_rejected[zeynep@ituedu.tr]` | RUN-03, RUN-04 | Passed |
| IT-344 | `test_non_itu_address_is_rejected[@itu.edu.tr]` | RUN-03, RUN-04 | Passed |
| IT-345 | `test_non_itu_address_is_rejected[zey nep@itu.edu.tr]` | RUN-03, RUN-04 | Passed |
| IT-346 | `test_non_itu_address_is_rejected[zeynep]` | RUN-03, RUN-04 | Passed |
| IT-347 | `test_weak_password_is_rejected[short]` | RUN-03, RUN-04 | Passed |
| IT-348 | `test_weak_password_is_rejected[no-digit]` | RUN-03, RUN-04 | Passed |
| IT-349 | `test_weak_password_is_rejected[no-letter]` | RUN-03, RUN-04 | Passed |
| IT-350 | `test_weak_password_is_rejected[spaces-and-digit]` | RUN-03, RUN-04 | Passed |
| IT-351 | `test_weak_password_is_rejected[over-72-bytes]` | RUN-03, RUN-04 | Passed |
| IT-352 | `test_password_rule_accepts_non_ascii_letters` | RUN-03, RUN-04 | Passed |
| IT-353 | `test_nobody_can_register_as_administrator` | RUN-03, RUN-04 | Passed |
| IT-354 | `test_display_name_is_required` | RUN-03, RUN-04 | Passed |
| IT-355 | `test_registered_address_cannot_register_again` | RUN-03, RUN-04 | Passed |
| IT-356 | `test_unverified_account_cannot_log_in` | RUN-03, RUN-04 | Passed |
| IT-357 | `test_registering_an_unverified_address_again_replaces_the_password` | RUN-03, RUN-04 | Passed |
| IT-358 | `test_a_stranger_cannot_take_over_an_unverified_address[same-code]` | RUN-03, RUN-04 | Passed |
| IT-359 | `test_a_stranger_cannot_take_over_an_unverified_address[new-code]` | RUN-03, RUN-04 | Passed |
| IT-360 | `test_a_registration_that_meets_a_verification_does_not_change_the_password` | RUN-03, RUN-04 | Passed |
| IT-361 | `test_verification_needs_the_password` | RUN-03, RUN-04 | Passed |
| IT-362 | `test_correct_code_activates_the_account_and_signs_in` | RUN-03, RUN-04 | Passed |
| IT-363 | `test_code_works_with_spaces_and_any_email_case` | RUN-03, RUN-04 | Passed |
| IT-364 | `test_code_cannot_be_used_twice` | RUN-03, RUN-04 | Passed |
| IT-365 | `test_wrong_code_is_rejected` | RUN-03, RUN-04 | Passed |
| IT-366 | `test_code_for_an_address_without_a_code_is_rejected[zeynep@itu.edu.tr]` | RUN-03, RUN-04 | Passed |
| IT-367 | `test_code_for_an_address_without_a_code_is_rejected[nobody@itu.edu.tr]` | RUN-03, RUN-04 | Passed |
| IT-368 | `test_code_is_rejected_after_5_wrong_attempts` | RUN-03, RUN-04 | Passed |
| IT-369 | `test_code_still_works_after_4_wrong_attempts` | RUN-03, RUN-04 | Passed |
| IT-370 | `test_code_older_than_10_minutes_is_rejected` | RUN-03, RUN-04 | Passed |
| IT-371 | `test_code_expires_exactly_after_10_minutes` | RUN-03, RUN-04 | Passed |
| IT-372 | `test_new_code_makes_the_old_one_invalid` | RUN-03, RUN-04 | Passed |
| IT-373 | `test_code_is_not_stored_in_plain_text` | RUN-03, RUN-04 | Passed |
| IT-374 | `test_second_code_within_a_minute_is_refused` | RUN-03, RUN-04 | Passed |
| IT-375 | `test_new_code_after_a_minute_is_sent` | RUN-03, RUN-04 | Passed |
| IT-376 | `test_at_most_5_codes_an_hour` | RUN-03, RUN-04 | Passed |
| IT-377 | `test_resend_reveals_nothing_about_other_addresses[unknown]` | RUN-03, RUN-04 | Passed |
| IT-378 | `test_resend_reveals_nothing_about_other_addresses[verified]` | RUN-03, RUN-04 | Passed |
| IT-379 | `test_account_is_kept_when_the_email_cannot_be_sent` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_request_chat_lifecycle.py](../tests/integration/test_request_chat_lifecycle.py)

2 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-380 | `test_pending_rejected_retry_and_sent_chat_ids` | RUN-03, RUN-04 | Passed |
| IT-381 | `test_matched_request_keeps_activity_details_for_both_members` | RUN-03, RUN-04 | Passed |

### [tests/integration/test_scan_findings.py](../tests/integration/test_scan_findings.py)

17 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-382 | `test_connecting_to_a_read_only_chat_says_so_at_once` | RUN-03, RUN-04 | Passed |
| IT-383 | `test_a_message_with_a_nul_character_is_refused` | RUN-03, RUN-04 | Passed |
| IT-384 | `test_a_second_suspension_never_shortens_the_first[PERMANENT-1_DAY-None]` | RUN-03, RUN-04 | Passed |
| IT-385 | `test_a_second_suspension_never_shortens_the_first[7_DAYS-1_DAY-7]` | RUN-03, RUN-04 | Passed |
| IT-386 | `test_a_second_suspension_never_shortens_the_first[1_DAY-7_DAYS-7]` | RUN-03, RUN-04 | Passed |
| IT-387 | `test_a_second_suspension_never_shortens_the_first[1_DAY-PERMANENT-None]` | RUN-03, RUN-04 | Passed |
| IT-388 | `test_a_new_suspension_after_an_ended_one_has_its_own_length` | RUN-03, RUN-04 | Passed |
| IT-389 | `test_an_ended_suspension_is_not_shown_to_the_administrator` | RUN-03, RUN-04 | Passed |
| IT-390 | `test_register_does_not_promise_a_code_it_cannot_send` | RUN-03, RUN-04 | Passed |
| IT-391 | `test_a_request_for_an_ended_activity_can_only_be_declined` | RUN-03, RUN-04 | Passed |
| IT-392 | `test_the_inbox_holds_the_requests_of_every_own_post` | RUN-03, RUN-04 | Passed |
| IT-393 | `test_a_match_without_an_accepted_request_does_not_stop_a_deletion[delete_post]` | RUN-03, RUN-04 | Passed |
| IT-394 | `test_a_match_without_an_accepted_request_does_not_stop_a_deletion[delete_account]` | RUN-03, RUN-04 | Passed |
| IT-395 | `test_a_match_without_an_accepted_request_does_not_stop_a_deletion[suspend]` | RUN-03, RUN-04 | Passed |
| IT-396 | `test_a_time_with_a_utc_offset_is_refused[start_time]` | RUN-03, RUN-04 | Passed |
| IT-397 | `test_a_time_with_a_utc_offset_is_refused[end_time]` | RUN-03, RUN-04 | Passed |
| IT-398 | `test_a_value_the_database_refuses_is_a_422` | RUN-03, RUN-04 | Passed |

### [tests/e2e/test_e2e_end_of_day.py](../tests/e2e/test_e2e_end_of_day.py)

2 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-399 | `test_2359_deletes_the_days_activities_and_keeps_later_days_and_open_reports` | RUN-03, RUN-04 | Passed |
| IT-400 | `test_a_missed_2359_run_is_made_up_when_the_server_starts_again` | RUN-03, RUN-04 | Passed |

### [tests/e2e/test_e2e_known_gaps.py](../tests/e2e/test_e2e_known_gaps.py)

6 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-401 | `test_e2e_d1_deleting_an_account_with_an_open_report_keeps_the_report` | RUN-03, RUN-04 | Passed |
| IT-402 | `test_e2e_d3_the_sixth_failed_login_locks_the_account_for_15_minutes` | RUN-03, RUN-04 | Passed |
| IT-403 | `test_e2e_d4_more_than_100_requests_a_minute_get_429` | RUN-03, RUN-04 | Passed |
| IT-404 | `test_e2e_d5_a_member_can_reset_a_forgotten_password` | RUN-03, RUN-04 | Passed |
| IT-405 | `test_e2e_d6_the_first_administrator_can_be_created_with_a_server_command` | RUN-03, RUN-04 | Passed |
| IT-406 | `test_e2e_d6_the_command_runs_as_a_process_against_postgresql` | RUN-04 | Passed |

### [tests/e2e/test_e2e_main_journey.py](../tests/e2e/test_e2e_main_journey.py)

1 case.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-407 | `test_register_post_request_match_chat_report_end_of_day` | RUN-03, RUN-04 | Passed |

### [tests/e2e/test_e2e_pg_concurrency.py](../tests/e2e/test_e2e_pg_concurrency.py)

5 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-408 | `test_two_accepts_wait_for_the_post_lock_and_then_make_exactly_one_match` | RUN-04 | Passed |
| IT-409 | `test_two_identical_requests_wait_for_the_post_lock_and_then_make_one_request` | RUN-04 | Passed |
| IT-410 | `test_two_overlapping_posts_at_once_make_exactly_one_post` | RUN-04 | Passed |
| IT-411 | `test_a_login_while_another_is_in_progress_answers_429_at_once_and_counts_nothing` | RUN-04 | Passed |
| IT-412 | `test_wrong_passwords_sent_at_once_cannot_try_more_than_the_limit` | RUN-04 | Passed |

### [tests/e2e/test_e2e_report_evidence.py](../tests/e2e/test_e2e_report_evidence.py)

4 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-413 | `test_open_report_keeps_its_evidence_after_the_day_ends_for_at_most_seven_days` | RUN-03, RUN-04 | Passed |
| IT-414 | `test_evidence_is_a_snapshot_that_later_changes_do_not_alter` | RUN-03, RUN-04 | Passed |
| IT-415 | `test_handled_report_deletes_its_evidence_at_once[dismiss]` | RUN-03, RUN-04 | Passed |
| IT-416 | `test_handled_report_deletes_its_evidence_at_once[suspend]` | RUN-03, RUN-04 | Passed |

### [tests/e2e/test_e2e_request_lifecycle.py](../tests/e2e/test_e2e_request_lifecycle.py)

3 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-417 | `test_pending_chat_rejection_new_request_and_withdrawal` | RUN-03, RUN-04 | Passed |
| IT-418 | `test_cancelled_match_reopens_the_post_and_makes_the_chat_read_only` | RUN-03, RUN-04 | Passed |
| IT-419 | `test_deleting_posts_removes_their_requests_and_chats` | RUN-03, RUN-04 | Passed |

### [tests/e2e/test_e2e_safety.py](../tests/e2e/test_e2e_safety.py)

3 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| IT-420 | `test_blocking_mid_conversation_cleans_up_both_sides_without_telling_the_blocked_member` | RUN-03, RUN-04 | Passed |
| IT-421 | `test_report_to_suspension_ends_sessions_cancels_matches_and_ends_on_time` | RUN-03, RUN-04 | Passed |
| IT-422 | `test_account_deletion_removes_the_member_and_cancels_the_match` | RUN-03, RUN-04 | Passed |

---

## Appendix C — Security and Staging Tests

SEC-76 and SEC-77 are manual and are described in Section 3.1 of the Test Specification. The staging tests were skipped in every run because they need staging accounts.

### [tests/security/test_security_access.py](../tests/security/test_security_access.py)

1 case.

| ID | Test | Run | Status |
|---|---|---|---|
| SEC-01 | `test_the_post_owner_cannot_withdraw_a_request` | RUN-06 | Passed |

### [tests/security/test_security_input_validation.py](../tests/security/test_security_input_validation.py)

3 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| SEC-02 | `test_server_owned_post_fields_cannot_be_set_by_the_client` | RUN-06 | Passed |
| SEC-03 | `test_server_owned_request_fields_and_sql_text_are_harmless` | RUN-06 | Passed |
| SEC-04 | `test_an_oversized_chat_frame_is_refused_and_not_stored` | RUN-06 | Passed |

### [tests/security/test_security_route_authorization.py](../tests/security/test_security_route_authorization.py)

69 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| SEC-05 | `test_the_route_list_is_complete_enough_to_be_meaningful` | RUN-06 | Passed |
| SEC-06 | `test_route_rejects_a_missing_token[DELETE-/activities/{activity_id}]` | RUN-06 | Passed |
| SEC-07 | `test_route_rejects_a_missing_token[DELETE-/blocks/{user_id}]` | RUN-06 | Passed |
| SEC-08 | `test_route_rejects_a_missing_token[DELETE-/notifications/device-tokens/{token}]` | RUN-06 | Passed |
| SEC-09 | `test_route_rejects_a_missing_token[DELETE-/requests/{request_id}]` | RUN-06 | Passed |
| SEC-10 | `test_route_rejects_a_missing_token[DELETE-/users/me]` | RUN-06 | Passed |
| SEC-11 | `test_route_rejects_a_missing_token[GET-/activities]` | RUN-06 | Passed |
| SEC-12 | `test_route_rejects_a_missing_token[GET-/activities/mine]` | RUN-06 | Passed |
| SEC-13 | `test_route_rejects_a_missing_token[GET-/activities/{activity_id}]` | RUN-06 | Passed |
| SEC-14 | `test_route_rejects_a_missing_token[GET-/activities/{activity_id}/requests]` | RUN-06 | Passed |
| SEC-15 | `test_route_rejects_a_missing_token[GET-/admin/reports]` | RUN-06 | Passed |
| SEC-16 | `test_route_rejects_a_missing_token[GET-/admin/reports/{report_id}]` | RUN-06 | Passed |
| SEC-17 | `test_route_rejects_a_missing_token[GET-/auth/me]` | RUN-06 | Passed |
| SEC-18 | `test_route_rejects_a_missing_token[GET-/blocks]` | RUN-06 | Passed |
| SEC-19 | `test_route_rejects_a_missing_token[GET-/chats/{chat_id}]` | RUN-06 | Passed |
| SEC-20 | `test_route_rejects_a_missing_token[GET-/chats/{chat_id}/messages]` | RUN-06 | Passed |
| SEC-21 | `test_route_rejects_a_missing_token[GET-/requests/incoming]` | RUN-06 | Passed |
| SEC-22 | `test_route_rejects_a_missing_token[GET-/requests/sent]` | RUN-06 | Passed |
| SEC-23 | `test_route_rejects_a_missing_token[GET-/users/me/profile]` | RUN-06 | Passed |
| SEC-24 | `test_route_rejects_a_missing_token[GET-/users/{user_id}/profile]` | RUN-06 | Passed |
| SEC-25 | `test_route_rejects_a_missing_token[PATCH-/activities/{activity_id}]` | RUN-06 | Passed |
| SEC-26 | `test_route_rejects_a_missing_token[PATCH-/users/me/profile]` | RUN-06 | Passed |
| SEC-27 | `test_route_rejects_a_missing_token[POST-/activities]` | RUN-06 | Passed |
| SEC-28 | `test_route_rejects_a_missing_token[POST-/activities/{activity_id}/requests]` | RUN-06 | Passed |
| SEC-29 | `test_route_rejects_a_missing_token[POST-/admin/reports/{report_id}/dismiss]` | RUN-06 | Passed |
| SEC-30 | `test_route_rejects_a_missing_token[POST-/admin/reports/{report_id}/suspend]` | RUN-06 | Passed |
| SEC-31 | `test_route_rejects_a_missing_token[POST-/admin/users/{user_id}/lift-suspension]` | RUN-06 | Passed |
| SEC-32 | `test_route_rejects_a_missing_token[POST-/admin/users/{user_id}/suspend]` | RUN-06 | Passed |
| SEC-33 | `test_route_rejects_a_missing_token[POST-/blocks]` | RUN-06 | Passed |
| SEC-34 | `test_route_rejects_a_missing_token[POST-/matches/{match_id}/cancel]` | RUN-06 | Passed |
| SEC-35 | `test_route_rejects_a_missing_token[POST-/notifications/device-tokens]` | RUN-06 | Passed |
| SEC-36 | `test_route_rejects_a_missing_token[POST-/notifications/test]` | RUN-06 | Passed |
| SEC-37 | `test_route_rejects_a_missing_token[POST-/reports]` | RUN-06 | Passed |
| SEC-38 | `test_route_rejects_a_missing_token[POST-/requests/{request_id}/accept]` | RUN-06 | Passed |
| SEC-39 | `test_route_rejects_a_missing_token[POST-/requests/{request_id}/reject]` | RUN-06 | Passed |
| SEC-40 | `test_route_rejects_a_forged_token[DELETE-/activities/{activity_id}]` | RUN-06 | Passed |
| SEC-41 | `test_route_rejects_a_forged_token[DELETE-/blocks/{user_id}]` | RUN-06 | Passed |
| SEC-42 | `test_route_rejects_a_forged_token[DELETE-/notifications/device-tokens/{token}]` | RUN-06 | Passed |
| SEC-43 | `test_route_rejects_a_forged_token[DELETE-/requests/{request_id}]` | RUN-06 | Passed |
| SEC-44 | `test_route_rejects_a_forged_token[DELETE-/users/me]` | RUN-06 | Passed |
| SEC-45 | `test_route_rejects_a_forged_token[GET-/activities]` | RUN-06 | Passed |
| SEC-46 | `test_route_rejects_a_forged_token[GET-/activities/mine]` | RUN-06 | Passed |
| SEC-47 | `test_route_rejects_a_forged_token[GET-/activities/{activity_id}]` | RUN-06 | Passed |
| SEC-48 | `test_route_rejects_a_forged_token[GET-/activities/{activity_id}/requests]` | RUN-06 | Passed |
| SEC-49 | `test_route_rejects_a_forged_token[GET-/admin/reports]` | RUN-06 | Passed |
| SEC-50 | `test_route_rejects_a_forged_token[GET-/admin/reports/{report_id}]` | RUN-06 | Passed |
| SEC-51 | `test_route_rejects_a_forged_token[GET-/auth/me]` | RUN-06 | Passed |
| SEC-52 | `test_route_rejects_a_forged_token[GET-/blocks]` | RUN-06 | Passed |
| SEC-53 | `test_route_rejects_a_forged_token[GET-/chats/{chat_id}]` | RUN-06 | Passed |
| SEC-54 | `test_route_rejects_a_forged_token[GET-/chats/{chat_id}/messages]` | RUN-06 | Passed |
| SEC-55 | `test_route_rejects_a_forged_token[GET-/requests/incoming]` | RUN-06 | Passed |
| SEC-56 | `test_route_rejects_a_forged_token[GET-/requests/sent]` | RUN-06 | Passed |
| SEC-57 | `test_route_rejects_a_forged_token[GET-/users/me/profile]` | RUN-06 | Passed |
| SEC-58 | `test_route_rejects_a_forged_token[GET-/users/{user_id}/profile]` | RUN-06 | Passed |
| SEC-59 | `test_route_rejects_a_forged_token[PATCH-/activities/{activity_id}]` | RUN-06 | Passed |
| SEC-60 | `test_route_rejects_a_forged_token[PATCH-/users/me/profile]` | RUN-06 | Passed |
| SEC-61 | `test_route_rejects_a_forged_token[POST-/activities]` | RUN-06 | Passed |
| SEC-62 | `test_route_rejects_a_forged_token[POST-/activities/{activity_id}/requests]` | RUN-06 | Passed |
| SEC-63 | `test_route_rejects_a_forged_token[POST-/admin/reports/{report_id}/dismiss]` | RUN-06 | Passed |
| SEC-64 | `test_route_rejects_a_forged_token[POST-/admin/reports/{report_id}/suspend]` | RUN-06 | Passed |
| SEC-65 | `test_route_rejects_a_forged_token[POST-/admin/users/{user_id}/lift-suspension]` | RUN-06 | Passed |
| SEC-66 | `test_route_rejects_a_forged_token[POST-/admin/users/{user_id}/suspend]` | RUN-06 | Passed |
| SEC-67 | `test_route_rejects_a_forged_token[POST-/blocks]` | RUN-06 | Passed |
| SEC-68 | `test_route_rejects_a_forged_token[POST-/matches/{match_id}/cancel]` | RUN-06 | Passed |
| SEC-69 | `test_route_rejects_a_forged_token[POST-/notifications/device-tokens]` | RUN-06 | Passed |
| SEC-70 | `test_route_rejects_a_forged_token[POST-/notifications/test]` | RUN-06 | Passed |
| SEC-71 | `test_route_rejects_a_forged_token[POST-/reports]` | RUN-06 | Passed |
| SEC-72 | `test_route_rejects_a_forged_token[POST-/requests/{request_id}/accept]` | RUN-06 | Passed |
| SEC-73 | `test_route_rejects_a_forged_token[POST-/requests/{request_id}/reject]` | RUN-06 | Passed |

### [tests/security/test_security_secrets.py](../tests/security/test_security_secrets.py)

2 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| SEC-74 | `test_the_default_password_hash_cost_is_12` | RUN-06 | Passed |
| SEC-75 | `test_passwords_and_tokens_are_not_logged` | RUN-06 | Passed |

### [tests/staging/test_staging_flow.py](../tests/staging/test_staging_flow.py)

14 cases.

| ID | Test | Run | Status |
|---|---|---|---|
| STG-01 | `test_stg_01_the_server_answers_health_and_root` | RUN-10 | Passed |
| STG-02 | `test_stg_02_protected_endpoints_refuse_anonymous_callers` | RUN-10 | Passed |
| STG-03 | `test_stg_03_login_me_and_refresh` | RUN-10 | Passed |
| STG-04 | `test_stg_04_the_venue_catalog_is_seeded_for_the_three_categories` | RUN-10 | Passed |
| STG-05 | `test_stg_05_main_flow_post_request_chat_accept_cancel_delete` | RUN-10 | Passed |
| STG-06 | `test_stg_06_two_simultaneous_accepts_make_exactly_one_match` | RUN-10 | Passed |
| STG-07 | `test_stg_07_two_simultaneous_requests_from_one_member_make_one_request` | RUN-10 | Passed |
| STG-08 | `test_stg_08_block_hides_posts_declines_requests_and_unblock_restores_visibility` | RUN-10 | Passed |
| STG-09 | `test_stg_09_report_review_and_dismissal_delete_the_evidence` | Manual | Passed |
| STG-10 | `test_stg_10_registration_with_a_real_e_mail_code` | Manual | Passed |
| STG-11 | `test_stg_11_the_sixth_failed_login_locks_the_account` | Manual | Passed |
| STG-12 | `test_stg_12_profile_can_be_read_changed_restored_and_a_member_profile_has_no_address` | RUN-10 | Passed |
| STG-13 | `test_stg_13_logout_ends_the_session_of_that_device_only` | RUN-10 | Passed |
| STG-14 | `test_stg_14_a_device_token_can_be_registered_and_removed` | RUN-10 | Passed |

---

## Appendix D — Black Box Results and Evidence

The expected results are in Section 2.3.2 of the Test Specification. RUN-07 and RUN-08 are in Appendix E. A UNIT or IT ID here means that this test performs the action and checks the result.

| ID | Flow | Actual result | Status | Evidence |
|---|---|---|---|---|
| BB-001 | UC-01, main | As expected | Passed | IT-339, IT-362, UNIT-283, UNIT-287 |
| BB-002 | UC-01, A1 | As expected | Passed | IT-340–351, UNIT-280, UNIT-282 |
| BB-003 | UC-01, A2 | As expected | Passed | IT-355, UNIT-285 |
| BB-004 | UC-01, A3 | As expected | Passed | IT-365, IT-368, UNIT-290, UNIT-292 |
| BB-005 | UC-01, A4 | As expected | Passed | IT-370, IT-371, UNIT-291 |
| BB-006 | UC-01, A5 | As expected | Passed | IT-374, IT-376, UNIT-293 |
| BB-007 | UC-01, E1 | As expected | Passed | IT-379, UNIT-284 |
| BB-008 | UC-02, main | As expected | Passed | IT-079, UNIT-295, UNIT-304 |
| BB-009 | UC-02, A1 | As expected | Passed | IT-081, UNIT-296 |
| BB-010 | UC-02, A2 | As expected | Passed | IT-082, UNIT-298 |
| BB-011 | UC-02, A3 | Refused, but neither the API nor the app gives the end date | Failed | IT-083, UNIT-299, RUN-07 |
| BB-012 | UC-02, A4 | As expected | Passed | IT-099, UNIT-279, UNIT-574 |
| BB-013 | UC-02, A5 | As expected | Passed | IT-214, IT-217, UNIT-202 |
| BB-014 | UC-02, A6 | As expected | Passed | UNIT-201 |
| BB-015 | UC-02, E1 | As expected | Passed | UNIT-300, RUN-08 |
| BB-016 | UC-03, main | As expected | Passed | IT-310, UNIT-577 |
| BB-017 | UC-03, A1 | As expected | Passed | IT-316, IT-317, UNIT-579 |
| BB-018 | UC-03, A2 | As expected | Passed | RUN-08 |
| BB-019 | UC-03, A3 | As expected | Passed | RUN-08 |
| BB-020 | UC-03, E1 | As expected | Passed | RUN-08 |
| BB-021 | UC-04, main | As expected | Passed | IT-013, IT-407, UNIT-392, UNIT-543 |
| BB-022 | UC-04, A1 | As expected | Passed | IT-021–026, UNIT-396–399 |
| BB-023 | UC-04, A2 | Refused, and the API names the other post, but the app shows a general message | Failed | IT-028, IT-050, UNIT-546 |
| BB-024 | UC-04, A3 | The app has no confirmation | Blocked | Code inspection |
| BB-025 | UC-04, E1 | As expected | Passed | RUN-08 |
| BB-026 | UC-05, main | As expected | Passed | IT-033, IT-037, UNIT-537, UNIT-550 |
| BB-027 | UC-05, A1 | As expected | Passed | IT-047, IT-419, UNIT-551 |
| BB-028 | UC-05, A2 | As expected | Passed | IT-044, IT-227, UNIT-552, UNIT-553 |
| BB-029 | UC-05, A3 | As expected | Passed | IT-040, UNIT-544 |
| BB-030 | UC-05, E1 | As expected | Passed | RUN-08 |
| BB-031 | UC-06, main | As expected | Passed | IT-052, IT-053, IT-056, UNIT-406, UNIT-408 |
| BB-032 | UC-06, A1 | As expected | Passed | UNIT-229 |
| BB-033 | UC-06, A2 | As expected | Passed | UNIT-229 |
| BB-034 | UC-06, E1 | As expected | Passed | UNIT-409 |
| BB-035 | UC-07, main | As expected | Passed | IT-189, IT-407, UNIT-411 |
| BB-036 | UC-07, A1 | As expected | Passed | IT-195, IT-409, UNIT-412 |
| BB-037 | UC-07, A2 | As expected | Passed | IT-190, IT-191, UNIT-413 |
| BB-038 | UC-07, A3 | As expected | Passed | IT-417, UNIT-437 |
| BB-039 | UC-07, E1 | As expected | Passed | IT-199 |
| BB-040 | UC-08, main | As expected | Passed | IT-203, IT-407, IT-408, UNIT-431 |
| BB-041 | UC-08, A1 | As expected | Passed | IT-166, IT-211, UNIT-432 |
| BB-042 | UC-08, A2 | As expected | Passed | IT-149, UNIT-428 |
| BB-043 | UC-08, E1 | As expected | Passed | IT-208, IT-209, UNIT-351, UNIT-433 |
| BB-044 | UC-09, main | As expected | Passed | IT-117, IT-118, IT-144, UNIT-374 |
| BB-045 | UC-09, A1 | As expected | Passed | IT-151, UNIT-379, UNIT-390 |
| BB-046 | UC-09, A2 | The chat has no such action; it exists on the member profile | Blocked | Code inspection |
| BB-047 | UC-09, A3 | The chat has no such action; it exists in Requests | Blocked | Code inspection |
| BB-048 | UC-09, A4 | FR-33 (Could) is not implemented | Blocked | Code inspection |
| BB-049 | UC-09, A5 | As expected | Passed | IT-146, IT-399, UNIT-377 |
| BB-050 | UC-09, E1 | As expected | Passed | IT-143, UNIT-360, UNIT-381 |
| BB-051 | UC-10, main | As expected | Passed | UNIT-516–519, UNIT-529, UNIT-593 |
| BB-052 | UC-10, A1 | The tap is dropped; Home opens after the login | Failed | UNIT-594 |
| BB-053 | UC-10, A2 | "This activity has ended" is shown with a button to Home | Passed | UNIT-378 |
| BB-054 | UC-10, E1 | As expected | Passed | UNIT-526 |
| BB-055 | UC-11, main | The block works, but the confirmation does not say that requests and a match end | Failed | IT-231–233, IT-235, UNIT-464 |
| BB-056 | UC-11, A1 | The app has no combined action | Blocked | Code inspection |
| BB-057 | UC-11, A2 | As expected | Passed | UNIT-465 |
| BB-058 | UC-11, A3 | As expected | Passed | IT-228, IT-234, UNIT-466 |
| BB-059 | UC-11, E1 | As expected | Passed | RUN-08 |
| BB-060 | UC-12, main | As expected | Passed | IT-238, IT-239, IT-246, UNIT-470, UNIT-471 |
| BB-061 | UC-12, A1 | As expected | Passed | UNIT-507, RUN-07 |
| BB-062 | UC-12, A2 | As expected | Passed | IT-257 |
| BB-063 | UC-12, E1 | As expected | Passed | UNIT-473 |
| BB-064 | UC-13, main | As expected | Passed | IT-264, IT-266, IT-269, IT-421, UNIT-477 |
| BB-065 | UC-13, A1 | As expected | Passed | IT-253, IT-268, UNIT-489 |
| BB-066 | UC-13, A2 | As expected | Passed | IT-272, UNIT-486 |
| BB-067 | UC-13, A3 | As expected | Passed | IT-270, IT-421 |
| BB-068 | UC-13, A4 | FR-32 (Could) is not implemented | Blocked | Code inspection |
| BB-069 | UC-13, E1 | As expected | Passed | IT-258, UNIT-475 |
| BB-070 | UC-14, main | As expected | Passed | IT-399, UNIT-047, UNIT-048, UNIT-052 |
| BB-071 | UC-14, A1 | As expected | Passed | UNIT-046 |
| BB-072 | UC-14, E1 | Deleted at start, as a background task beside the first requests | Passed | IT-400, UNIT-049, UNIT-059 |
| BB-073 | UC-14, E2 | As expected | Passed | UNIT-056 |
| BB-074 | UC-15, main | The password is changed, but all sessions end and the app returns to the login | Failed | IT-279, IT-280, UNIT-212 |
| BB-075 | UC-15, A1 | As expected | Passed | IT-287, IT-288, IT-290, UNIT-211 |
| BB-076 | UC-15, A2 | As expected | Passed | IT-286, UNIT-210 |
| BB-077 | UC-15, A3 | As expected | Passed | IT-282, IT-283, UNIT-197 |
| BB-078 | UC-15, E1 | As expected | Passed | IT-293 |
| BB-079 | UC-16, main | As expected; the app opens Welcome, which leads to registration | Passed | IT-001, IT-002, IT-422, UNIT-217 |
| BB-080 | UC-16, A1 | As expected | Passed | IT-003, UNIT-216 |
| BB-081 | UC-16, A2 | As expected | Passed | RUN-08 |
| BB-082 | UC-16, E1 | Rolled back completely, so the account stays usable until the retry | Passed | RUN-08 |
| BB-083 | UC-17, main | As expected | Passed | IT-224, IT-225, IT-418, UNIT-440 |
| BB-084 | UC-17, A1 | As expected | Passed | IT-417, UNIT-437 |
| BB-085 | UC-17, A2 | As expected | Passed | IT-226, UNIT-443, UNIT-444, RUN-07 |
| BB-086 | UC-17, E1 | As expected | Passed | RUN-08 |
| BB-087 | UC-01 | As expected | Passed | RUN-07 |
| BB-088 | UC-01 | As expected | Passed | RUN-07 |
| BB-089 | UC-01 | As expected | Passed | IT-353 |
| BB-090 | UC-01 | As expected | Passed | IT-369, IT-371 |
| BB-091 | UC-02 | As expected | Passed | IT-215 |
| BB-092 | UC-03 | As expected | Passed | RUN-07 |
| BB-093 | UC-04 | As expected | Passed | IT-017–020 |
| BB-094 | UC-04 | As expected | Passed | RUN-07 |
| BB-095 | UC-04 | As expected | Passed | IT-029 |
| BB-096 | UC-04 | As expected | Passed | RUN-07 |
| BB-097 | UC-06 | As expected | Passed | RUN-07 |
| BB-098 | UC-06 | As expected | Passed | RUN-07 |
| BB-099 | UC-07 | As expected | Passed | RUN-07 |
| BB-100 | UC-09 | As expected | Passed | IT-133–141 |
| BB-101 | UC-12 | As expected | Passed | RUN-07 |
| BB-102 | UC-13 | As expected | Passed | IT-275–277 |
| BB-103 | UC-17 | As expected | Passed | RUN-07 |
| BB-104 | All | As expected | Passed | RUN-07 |

---

## Appendix E — Boundary Values and Supplementary Checks

These checks give evidence for BB cases that no repository test covers. They ran locally on 2026-12-23 on `fa2d741` and are not counted as separate tests.

### E.1 RUN-07: boundary values

Requests were sent to the API with the FastAPI test client and SQLite. All other fields were valid.

| BB case | Input | Observed answer |
|---|---|---|
| BB-087 | Password of 7 characters | `400 WEAK_PASSWORD` |
| BB-087 | Password of 8 characters | `201` |
| BB-087 | Password of 72 bytes | `201` |
| BB-087 | Password of 73 bytes | `400 WEAK_PASSWORD` |
| BB-088 | Display name of 1 and of 150 characters | `201`, `201` |
| BB-088 | Display name of 151 characters | `422 VALIDATION_ERROR` |
| BB-096 | Note of 300 characters | `201` |
| BB-096 | Note of 301 characters | `422 VALIDATION_ERROR` |
| BB-094 | Window 20:00–20:01 | `201` |
| BB-094 | Window 15:00–15:00 | `422 INVALID_WINDOW` |
| BB-094 | Window 22:00–23:59 | `201` |
| BB-094 | Window 21:00–24:00 | `422 VALIDATION_ERROR` |
| BB-099 | Request message of 0 characters | `422 VALIDATION_ERROR` |
| BB-099 | Request message of 1 and of 1,000 characters | `201`, `201` |
| BB-099 | Request message of 1,001 characters | `422 VALIDATION_ERROR` |
| BB-092 | 10 interests; 11 interests | `200`; `422 VALIDATION_ERROR` |
| BB-092 | Interest of 30 characters; of 31 | `200`; `422 VALIDATION_ERROR` |
| BB-101 | Report details of 1,000 characters; of 1,001 | `201`; `422 VALIDATION_ERROR` |
| BB-061 | Report without a reason | `422 VALIDATION_ERROR` |
| BB-098 | Feed with 20 posts | 20 items, `has_more` false |
| BB-098 | Feed with 21 posts | 20 items, `has_more` true |
| BB-097 | `from=0&to=1`; `from=23&to=24` | `200`; `200` |
| BB-097 | `from=24`; `to=0`; `to=25` | `422 VALIDATION_ERROR` for each |
| BB-097 | `from=18&to=18` | `422 INVALID_HOUR_RANGE` |
| BB-104 | 100th request in a minute | `200` |
| BB-104 | 101st request in a minute | `429 RATE_LIMITED`, `Retry-After: 59` |
| BB-103 | Cancel a match 1 minute before the start | `204` |
| BB-103, BB-085 | Cancel a match exactly at the start | `409 ACTIVITY_STARTED` |
| BB-011 | Log in while suspended for 7 days | `403 ACCOUNT_SUSPENDED`, "This account is suspended." |

The same script measured the feed with 500 open posts (60 sequential calls each, SQLite, no network):

| Feed request | Median | 95th percentile | Maximum |
|---|---:|---:|---:|
| Without filters | 18.6 ms | 26.6 ms | 39.4 ms |
| Library, 09:00–18:00 | 21.7 ms | 28.6 ms | 33.9 ms |

### E.2 RUN-08: supplementary checks

| BB case | Check | Result |
|---|---|---|
| BB-015 | Typed e-mail address kept without a connection | Passed |
| BB-018 | Leaving the edit form discards the changes | Passed |
| BB-019 | Profile leads to the account deletion | Passed |
| BB-020 | Profile values kept when saving fails | Passed |
| BB-025 | Post details kept when publishing fails | Passed |
| BB-030 | Owner informed when an edit fails | Passed |
| BB-059 | Member informed when a block fails | Passed |
| BB-081 | Account kept after a cancel | Passed |
| BB-082 | Failed deletion changes nothing; the retry completes | Passed |
| BB-086 | Cancellation valid when push fails | Passed |

To repeat the checks, save the first listing as a `.test.tsx` file in `tests/unit/mobile/` and run Jest, and save the second one as a `test_*.py` file in `tests/integration/` and run Pytest.

```tsx
import { act, fireEvent, render, screen } from "@testing-library/react-native";
import { Alert, type AlertButton } from "react-native";
import { ActivityApiError } from "../../../mobile/src/activities/activityService";
import { AuthProvider } from "../../../mobile/src/auth/AuthContext";
import { createMockAuthService } from "../../../mobile/src/auth/mockAuthService";
import { createMemorySessionStore } from "../../../mobile/src/auth/sessionStore";
import { AuthError } from "../../../mobile/src/auth/types";
import { ModerationProvider } from "../../../mobile/src/moderation/ModerationContext";
import { moderationError } from "../../../mobile/src/moderation/moderationService";
import { ProfileProvider } from "../../../mobile/src/profile/ProfileContext";
import { ProfileError, type ProfileService } from "../../../mobile/src/profile/profileService";
import { PrototypeProvider } from "../../../mobile/src/prototype/PrototypeData";
import { DeleteAccountScreen } from "../../../mobile/src/screens/AccountScreens";
import { LoginScreen } from "../../../mobile/src/screens/AuthScreens";
import CreateActivityScreen from "../../../mobile/src/screens/CreateActivityScreen";
import { MemberProfileScreen } from "../../../mobile/src/screens/ModerationScreens";
import { EditProfileScreen, ProfileScreen } from "../../../mobile/src/screens/ProfileScreens";

const mockNavigate = jest.fn();
const mockGoBack = jest.fn();
let mockParams: object | undefined;
jest.mock("@react-navigation/native", () => ({
  useNavigation: () => ({ navigate: mockNavigate, goBack: mockGoBack, reset: jest.fn() }),
  useRoute: () => ({ params: mockParams }),
  useFocusEffect: (effect: () => void) => jest.requireActual("react").useEffect(effect, [effect]),
}));
beforeEach(() => {
  jest.clearAllMocks();
  mockParams = undefined;
});

const user = { id: 1, email: "ece@itu.edu.tr", displayName: "Ece", role: "USER" as const };
const OFFLINE = "Check your connection and try again.";
const now = () => new Date(2026, 11, 10, 15, 0);
const press = (name: string) => fireEvent.press(screen.getByRole("button", { name }));
const signedIn = (ui: React.ReactNode, auth = createMockAuthService()) => {
  auth.refresh = async () => ({ accessToken: "a", refreshToken: "r", expiresAt: Date.now() + 9e5, user });
  return render(
    <AuthProvider service={auth} store={createMemorySessionStore({ refreshToken: "r", user })} mode="api">
      <PrototypeProvider>{ui}</PrototypeProvider>
    </AuthProvider>,
  );
};
const post = {
  id: 7, category: "Library", venue: { id: 1, name: "Main" }, planned_date: "2026-12-10",
  start_time: "19:00:00", end_time: "23:00:00", note: "Old note", status: "OPEN",
};
const failing = async () => { throw new ActivityApiError("NETWORK", OFFLINE); };
const activities = {
  getVenues: async () => [{ id: 1, name: "Main" }], get: async () => post, create: failing, update: failing,
} as never;

const savedProfile = { name: "Ece", faculty: "", department: "Architecture", interests: [], activityPreferences: [] };
const profiles = (update: () => Promise<never>): ProfileService => ({
  getMyProfile: async () => savedProfile,
  updateMyProfile: jest.fn(update),
});

test("UC-03 A2: leaving the edit form discards the changes", async () => {
  const service = profiles(async () => { throw new Error("must not be called"); });
  const open = () => signedIn(<ProfileProvider service={service}><EditProfileScreen /></ProfileProvider>);
  const first = await open();
  await fireEvent.changeText(await screen.findByLabelText("Faculty or department"), "Law");
  await press("Go back");
  expect(mockGoBack).toHaveBeenCalled();
  expect(service.updateMyProfile).not.toHaveBeenCalled();
  await first.unmount();
  await open();
  expect((await screen.findByLabelText("Faculty or department")).props.value).toBe("Architecture");
});

test("UC-03 E1: a profile that cannot be saved keeps the entered values", async () => {
  const service = profiles(async () => { throw new ProfileError("NETWORK" as never, OFFLINE); });
  await signedIn(<ProfileProvider service={service}><EditProfileScreen /></ProfileProvider>);
  await fireEvent.changeText(await screen.findByLabelText("Faculty or department"), "Law");
  await press("Save changes");
  expect(await screen.findByText(OFFLINE)).toBeTruthy();
  expect(screen.getByLabelText("Faculty or department").props.value).toBe("Law");
});

test("UC-04 E1: a post that cannot be saved keeps the entered details", async () => {
  await signedIn(<CreateActivityScreen now={now} activityService={activities} />);
  await fireEvent.press(await screen.findByRole("button", { name: "Main" }));
  await fireEvent.changeText(screen.getByLabelText("Start time"), "19:00");
  await fireEvent.changeText(screen.getByLabelText("End time"), "20:00");
  await press("Publish activity");
  expect(await screen.findByText(OFFLINE)).toBeTruthy();
  expect(screen.getByLabelText("Start time").props.value).toBe("19:00");
  expect(screen.getByRole("button", { name: "Publish activity" })).toBeTruthy();
  expect(mockNavigate).not.toHaveBeenCalled();
});

test("UC-05 E1: an edit that cannot be saved informs the owner", async () => {
  mockParams = { activityId: "7" };
  await signedIn(<CreateActivityScreen now={now} activityService={activities} />);
  await fireEvent.changeText(await screen.findByLabelText("A note for your campus buddy"), "New note");
  await press("Save changes");
  expect(await screen.findByText(OFFLINE)).toBeTruthy();
  expect(mockNavigate).not.toHaveBeenCalled();
});

test("UC-11 E1: a block that cannot be saved informs the member", async () => {
  const alert = jest.spyOn(Alert, "alert").mockImplementation(() => undefined);
  mockParams = { memberId: "2" };
  const block = jest.fn(async () => { throw moderationError("NETWORK"); });
  const service = { block, getMember: async () => ({ id: "2", name: "Ada", department: "", blockedByMe: false }) };
  await render(
    <PrototypeProvider>
      <ModerationProvider value={{ service: service as never, meId: "1", isAdmin: false }}><MemberProfileScreen /></ModerationProvider>
    </PrototypeProvider>,
  );
  await screen.findByText("Ada");
  await fireEvent.press(screen.getByRole("button", { name: /^Block/ }));
  const confirm = (alert.mock.calls.at(-1)?.[2] as AlertButton[]).find((item) => item.text !== "Cancel");
  await act(async () => confirm?.onPress?.());
  expect(block).toHaveBeenCalledTimes(1);
  expect(await screen.findByText(/Check your connection and try again/)).toBeTruthy();
  expect(screen.getByRole("button", { name: /^Block/ })).toBeTruthy();
});

test("UC-16 A2: a member who cancels keeps the account", async () => {
  const auth = createMockAuthService();
  auth.deleteAccount = jest.fn();
  await signedIn(<DeleteAccountScreen />, auth);
  await fireEvent.press(await screen.findByRole("button", { name: "Keep my account" }));
  expect(mockGoBack).toHaveBeenCalled();
  expect(auth.deleteAccount).not.toHaveBeenCalled();
});

test("UC-02 E1: without a connection the typed e-mail address is kept", async () => {
  const auth = createMockAuthService();
  auth.login = async () => { throw new AuthError("NETWORK_ERROR"); };
  await render(<AuthProvider service={auth}><LoginScreen /></AuthProvider>);
  await fireEvent.changeText(screen.getByLabelText("İTÜ e-mail"), user.email);
  await fireEvent.changeText(screen.getByLabelText("Password"), "campus123");
  await press("Log in");
  expect(await screen.findByText(/Check your connection and try again/)).toBeTruthy();
  expect(screen.getByLabelText("İTÜ e-mail").props.value).toBe(user.email);
});

test("UC-03 A3: the profile screen leads to the account deletion", async () => {
  const service = profiles(async () => { throw new Error("must not be called"); });
  await signedIn(<ProfileProvider service={service}><ProfileScreen /></ProfileProvider>);
  await fireEvent.press(await screen.findByText("Delete account"));
  expect(mockNavigate).toHaveBeenCalledWith("DeleteAccount");
});
```

```python
from datetime import timedelta

import pytest

from app.activities.service import now_local
from app.database.models import ActivityPost, JoinRequest, PushToken, User
from app.notifications import fcm


def unavailable(*_args, **_kwargs):
    raise RuntimeError("push service unavailable")


def test_uc17_e1_cancellation_stays_valid_when_the_push_fails(client, db, make_chat, auth_headers, monkeypatch):
    ctx = make_chat(planned_date=now_local().date() + timedelta(days=1))
    db.add(PushToken(user_id=ctx.requester.id, token="device-1", platform="ANDROID"))
    db.commit()
    post_id, request_id = ctx.post.id, ctx.match.join_request_id
    monkeypatch.setattr(fcm, "send_message", unavailable)
    response = client.post(f"/matches/{ctx.match.id}/cancel", headers=auth_headers(ctx.owner))
    db.expire_all()
    assert response.status_code == 204
    assert db.get(ActivityPost, post_id).status == "OPEN"
    assert db.get(JoinRequest, request_id).status == "CANCELLED"


def test_uc16_e1_failed_deletion_changes_nothing_and_a_retry_completes(client, db, make_chat, auth_headers, monkeypatch):
    from app.profiles import deletion

    ctx = make_chat(planned_date=now_local().date() + timedelta(days=1))
    owner_id, post_id, headers = ctx.owner.id, ctx.post.id, auth_headers(ctx.owner)
    body = {"password": "campus123"}
    real = db.commit
    with monkeypatch.context() as broken:
        broken.setattr(db, "commit", unavailable)
        with pytest.raises(RuntimeError):
            deletion.delete_account(db, ctx.owner, body["password"])
    db.rollback()
    assert db.commit == real
    assert db.get(User, owner_id).status == "ACTIVE"
    assert db.get(ActivityPost, post_id).status == "MATCHED"
    assert client.get("/auth/me", headers=headers).status_code == 200
    assert client.request("DELETE", "/users/me", headers=headers, json=body).status_code == 204
    db.expire_all()
    assert db.get(User, owner_id) is None
    assert db.get(ActivityPost, post_id) is None
```

---

## Appendix F — Manual Test Procedures

None of these procedures has a recorded execution yet. The tester records the date, the build, the device, the result of each step, and a screenshot of each deviation.

| ID | Preparation | Steps | Record |
|---|---|---|---|
| SEC-76 | Staging address | 1. Call `/health` over `http://`. 2. Call it over `https://`. 3. Open the chat socket with `ws://`, then with `wss://`. | Status codes, redirect target, certificate |
| UAT-01 | Five participants with accounts; five open posts by other members | 1. Ask the participant to publish a library post for today. 2. Ask them to find a gym post for the evening. Do not help. | Time, number of screens, number of filter selections, comments |
| UAT-02 | Android and iOS phone with Expo Go | 1. Register, verify, and log in. 2. Open Home, Add Activity, the feed, a post, Requests, a chat, Profile, and Safety. 3. Rotate focus through all text fields with the keyboard open. 4. Close and reopen the app. | Crashes, cut text, hidden buttons |
| UAT-03 | Two phones with different accounts | 1. A publishes a post. 2. B filters the feed and sends a request. 3. Both chat. 4. A accepts. 5. B cancels the match. | State on both phones after each step |
| UAT-04 | Android development build with Firebase; app in the background | 1. Send a request to A. 2. A accepts. 3. B sends a chat message. 4. A cancels the match. 5. Tap each notification. | Arrival time, opened screen |
| UAT-05 | Open chat on two phones | 1. Turn on flight mode on A. 2. Write two messages. 3. Turn it off and wait. | Messages on B, duplicates, time to reconnect |
| UAT-06 | Style guide, contrast checker | 1. Compare the colors, text sizes, and buttons of each screen. 2. Measure the contrast of all text colors. 3. Cause an error on each form. | Deviations, contrast values, error texts |

---

## Appendix G — Traceability

Every Must and Should requirement has at least one test. The black box case is listed first; the ranges name the test files that check the rule in detail.

| Requirement | Tests |
|---|---|
| FR-01 | BB-001, BB-002, BB-087, IT-339–361 |
| FR-02 | BB-004, BB-005, BB-006, BB-090, IT-362–379 |
| FR-03 | BB-008, BB-012, IT-079–103, UNIT-303–316 |
| FR-04 | BB-069, IT-104–109, IT-258–263 |
| FR-05 | BB-016, IT-308–338 |
| FR-06 | BB-021, BB-093, IT-013–020 |
| FR-07 | BB-022, BB-094, IT-021–027, UNIT-127–144, UNIT-558–573 |
| FR-08 | BB-026, BB-027, IT-033–047 |
| FR-09 | BB-070, BB-071, BB-073, IT-399, UNIT-046–060 |
| FR-10 | BB-031, BB-098, IT-051–064 |
| FR-11 | BB-031, BB-097, IT-053, IT-057, IT-060 |
| FR-12 | BB-031, IT-053, IT-059, UNIT-227 |
| FR-13 | BB-035, BB-036, BB-037, IT-187–199 |
| FR-14 | BB-040, BB-041, IT-200–202, UNIT-430–435 |
| FR-15 | BB-040, IT-203–210, IT-408 |
| FR-16 | BB-044, BB-045, BB-049, IT-146–153, IT-165–172 |
| FR-17 | BB-044, IT-110–118 |
| FR-18 | BB-035, BB-040, BB-051, IT-189, UNIT-068–074; UAT-04 |
| FR-19 | BB-051, BB-052, BB-053, UNIT-516–534; UAT-04 |
| FR-20 | BB-055, BB-057, IT-228–237, IT-420 |
| FR-21 | BB-060, BB-061, BB-101, IT-238–245 |
| FR-22 | BB-064, BB-065, BB-066, BB-102, IT-264–278 |
| FR-23 | BB-064, BB-067, BB-011, IT-094, IT-270, IT-421 |
| FR-24 | BB-074, BB-075, BB-076, BB-077, IT-279–294 |
| FR-25 | BB-079, BB-080, BB-082, IT-001–007, IT-422 |
| FR-26 | BB-084, IT-417, SEC-01 |
| FR-27 | BB-083, BB-085, BB-103, IT-224–226, IT-418 |
| FR-28 | BB-028, IT-227, IT-419 |
| FR-29 | BB-060, BB-070, IT-246–257, IT-413–416 |
| FR-30 | BB-058, IT-228, IT-234 |
| FR-31 | BB-089, IT-065–077, IT-405, IT-406 |
| FR-32 (Could) | BB-068, Blocked: not implemented |
| FR-33 (Could) | BB-048, Blocked: not implemented |
| FR-34 | BB-016, BB-092, IT-314, IT-315 |
| FR-35 | BB-023, BB-095, IT-028–032, IT-050, IT-410 |
| NFR-01 | UNIT-001–016, SEC-74, SEC-75 |
| NFR-02 | UNIT-353, SEC-76 |
| NFR-03 | IT-086–098, SEC-05–73 |
| NFR-04 | IT-112, IT-129, IT-153, IT-252, SEC-01 |
| NFR-05 | LOAD-01, LOAD-02 |
| NFR-06 | PERF-01 |
| NFR-07 | IT-117, PERF-02 |
| NFR-08 | UAT-01 |
| NFR-09 | UAT-06 |
| NFR-10 | BB-050, IT-143, UNIT-360, UAT-05 |
| NFR-11 | BB-072, IT-400 |
| NFR-12 | BB-070, IT-399, IT-413 |
| NFR-13 | UAT-02 |
| NFR-14 | Coverage in Section 4.1; Ruff, type check, and reviews on every pull request |
| NFR-15 | BB-013, BB-091, BB-104, IT-214–223, IT-411, IT-412, UNIT-145–159 |
