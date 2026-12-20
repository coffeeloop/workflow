"""Shared ticket parsing, state, and hook I/O for the workflow plugin. Stdlib only.

Facade: the code lives in tools/wfcore/ (ticket, edit, yamlish, gitio, hookio, runs, tables).
Importers keep `import wflib`; the names below are the same objects as in their wfcore module.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from wfcore.edit import VERIFY_HEAD, append_section, rotate_verify, set_cell, set_field  # noqa: F401
from wfcore.gitio import git_out, missing_at_sha  # noqa: F401
from wfcore.hookio import (  # noqa: F401
                           actor,
                           emit,
                           hook_input,
                           load_json,
                           log_event,
                           notify,
                           pre_decision,
                           project_root,
                           rel_to,
                           remember_ticket,
                           session_ticket,
                           state_dir,
                           today,
)
from wfcore.runs import (  # noqa: F401
                           ERROR_LINE,
                           busy_ports,
                           e2e_problems,
                           error_lines,
                           logs_dir,
                           port_busy,
                           write_run,
)
from wfcore.tables import CELL_SPLIT, FROM, duplicates, findings, table  # noqa: F401
from wfcore.ticket import (  # noqa: F401
                           BLOCKED,
                           DRY_RUN,
                           FENCE,
                           FM,
                           LOCKED,
                           MARKERS,
                           RES,
                           SC,
                           STATUSES,
                           TEST_SHA,
                           TESTS,
                           base_not_failing,
                           design_input_problem,
                           dry_run,
                           fence_scan,
                           heading_mask,
                           is_under,
                           locked_tests,
                           parse,
                           read,
                           sections,
                           test_baselines,
                           test_paths,
                           test_sha,
                           tickets,
)
from wfcore.tiers import EFFORTS, TIERS, VENDOR, load_models, model_for  # noqa: F401
from wfcore.yamlish import console_allow, harness, parse_yaml  # noqa: F401
