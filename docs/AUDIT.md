# Audit

## Metrics
| Metric | Value | Change |
|---|---|---|
| files | 85 | +19 |
| lines | 10762 | +1498 |
| file-size | 1 | -1 |
| function-size | 3 | 0 |
| duplicate | 170 | +38 |
| layer | 0 | 0 |
| check failures | 0 | 0 |
| test:src | 1.98 | +0.17 |

## Findings
FINDING file-size tools/ledger.py:1 445
FINDING function-size tools/guard_diff.py:42 74
FINDING function-size tools/ledger.py:288 126
FINDING function-size tools/smoke.py:40 70
FINDING duplicate features/test_T004_post_hoc_lock.py:23 features/test_T002_guard_baselines.py:26
FINDING duplicate features/test_T005_ticket_log_split.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T005_ticket_log_split.py:25 features/test_T002_guard_baselines.py:26
FINDING duplicate features/test_T006_retro_prune_flag.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T008_apostrophe_in_value.py:2 features/test_T007_frontmatter_comments.py:4
FINDING duplicate features/test_T008_apostrophe_in_value.py:14 features/test_T007_frontmatter_comments.py:16
FINDING duplicate features/test_T010_wf_res_multiline.py:2 features/test_T007_frontmatter_comments.py:3
FINDING duplicate features/test_T014_window_arg.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T014_window_arg.py:3 features/test_T006_retro_prune_flag.py:3
FINDING duplicate features/test_T019_malformed_event_ts.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T019_malformed_event_ts.py:3 features/test_T006_retro_prune_flag.py:3
FINDING duplicate features/test_T019_malformed_event_ts.py:14 features/test_T006_retro_prune_flag.py:20
FINDING duplicate features/test_T021_unterminated_quote_comment.py:2 features/test_T007_frontmatter_comments.py:4
FINDING duplicate features/test_T021_unterminated_quote_comment.py:14 features/test_T007_frontmatter_comments.py:16
FINDING duplicate features/test_T022_hardlink_at_test.py:3 features/test_T011_symlink_escape.py:2
FINDING duplicate features/test_T024_not_run_match.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T025_append_section_fence.py:2 features/test_T013_fenced_heading.py:2
FINDING duplicate features/test_T026_lenient_int_parse.py:2 features/test_T006_retro_prune_flag.py:3
FINDING duplicate features/test_T026_lenient_int_parse.py:12 features/test_T014_window_arg.py:13
FINDING duplicate features/test_T030_auto_approve.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T030_auto_approve.py:16 features/test_T024_not_run_match.py:17
FINDING duplicate features/test_T030_auto_approve.py:24 features/test_T024_not_run_match.py:25
FINDING duplicate features/test_T032_ready_hook_matched.py:3 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T032_ready_hook_matched.py:4 features/test_T030_auto_approve.py:3
FINDING duplicate features/test_T032_ready_hook_matched.py:18 features/test_T030_auto_approve.py:14
FINDING duplicate features/test_T032_ready_hook_matched.py:20 features/test_T024_not_run_match.py:17
FINDING duplicate features/test_T032_ready_hook_matched.py:22 features/test_T030_auto_approve.py:18
FINDING duplicate features/test_T032_ready_hook_matched.py:40 features/test_T030_auto_approve.py:35
FINDING duplicate features/test_T037_issue_full_body.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T038_issue_pull.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T038_issue_pull.py:3 features/test_T037_issue_full_body.py:3
FINDING duplicate features/test_T038_issue_pull.py:42 features/test_T037_issue_full_body.py:25
FINDING duplicate features/test_T038_issue_pull.py:67 features/test_T037_issue_full_body.py:45
FINDING duplicate features/test_T039_pull_before_read.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T039_pull_before_read.py:13 features/test_T037_issue_full_body.py:10
FINDING duplicate features/test_T039_pull_before_read.py:15 features/test_T038_issue_pull.py:12
FINDING duplicate features/test_T039_pull_before_read.py:28 features/test_T038_issue_pull.py:22
FINDING duplicate features/test_T039_pull_before_read.py:48 features/test_T037_issue_full_body.py:25
FINDING duplicate features/test_T039_pull_before_read.py:55 features/test_T038_issue_pull.py:49
FINDING duplicate features/test_T039_pull_before_read.py:73 features/test_T037_issue_full_body.py:45
FINDING duplicate features/test_T039_pull_before_read.py:80 features/test_T038_issue_pull.py:73
FINDING duplicate features/test_T041_no_final_newline.py:5 features/test_T037_issue_full_body.py:4
FINDING duplicate features/test_T041_no_final_newline.py:13 features/test_T038_issue_pull.py:12
FINDING duplicate features/test_T041_no_final_newline.py:43 features/test_T037_issue_full_body.py:25
FINDING duplicate features/test_T041_no_final_newline.py:50 features/test_T038_issue_pull.py:49
FINDING duplicate features/test_T041_no_final_newline.py:68 features/test_T037_issue_full_body.py:45
FINDING duplicate features/test_T041_no_final_newline.py:74 features/test_T038_issue_pull.py:73
FINDING duplicate features/test_T042_protected_part_bypasses.py:4 features/test_T029_roadmap_review.py:2
FINDING duplicate features/test_T042_protected_part_bypasses.py:14 features/test_T037_issue_full_body.py:9
FINDING duplicate features/test_T042_protected_part_bypasses.py:17 features/test_T038_issue_pull.py:12
FINDING duplicate features/test_T042_protected_part_bypasses.py:47 features/test_T037_issue_full_body.py:25
FINDING duplicate features/test_T042_protected_part_bypasses.py:54 features/test_T038_issue_pull.py:49
FINDING duplicate features/test_T042_protected_part_bypasses.py:72 features/test_T037_issue_full_body.py:45
FINDING duplicate features/test_T042_protected_part_bypasses.py:78 features/test_T038_issue_pull.py:73
FINDING duplicate features/test_T046_lone_cr_and_moved_frontmatter.py:2 features/test_T041_no_final_newline.py:2
FINDING duplicate features/test_T046_lone_cr_and_moved_frontmatter.py:5 features/test_T037_issue_full_body.py:4
FINDING duplicate features/test_T046_lone_cr_and_moved_frontmatter.py:13 features/test_T038_issue_pull.py:12
FINDING duplicate features/test_T046_lone_cr_and_moved_frontmatter.py:43 features/test_T037_issue_full_body.py:25
FINDING duplicate features/test_T046_lone_cr_and_moved_frontmatter.py:50 features/test_T038_issue_pull.py:49
FINDING duplicate features/test_T046_lone_cr_and_moved_frontmatter.py:68 features/test_T037_issue_full_body.py:45
FINDING duplicate features/test_T046_lone_cr_and_moved_frontmatter.py:74 features/test_T038_issue_pull.py:73
FINDING duplicate features/test_T049_pull_by_id.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T049_pull_by_id.py:3 features/test_T039_pull_before_read.py:3
FINDING duplicate features/test_T049_pull_by_id.py:13 features/test_T037_issue_full_body.py:10
FINDING duplicate features/test_T049_pull_by_id.py:15 features/test_T038_issue_pull.py:12
FINDING duplicate features/test_T049_pull_by_id.py:18 features/test_T039_pull_before_read.py:18
FINDING duplicate features/test_T049_pull_by_id.py:28 features/test_T038_issue_pull.py:22
FINDING duplicate features/test_T049_pull_by_id.py:48 features/test_T037_issue_full_body.py:25
FINDING duplicate features/test_T049_pull_by_id.py:55 features/test_T038_issue_pull.py:49
FINDING duplicate features/test_T049_pull_by_id.py:56 features/test_T039_pull_before_read.py:56
FINDING duplicate features/test_T049_pull_by_id.py:73 features/test_T037_issue_full_body.py:45
FINDING duplicate features/test_T049_pull_by_id.py:74 features/test_T039_pull_before_read.py:74
FINDING duplicate features/test_T049_pull_by_id.py:80 features/test_T038_issue_pull.py:73
FINDING duplicate features/test_T049_pull_by_id.py:84 features/test_T039_pull_before_read.py:84
FINDING duplicate features/test_T052_dry_run_line.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T052_dry_run_line.py:6 features/test_T024_not_run_match.py:6
FINDING duplicate features/test_T052_dry_run_line.py:29 features/test_T024_not_run_match.py:30
FINDING duplicate features/test_T052_dry_run_line.py:53 features/test_T024_not_run_match.py:54
FINDING duplicate features/test_T054_autorun.py:2 features/test_T041_no_final_newline.py:2
FINDING duplicate features/test_T055_autorun_clean_stops.py:6 features/test_T007_frontmatter_comments.py:4
FINDING duplicate features/test_T055_autorun_clean_stops.py:15 features/test_T054_autorun.py:12
FINDING duplicate features/test_T055_autorun_clean_stops.py:83 features/test_T054_autorun.py:81
FINDING duplicate features/test_T057_pull_arg_order.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T057_pull_arg_order.py:3 features/test_T039_pull_before_read.py:3
FINDING duplicate features/test_T057_pull_arg_order.py:13 features/test_T037_issue_full_body.py:10
FINDING duplicate features/test_T057_pull_arg_order.py:15 features/test_T038_issue_pull.py:12
FINDING duplicate features/test_T057_pull_arg_order.py:18 features/test_T039_pull_before_read.py:18
FINDING duplicate features/test_T057_pull_arg_order.py:28 features/test_T038_issue_pull.py:22
FINDING duplicate features/test_T057_pull_arg_order.py:48 features/test_T037_issue_full_body.py:25
FINDING duplicate features/test_T057_pull_arg_order.py:55 features/test_T038_issue_pull.py:49
FINDING duplicate features/test_T057_pull_arg_order.py:56 features/test_T039_pull_before_read.py:56
FINDING duplicate features/test_T057_pull_arg_order.py:73 features/test_T037_issue_full_body.py:45
FINDING duplicate features/test_T057_pull_arg_order.py:74 features/test_T039_pull_before_read.py:74
FINDING duplicate features/test_T057_pull_arg_order.py:80 features/test_T038_issue_pull.py:73
FINDING duplicate features/test_T057_pull_arg_order.py:84 features/test_T039_pull_before_read.py:84
FINDING duplicate features/test_T060_break_empty_string_arg.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T060_break_empty_string_arg.py:3 features/test_T039_pull_before_read.py:3
FINDING duplicate features/test_T060_break_empty_string_arg.py:11 features/test_T037_issue_full_body.py:10
FINDING duplicate features/test_T060_break_empty_string_arg.py:13 features/test_T038_issue_pull.py:12
FINDING duplicate features/test_T060_break_empty_string_arg.py:16 features/test_T039_pull_before_read.py:18
FINDING duplicate features/test_T060_break_empty_string_arg.py:26 features/test_T038_issue_pull.py:22
FINDING duplicate features/test_T060_break_empty_string_arg.py:46 features/test_T037_issue_full_body.py:25
FINDING duplicate features/test_T060_break_empty_string_arg.py:53 features/test_T038_issue_pull.py:49
FINDING duplicate features/test_T060_break_empty_string_arg.py:54 features/test_T039_pull_before_read.py:56
FINDING duplicate features/test_T060_break_empty_string_arg.py:71 features/test_T037_issue_full_body.py:45
FINDING duplicate features/test_T060_break_empty_string_arg.py:72 features/test_T039_pull_before_read.py:74
FINDING duplicate features/test_T060_break_empty_string_arg.py:78 features/test_T038_issue_pull.py:73
FINDING duplicate features/test_T060_break_empty_string_arg.py:82 features/test_T039_pull_before_read.py:84
FINDING duplicate features/test_T061_parse_args_strict.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T061_parse_args_strict.py:3 features/test_T039_pull_before_read.py:3
FINDING duplicate features/test_T061_parse_args_strict.py:34 features/test_T037_issue_full_body.py:45
FINDING duplicate features/test_T061_parse_args_strict.py:41 features/test_T037_issue_full_body.py:51
FINDING duplicate features/test_T066_audit_skill.py:2 features/test_T029_roadmap_review.py:2
FINDING duplicate features/test_T066_audit_skill.py:18 features/test_T029_roadmap_review.py:17
FINDING duplicate features/test_T071_design_input.py:3 features/test_T041_no_final_newline.py:2
FINDING duplicate features/test_T071_design_input.py:6 features/test_T030_auto_approve.py:4
FINDING duplicate features/test_T071_design_input.py:14 features/test_T032_ready_hook_matched.py:13
FINDING duplicate features/test_T071_design_input.py:19 features/test_T030_auto_approve.py:14
FINDING duplicate features/test_T071_design_input.py:21 features/test_T024_not_run_match.py:17
FINDING duplicate features/test_T071_design_input.py:70 features/test_T032_ready_hook_matched.py:59
FINDING duplicate features/test_T085_shared_backlog_parser.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T085_shared_backlog_parser.py:3 features/test_T005_ticket_log_split.py:3
FINDING duplicate features/test_T085_shared_backlog_parser.py:38 features/test_T037_issue_full_body.py:12
FINDING duplicate features/test_T086_split_wflib.py:4 features/test_T055_autorun_clean_stops.py:4
FINDING duplicate features/test_T086_split_wflib.py:6 features/test_T029_roadmap_review.py:3
FINDING duplicate features/test_T087_ghproject_main_args.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T087_ghproject_main_args.py:3 features/test_T039_pull_before_read.py:3
FINDING duplicate features/test_T087_ghproject_main_args.py:5 features/test_T060_break_empty_string_arg.py:5
FINDING duplicate features/test_T087_ghproject_main_args.py:11 features/test_T037_issue_full_body.py:10
FINDING duplicate features/test_T087_ghproject_main_args.py:13 features/test_T038_issue_pull.py:12
FINDING duplicate features/test_T087_ghproject_main_args.py:16 features/test_T039_pull_before_read.py:18
FINDING duplicate features/test_T087_ghproject_main_args.py:26 features/test_T038_issue_pull.py:22
FINDING duplicate features/test_T087_ghproject_main_args.py:46 features/test_T037_issue_full_body.py:25
FINDING duplicate features/test_T087_ghproject_main_args.py:53 features/test_T038_issue_pull.py:49
FINDING duplicate features/test_T087_ghproject_main_args.py:54 features/test_T039_pull_before_read.py:56
FINDING duplicate features/test_T087_ghproject_main_args.py:71 features/test_T037_issue_full_body.py:45
FINDING duplicate features/test_T087_ghproject_main_args.py:72 features/test_T039_pull_before_read.py:74
FINDING duplicate features/test_T087_ghproject_main_args.py:78 features/test_T038_issue_pull.py:73
FINDING duplicate features/test_T087_ghproject_main_args.py:82 features/test_T039_pull_before_read.py:84
FINDING duplicate features/test_T087_ghproject_main_args.py:87 features/test_T060_break_empty_string_arg.py:87
FINDING duplicate features/test_T087_ghproject_main_args.py:108 features/test_T060_break_empty_string_arg.py:108
FINDING duplicate features/test_T088_duplicate_id_rows.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate features/test_T088_duplicate_id_rows.py:3 features/test_T005_ticket_log_split.py:3
FINDING duplicate features/test_T088_duplicate_id_rows.py:4 features/test_T054_autorun.py:5
FINDING duplicate features/test_T088_duplicate_id_rows.py:69 features/test_T054_autorun.py:70
FINDING duplicate features/test_T088_duplicate_id_rows.py:94 features/test_T054_autorun.py:94
FINDING duplicate features/test_T104_trust_boundary_breaker_gate.py:2 features/test_T071_design_input.py:5
FINDING duplicate features/test_T105_break_placeholder_source.py:2 features/test_T104_trust_boundary_breaker_gate.py:3
FINDING duplicate features/test_T105_break_placeholder_source.py:30 features/test_T104_trust_boundary_breaker_gate.py:47
FINDING duplicate features/test_T105_break_placeholder_source.py:52 features/test_T104_trust_boundary_breaker_gate.py:73
FINDING duplicate features/test_T108_ci_gen.py:2 features/test_T071_design_input.py:5
FINDING duplicate tests/test_backlog.py:12 features/test_T104_trust_boundary_breaker_gate.py:47
FINDING duplicate tests/test_backlog.py:19 features/test_T104_trust_boundary_breaker_gate.py:55
FINDING duplicate tests/test_ghproject.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate tests/test_ghproject.py:3 features/test_T037_issue_full_body.py:3
FINDING duplicate tests/test_ghproject.py:10 features/test_T037_issue_full_body.py:12
FINDING duplicate tests/test_ghproject.py:19 features/test_T037_issue_full_body.py:19
FINDING duplicate tests/test_ghproject.py:39 features/test_T037_issue_full_body.py:45
FINDING duplicate tests/test_ghproject.py:47 features/test_T037_issue_full_body.py:52
FINDING duplicate tests/test_guard_diff.py:31 features/test_T002_guard_baselines.py:26
FINDING duplicate tests/test_hooks.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate tests/test_ledger.py:2 features/test_T004_post_hoc_lock.py:2
FINDING duplicate tests/test_runtime.py:7 features/test_T007_frontmatter_comments.py:4
FINDING duplicate tests/test_runtime.py:8 features/test_T010_wf_res_multiline.py:4
FINDING duplicate tests/test_runtime.py:32 features/test_T010_wf_res_multiline.py:16
FINDING duplicate tests/test_runtime.py:54 features/test_T010_wf_res_multiline.py:37
FINDING duplicate tools/ci_gen.py:7 tools/backlog.py:21
FINDING duplicate tools/gate.py:20 tools/autorun.py:10
FINDING duplicate tools/ghproject.py:17 tools/autorun.py:9
FINDING duplicate tools/guard_diff.py:133 tools/gate.py:134

## Hotspots
- tools/ghproject.py: 7880 (20 commits x 394 lines)
- tools/ledger.py: 5340 (12 commits x 445 lines)
- hooks/post_tool.py: 3225 (15 commits x 215 lines)
- hooks/pre_tool.py: 1876 (7 commits x 268 lines)
- tools/wflib.py: 1430 (22 commits x 65 lines)
- tools/gate.py: 1050 (7 commits x 150 lines)
- tools/backlog.py: 984 (6 commits x 164 lines)
- tools/guard_diff.py: 894 (6 commits x 149 lines)
- tools/autorun.py: 590 (5 commits x 118 lines)
- tools/replay.py: 444 (3 commits x 148 lines)

## Checks
- sast: skipped
- boundaries: skipped
- dupes: skipped
- mutate: skipped
