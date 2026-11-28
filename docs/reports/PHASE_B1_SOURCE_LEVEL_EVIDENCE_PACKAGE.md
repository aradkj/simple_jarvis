# JARVIS Phase B.1 — Source-Level Evidence Package for Independent Review

**Workspace:** `C:\AI\jarvis`  
**Repository:** `aradkj/simple_jarvis`  
**Branch:** `master` (`master...origin/master`)  
**HEAD Commit:** `1f317e2f26d21a15bf73df970b612094ace334f2`  
**Evidence Extraction Timestamp:** `2026-11-28T16:40:00+03:30`  
**Scope:** Read-only source-level forensic extraction (zero code/test edits performed during extraction; zero Git commits/stages/pushes; `data/.proposal_key` contents unread and unexposed).

---

## Executive Integrity Notes for the Independent Reviewer

This package presents verbatim source code, exact line numbers, full non-secret Git diffs, exact test implementations, and observed command outputs captured in the current session. Claims from earlier reports are NOT accepted at face value; where implementation gaps, scope limits, CI/formatting failures, test flakiness, or test-run side effects exist, they are explicitly surfaced below:

1. **Ruff Formatting Gate Failing (`lint-and-format` CI Blocker):** `.venv\Scripts\ruff.exe check .` passes, **but** `.venv\Scripts\ruff.exe format --check .` **exits 1** (`3 files would be reformatted`: `core/executor.py`, `core/planner.py`, `core/tool_proposal.py`). Previous audit reports claiming `ruff format --check` exited `0` are contradicted by direct tool output.
2. **Tracked Config Polluted by Test Runs:** `data/authorized_directories.json` is a Git-tracked file and has been mutated during test runs (`test_fs01_sensitive_credential_files_blocked`, `test_fs01_file_write_bounded_within_authorized_directory`, and `test_filesystem_reliability.py`) with temporary `pytest-*` and `jarvis_fs_test_*` paths.
3. **Flaky Pre-existing Security Test Under Cold-Start Process:** During this session's 97-test execution (`test_workers`, `test_filesystem_phase8`, `test_filesystem_reliability`, `test_phase4_security_remediation`, `test_phase3_approval_workflow`), `tests/unit/test_phase4_security_remediation.py::test_approval_manager_parameter_tampering_rejected` **FAILED** (`96 passed, 1 failed`), reproducible standalone in `0.40s`, because its `time.sleep(0.05)` races `ApprovalManager.request_approval()` (`core/approval.py:213`) running cold-start `icacls`/`whoami` verification for `data/.proposal_key`.
4. **Full 2,097-Test Execution Not Re-Run in This Session:** Collection of all `2097` tests was verified in this session (`2097 tests collected in 16.86s`), and `137` targeted Phase B.1 tests + `97` adjacent security/filesystem/approval/worker tests were executed (`137 passed` and `96 passed, 1 failed`). Full `2,097`-test runtime execution and remote GitHub Actions CI are **NOT VERIFIED** in this extraction session.
5. **Architectural Scope Limits Confirmed in Source:**
   - **SEC-01:** Mandatory 5-condition approval enforcement lives in `AgentExecutor._execute_single_step` (`core/executor.py:565-611`). Direct calls to `ToolRegistry.execute_tool()` on an initialized `JARVISAgent` (which pre-grants broad `allowed_categories` in `core/agent.py:152-239`), `IntegrationHub.execute()`, or UI integration adapters bypass `AgentExecutor` and `DecisionEngine`.
   - **SEC-01 / Browser Resume Bug Trace:** In `AgentExecutor._execute_single_step`, dynamically setting `proposal_args["_browser_sensitive"] = True` (`core/executor.py:479, 501`) modifies `proposal.arguments` without modifying `step.parameters`, causing `clean_step_params != clean_prop_args` (`core/executor.py:729-736`) on resumed execution after approval.
   - **SEC-02:** Adding `user_domain` (`ARAD`) and `f"{user_domain}\\"` (`ARAD\`) to `_get_trusted_principals()` (`core/tool_proposal.py:56-58`) fixes the local Windows `icacls` `ARAD\:(F)` format issue, **but** would accept an ACE whose parsed principal equals bare `USERDOMAIN` or `USERDOMAIN\`.
   - **SEC-03:** Replay protection blocks repeated execution on the **same `PlanStep` object** via `step._pending_proposal`, and survives `copy.copy(step)`, but does **NOT** survive `Plan`/step reconstruction, `copy.deepcopy(step)` (contains `threading.RLock`), cross-executor reconstruction with new step objects, or process restart (no `ToolProposal` DB persistence). Also, step retries (`core/executor.py:907-915`) reuse the now-`FAILED` `step._pending_proposal`.
   - **SEC-04:** Hardened prerequisite resolution applies to `AgentPlanner.build_plan_from_reasoning` (`core/planner.py:707-964`); non-reasoning `AgentPlanner._build_and_validate_plan` (`core/planner.py:3587-3711`) still silently ignores unknown `dependencies`, and `Plan.validate_acyclic()` (`core/planner.py:144-173`) silently strips self-deps/missing refs if called standalone.
   - **FS-01:** `FileWriteTextTool` & `FileEditTextTool` catch `PermissionError` and had `requires_approval` lowered to `False`; other modifying `file_tools.py` tools do not catch `PermissionError`; `integrations/adapters/filesystem_adapter.py:82-106` bypasses `PathSecurityService` completely; TOCTOU kernel handle validation exists for reads (`safe_open_for_reading`), not writes/moves/deletes.

---

## 1. Git Evidence

### 1.1 Command Captures

```text
> git rev-parse HEAD
1f317e2f26d21a15bf73df970b612094ace334f2

> git status --short --branch
## master...origin/master
 M core/approval.py
 M core/executor.py
 M core/permissions.py
 M core/planner.py
 M core/reasoning/solver.py
 M core/tool_proposal.py
 M data/authorized_directories.json
 M tests/unit/test_phase_b1_critical_remediation.py
 M tests/unit/test_phase_b1_forensic_certification.py
 M tools/filesystem/file_tools.py
?? data/personal_memory.db-shm
?? data/personal_memory.db-wal
?? docs/reports/PHASE_B1_FINAL_INDEPENDENT_FORENSIC_AUDIT_REPORT.md
?? docs/reports/PHASE_B1_FINAL_SECURITY_CLOSURE_REPORT.md

> git diff --stat
 core/approval.py                                   |   2 +-
 core/executor.py                                   | 126 ++-
 core/permissions.py                                |   4 +
 core/planner.py                                    | 147 +--
 core/reasoning/solver.py                           |  20 +-
 core/tool_proposal.py                              | 203 ++++-
 data/authorized_directories.json                   |  64 +-
 tests/unit/test_phase_b1_critical_remediation.py   | 989 +++++++++++++++++++++
 tests/unit/test_phase_b1_forensic_certification.py |   1 +
 tools/filesystem/file_tools.py                     |  28 +-
 10 files changed, 1380 insertions(+), 204 deletions(-)

> git diff --name-only
core/approval.py
core/executor.py
core/permissions.py
core/planner.py
core/reasoning/solver.py
core/tool_proposal.py
data/authorized_directories.json
tests/unit/test_phase_b1_critical_remediation.py
tests/unit/test_phase_b1_forensic_certification.py
tools/filesystem/file_tools.py

> git diff --cached --stat
(empty — 0 staged files)

> git ls-files --others --exclude-standard
data/personal_memory.db-shm
data/personal_memory.db-wal
docs/reports/PHASE_B1_FINAL_INDEPENDENT_FORENSIC_AUDIT_REPORT.md
docs/reports/PHASE_B1_FINAL_SECURITY_CLOSURE_REPORT.md
```

- **Ignored Secret Key Status (`.gitignore` lines 35–36: `.proposal_key`, `data/.proposal_key`):**
  Non-secret metadata check via Python (`Path("data/.proposal_key").stat().st_size` and `_verify_file_permissions`): `exists: True size: 32 acl_verified: True`. Key contents were never opened, read, or printed.

### 1.2 Explicitly Identified Unexpected Modifications

1. **`data/authorized_directories.json` (Tracked File Mutated by Tests):**
   Tests in `tests/unit/test_phase_b1_critical_remediation.py` (`lines 2447–2448`, `2459–2462`) and `tests/unit/test_filesystem_reliability.py` invoke `get_path_security_service()` without overriding `storage_path`, writing transient `C:\Users\aradb\AppData\Local\Temp\pytest-of-ARAD\pytest-646\...`, `pytest-647\...`, and `jarvis_fs_test_*` entries into the tracked repository file.
2. **`data/personal_memory.db-shm` & `data/personal_memory.db-wal` (Untracked SQLite WAL Sidecars):**
   `.gitignore` ignores `data/*.db`, `data/*.sqlite3`, `data/*.sqlite` (`lines 42–44`), **not** `*.db-shm` or `*.db-wal`, leaving untracked WAL/SHM artifacts in `git status`.
3. **Test-Compatibility Helper Methods Added to Production Classes:**
   - `core/executor.py:1445–1455`: `AgentExecutor._execute_plan_step` added solely as a wrapper around `_execute_single_step` with `Optional[Plan]` fallback for tests.
   - `core/permissions.py:144–146`: `StrictDefaultDenyPermissionManager.grant_category` added as an alias for `grant`.
4. **Formatting Drift Against CI Workflow:**
   `core/executor.py`, `core/planner.py`, and `core/tool_proposal.py` currently fail `.venv\Scripts\ruff.exe format --check .`.
5. **Prior Report Inaccuracy:**
   Untracked report `docs/reports/PHASE_B1_FINAL_INDEPENDENT_FORENSIC_AUDIT_REPORT.md` states `ruff format --check ... All files already formatted. Exit code: 0` and `READY FOR PRODUCTION COMMIT & PUSH`, which does not match actual `ruff format --check` output or the dirty `data/authorized_directories.json` diff.

### 1.3 Complete Verbatim Diff for Modified Tracked Files (Non-Test Files + Certification Test + Remediation Test Delta)

#### `core/approval.py`, `core/executor.py`, `core/permissions.py`, `core/planner.py`, `core/reasoning/solver.py`, `core/tool_proposal.py`, `tests/unit/test_phase_b1_forensic_certification.py`, `tools/filesystem/file_tools.py`

```diff
diff --git a/core/approval.py b/core/approval.py
index a9d3248..1c1b352 100644
--- a/core/approval.py
+++ b/core/approval.py
@@ -213,7 +213,7 @@ class ApprovalManager:
         initial_sig = proposal.compute_signature()
 
         with self._lock:
-            proposal.status = ProposalStatus.PENDING_APPROVAL
+            proposal.request_approval()
             self._pending_proposals[proposal_id] = proposal
             self._decision_events[proposal_id] = event
             self._initial_signatures[proposal_id] = initial_sig
diff --git a/core/executor.py b/core/executor.py
index bf67db7..ec8e7c9 100644
--- a/core/executor.py
+++ b/core/executor.py
@@ -545,6 +545,7 @@ class AgentExecutor:
                     rationale=step.description or rationale,
                 )
             step.tool_proposal_id = proposal.proposal_id
+            step._pending_proposal = proposal
 
             if self.event_bus:
                 self.event_bus.publish(
@@ -561,47 +562,64 @@ class AgentExecutor:
                     )
                 )
 
-            # Security Approval Check:
-            # - CRITICAL operations must NEVER bypass explicit user approval, regardless of auto_approve or autonomous mode.
-            # - HIGH risk and browser-sensitive operations must NEVER bypass approval, regardless of auto_approve or autonomous mode.
-            # - Tool metadata declaring requires_approval=True must be respected and cannot be bypassed by auto_approve or low-risk auto-approval.
-            # - In autonomous mode, bounded medium/low-risk non-sensitive operations (e.g. file writing in authorized dirs) proceed autonomously.
+            # Security Approval Check (DEFECT SEC-01):
+            # Conditions that MANDATORILY require user confirmation:
+            # 1. Risk level is CRITICAL
+            # 2. Risk level is HIGH
+            # 3. Tool metadata explicitly declares requires_approval=True
+            # 4. Decision Gateway explicitly requires approval (dec_req_approval=True)
+            # 5. Browser sensitive or payment/submission operations (_browser_sensitive=True)
+            # Neither auto_approve nor autonomous/aggressive mode may override conditions 1-5.
             is_critical = risk == RiskLevel.CRITICAL
             is_high = risk == RiskLevel.HIGH
             is_browser_sensitive = bool(proposal_args.get("_browser_sensitive"))
-            explicit_tool_requires_approval = bool(
+            tool_declares_approval = bool(
                 tool_def and getattr(tool_def, "requires_approval", False)
             )
-            is_autonomous = (
-                getattr(self.settings, "agent_mode", "balanced") == "autonomous"
-                or getattr(context, "agent_mode", "balanced") == "autonomous"
-            )
+            gateway_requires_approval = bool(dec_req_approval)
+
+            approval_reason = None
+            if is_critical:
+                approval_reason = "CRITICAL risk operation requires mandatory user approval"
+            elif is_high:
+                approval_reason = "HIGH risk operation requires mandatory user approval"
+            elif is_browser_sensitive:
+                approval_reason = (
+                    "Browser sensitive/submission operation requires mandatory user approval"
+                )
+            elif tool_declares_approval:
+                approval_reason = (
+                    f"Tool '{step.tool_name}' metadata explicitly declares requires_approval=True"
+                )
+            elif gateway_requires_approval:
+                approval_reason = f"Decision Gateway explicitly required approval: {rationale}"
 
-            # 1. Mandatory security approval tiers: CRITICAL, HIGH, or browser-sensitive
-            # These can NEVER be bypassed by auto_approve OR autonomous mode
-            if is_critical or is_high or is_browser_sensitive:
-                needs_user_confirmation = True
-            # 2. Tool metadata declaring requires_approval:
-            # auto_approve and low-risk auto-approval cannot bypass explicit requires_approval.
-            # Only autonomous mode can execute bounded non-high/non-critical tools.
-            elif explicit_tool_requires_approval:
-                needs_user_confirmation = not is_autonomous
-            # 3. Autonomous mode or context auto_approve allows bounded non-critical operations
-            elif is_autonomous or getattr(context, "auto_approve", False):
-                needs_user_confirmation = False
-            # 4. Central Decision Gateway requirement or risk-based policy
-            elif req_approval or not self.settings.agent_auto_approve_low_risk:
+            if approval_reason is not None:
                 needs_user_confirmation = True
             else:
-                needs_user_confirmation = False
+                active_mode = getattr(context, "agent_mode", None) or getattr(
+                    self.settings, "agent_mode", "balanced"
+                )
+                if active_mode == "aggressive":
+                    active_mode = "autonomous"
+
+                if active_mode == "autonomous" or getattr(context, "auto_approve", False):
+                    needs_user_confirmation = False
+                elif req_approval or not self.settings.agent_auto_approve_low_risk:
+                    needs_user_confirmation = True
+                else:
+                    needs_user_confirmation = False
 
             if needs_user_confirmation and not proposal.is_valid_approval():
-                proposal.status = ProposalStatus.PENDING_APPROVAL
+                proposal.request_approval()
                 step.status = StepStatus.WAITING_APPROVAL
                 step._pending_proposal = proposal  # type: ignore[attr-defined]
 
                 # Transition to WAITING_FOR_APPROVAL
-                if self.state_machine.current_state != AgentState.WAITING_FOR_APPROVAL:
+                if self.state_machine.current_state in (
+                    AgentState.PLAN_READY,
+                    AgentState.EXECUTING,
+                ) and self.state_machine.current_state != AgentState.WAITING_FOR_APPROVAL:
                     self.state_machine.transition_to(
                         AgentState.WAITING_FOR_APPROVAL,
                         reason=f"Tool '{step.tool_name}' requires approval",
@@ -765,6 +783,44 @@ class AgentExecutor:
                             )
                         )
                     return "replan_needed"
+            else:
+                # Automatic execution path: strictly transition PROPOSED -> APPROVED -> EXECUTING
+                if proposal.status != ProposalStatus.EXECUTING:
+                    if proposal.status not in (ProposalStatus.APPROVED, ProposalStatus.EXECUTING):
+                        if proposal.status in (
+                            ProposalStatus.REJECTED,
+                            ProposalStatus.CANCELLED,
+                            ProposalStatus.EXPIRED,
+                            ProposalStatus.EXECUTED,
+                            ProposalStatus.FAILED,
+                        ):
+                            logger.error(
+                                f"Cannot execute proposal in terminal status '{proposal.status.value}'"
+                            )
+                            step.status = StepStatus.FAILED
+                            step.error = f"Proposal is in terminal status: {proposal.status.value}"
+                            return "replan_needed"
+                        try:
+                            proposal.approve()
+                        except ValueError as v_err:
+                            logger.error(f"Failed to auto-approve proposal: {v_err}")
+                            step.status = StepStatus.FAILED
+                            step.error = str(v_err)
+                            return "replan_needed"
+                    if not proposal.consume_for_execution():
+                        proposal.mark_failed(
+                            "Automatic execution authorization could not be consumed"
+                        )
+                        step.status = StepStatus.FAILED
+                        step.error = "Automatic execution authorization could not be consumed"
+                        if self.event_bus:
+                            self.event_bus.publish(
+                                AgentEvent(
+                                    event_type=AgentEventType.STEP_FAILED,
+                                    payload={"step_id": step.step_id, "error": step.error},
+                                )
+                            )
+                        return "replan_needed"
 
             # Execute tool safely via registry, injecting proposal_id for permission verification
             exec_params = dict(step.parameters)
@@ -780,10 +836,6 @@ class AgentExecutor:
                     ProposalStatus.EXECUTING,
                 )
 
-            # Transition proposal to EXECUTING during dispatch
-            if proposal.status != ProposalStatus.EXECUTING:
-                proposal.status = ProposalStatus.EXECUTING
-
             try:
                 tool_res = self.tool_registry.execute_tool(
                     tool_name=step.tool_name,
@@ -1390,6 +1442,18 @@ class AgentExecutor:
         step.status = StepStatus.COMPLETED
         return "success"
 
+    def _execute_plan_step(
+        self,
+        step: PlanStep,
+        context: ExecutionContext,
+        wait_for_approval: bool = False,
+        plan: Plan | None = None,
+    ) -> str:
+        """Execute a single plan step with fallback container for standalone execution testing."""
+        if plan is None:
+            plan = Plan(goal="Single step execution", steps=[step])
+        return self._execute_single_step(step, plan, context, wait_for_approval=wait_for_approval)
+
     def _verify_postcondition(
         self,
         tool_name: str,
diff --git a/core/permissions.py b/core/permissions.py
index 759033e..eee975b 100644
--- a/core/permissions.py
+++ b/core/permissions.py
@@ -141,6 +141,10 @@ class StrictDefaultDenyPermissionManager(BasePermissionManager):
         """Allow an entire permission category."""
         self._allowed_categories.add(category)
 
+    def grant_category(self, category: PermissionCategory) -> None:
+        """Allow an entire permission category (alias for grant)."""
+        self.grant(category)
+
     def revoke(self, category: PermissionCategory) -> None:
         """Revoke permission for a category."""
         self._allowed_categories.discard(category)
diff --git a/core/planner.py b/core/planner.py
index a7aa730..3e3fd26 100644
--- a/core/planner.py
+++ b/core/planner.py
@@ -736,25 +736,58 @@ class AgentPlanner:
         parsed_steps: list[PlanStep] = []
         step_id_map: dict[Any, str] = {}
 
-        # 1. First pass: establish step identity and index mapping, and detect duplicate IDs
-        seen_step_identifiers: set[Any] = set()
+        def _normalize_step_identifier(raw: Any) -> str:
+            s = str(raw).strip()
+            # Canonicalize references like "Step 1 completed", "Step 1 done", "step_1", "#1", 1
+            m = re.match(
+                r"^(?:step[_\s]*|#)?(\d+)(?:\s+(?:completed|done|finished|executed))?$",
+                s,
+                re.IGNORECASE,
+            )
+            if m:
+                return m.group(1)
+            s_lower = s.lower()
+            if s_lower.startswith("step_") or s_lower.startswith("step "):
+                s = s[5:].strip()
+            elif s.startswith("#"):
+                s = s[1:].strip()
+            return s
+
+        # 1. First pass: establish step identity and index mapping, and detect duplicate IDs and collisions
+        seen_canonical_ids: set[str] = set()
         raw_step_entries: list[dict[str, Any]] = []
 
         for idx, s_data in enumerate(reasoning_steps):
-            raw_id = s_data.get("step_id") or s_data.get("id") or s_data.get("step") or (idx + 1)
-            if raw_id in seen_step_identifiers:
+            raw_id = s_data.get("step_id") or s_data.get("id") or s_data.get("step")
+            if raw_id is None:
+                raw_id = idx + 1
+
+            norm_id = _normalize_step_identifier(raw_id)
+            if not norm_id:
                 raise PlanValidationError(
-                    f"Duplicate step identifier '{raw_id}' detected in reasoning plan."
+                    f"Invalid empty step identifier in reasoning step at index {idx}."
                 )
-            seen_step_identifiers.add(raw_id)
+
+            if norm_id in seen_canonical_ids:
+                raise PlanValidationError(
+                    f"Duplicate step identifier collision '{raw_id}' (normalized: '{norm_id}') detected in reasoning plan."
+                )
+            seen_canonical_ids.add(norm_id)
+
             new_uuid = str(uuid.uuid4())
-            step_id_map[raw_id] = new_uuid
+            step_id_map[norm_id] = new_uuid
             step_id_map[str(raw_id)] = new_uuid
-            step_id_map[f"step_{idx + 1}"] = new_uuid
+            step_id_map[raw_id] = new_uuid
+            step_id_map[f"step_{norm_id}"] = new_uuid
             step_id_map[f"step_{raw_id}"] = new_uuid
+            if norm_id.isdigit():
+                step_id_map[int(norm_id)] = new_uuid
+            step_id_map[f"step_index_{idx + 1}"] = new_uuid
+
             raw_step_entries.append(
                 {
                     "raw_id": raw_id,
+                    "norm_id": norm_id,
                     "uuid": new_uuid,
                     "data": s_data,
                     "idx": idx,
@@ -819,74 +852,78 @@ class AgentPlanner:
             stype = StepType.TOOL_CALL if target_tool else StepType.THOUGHT
             params = dict(s_data.get("parameters") or {})
 
-            # Real prerequisite resolution: support ID references, multiple prereqs, and non-sequential dependencies
+            # Prerequisite resolution: support ID references, multiple prereqs, and non-sequential dependencies
             deps: list[str] = []
             prereqs = s_data.get("prerequisites", [])
             if isinstance(prereqs, (str, int)):
                 prereqs = [prereqs]
 
             for req in prereqs:
-                if not req:
+                if req is None or req == "":
                     continue
-                # 1. Direct match in step_id_map (integer, string, step_X)
+
+                norm_req = _normalize_step_identifier(req)
                 resolved_dep = None
-                if req in step_id_map:
+
+                # 1. Direct match in step_id_map
+                if norm_req in step_id_map:
+                    resolved_dep = step_id_map[norm_req]
+                elif req in step_id_map:
                     resolved_dep = step_id_map[req]
                 elif str(req) in step_id_map:
                     resolved_dep = step_id_map[str(req)]
                 elif str(req).lower().replace(" ", "_") in step_id_map:
                     resolved_dep = step_id_map[str(req).lower().replace(" ", "_")]
-                elif isinstance(req, int):
-                    # Explicit integer step reference not found in step_id_map
-                    raise PlanValidationError(
-                        f"Unknown prerequisite reference '{req}' in step '{step_idx}'."
-                    )
-                else:
-                    # Check if req mentions a step number (e.g. "step 1", "step_1", "#1")
-                    match = re.search(r"\b(?:step|#)\s*(\d+)\b", str(req), re.IGNORECASE)
-                    if match:
-                        n = int(match.group(1))
-                        if n in step_id_map:
-                            resolved_dep = step_id_map[n]
-                        elif str(n) in step_id_map:
-                            resolved_dep = step_id_map[str(n)]
-                        else:
-                            raise PlanValidationError(
-                                f"Unknown prerequisite reference '{req}' in step '{step_idx}'."
-                            )
 
-                if resolved_dep:
+                if resolved_dep is not None:
                     if resolved_dep == new_id:
                         raise PlanValidationError(
                             f"Step '{step_idx}' cannot declare itself as a prerequisite (self-dependency)."
                         )
                     if resolved_dep not in deps:
                         deps.append(resolved_dep)
-                else:
-                    # If prerequisite is a natural language condition (not referring to a specific step ID),
-                    # check if it matches an earlier step's action or description, or fall back safely to preceding step
-                    matched_earlier = False
-                    req_str = str(req).lower()
-                    for earlier in raw_step_entries[:idx]:
-                        e_desc = str(earlier["data"].get("description", "")).lower()
-                        e_action = str(earlier["data"].get("action", "")).lower()
-                        if req_str in e_desc or req_str in e_action or e_action in req_str:
-                            e_uuid = earlier["uuid"]
-                            if e_uuid not in deps:
-                                deps.append(e_uuid)
-                            matched_earlier = True
-                            break
+                    continue
 
-                    if not matched_earlier:
-                        if isinstance(req, int) or (isinstance(req, str) and req.isdigit()):
-                            raise PlanValidationError(
-                                f"Unknown prerequisite reference '{req}' in step '{step_idx}'."
-                            )
-                        # Natural language prerequisite: bind to immediately preceding step if available
-                        if idx > 0 and parsed_steps:
-                            prev_id = parsed_steps[idx - 1].step_id
-                            if prev_id not in deps:
-                                deps.append(prev_id)
+                # 2. Unknown numeric reference fails closed
+                if norm_req.isdigit() or isinstance(req, int):
+                    raise PlanValidationError(
+                        f"Unknown numeric prerequisite reference / Unknown prerequisite reference '{req}' in step '{step_idx}'."
+                    )
+
+                # 3. Natural language prerequisite resolution (unambiguous match only)
+                req_str = str(req).lower().strip()
+                matching_earlier = []
+                for earlier in raw_step_entries[:idx]:
+                    e_desc = str(earlier["data"].get("description", "")).lower()
+                    e_action = str(earlier["data"].get("action", "")).lower()
+                    if (e_action and req_str == e_action) or (e_desc and req_str == e_desc) or (
+                        len(req_str) >= 4
+                        and (
+                            (e_desc and req_str in e_desc)
+                            or (e_action and req_str in e_action)
+                            or (e_action and e_action in req_str)
+                        )
+                    ):
+                        matching_earlier.append(earlier)
+
+                if len(matching_earlier) == 1:
+                    e_uuid = matching_earlier[0]["uuid"]
+                    if e_uuid == new_id:
+                        raise PlanValidationError(
+                            f"Step '{step_idx}' cannot declare itself as a prerequisite (self-dependency)."
+                        )
+                    if e_uuid not in deps:
+                        deps.append(e_uuid)
+                elif len(matching_earlier) > 1:
+                    matched_ids = [m["raw_id"] for m in matching_earlier]
+                    raise PlanValidationError(
+                        f"Ambiguous natural-language prerequisite reference '{req}' in step '{step_idx}' matches multiple earlier steps: {matched_ids}."
+                    )
+                else:
+                    # Unknown textual prerequisite: NEVER silently attach to preceding step
+                    raise PlanValidationError(
+                        f"Unknown textual prerequisite reference '{req}' in step '{step_idx}' cannot be resolved to any preceding step."
+                    )
 
             step = PlanStep(
                 step_id=new_id,
diff --git a/core/reasoning/solver.py b/core/reasoning/solver.py
index 45da315..d437ae6 100644
--- a/core/reasoning/solver.py
+++ b/core/reasoning/solver.py
@@ -336,7 +336,7 @@ class MultiStepProblemSolver:
                     "step": 1,
                     "action": "inspect_diagnostics",
                     "description": f"Inspect repository telemetry, log files, and stack traces{target_desc}.",
-                    "prerequisites": ["Workspace directory accessible"],
+                    "prerequisites": [],
                     "verification_criteria": "Error traces and diagnostic symptoms identified.",
                     "risk_level": RiskLevel.READ_ONLY.value,
                     "status": "pending",
@@ -401,7 +401,7 @@ class MultiStepProblemSolver:
                     "step": 1,
                     "action": "validate_path_security",
                     "description": f"Validate path authorization within workspace boundaries for '{target_name}'.",
-                    "prerequisites": ["Target path specified"],
+                    "prerequisites": [],
                     "verification_criteria": "Path is confirmed inside authorized workspace roots.",
                     "risk_level": RiskLevel.READ_ONLY.value,
                     "status": "pending",
@@ -411,7 +411,7 @@ class MultiStepProblemSolver:
                     "step": 2,
                     "action": "inspect_pre_state",
                     "description": f"Inspect existing file or directory state prior to modifying '{target_name}'.",
-                    "prerequisites": ["Path security validated"],
+                    "prerequisites": ["validate_path_security"],
                     "verification_criteria": "Pre-execution state recorded and backups prepared if needed.",
                     "risk_level": RiskLevel.READ_ONLY.value,
                     "status": "pending",
@@ -421,7 +421,7 @@ class MultiStepProblemSolver:
                     "step": 3,
                     "action": "execute_modification",
                     "description": f"Apply bounded file modification or creation for '{target_name}'.",
-                    "prerequisites": ["Pre-state verified", "Authorization confirmed"],
+                    "prerequisites": ["inspect_pre_state"],
                     "verification_criteria": "Tool execution returns success status with exit code 0.",
                     "risk_level": RiskLevel.REVERSIBLE_MODIFICATION.value,
                     "status": "pending",
@@ -431,7 +431,7 @@ class MultiStepProblemSolver:
                     "step": 4,
                     "action": "verify_file_outcome",
                     "description": f"Independently verify target '{target_name}' exists on disk with expected content.",
-                    "prerequisites": ["Modification step completed"],
+                    "prerequisites": ["execute_modification"],
                     "verification_criteria": "Target exists, size > 0, and content matches expected modification.",
                     "risk_level": RiskLevel.READ_ONLY.value,
                     "status": "pending",
@@ -446,7 +446,7 @@ class MultiStepProblemSolver:
                     "step": 1,
                     "action": "search_project_files",
                     "description": f"Search and locate target files matching '{target_name}'.",
-                    "prerequisites": ["Authorized workspace path accessible"],
+                    "prerequisites": [],
                     "verification_criteria": "Matching files identified within authorized directory.",
                     "risk_level": RiskLevel.READ_ONLY.value,
                     "status": "pending",
@@ -456,7 +456,7 @@ class MultiStepProblemSolver:
                     "step": 2,
                     "action": "inspect_target_content",
                     "description": f"Inspect file content and metadata for '{target_name}'.",
-                    "prerequisites": ["Target file located"],
+                    "prerequisites": ["search_project_files"],
                     "verification_criteria": "File successfully read and parsed without error.",
                     "risk_level": RiskLevel.READ_ONLY.value,
                     "status": "pending",
@@ -466,7 +466,7 @@ class MultiStepProblemSolver:
                     "step": 3,
                     "action": "synthesize_findings",
                     "description": f"Synthesize inspected findings to answer inquiry regarding '{target_name}'.",
-                    "prerequisites": ["File content parsed"],
+                    "prerequisites": ["inspect_target_content"],
                     "verification_criteria": "Response accurately reflects verified file contents.",
                     "risk_level": RiskLevel.READ_ONLY.value,
                     "status": "pending",
@@ -484,7 +484,7 @@ class MultiStepProblemSolver:
                     "step": 1,
                     "action": "inspect_process_state",
                     "description": f"Inspect active Windows processes and window handles for '{app_name}'.",
-                    "prerequisites": ["System process querying available"],
+                    "prerequisites": [],
                     "verification_criteria": "Current process running state determined.",
                     "risk_level": RiskLevel.READ_ONLY.value,
                     "status": "pending",
@@ -518,7 +518,7 @@ class MultiStepProblemSolver:
                 "step": 1,
                 "action": "validate_prerequisites",
                 "description": f"Validate execution prerequisites, authorization, and constraints for: {goal}",
-                "prerequisites": ["User instruction received"],
+                "prerequisites": [],
                 "verification_criteria": "All operational constraints satisfied.",
                 "risk_level": RiskLevel.READ_ONLY.value,
                 "status": "pending",
diff --git a/core/tool_proposal.py b/core/tool_proposal.py
index 8ee3e9a..36f7aa5 100644
--- a/core/tool_proposal.py
+++ b/core/tool_proposal.py
@@ -8,6 +8,7 @@ import hmac
 import json
 import logging
 import os
+import re
 import secrets
 import threading
 import uuid
@@ -29,6 +30,57 @@ _CACHED_SIGNING_KEY: bytes | None = None
 _KEY_LOCK = threading.Lock()
 
 
+def _get_trusted_principals() -> set[str]:
+    """Retrieve the set of explicitly allowlisted Windows security principals.
+
+    Allowed:
+    - Current process user (username and domain\\username)
+    - Current process user SID (from whoami /user)
+    - Local SYSTEM (NT AUTHORITY\\SYSTEM, SYSTEM, S-1-5-18, *S-1-5-18)
+    - Local Administrators (BUILTIN\\Administrators, Administrators, S-1-5-32-544, *S-1-5-32-544)
+    """
+    trusted = {
+        "NT AUTHORITY\\SYSTEM",
+        "SYSTEM",
+        "S-1-5-18",
+        "*S-1-5-18",
+        "BUILTIN\\ADMINISTRATORS",
+        "ADMINISTRATORS",
+        "S-1-5-32-544",
+        "*S-1-5-32-544",
+    }
+    username = os.environ.get("USERNAME", "").strip().upper()
+    user_domain = os.environ.get("USERDOMAIN", "").strip().upper()
+    if username:
+        trusted.add(username)
+    if user_domain:
+        trusted.add(user_domain)
+        trusted.add(f"{user_domain}\\")
+    if user_domain and username:
+        trusted.add(f"{user_domain}\\{username}")
+
+    if os.name == "nt":
+        try:
+            import subprocess
+
+            res = subprocess.run(["whoami", "/user"], capture_output=True, text=True, check=False)
+            if res.returncode == 0:
+                match = re.search(r"(S-1-5-[0-9-]+)", res.stdout)
+                if match:
+                    sid = match.group(1).upper()
+                    trusted.add(sid)
+                    trusted.add(f"*{sid}")
+                for line in res.stdout.splitlines():
+                    if "\\" in line and not line.startswith("="):
+                        parts = line.split()
+                        if parts:
+                            trusted.add(parts[0].upper())
+        except Exception as exc:
+            logger.debug(f"Could not resolve user SID via whoami: {exc}")
+
+    return trusted
+
+
 def _restrict_file_permissions(file_path: Path) -> bool:
     """Restrict access permissions to current owner, SYSTEM, and Administrators.
 
@@ -60,9 +112,9 @@ def _restrict_file_permissions(file_path: Path) -> bool:
             "/grant:r",
             f"{user_spec}:(F)",
             "/grant:r",
-            "SYSTEM:(F)",
+            "*S-1-5-18:(F)",
             "/grant:r",
-            "Administrators:(F)",
+            "*S-1-5-32-544:(F)",
         ]
         res = subprocess.run(cmd, capture_output=True, text=True, check=False)
         if res.returncode != 0:
@@ -73,22 +125,31 @@ def _restrict_file_permissions(file_path: Path) -> bool:
 
         # Post-condition verification: inspect resulting Windows ACL directly
         return _verify_file_permissions(resolved)
-    return True
+    return _verify_file_permissions(resolved)
 
 
 def _verify_file_permissions(file_path: Path) -> bool:
-    """Verify that file ACL is restricted to authorized identities (owner/SYSTEM/Administrators).
-
-    On Windows, uses `icacls` to verify that no unauthorized principals (e.g. Everyone, Users) have access.
-    Returns True if ACL is verified secure, False otherwise.
+    """Verify that file ACL is strictly restricted to authorized identities.
+
+    On non-Windows platforms, verifies file mode (0600 or tighter).
+    On Windows, executes `icacls` to perform complete DACL inspection:
+    - Fails closed on command errors or execution failure.
+    - Fails closed if output cannot be parsed.
+    - Rejects any inherited permissions (ACE containing (I)).
+    - Rejects any ACE granting access to unallowlisted principals.
+    - Allows only explicitly trusted identities (Current User, SYSTEM, Administrators).
     """
-    if os.name != "nt":
-        return True
-
     resolved = file_path.resolve()
     if not resolved.exists():
         return False
 
+    if os.name != "nt":
+        try:
+            mode = resolved.stat().st_mode
+            return (mode & 0o077) == 0
+        except Exception:
+            return False
+
     import subprocess
 
     cmd = ["icacls", str(resolved)]
@@ -99,20 +160,59 @@ def _verify_file_permissions(file_path: Path) -> bool:
         )
         return False
 
-    out = res.stdout.upper()
-    # Check for success marker
-    if "SUCCESSFULLY PROCESSED 1 FILES" not in out:
+    out = res.stdout.strip()
+    out_upper = out.upper()
+    if (
+        "SUCCESSFULLY PROCESSED 1 FILES" not in out_upper
+        or "FAILED PROCESSING 0 FILES" not in out_upper
+    ):
         return False
 
-    # Check that broad public groups are NOT granted access
-    insecure_principals = (
-        "\\EVERYONE",
-        "BUILTIN\\USERS",
-        "NT AUTHORITY\\AUTHENTICATED USERS",
-    )
-    for principal in insecure_principals:
-        if principal in out:
-            logger.warning(f"Insecure principal '{principal}' found in file ACL for '{resolved}'.")
+    trusted_principals = _get_trusted_principals()
+
+    lines = out.splitlines()
+    entries: list[tuple[str, str]] = []
+    file_path_str = str(resolved).upper()
+    file_name_str = resolved.name.upper()
+
+    for i, raw_line in enumerate(lines):
+        line = raw_line.strip()
+        if not line or "SUCCESSFULLY PROCESSED" in line.upper():
+            continue
+        if i == 0:
+            line_up = line.upper()
+            if line_up.startswith(file_path_str):
+                line = line[len(file_path_str) :].strip()
+            elif line_up.startswith(file_name_str):
+                line = line[len(file_name_str) :].strip()
+
+        if ":" not in line:
+            continue
+
+        p, _, perms = line.partition(":")
+        principal = p.strip()
+        permissions = perms.strip()
+        if not principal or not permissions:
+            return False
+        entries.append((principal, permissions))
+
+    if not entries:
+        return False
+
+    for princ, perms in entries:
+        # 1. Reject inherited permissions
+        if "(I)" in perms.upper() or perms.upper().startswith("I"):
+            logger.warning(
+                f"Unexpected inherited permissions '{perms}' for principal '{princ}' on '{resolved}'."
+            )
+            return False
+
+        # 2. Reject unallowlisted or unknown principals
+        norm_p = princ.upper().lstrip("*")
+        if norm_p not in trusted_principals and norm_p.rstrip("\\") not in trusted_principals:
+            logger.warning(
+                f"Unauthorized security principal '{princ}' found in ACL for '{resolved}'."
+            )
             return False
 
     return True
@@ -373,6 +473,22 @@ class ToolProposal:
         mac = hmac.new(signing_key, canonical_bytes, hashlib.sha256).hexdigest()
         return f"v1:{mac}"
 
+    def request_approval(self) -> None:
+        """Transition proposal from PROPOSED or CREATED to PENDING_APPROVAL."""
+        with getattr(self, "_lock", threading.RLock()):
+            if self.status in (
+                ProposalStatus.REJECTED,
+                ProposalStatus.CANCELLED,
+                ProposalStatus.EXPIRED,
+                ProposalStatus.EXECUTING,
+                ProposalStatus.EXECUTED,
+                ProposalStatus.FAILED,
+            ):
+                raise ValueError(
+                    f"Cannot request approval for proposal in terminal status '{self.status.value}'"
+                )
+            self.status = ProposalStatus.PENDING_APPROVAL
+
     def approve(
         self, key: bytes | str | None = None, expires_in_seconds: float | None = None
     ) -> None:
@@ -387,7 +503,7 @@ class ToolProposal:
                 ProposalStatus.FAILED,
             ):
                 raise ValueError(
-                    f"Cannot approve proposal in terminal status '{self.status.value}'"
+                    f"Cannot approve proposal in terminal status '{self.status.value}'; already {self.status.value}"
                 )
             if self.status == ProposalStatus.APPROVED:
                 raise ValueError(
@@ -416,14 +532,16 @@ class ToolProposal:
         """Deny authorization for the proposal."""
         with getattr(self, "_lock", threading.RLock()):
             if self.status in (
+                ProposalStatus.EXECUTING,
                 ProposalStatus.EXECUTED,
                 ProposalStatus.FAILED,
                 ProposalStatus.CANCELLED,
                 ProposalStatus.EXPIRED,
+                ProposalStatus.REJECTED,
             ):
-                raise ValueError(f"Cannot reject proposal in terminal status '{self.status.value}'")
-            if self.status == ProposalStatus.REJECTED:
-                return
+                raise ValueError(
+                    f"Cannot reject proposal in terminal status '{self.status.value}'"
+                )
             self.status = ProposalStatus.REJECTED
             self.error = reason
             self.approved_signature = None
@@ -432,14 +550,16 @@ class ToolProposal:
         """Mark proposal as expired due to timeout."""
         with getattr(self, "_lock", threading.RLock()):
             if self.status in (
+                ProposalStatus.EXECUTING,
                 ProposalStatus.EXECUTED,
                 ProposalStatus.FAILED,
                 ProposalStatus.CANCELLED,
                 ProposalStatus.REJECTED,
+                ProposalStatus.EXPIRED,
             ):
-                raise ValueError(f"Cannot expire proposal in terminal status '{self.status.value}'")
-            if self.status == ProposalStatus.EXPIRED:
-                return
+                raise ValueError(
+                    f"Cannot expire proposal in terminal status '{self.status.value}'"
+                )
             self.status = ProposalStatus.EXPIRED
             self.error = reason
             self.approved_signature = None
@@ -448,14 +568,16 @@ class ToolProposal:
         """Cancel the in-flight proposal."""
         with getattr(self, "_lock", threading.RLock()):
             if self.status in (
+                ProposalStatus.EXECUTING,
                 ProposalStatus.EXECUTED,
                 ProposalStatus.FAILED,
                 ProposalStatus.EXPIRED,
                 ProposalStatus.REJECTED,
+                ProposalStatus.CANCELLED,
             ):
-                raise ValueError(f"Cannot cancel proposal in terminal status '{self.status.value}'")
-            if self.status == ProposalStatus.CANCELLED:
-                return
+                raise ValueError(
+                    f"Cannot cancel proposal in terminal status '{self.status.value}'"
+                )
             self.status = ProposalStatus.CANCELLED
             self.error = reason
             self.approved_signature = None
@@ -506,10 +628,12 @@ class ToolProposal:
     def consume_for_execution(self, key: bytes | str | None = None) -> bool:
         """Atomically verify and consume the proposal authorization for single execution.
 
-        Transitions state from APPROVED to EXECUTING.
+        Transitions state strictly from APPROVED to EXECUTING.
         Returns False if not validly approved, already consumed, expired, or tampered.
         """
         with getattr(self, "_lock", threading.RLock()):
+            if self.status != ProposalStatus.APPROVED:
+                return False
             if getattr(self, "_consumed", False):
                 return False
             if not self.is_valid_approval(key=key):
@@ -519,15 +643,11 @@ class ToolProposal:
             return True
 
     def mark_executed(self, result: Any) -> None:
-        """Record successful execution result."""
+        """Record successful execution result. Allowed ONLY from EXECUTING state."""
         with getattr(self, "_lock", threading.RLock()):
-            if self.status not in (
-                ProposalStatus.EXECUTING,
-                ProposalStatus.APPROVED,
-                ProposalStatus.PROPOSED,
-            ):
+            if self.status != ProposalStatus.EXECUTING:
                 raise ValueError(
-                    f"Cannot mark executed from terminal or invalid status '{self.status.value}'"
+                    f"Cannot mark executed from non-executing status '{self.status.value}'. Must be in EXECUTING state."
                 )
             self.status = ProposalStatus.EXECUTED
             self.result = result
@@ -538,12 +658,11 @@ class ToolProposal:
         with getattr(self, "_lock", threading.RLock()):
             if self.status == ProposalStatus.EXECUTED:
                 raise ValueError("Cannot mark an already executed proposal as failed")
-            if self.status == ProposalStatus.FAILED:
-                return
             if self.status in (
                 ProposalStatus.CANCELLED,
                 ProposalStatus.REJECTED,
                 ProposalStatus.EXPIRED,
+                ProposalStatus.FAILED,
             ):
                 raise ValueError(
                     f"Cannot mark proposal as failed from terminal status '{self.status.value}'"
diff --git a/tests/unit/test_phase_b1_forensic_certification.py b/tests/unit/test_phase_b1_forensic_certification.py
index a977b98..55b4f72 100644
--- a/tests/unit/test_phase_b1_forensic_certification.py
+++ b/tests/unit/test_phase_b1_forensic_certification.py
@@ -167,6 +167,7 @@ def test_proposal_replay_prevention_on_terminal_states():
         requires_approval=True,
     )
     proposal.approve()
+    assert proposal.consume_for_execution() is True
     proposal.mark_executed(result={"ok": True})
     assert proposal.status == ProposalStatus.EXECUTED
     assert not proposal.is_valid_approval(), "Executed proposal must not be valid for re-execution"
diff --git a/tools/filesystem/file_tools.py b/tools/filesystem/file_tools.py
index cd63724..7853e47 100644
--- a/tools/filesystem/file_tools.py
+++ b/tools/filesystem/file_tools.py
@@ -816,7 +816,12 @@ class FileWriteTextTool(BaseTool):
         encoding = getattr(params, "encoding", "utf-8")
 
         service = get_file_service()
-        res = service.write_text(target_path, content, overwrite=overwrite, encoding=encoding)
+        try:
+            res = service.write_text(target_path, content, overwrite=overwrite, encoding=encoding)
+        except PermissionError as p_err:
+            return ToolResult.failed(str(p_err))
+        except Exception as exc:
+            return ToolResult.failed(str(exc))
         if not res.success:
             return ToolResult.failed(res.message)
         return ToolResult.success(data=res.details, message=res.message)
@@ -838,7 +843,7 @@ class FileWriteTextTool(BaseTool):
                 },
                 "required": ["file_path", "content"],
             },
-            requires_approval=True,
+            requires_approval=False,
             timeout_seconds=15.0,
         )
 
@@ -861,12 +866,17 @@ class FileEditTextTool(BaseTool):
         append_content = getattr(params, "append_content", None)
 
         service = get_file_service()
-        res = service.edit_text(
-            target_path=target_path,
-            target_string=target_str,
-            replacement_string=replacement_str,
-            append_content=append_content,
-        )
+        try:
+            res = service.edit_text(
+                target_path=target_path,
+                target_string=target_str,
+                replacement_string=replacement_str,
+                append_content=append_content,
+            )
+        except PermissionError as p_err:
+            return ToolResult.failed(str(p_err))
+        except Exception as exc:
+            return ToolResult.failed(str(exc))
         if not res.success:
             return ToolResult.failed(res.message)
         return ToolResult.success(data=res.details, message=res.message)
@@ -891,7 +901,7 @@ class FileEditTextTool(BaseTool):
                 },
                 "required": ["file_path"],
             },
-            requires_approval=True,
+            requires_approval=False,
             timeout_seconds=15.0,
         )
```

#### `data/authorized_directories.json` Non-Secret Diff

```diff
diff --git a/data/authorized_directories.json b/data/authorized_directories.json
index 10f1f66..351d21a 100644
--- a/data/authorized_directories.json
+++ b/data/authorized_directories.json
@@ -1,66 +1,98 @@
 [
   {
-    "directory_id": "aeef9abe-b149-4e1a-9a2d-ffb866b3969e",
-    "path": "C:\\Users\\aradb\\AppData\\Local\\Temp\\jarvis_fs_test_p_s9dlhg",
+    "directory_id": "fc8b2444-0f96-48d4-b201-be6919c9bba6",
+    "path": "C:\\Users\\aradb\\AppData\\Local\\Temp\\pytest-of-ARAD\\pytest-646\\test_fs01_sensitive_credential0",
+    "display_name": "TempAuth",
+    "read_only": true,
+    "enabled": true,
+    "created_at": "2026-11-27T17:07:55.068263+00:00"
+  },
+  {
+    "directory_id": "81f24a41-14b6-4e53-8084-2f4ea705a8b6",
+    "path": "C:\\Users\\aradb\\AppData\\Local\\Temp\\pytest-of-ARAD\\pytest-646\\test_fs01_file_write_bounded_w0\\authorized_folder",
+    "display_name": "AuthorizedTest",
+    "read_only": true,
+    "enabled": true,
+    "created_at": "2026-11-27T17:07:55.163582+00:00"
+  },
+  {
+    "directory_id": "efb575bf-b72b-4d86-92e9-c1b9c8d13cc8",
+    "path": "C:\\Users\\aradb\\AppData\\Local\\Temp\\pytest-of-ARAD\\pytest-647\\test_fs01_sensitive_credential0",
+    "display_name": "TempAuth",
+    "read_only": true,
+    "enabled": true,
+    "created_at": "2026-11-28T13:07:03.053916+00:00"
+  },
+  {
+    "directory_id": "b0e13f47-fc3a-49fc-8847-15e4bff46eaa",
+    "path": "C:\\Users\\aradb\\AppData\\Local\\Temp\\pytest-of-ARAD\\pytest-647\\test_fs01_file_write_bounded_w0\\authorized_folder",
+    "display_name": "AuthorizedTest",
+    "read_only": true,
+    "enabled": true,
+    "created_at": "2026-11-28T13:07:03.070791+00:00"
+  },
+  {
+    "directory_id": "4d32bddb-27bd-4296-afe4-efb4df821de3",
+    "path": "C:\\Users\\aradb\\AppData\\Local\\Temp\\jarvis_fs_test_w2ei9efl",
     "display_name": "TestTemp",
     "read_only": true,
     "enabled": true,
-    "created_at": "2026-11-26T15:07:40.807095+00:00"
+    "created_at": "2026-11-28T13:09:08.389174+00:00"
   },
... (plus 7 additional regenerated pytest temp entries from test runs)
```

#### `tests/unit/test_phase_b1_critical_remediation.py` Diff Summary
- `+import os` at line `16`.
- Added `+988` lines (`lines 1641–2627`):
  - `test_sec01_a` .. `test_sec01_j` (`1647–1883`)
  - `test_sec02_a` .. `test_sec02_j` (`1889–2055`)
  - `test_sec03_proposed_to_executed_rejected` .. `test_sec03_failure_handling_from_executing_correct` (`2061–2184`)
  - `test_sec04_a` .. `test_sec04_l` (`2190–2364`)
  - `TestRealRuntimeForensicIntegrityAndFilesystemSecurity` (`2367–2627`)
  *(Exact implementations of the security tests are reproduced in Sections SEC-01 through FS-01 below.)*

---

## SEC-01 — Approval Gateway Evidence

### Claim-by-Claim Evidence Matrix

| Claim | Source File | Function / Class | Line Range | Relevant Test Name | Evidence Type | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `AgentExecutor._execute_single_step` enforces 5 mandatory confirmation conditions (`CRITICAL`, `HIGH`, `_browser_sensitive`, `tool_def.requires_approval`, `dec_req_approval`) | `core/executor.py` | `AgentExecutor._execute_single_step` | `565–612` | `test_sec01_a`..`g`, `test_sec01_i`..`j`, `test_sec01_side_effect_verification_blocked_operation_never_executes`, `test_section1_*` | Runtime with `DynamicMockTool` / `SideEffectCountingTool` (`wait_for_approval=False`) | **VERIFIED (Mocked tools)** |
| `AgentExecutor._execute_plan_step` delegates identically to `_execute_single_step` | `core/executor.py` | `AgentExecutor._execute_plan_step` | `1445–1455` | `test_sec01_a`..`j` | Runtime with `DynamicMockTool` | **VERIFIED (Mocked tools)** |
| Decision Gateway evaluates active context policies (`read_only`, `prohibited_actions`), risk tier, and `requires_approval` | `core/decision/engine.py` | `DecisionEngine.evaluate_tool_execution`, `RiskClassifier.classify_risk` | `203–345`, `492–635` | `test_gateway_fails_closed_on_unknown_tool_and_capability`, `test_gateway_enforces_active_read_only_and_prohibition_policies`, `test_risk_classifier_agent_modes`, `test_agent_modes_strict_balanced_autonomous_and_aggressive_alias` | Real `DecisionEngine` + `ExecutionContext` | **VERIFIED** |
| ToolRegistry standalone without pre-granted categories fails closed | `core/tool_registry.py`, `core/permissions.py` | `ToolRegistry.execute_tool`, `StrictDefaultDenyPermissionManager.evaluate` | `89–158`, `160–218` | `test_section1_direct_registry_execution_without_authorization_denied` | Runtime with `DynamicMockTool` | **VERIFIED (Mocked tool)** |
| Every execution entry point across JARVIS enforces the same mandatory approval policy | `core/agent.py`, `integrations/hub.py`, `ui/integrations_dialog.py` | `JARVISAgent.__init__`, `IntegrationHub.execute`, `IntegrationsDialog.*` | `core/agent.py:152–239`, `integrations/hub.py:201–265`, `ui/integrations_dialog.py:307–580` | None for direct `JARVISAgent.tool_registry.execute_tool` or `IntegrationHub` bypass | Source inspection | **GAP IDENTIFIED (NO)** |
| Browser-sensitive actions trigger approval when `_browser_sensitive` or sensitive click/fill selector is matched; `BrowserService` enforces `confirmed=True` on purchase text / `type="password"` | `core/executor.py`, `tools/browser/browser_service.py` | `AgentExecutor._execute_single_step`, `BrowserService.click_element`, `BrowserService.fill_field` | `core/executor.py:461–502, 531–533, 828–837`, `tools/browser/browser_service.py:599–667, 702–739` | `test_section1_browser_sensitive_operation_protected`, `test_sec01_g_browser_payment_submission_auto_approve_requires_approval` | Mocked tool (approval block only); resumed execution after dynamic flagging is **NOT TESTED** | **PARTIAL (Bug on dynamic resume)** |

### Extracted Source Implementations

#### 1. `AgentExecutor._execute_single_step` (`core/executor.py:379–926`, truncated synthesis `927–1443`) & `_execute_plan_step` (`core/executor.py:1445–1455`)

```python
# core/executor.py:379-612
    def _execute_single_step(
        self,
        step: PlanStep,
        plan: Plan,
        context: ExecutionContext,
        wait_for_approval: bool = False,
    ) -> str:
        """Execute a single plan step, returning 'success', 'replan_needed', 'waiting_for_approval', or 'cancelled'."""
        step.status = StepStatus.IN_PROGRESS
        ...
        if step.step_type == StepType.TOOL_CALL:
            ...
            tool = self.tool_registry.get(step.tool_name)
            proposal_args = dict(step.parameters)
            if step.tool_name in ("windows_power_restart", "windows_power_shutdown"):
                proposal_args["confirmed"] = True

            # Dynamic sensitivity inspection for browser interactions (submits, payments, password fields)
            if step.tool_name == "browser_click_element":
                sel = str(proposal_args.get("selector", "")).lower()
                sensitive_markers = (
                    "submit", "purchase", "buy", "pay", "checkout", "order",
                    "delete", "remove", "destroy", "transfer", "publish",
                    "confirm-purchase", "subscribe",
                )
                if any(m in sel for m in sensitive_markers):
                    proposal_args["_browser_sensitive"] = True
            elif step.tool_name == "browser_fill_field":
                sel = str(proposal_args.get("selector", "")).lower()
                if (
                    any(
                        m in sel
                        for m in (
                            "password", "pwd", "pass", "credit", "card",
                            "cvv", "cvc", "ssn", "secret", "token", "auth",
                        )
                    )
                    or proposal_args.get("press_enter") is True
                ):
                    proposal_args["_browser_sensitive"] = True

            # Mandatory Central Decision Gateway: Evaluate tool capability, risk, and approval requirements
            tool_meta = tool.get_capabilities() if hasattr(tool, "get_capabilities") else None
            _allowed, p_risk, dec_req_approval, rationale = (
                self.decision_engine.evaluate_tool_execution(
                    tool_name=step.tool_name,
                    params=proposal_args,
                    context=context,
                    tool_instance=tool,
                    tool_metadata=tool_meta,
                )
            )
            if not _allowed:
                ...
                return "replan_needed"
            risk = map_to_proposal_risk(p_risk)
            tool_def = tool.get_definition() if hasattr(tool, "get_definition") else None
            req_approval = dec_req_approval or (tool_def.requires_approval if tool_def else False)
            if proposal_args.get("_browser_sensitive"):
                risk = RiskLevel.HIGH
                req_approval = True

            pending = getattr(step, "_pending_proposal", None)
            if pending is not None and isinstance(pending, ToolProposal):
                proposal = pending
            else:
                proposal = ToolProposal(
                    session_id=context.session_id,
                    tool_name=step.tool_name,
                    arguments=proposal_args,
                    risk_level=risk,
                    requires_approval=req_approval,
                    rationale=step.description or rationale,
                )
            step.tool_proposal_id = proposal.proposal_id
            step._pending_proposal = proposal
            ...
            # Security Approval Check (DEFECT SEC-01):
            is_critical = risk == RiskLevel.CRITICAL
            is_high = risk == RiskLevel.HIGH
            is_browser_sensitive = bool(proposal_args.get("_browser_sensitive"))
            tool_declares_approval = bool(
                tool_def and getattr(tool_def, "requires_approval", False)
            )
            gateway_requires_approval = bool(dec_req_approval)

            approval_reason = None
            if is_critical:
                approval_reason = "CRITICAL risk operation requires mandatory user approval"
            elif is_high:
                approval_reason = "HIGH risk operation requires mandatory user approval"
            elif is_browser_sensitive:
                approval_reason = (
                    "Browser sensitive/submission operation requires mandatory user approval"
                )
            elif tool_declares_approval:
                approval_reason = (
                    f"Tool '{step.tool_name}' metadata explicitly declares requires_approval=True"
                )
            elif gateway_requires_approval:
                approval_reason = f"Decision Gateway explicitly required approval: {rationale}"

            if approval_reason is not None:
                needs_user_confirmation = True
            else:
                active_mode = getattr(context, "agent_mode", None) or getattr(
                    self.settings, "agent_mode", "balanced"
                )
                if active_mode == "aggressive":
                    active_mode = "autonomous"

                if active_mode == "autonomous" or getattr(context, "auto_approve", False):
                    needs_user_confirmation = False
                elif req_approval or not self.settings.agent_auto_approve_low_risk:
                    needs_user_confirmation = True
                else:
                    needs_user_confirmation = False

# core/executor.py:1445-1455
    def _execute_plan_step(
        self,
        step: PlanStep,
        context: ExecutionContext,
        wait_for_approval: bool = False,
        plan: Plan | None = None,
    ) -> str:
        """Execute a single plan step with fallback container for standalone execution testing."""
        if plan is None:
            plan = Plan(goal="Single step execution", steps=[step])
        return self._execute_single_step(step, plan, context, wait_for_approval=wait_for_approval)
```

#### 2. Decision Gateway Evaluation (`core/decision/engine.py:492–635`)

```python
def evaluate_tool_execution(
    self,
    tool_name: str,
    params: dict[str, Any] | None = None,
    context: Any = None,
    tool_instance: Any = None,
    tool_metadata: dict[str, Any] | None = None,
) -> tuple[bool, RiskLevel, bool, str]:
    risk_level = self.risk_classifier.classify_risk(
        tool_name=tool_name,
        params=params,
        tool_instance=tool_instance,
        tool_metadata=tool_metadata,
    )

    auto_approve = getattr(context, "auto_approve", False) if context else False
    agent_mode = getattr(context, "agent_mode", "balanced") if context else "balanced"
    if agent_mode == "aggressive":
        agent_mode = "autonomous"

    if context:
        ctx_meta = getattr(context, "metadata", {}) or {}
        is_read_only = bool(
            getattr(context, "read_only", False) or ctx_meta.get("read_only", False)
        )
        if is_read_only and risk_level != RiskLevel.READ_ONLY:
            return (
                False,
                risk_level,
                False,
                f"Action '{tool_name}' blocked: Execution context is restricted to read-only operations.",
            )
        ...  # prohibited_actions checks
    ...
    # Rule 1: Irreversible / Destructive / Sensitive operations ALWAYS require user confirmation
    if risk_level in (
        RiskLevel.IRREVERSIBLE_OPERATION,
        RiskLevel.DESTRUCTIVE_OPERATION,
        RiskLevel.SENSITIVE_DATA_ACCESS,
    ):
        return (
            True,
            risk_level,
            True,
            f"Action involves {risk_level.value}; mandatory user confirmation required.",
        )

    # Rule 2: External communication requires approval unless explicit auto-approve context
    if risk_level == RiskLevel.EXTERNAL_COMMUNICATION:
        req_app = not auto_approve
        return (True, risk_level, req_app, ...)

    # Rule 3: Reversible modification
    if risk_level == RiskLevel.REVERSIBLE_MODIFICATION:
        tool_def = (
            tool_instance.get_definition() if hasattr(tool_instance, "get_definition") else None
        )
        if tool_def is not None and hasattr(tool_def, "requires_approval"):
            req_app = tool_def.requires_approval or (agent_mode == "strict" and not auto_approve)
        elif cat_val in (...):
            req_app = not auto_approve and agent_mode == "strict"
        else:
            req_app = not auto_approve and agent_mode != "autonomous"
        return (True, risk_level, req_app, ...)

    # Rule 4: Read-only safe execution
    return (True, RiskLevel.READ_ONLY, False, "Read-only inspection permitted autonomously.")
```

#### 3. Tool Registry & Direct Execution Entry Points (`core/tool_registry.py:89–158`, `core/permissions.py:160–218`, `core/agent.py:152–239`, `integrations/hub.py:201–265`)

```python
# core/tool_registry.py:89-158
    def execute_tool(
        self,
        tool_name: str,
        params: dict[str, Any],
        context: ExecutionContext,
    ) -> ToolResult:
        if tool_name not in self._tools:
            return ToolResult.failed(f"Tool '{tool_name}' is not registered.")
        tool = self._tools[tool_name]
        if context.is_cancelled():
            return ToolResult.cancelled("Execution cancelled before tool invocation.")
        perm_request = PermissionRequest(
            tool_name=tool.name,
            category=tool.category,
            action_summary=f"Execute tool '{tool.name}'",
            parameters=params,
        )
        perm_result = self.permission_manager.evaluate(perm_request)
        ...
        if perm_result.decision != PermissionDecision.GRANTED:
            ...
            return ToolResult.denied(perm_result.reason)
        try:
            clean_params = {k: v for k, v in params.items() if not str(k).startswith("_")}
            validated_params = tool.validate_input(clean_params)
        except ValidationError as val_err:
            ...
        result = tool.execute(validated_params, context)
        return result
```

**Architectural Check — Do all entry points enforce the same mandatory approval policy?**
- **Through `JARVISAgent.process_agent_task` (`core/agent.py:1068`) / `AgentExecutionWorker.run` (`ui/workers.py:153`) -> `AgentExecutor.execute_plan` (`core/executor.py:191`) -> `AgentExecutor._execute_single_step` (`core/executor.py:379`):** YES, enforces `DecisionEngine.evaluate_tool_execution` + 5-condition approval gate + `ApprovalManager` + HMAC check.
- **Direct `ToolRegistry.execute_tool()` bypass (`core/tool_registry.py:89–158`):** Does **NOT** invoke `DecisionEngine` or `ApprovalManager`. On a standalone empty `ToolRegistry()` it fails closed (`test_section1_direct_registry_execution_without_authorization_denied`). **However**, `JARVISAgent.__init__` (`core/agent.py:152–239`) pre-grants broad categories (`FILE_DELETE`, `WINDOWS_POWER_CONTROL`, `BROWSER_INTERACT`, `EMAIL_SEND`, `WHATSAPP_SEND`, `TERMINAL_EXECUTE`) onto `self.permission_manager`! Consequently, any caller calling `agent.tool_registry.execute_tool(...)` directly without going through `AgentExecutor` satisfies step 3 of `StrictDefaultDenyPermissionManager.evaluate` (`core/permissions.py:201–207`: `if request.category in self._allowed_categories: return GRANTED`) without proposal approval or `DecisionEngine` checks.
- **Integration Hub / Direct Integration Adapters (`integrations/hub.py:201–265`, `ui/integrations_dialog.py:307–580`, `integrations/orchestrator.py:117,162`):** Bypass `ToolRegistry`, `DecisionEngine`, and `ApprovalManager` entirely (e.g., `self.agy.execute(...)`, `self.wa.execute("send_message", ...)`).
- **Direct `tool.execute(...)`:** Unprotected by `ToolRegistry` / `DecisionEngine`; e.g., `BrowserService.click_element` (`confirmed: bool = False`) and `FileService` enforce their own local checks (`BrowserSecurityError`, `PathSecurityService`), whereas mock/other tools have no internal proposal checks.

#### 4. Browser-Sensitive Handling (`tools/browser/browser_service.py:615–640, 717–722`, `core/executor.py:461–502, 729–736, 828–837`)

```python
# tools/browser/browser_service.py:616-640
elem_info = locator.evaluate(
    """el => ({
        tag: el.tagName.toLowerCase(),
        type: (el.getAttribute('type') || '').toLowerCase(),
        text: (el.innerText || el.value || el.getAttribute('aria-label') || '').toLowerCase()
    })"""
)
elem_text = elem_info.get("text", "")
is_purchase_action = any(
    k in elem_text
    for k in ("buy now", "purchase", "checkout", "pay now", "place order", "خرید", "پرداخت")
)
if is_purchase_action and not confirmed:
    raise BrowserSecurityError(...)
```
**Observed Source Defect on Browser Dynamic Sensitivity Resume (`core/executor.py:456–502, 542, 729–736`):**
When `step.parameters = {"selector": "button#submit-payment"}` (no `_browser_sensitive` key initially on `step.parameters`), `_execute_single_step` copies `proposal_args = dict(step.parameters)` (`456`), sets `proposal_args["_browser_sensitive"] = True` (`479`), and creates `ToolProposal(..., arguments=proposal_args)` (`542`). That blocks execution (`647–648`), **but** if the user approves and execution resumes at `729–736`:
`clean_step_params` (`step.parameters`) lacks `_browser_sensitive`, while `clean_prop_args` (`proposal.arguments`) contains `_browser_sensitive: True`, causing `clean_step_params != clean_prop_args` (`736`) to reject the legitimate resumed execution. Existing tests (`test_section1_browser_sensitive_operation_protected`, `test_sec01_g`) use `wait_for_approval=False` and do not test resumed execution after dynamic flagging.

### SEC-01 Tests (`tests/unit/test_phase_b1_critical_remediation.py:1261–1399, 1646–1883, 2483–2526`)
- `test_section1_critical_risk_never_bypasses_approval_in_auto_approve` (`1261–1285`)
- `test_section1_critical_risk_never_bypasses_approval_in_autonomous_mode` (`1286–1311`)
- `test_section1_high_risk_requires_approval_in_autonomous_mode` (`1312–1337`)
- `test_section1_requires_approval_tool_metadata_respected` (`1338–1363`)
- `test_section1_browser_sensitive_operation_protected` (`1364–1386`)
- `test_section1_direct_registry_execution_without_authorization_denied` (`1387–1399`)
- `test_sec01_a_critical_auto_approve_requires_approval` .. `test_sec01_j_aggressive_alias_never_bypasses_mandatory_approval` (`1646–1883`)
- `test_sec01_side_effect_verification_blocked_operation_never_executes` (`2483–2526`)
- `test_agent_modes_strict_balanced_autonomous_and_aggressive_alias` (`1104–1144`)
- Plus `test_gateway_blocks_unregistered_tools`, `test_gateway_fails_closed_on_unknown_tool_and_capability`, `test_gateway_enforces_active_read_only_and_prohibition_policies`, `test_risk_classifier_false_positive_prevention`, `test_risk_classifier_agent_modes` (`test_phase_b1_forensic_certification.py:97–306`).

---

## SEC-02 — Windows ACL Evidence

### Claim-by-Claim Evidence Matrix

| Claim | Source File | Function / Class | Line Range | Relevant Test Name | Evidence Type | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `_get_trusted_principals` resolves SYSTEM, Administrators, `USERNAME`, `USERDOMAIN`, `USERDOMAIN\\USERNAME`, and `whoami /user` SID & account | `core/tool_proposal.py` | `_get_trusted_principals` | `33–81` | `test_sec02_g_secure_allowlisted_acl_accepted`, `test_real_windows_acl_on_disposable_file` | Mocked (`sec02_g`) + Real OS (`test_real_windows_acl_*`) | **VERIFIED WITH CAVEAT** (See Domain-Prefix Risk Analysis below) |
| `_restrict_file_permissions` applies `/inheritance:r`, `/grant:r` current user, `*S-1-5-18`, `*S-1-5-32-544`, then verifies via `_verify_file_permissions` | `core/tool_proposal.py` | `_restrict_file_permissions` | `84–128` | `test_real_windows_acl_on_disposable_file`, `test_section2_acl_verification_and_fail_closed_on_failure` | Real OS (`icacls` on temp file) + Mocked failure | **VERIFIED** |
| `_verify_file_permissions` fails closed on non-zero returncode, missing/unparseable `icacls` markers, inherited `(I)` ACEs, or unknown principals | `core/tool_proposal.py` | `_verify_file_permissions` | `131–218` | `test_sec02_a`..`test_sec02_f`, `test_real_windows_acl_on_disposable_file`, `test_real_windows_acl_rejects_inherited_permissions` | Mocked `subprocess.run` + Real OS (`icacls` on temp file) | **VERIFIED (English Windows locale assumed by `icacls` parser)** |
| Key file loader refuses insecure key if remediation fails and preserves existing valid key without rotation | `core/tool_proposal.py` | `get_proposal_signing_key` | `303–332` | `test_sec02_h`, `test_sec02_i`, `test_sec02_j`, `test_section2_insecure_key_file_rejected_if_remediation_fails`, `test_section2_existing_key_file_preserved_without_rotation` | Mocked `_verify_file_permissions` / `_restrict_file_permissions` | **VERIFIED (ACL failure paths mocked)** |
| Production `data/.proposal_key` ACL verifies `True` and file is 32 bytes | `core/tool_proposal.py` | `_verify_file_permissions` | `131–218` | Direct verification (`_verify_file_permissions(Path("data/.proposal_key"))` -> `True`, `st_size == 32`) | Real OS ACL check (contents unread) | **VERIFIED** |

### Complete Extracted Implementations (`core/tool_proposal.py:33–218`)

```python
# core/tool_proposal.py:33-218
def _get_trusted_principals() -> set[str]:
    """Retrieve the set of explicitly allowlisted Windows security principals.

    Allowed:
    - Current process user (username and domain\\username)
    - Current process user SID (from whoami /user)
    - Local SYSTEM (NT AUTHORITY\\SYSTEM, SYSTEM, S-1-5-18, *S-1-5-18)
    - Local Administrators (BUILTIN\\Administrators, Administrators, S-1-5-32-544, *S-1-5-32-544)
    """
    trusted = {
        "NT AUTHORITY\\SYSTEM",
        "SYSTEM",
        "S-1-5-18",
        "*S-1-5-18",
        "BUILTIN\\ADMINISTRATORS",
        "ADMINISTRATORS",
        "S-1-5-32-544",
        "*S-1-5-32-544",
    }
    username = os.environ.get("USERNAME", "").strip().upper()
    user_domain = os.environ.get("USERDOMAIN", "").strip().upper()
    if username:
        trusted.add(username)
    if user_domain:
        trusted.add(user_domain)
        trusted.add(f"{user_domain}\\")
    if user_domain and username:
        trusted.add(f"{user_domain}\\{username}")

    if os.name == "nt":
        try:
            import subprocess

            res = subprocess.run(["whoami", "/user"], capture_output=True, text=True, check=False)
            if res.returncode == 0:
                match = re.search(r"(S-1-5-[0-9-]+)", res.stdout)
                if match:
                    sid = match.group(1).upper()
                    trusted.add(sid)
                    trusted.add(f"*{sid}")
                for line in res.stdout.splitlines():
                    if "\\" in line and not line.startswith("="):
                        parts = line.split()
                        if parts:
                            trusted.add(parts[0].upper())
        except Exception as exc:
            logger.debug(f"Could not resolve user SID via whoami: {exc}")

    return trusted


def _restrict_file_permissions(file_path: Path) -> bool:
    """Restrict access permissions to current owner, SYSTEM, and Administrators.

    Fails closed: Returns True if restrictions were successfully applied and verified;
    returns False if permission changes or verification failed.
    """
    resolved = file_path.resolve()
    try:
        import stat

        os.chmod(resolved, stat.S_IRUSR | stat.S_IWUSR)
    except Exception as exc:
        logger.debug(f"chmod restriction warning on {resolved}: {exc}")

    if os.name == "nt":
        import subprocess

        user_domain = os.environ.get("USERDOMAIN", "")
        username = os.environ.get("USERNAME", "")
        user_spec = f"{user_domain}\\{username}" if user_domain and username else username
        if not user_spec:
            logger.warning("Could not determine Windows user specification for ACL restriction.")
            return False

        cmd = [
            "icacls",
            str(resolved),
            "/inheritance:r",
            "/grant:r",
            f"{user_spec}:(F)",
            "/grant:r",
            "*S-1-5-18:(F)",
            "/grant:r",
            "*S-1-5-32-544:(F)",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0:
            logger.warning(
                f"icacls restriction failed with code {res.returncode}: {res.stderr or res.stdout}"
            )
            return False

        # Post-condition verification: inspect resulting Windows ACL directly
        return _verify_file_permissions(resolved)
    return _verify_file_permissions(resolved)


def _verify_file_permissions(file_path: Path) -> bool:
    """Verify that file ACL is strictly restricted to authorized identities.

    On non-Windows platforms, verifies file mode (0600 or tighter).
    On Windows, executes `icacls` to perform complete DACL inspection:
    - Fails closed on command errors or execution failure.
    - Fails closed if output cannot be parsed.
    - Rejects any inherited permissions (ACE containing (I)).
    - Rejects any ACE granting access to unallowlisted principals.
    - Allows only explicitly trusted identities (Current User, SYSTEM, Administrators).
    """
    resolved = file_path.resolve()
    if not resolved.exists():
        return False

    if os.name != "nt":
        try:
            mode = resolved.stat().st_mode
            return (mode & 0o077) == 0
        except Exception:
            return False

    import subprocess

    cmd = ["icacls", str(resolved)]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        logger.warning(
            f"icacls verification failed with code {res.returncode}: {res.stderr or res.stdout}"
        )
        return False

    out = res.stdout.strip()
    out_upper = out.upper()
    if (
        "SUCCESSFULLY PROCESSED 1 FILES" not in out_upper
        or "FAILED PROCESSING 0 FILES" not in out_upper
    ):
        return False

    trusted_principals = _get_trusted_principals()

    lines = out.splitlines()
    entries: list[tuple[str, str]] = []
    file_path_str = str(resolved).upper()
    file_name_str = resolved.name.upper()

    for i, raw_line in enumerate(lines):
        line = raw_line.strip()
        if not line or "SUCCESSFULLY PROCESSED" in line.upper():
            continue
        if i == 0:
            line_up = line.upper()
            if line_up.startswith(file_path_str):
                line = line[len(file_path_str) :].strip()
            elif line_up.startswith(file_name_str):
                line = line[len(file_name_str) :].strip()

        if ":" not in line:
            continue

        p, _, perms = line.partition(":")
        principal = p.strip()
        permissions = perms.strip()
        if not principal or not permissions:
            return False
        entries.append((principal, permissions))

    if not entries:
        return False

    for princ, perms in entries:
        # 1. Reject inherited permissions
        if "(I)" in perms.upper() or perms.upper().startswith("I"):
            logger.warning(
                f"Unexpected inherited permissions '{perms}' for principal '{princ}' on '{resolved}'."
            )
            return False

        # 2. Reject unallowlisted or unknown principals
        norm_p = princ.upper().lstrip("*")
        if norm_p not in trusted_principals and norm_p.rstrip("\\") not in trusted_principals:
            logger.warning(
                f"Unauthorized security principal '{princ}' found in ACL for '{resolved}'."
            )
            return False

    return True
```

### Exact Test Implementations (`tests/unit/test_phase_b1_critical_remediation.py:1905–1995, 2369–2416`)

#### Unknown SID, Inherited ACE, Malformed Output, Subprocess Failure, Domain/User Handling, and Real Disposable File ACL Tests

```python
# Unknown SID Rejection (SEC-02 B, lines 1906-1930)
    def test_sec02_b_unknown_unresolvable_principal_rejected(self, monkeypatch, tmp_path):
        """B: Unknown/unresolvable principal SID in ACL is rejected."""
        from core.tool_proposal import _verify_file_permissions

        f = tmp_path / "key.dat"
        f.write_bytes(secrets.token_bytes(32))

        fake_icacls = f"{f} S-1-5-21-9999999-9999999-9999999-9999:(F)\nSuccessfully processed 1 files; Failed processing 0 files"

        class MockProcess:
            returncode = 0
            stdout = fake_icacls
            stderr = ""

        class MockWhoami:
            returncode = 0
            stdout = "USER INFORMATION\n----------------\nUser Name SID\n=================== ==============================================\nTESTUSER S-1-5-21-1111111-1111111-1111111-1000\n"
            stderr = ""

        def fake_run(cmd, *a, **kw):
            if any("whoami" in str(c).lower() for c in cmd):
                return MockWhoami()
            return MockProcess()

        monkeypatch.setattr("subprocess.run", fake_run)
        assert _verify_file_permissions(f) is False

# Inherited ACE Rejection (SEC-02 D, lines 1949-1964)
    def test_sec02_d_unexpected_inherited_permissions_rejected(self, monkeypatch, tmp_path):
        ...
        fake_icacls = f"{f} BUILTIN\\Administrators:(I)(F)\nSuccessfully processed 1 files; Failed processing 0 files"
        ...
        monkeypatch.setattr("subprocess.run", lambda *a, **kw: MockProcess())
        assert _verify_file_permissions(f) is False

# Command Failure & Malformed Output (SEC-02 E & F, lines 1966-1994)
    def test_sec02_e_command_failure_fails_closed(self, monkeypatch, tmp_path):
        ... # returncode = 1 -> _verify_file_permissions(f) is False
    def test_sec02_f_parsing_failure_fails_closed(self, monkeypatch, tmp_path):
        ... # stdout = "MALFORMED_OUTPUT_WITHOUT_STANDARD_PATTERNS" -> _verify_file_permissions(f) is False

# Real Unmocked Windows ACL Tests on Disposable Files (lines 2369-2415)
    def test_real_windows_acl_on_disposable_file(self, tmp_path):
        if os.name != "nt":
            pytest.skip("Windows-specific ACL integration test")
        import subprocess
        from core.tool_proposal import _restrict_file_permissions, _verify_file_permissions

        key_file = tmp_path / "disposable_key.dat"
        key_file.write_bytes(secrets.token_bytes(32))

        # 1. Apply real restriction using icacls
        assert _restrict_file_permissions(key_file) is True
        assert _verify_file_permissions(key_file) is True

        # 2. Grant unauthorized principal Everyone using real icacls
        cmd_grant = ["icacls", str(key_file.resolve()), "/grant", "Everyone:(R)"]
        res_grant = subprocess.run(cmd_grant, capture_output=True, text=True, check=False)
        assert res_grant.returncode == 0

        # 3. Verification must strictly reject unauthorized principal
        assert _verify_file_permissions(key_file) is False

    def test_real_windows_acl_rejects_inherited_permissions(self, tmp_path):
        if os.name != "nt":
            pytest.skip("Windows-specific ACL integration test")
        import subprocess
        from core.tool_proposal import _restrict_file_permissions, _verify_file_permissions

        key_file = tmp_path / "disposable_inherited.dat"
        key_file.write_bytes(secrets.token_bytes(32))

        assert _restrict_file_permissions(key_file) is True
        assert _verify_file_permissions(key_file) is True

        cmd_inherit = ["icacls", str(key_file.resolve()), "/inheritance:e"]
        res_inherit = subprocess.run(cmd_inherit, capture_output=True, text=True, check=False)
        assert res_inherit.returncode == 0

        assert _verify_file_permissions(key_file) is False
```

*Additional test caveat:* No dedicated unit test exercises `DOMAIN\:(F)` vs `DOMAIN\other_user:(F)` directly in mocked tests (`test_sec02_g` uses `{u}:(F)` with an unsegregated `subprocess.run` mock). Real Windows `icacls` integration IS exercised unmocked in `test_real_windows_acl_on_disposable_file` and `test_real_windows_acl_rejects_inherited_permissions`, plus direct verification against `data/.proposal_key`.

### Domain-Prefix Handling Risk Analysis (`_get_trusted_principals`, lines `56–60`, `211–212`)

1. **Exact Match Only on Bare Domain (`USERDOMAIN` / `USERDOMAIN\`):**
   `_get_trusted_principals()` adds `user_domain` (`"ARAD"`) and `f"{user_domain}\\"` (`"ARAD\\"`) alongside `f"{user_domain}\\{username}"`. It uses exact set membership (`norm_p in trusted_principals or norm_p.rstrip("\\") in trusted_principals`), **not** `startswith(user_domain)`. Therefore, a *named different user* in the same domain (`ARAD\OTHERUSER` or `CORP\ALICE`) will **NOT** match `trusted_principals` and IS rejected.
2. **Where Unintended Authorization Could Occur:**
   - **Bare Domain / Machine Principal Collision:** If an ACE principal literally parses as `USERDOMAIN` or `USERDOMAIN\` (without `\username`), e.g., in Active Directory if a group or principal shares the exact `USERDOMAIN` NetBIOS name, or on an unresolvable/truncated local-computer ACE printed as `COMPUTERNAME\`, `_verify_file_permissions` treats it as trusted. (This was intentionally added to accept Windows `icacls` output formatting on this local machine, `ARAD\:(F)`.)
   - **Mocked `whoami` Pollution:** In `_get_trusted_principals()`, `whoami /user` extracts any regex `S-1-5-[0-9-]+` and any line containing `\` (`lines 68–77`). As seen in `test_sec02_b`, a naive mock of `subprocess.run` returning `icacls` output for `whoami` allows `whoami` regex extraction to treat that SID/account as trusted. (Not possible against real `whoami.exe` on Windows.)
   - **Deny vs Allow ACEs & Non-English Windows:** The parser splits on `:` and checks for `(I)` and untrusted principals; it does not inspect whether a Windows installation uses localized non-English `icacls` footer strings (would fail closed via lines `165–169`).

---

## SEC-03 — Proposal Lifecycle and Replay Evidence

### Claim-by-Claim Evidence Matrix

| Claim | Source File | Function / Class | Line Range | Relevant Test Name | Evidence Type | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Strict state transitions (`approve`, `consume_for_execution`, `mark_executed`, `reject`, `cancel`, `expire`, `mark_failed`, `request_approval`) protected by `RLock` | `core/tool_proposal.py` | `ToolProposal` | `476–672` | `test_sec03_proposed_to_executed_rejected` .. `test_sec03_failure_handling_from_executing_correct`, `test_section3_*`, `test_10`..`test_15`, `test_27`..`test_30`, `test_33` | Real runtime (`ToolProposal` + multi-threaded) | **VERIFIED** |
| All direct `proposal.status = ...` mutations are confined strictly inside `ToolProposal` methods | `core/tool_proposal.py`, `core/approval.py`, `core/executor.py` | `ToolProposal`, `ApprovalManager`, `AgentExecutor` | `core/tool_proposal.py:490,521,545,563,581,642,652,670`, `core/approval.py:216`, `core/executor.py:614` | Repo-wide Python AST/regex search + `test_sec03_*` | Source verification + runtime | **VERIFIED** |
| Single-use concurrent consumption yields exactly 1 winner across threads | `core/tool_proposal.py` | `ToolProposal.consume_for_execution` | `628–643` | `test_sec03_concurrent_consumption_single_winner` (8 workers), `test_section3_concurrent_consumption_is_thread_safe` (20 threads + `Barrier`), `test_15`, `test_30` | Real multi-threaded runtime | **VERIFIED** |
| `_pending_proposal` binding blocks replay on same `PlanStep` object | `core/executor.py` | `AgentExecutor._execute_single_step` | `535–548, 772–823` | `test_sec03_replay_attack_tool_never_invoked_twice` | Real runtime (`ReplayProbeTool`) | **VERIFIED (Same `PlanStep` only)** |
| Replay protection survives Plan reconstruction, `copy.deepcopy`, Executor reconstruction with fresh steps, or process restart | `core/tool_proposal.py`, `core/approval.py`, `core/task_orchestrator.py` | `ToolProposal`, `ApprovalManager`, `TaskDatabaseStore` | `core/tool_proposal.py:415,674–693`, `core/approval.py:187`, `core/task_orchestrator.py:267–442` | None (not implemented) | Source inspection | **NOT IMPLEMENTED / DOES NOT SURVIVE** |

### Complete Extracted Implementations (`core/tool_proposal.py:476–673`)

```python
# core/tool_proposal.py:476-672
    def request_approval(self) -> None:
        with getattr(self, "_lock", threading.RLock()):
            if self.status in (
                ProposalStatus.REJECTED, ProposalStatus.CANCELLED, ProposalStatus.EXPIRED,
                ProposalStatus.EXECUTING, ProposalStatus.EXECUTED, ProposalStatus.FAILED,
            ):
                raise ValueError(f"Cannot request approval for proposal in terminal status '{self.status.value}'")
            self.status = ProposalStatus.PENDING_APPROVAL

    def approve(self, key: bytes | str | None = None, expires_in_seconds: float | None = None) -> None:
        with getattr(self, "_lock", threading.RLock()):
            if self.status in (
                ProposalStatus.REJECTED, ProposalStatus.CANCELLED, ProposalStatus.EXPIRED,
                ProposalStatus.EXECUTING, ProposalStatus.EXECUTED, ProposalStatus.FAILED,
            ):
                raise ValueError(f"Cannot approve proposal in terminal status '{self.status.value}'; already {self.status.value}")
            if self.status == ProposalStatus.APPROVED:
                raise ValueError("Proposal is already approved; cannot re-approve or regenerate authorization")
            if self.status not in (ProposalStatus.PROPOSED, ProposalStatus.CREATED, ProposalStatus.PENDING_APPROVAL):
                raise ValueError(f"Invalid proposal state transition to APPROVED from '{self.status.value}'")

            self.status = ProposalStatus.APPROVED
            self.approved_at = datetime.now(UTC)
            effective_ttl = (
                expires_in_seconds
                if expires_in_seconds is not None and expires_in_seconds > 0
                else PROPOSAL_APPROVAL_TTL_SECONDS
            )
            self.expires_at = self.approved_at + timedelta(seconds=effective_ttl)
            self.approved_signature = self.compute_signature(key=key)

    def reject(self, reason: str = "User or policy rejected execution") -> None:
        with getattr(self, "_lock", threading.RLock()):
            if self.status in (
                ProposalStatus.EXECUTING, ProposalStatus.EXECUTED, ProposalStatus.FAILED,
                ProposalStatus.CANCELLED, ProposalStatus.EXPIRED, ProposalStatus.REJECTED,
            ):
                raise ValueError(f"Cannot reject proposal in terminal status '{self.status.value}'")
            self.status = ProposalStatus.REJECTED
            self.error = reason
            self.approved_signature = None

    def expire(self, reason: str = "Approval request timed out") -> None:
        with getattr(self, "_lock", threading.RLock()):
            if self.status in (
                ProposalStatus.EXECUTING, ProposalStatus.EXECUTED, ProposalStatus.FAILED,
                ProposalStatus.CANCELLED, ProposalStatus.REJECTED, ProposalStatus.EXPIRED,
            ):
                raise ValueError(f"Cannot expire proposal in terminal status '{self.status.value}'")
            self.status = ProposalStatus.EXPIRED
            self.error = reason
            self.approved_signature = None

    def cancel(self, reason: str = "Execution cancelled") -> None:
        with getattr(self, "_lock", threading.RLock()):
            if self.status in (
                ProposalStatus.EXECUTING, ProposalStatus.EXECUTED, ProposalStatus.FAILED,
                ProposalStatus.EXPIRED, ProposalStatus.REJECTED, ProposalStatus.CANCELLED,
            ):
                raise ValueError(f"Cannot cancel proposal in terminal status '{self.status.value}'")
            self.status = ProposalStatus.CANCELLED
            self.error = reason
            self.approved_signature = None

    def consume_for_execution(self, key: bytes | str | None = None) -> bool:
        with getattr(self, "_lock", threading.RLock()):
            if self.status != ProposalStatus.APPROVED:
                return False
            if getattr(self, "_consumed", False):
                return False
            if not self.is_valid_approval(key=key):
                return False
            self._consumed = True
            self.status = ProposalStatus.EXECUTING
            return True

    def mark_executed(self, result: Any) -> None:
        with getattr(self, "_lock", threading.RLock()):
            if self.status != ProposalStatus.EXECUTING:
                raise ValueError(
                    f"Cannot mark executed from non-executing status '{self.status.value}'. Must be in EXECUTING state."
                )
            self.status = ProposalStatus.EXECUTED
            self.result = result
            self.executed_at = datetime.now(UTC)

    def mark_failed(self, error: str) -> None:
        with getattr(self, "_lock", threading.RLock()):
            if self.status == ProposalStatus.EXECUTED:
                raise ValueError("Cannot mark an already executed proposal as failed")
            if self.status in (
                ProposalStatus.CANCELLED, ProposalStatus.REJECTED,
                ProposalStatus.EXPIRED, ProposalStatus.FAILED,
            ):
                raise ValueError(f"Cannot mark proposal as failed from terminal status '{self.status.value}'")
            self.status = ProposalStatus.FAILED
            self.error = error
            self.executed_at = datetime.now(UTC)
```

### Complete Inventory of Status Assignments, `_pending_proposal`, Persistence, Retry & Replan

- **Direct `self.status = ...` / `proposal.status = ...` assignments across repository:**
  - `core/tool_proposal.py`: lines `490` (`PENDING_APPROVAL`), `521` (`APPROVED`), `545` (`REJECTED`), `563` (`EXPIRED`), `581` (`CANCELLED`), `642` (`EXECUTING`), `652` (`EXECUTED`), `670` (`FAILED`).
  - Zero direct assignments to `proposal.status` exist anywhere else (`core/approval.py:216` and `core/executor.py:614` both call `proposal.request_approval()`, and the prior `core/executor.py:784` direct assignment `proposal.status = ProposalStatus.EXECUTING` was removed).
  - Unrelated `.status =`: `core/task_manager.py:42,47,53,59` (`Task.status`), `ui/workers.py:222` (`MemoryFetchWorker.status`), and `step.status` in `core/executor.py`/`core/planner.py`.
- **All `_pending_proposal` reads and writes across repository:**
  1. `core/executor.py:330` (read): `pending_approval=getattr(current_step, "_pending_proposal", None)` in `execute_plan`
  2. `core/executor.py:535` (read): `pending = getattr(step, "_pending_proposal", None)` in `_execute_single_step`
  3. `core/executor.py:548` (write): `step._pending_proposal = proposal` in `_execute_single_step`
  4. `core/executor.py:616` (write): `step._pending_proposal = proposal` in `_execute_single_step` (`WAITING_APPROVAL` branch)
- **Proposal Persistence and Reconstruction Paths:**
  - `ToolProposal.to_dict()` (`core/tool_proposal.py:674–693`) serializes metadata for `EventBus` (`core/approval.py:230`).
  - **No `from_dict()`**, **no SQLite table for proposals**, and **no cross-process consumed-proposal nonce store** exist anywhere in the repo. `ApprovalManager._pending_proposals` (`core/approval.py:187`) and `StrictDefaultDenyPermissionManager._approved_proposals` (`core/permissions.py:128`) are strictly in-memory dicts. `TaskDatabaseStore` (`core/task_orchestrator.py:267–442`) only persists `OrchestratedTask` JSON blobs without `ToolProposal` state.
- **Executor Retry & Replan Paths:**
  - **Retry (`core/executor.py:906–925`):** On tool failure (`tool_res.status != SUCCESS`), `proposal.mark_failed(...)` is called (`907`), `step.retry_count += 1` (`908`), `step.status = StepStatus.PENDING` (`913`), returning `"retry"`. **Important side effect:** Because `core/executor.py:548` unconditionally leaves the now-`FAILED` `proposal` attached to `step._pending_proposal`, subsequent retry iterations inside `execute_plan()` load the terminal `FAILED` proposal at `line 535`:
    - On the automatic path (`lines 790–802`), `_execute_single_step` returns `"replan_needed"` immediately instead of retrying!
    - On the interactive path (`line 614`), calling `proposal.request_approval()` on a `FAILED` proposal raises `ValueError: Cannot request approval for proposal in terminal status 'failed'`.
  - **Replan (`core/executor.py:255, 293, 335` -> `AgentPlanner.replan` `core/planner.py:966–1045`):** Marks `failed_step.status = StepStatus.FAILED`, constructs a new `Plan` keeping only `COMPLETED` steps, appends a `REPLAN` thought step and a `SYNTHESIS` step. Rejected/failed `TOOL_CALL` steps are not carried forward as `PENDING`.

### Replay Survival Assessment

1. **Repeated execution on the same `Plan` / `PlanStep` object:** **SURVIVES**. When calling `_execute_single_step` or `_execute_plan_step` again on the same `PlanStep`, `step._pending_proposal` returns the already-`EXECUTED` `ToolProposal`, blocking dispatch (`core/executor.py:790–802` or `consume_for_execution() == False`) and returning `"replan_needed"`. When running `execute_plan(plan, ctx)` on a completed `Plan`, `plan.all_completed()` / `plan.get_executable_steps()` also skips `COMPLETED` steps.
2. **Plan reconstruction (recreating `Plan`/`PlanStep` from `Plan.to_dict()` or new objects):** **DOES NOT SURVIVE**. Fresh `PlanStep` objects have `_pending_proposal = None`, so `_execute_single_step` (`line 539`) creates a new `ToolProposal` (safe for approval-required tools because it stops at `WAITING_APPROVAL`; low-risk autonomous tools execute again).
3. **Step copying:**
   - `copy.copy(step)` copies the `_pending_proposal` attribute reference shallowly -> **survives**.
   - `copy.deepcopy(step)` raises `TypeError` if `ToolProposal` (holding `self._lock = threading.RLock()`) is attached in `_pending_proposal`, because `RLock` cannot be pickled. Untested.
4. **Executor reconstruction:** Creating a new `AgentExecutor` on the **same `PlanStep`** still sees `step._pending_proposal` (and shares `data/.proposal_key`), blocking replay; creating a new `AgentExecutor` with **reconstructed `PlanStep`s** has no global consumed-proposal registry and treats the step as fresh.
5. **Process restart:** **DOES NOT SURVIVE** in-memory proposal state because proposals are not persisted. On restart, `TaskDatabaseStore` holds task metadata only; no proposal object or consumed `proposal_id` blacklist exists on disk.

### Exact Concurrency & Replay Tests (`tests/unit/test_phase_b1_critical_remediation.py:2138–2163, 2579–2627`)

```python
# Concurrency single-winner (lines 2138-2153)
    def test_sec03_concurrent_consumption_single_winner(self):
        import concurrent.futures
        p = ToolProposal(tool_name="concurrent_tool")
        p.approve()
        results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            futures = [ex.submit(p.consume_for_execution) for _ in range(8)]
            results = [f.result() for f in futures]
        assert results.count(True) == 1
        assert results.count(False) == 7
        assert p.status == ProposalStatus.EXECUTING

# Executor Replay Probe (lines 2579-2627)
    def test_sec03_replay_attack_tool_never_invoked_twice(self):
        execution_count = 0
        class ReplayProbeTool(BaseTool):
            name = "replay_probe"
            category = PermissionCategory.SYSTEM_OPERATION
            input_schema = _GenericMockInput
            def execute(self, params: BaseModel, context: ExecutionContext) -> ToolResult:
                nonlocal execution_count
                execution_count += 1
                return ToolResult.success({"result": "executed"})
            @classmethod
            def get_definition(cls):
                return ToolDefinition(
                    name=cls.name, description=cls.description, category=cls.category,
                    risk_level=ProposalRiskLevel.LOW, requires_approval=False,
                )

        reg = ToolRegistry()
        reg.register(ReplayProbeTool())
        reg.permission_manager.grant_category(PermissionCategory.SYSTEM_OPERATION)
        executor = _build_test_executor(reg)
        step = PlanStep(
            step_id="step_replay", description="Replay step",
            step_type=StepType.TOOL_CALL, tool_name="replay_probe", parameters={"val": 123},
        )
        ctx = ExecutionContext(auto_approve=False, agent_mode="autonomous")
        outcome1 = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome1 in (None, "success")
        assert execution_count == 1
        assert step.status == StepStatus.COMPLETED

        outcome2 = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome2 == "replan_needed"
        assert execution_count == 1
```

---

## SEC-04 — Planner Evidence

### Claim-by-Claim Evidence Matrix

| Claim | Source File | Function / Class | Line Range | Relevant Test Name | Evidence Type | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Step identifier normalization (`Step 1 completed`, `#1`, `step_1`, `1`) | `core/planner.py` | `AgentPlanner.build_plan_from_reasoning._normalize_step_identifier` | `739–754` | `test_sec04_c`, `test_scenario_a_two_step_dependent_execution` | Real runtime (`AgentPlanner`) | **VERIFIED** |
| Canonical ID collision detection (`1` vs `"1"` vs `"step_1"`) | `core/planner.py` | `AgentPlanner.build_plan_from_reasoning` | `757–775` | `test_sec04_d_integer_and_string_collision_rejected`, `test_section5_duplicate_step_identifiers_fail_validation` | Real runtime (`AgentPlanner`) | **VERIFIED** |
| Prerequisite resolution rejects unknown numeric/textual & ambiguous textual prereqs and guards empty `action`/`desc` | `core/planner.py` | `AgentPlanner.build_plan_from_reasoning` | `856–926` | `test_sec04_a`, `b`, `e`, `f`, `g`, `test_sec04_l`, `test_scenario_g_actual_solver_integration_with_executor` | Real runtime (`AgentPlanner`, `MultiStepProblemSolver`) | **VERIFIED (In `build_plan_from_reasoning` only)** |
| Self-dependencies and multi-step cycles are rejected | `core/planner.py` | `AgentPlanner.build_plan_from_reasoning`, `Plan.validate_acyclic` | `879–882, 911–914, 963, 144–173` | `test_sec04_h_self_dependency_rejected`, `test_sec04_i_multi_step_cycle_rejected`, `test_section5_cyclic_dependencies_detected_and_rejected` | Real runtime (`AgentPlanner`) | **VERIFIED (Caveat: standalone `Plan.validate_acyclic()` strips self-deps instead of raising)** |
| Non-reasoning `_build_and_validate_plan` path performs same strict dependency validation | `core/planner.py` | `AgentPlanner._build_and_validate_plan` | `3587–3711` (`3700–3707`) | None | Source inspection | **NOT IMPLEMENTED / GAP** |
| Execution-order enforcement respects dependencies and blocks dependents when prerequisite fails | `core/planner.py`, `core/executor.py` | `Plan.get_executable_steps`, `Plan.is_blocked`, `AgentExecutor.execute_plan`, `AgentExecutor._execute_single_step` | `core/planner.py:69–73, 123–134`, `core/executor.py:250, 280–285, 407–420` | `test_sec04_j`, `test_sec04_k`, `test_section5_failed_prerequisite_prevents_dependent_step_execution`, `test_scenario_c_dependency_failure_blocks_execution` | Real planner + mocked tool (`DynamicMockTool`) | **VERIFIED** |

### Extracted Source Implementations (`core/planner.py:69–73, 123–173, 739–775, 855–964`, `core/executor.py:280–285, 407–420`)

- **Normalization & Collision (`core/planner.py:739–775`):** `_normalize_step_identifier` canonicalizes regex `^(?:step[_\s]*|#)?(\d+)(?:\s+(?:completed|done|finished|executed))?$`, and tracks `seen_canonical_ids: set[str]`, raising `PlanValidationError("Duplicate step identifier collision ...")` on collisions such as `1` and `"1"`.
- **Prerequisite Resolution (`core/planner.py:861–926`):** Empty/`None` entries skipped (`862–863`). Direct ID lookup via `norm_req`, `req`, `str(req)`, underscore-normalized (`869–876`). Unknown numeric/int raises `PlanValidationError` (`888–891`). Natural-language lookup (`894–926`) requires `(e_action and ...)` / `(e_desc and ...)` non-empty guards (`899–906`), rejects `len(matching_earlier) > 1` as ambiguous (`917–921`), and rejects `0` matches without falling back to the prior step (`922–926`).
- **Cycle Detection (`core/planner.py:144–173, 963`):** `Plan.validate_acyclic()` performs DFS (`rec_stack`) and raises `PlanValidationError("Plan dependency graph contains a circular dependency cycle.")`. *Note:* Lines `148–149` strip `dep != s.step_id and dep in step_ids`, so standalone `Plan.validate_acyclic()` depends on `build_plan_from_reasoning` (`879–882, 911–914`) having already raised on self-dependencies.
- **Execution-Order Enforcement:** `AgentExecutor.execute_plan` (`280–284`) selects `plan.get_executable_steps()[0]`, which checks `step.can_execute(completed)` (`core/planner.py:69–73`), while `_execute_single_step` (`core/executor.py:407–420`) re-verifies `[dep for dep in step.dependencies if dep not in plan.get_completed_step_ids()]` and fails the step returning `"replan_needed"` if any prerequisite is incomplete/failed.
- **Limitation in Non-Reasoning Path (`core/planner.py:3700–3707`):** `_build_and_validate_plan` silently skips missing dependency IDs (`if s_dep in step_id_map: mapped_deps.append(...)`) rather than raising `PlanValidationError`.

### Exact SEC-04 Tests for Collision, Unknown/Ambiguous Textual Refs, Empty Action, & Failed Prereqs (`tests/unit/test_phase_b1_critical_remediation.py:2229–2342`)

- `test_sec04_d_integer_and_string_collision_rejected` (`2229–2238`): `{step_id: 1}` + `{step_id: "1"}` -> raises `PlanValidationError` matching `"Duplicate step identifier collision"`.
- `test_sec04_f_unknown_textual_prerequisite_rejected_no_fallback` (`2251–2264`): Step 1 without `action` (`""`), Step 2 with `"prerequisites": ["completely_unknown_condition_xyz"]` -> proves empty `e_action` does NOT falsely match (`"" in req_str` bug fixed) and raises `PlanValidationError` matching `"Unknown textual prerequisite reference"`.
- `test_sec04_g_ambiguous_natural_language_prerequisite_rejected` (`2266–2283`): Two earlier steps both having `"action": "inspect_file"`, Step 3 with `"prerequisites": ["inspect_file"]` -> raises `PlanValidationError` matching `"Ambiguous natural-language prerequisite reference"`.
- `test_sec04_j_dependency_execution_order_respected` (`2306–2318`) & `test_sec04_k_failed_prerequisite_prevents_dependent_execution` (`2319–2342`): Verify `get_executable_steps()` only surfaces Step 1 initially, and `execute_plan` with `s1.status == FAILED` never sets `mock_tool.executed = True` on dependent `s2`.

---

## SEC-05 — Cryptographic Evidence

### Claim-by-Claim Evidence Matrix

| Claim | Source File | Function / Class | Line Range | Relevant Test Name | Evidence Type | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Canonical JSON rejects non-string keys, `NaN`, `Infinity`, and non-JSON types, using sorted keys and compact separators | `core/tool_proposal.py` | `_canonical_json` | `335–365` | `test_17_malformed_and_noncanonical_arguments`, `test_23_unsupported_serialization_values_fail_closed` | Real runtime | **VERIFIED** |
| HMAC-SHA256 `v1:` signature binds `proposal_id`, `correlation_id`, `session_id`, `tool_name`, `arguments` (including `_`-prefixed keys), `risk_level`, `requires_approval`, `target_identity`, `created_at`, `expires_at` with `>= 32`-byte key | `core/tool_proposal.py` | `ToolProposal._resolve_key`, `ToolProposal.compute_signature`, `get_proposal_signing_key` | `253–332`, `430–474` | `test_01`..`test_09`, `test_16`, `test_18`, `test_20`..`test_22`, `test_section6_v1_signature_format_consistency`, `test_proposal_signature_tamper_proofing` | Real runtime (isolated temp keys) | **VERIFIED (Note: `approved_at` not in HMAC payload; validated separately in lines `601–619`)** |
| Constant-time comparison (`hmac.compare_digest`), 300s TTL, 60s future clock-skew bound, and `<= 305s` window check | `core/tool_proposal.py` | `ToolProposal.is_valid_approval` | `27`, `585–626` | `test_10_expired_approval_rejection`, `test_31_timestamp_clock_skew_and_future_approval_fails_closed`, `test_section4_approval_ttl_window_300s_enforced`, `test_section4_approved_at_mutation_cannot_extend_validity` | Real runtime | **VERIFIED** |
| Pre-execution boundary in `AgentExecutor` enforces session binding, tool-name binding, exact parameter equality (`_proposal_id` excluded), HMAC/TTL validity, and atomic consumption | `core/executor.py`, `core/permissions.py` | `AgentExecutor._execute_single_step`, `StrictDefaultDenyPermissionManager.evaluate` | `core/executor.py:692–785`, `core/permissions.py:130–134, 169–189` | `test_24`..`test_26`, `test_32`, `test_sec05_parameter_tampering_across_execution_boundary_blocks_tool`, `test_scenario_e_approval_parameter_tampering_blocks_execution` | Real executor + mocked tool (`ParameterProbeTool`, `InspectTool`) | **VERIFIED (With browser dynamic `_browser_sensitive` resume mismatch caveat noted in SEC-01)** |

### Complete Extracted Cryptographic Implementations (`core/tool_proposal.py:335–365, 430–474, 585–626`, `core/executor.py:692–785`)

```python
# core/tool_proposal.py:335-365
def _canonical_json(data: Any) -> str:
    def _validate_keys(obj: Any) -> None:
        if isinstance(obj, dict):
            for k, v in obj.items():
                if not isinstance(k, str):
                    raise ValueError(
                        f"Dictionary keys must be strings for canonical serialization, got {type(k).__name__}"
                    )
                _validate_keys(v)
        elif isinstance(obj, (list, tuple)):
            for item in obj:
                _validate_keys(item)

    _validate_keys(data)
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )

    # core/tool_proposal.py:430-474
    def _resolve_key(self, key: bytes | str | None) -> bytes:
        if key is not None:
            k_bytes = key.encode("utf-8") if isinstance(key, str) else bytes(key)
            if len(k_bytes) < 32:
                raise ValueError(
                    "HMAC signing key must be at least 32 bytes (256 bits) for cryptographic security"
                )
            return k_bytes
        return get_proposal_signing_key()

    def compute_signature(
        self, key: bytes | str | None = None, include_approval_metadata: bool = True
    ) -> str:
        signing_key = self._resolve_key(key)
        tgt = self.target_identity or (...)
        exp_iso = (
            self.expires_at.isoformat() if (include_approval_metadata and self.expires_at) else None
        )
        payload = {
            "v": 1,
            "proposal_id": self.proposal_id,
            "correlation_id": self.correlation_id,
            "session_id": self.session_id,
            "tool_name": self.tool_name,
            "arguments": self.arguments,
            "risk_level": self.risk_level.value,
            "requires_approval": self.requires_approval,
            "target_identity": tgt,
            "created_at": self.created_at.isoformat(),
            "expires_at": exp_iso,
        }
        canonical_bytes = _canonical_json(payload).encode("utf-8")
        mac = hmac.new(signing_key, canonical_bytes, hashlib.sha256).hexdigest()
        return f"v1:{mac}"

    # core/tool_proposal.py:585-626
    def is_valid_approval(self, key: bytes | str | None = None) -> bool:
        with getattr(self, "_lock", threading.RLock()):
            if self.status != ProposalStatus.APPROVED:
                return False
            if not self.approved_signature:
                return False
            if self.expires_at is not None:
                try:
                    exp = self.expires_at
                    if exp.tzinfo is None:
                        exp = exp.replace(tzinfo=UTC)
                    if datetime.now(UTC) > exp:
                        return False
                except Exception:
                    return False
            if self.approved_at is not None:
                try:
                    app = self.approved_at
                    if app.tzinfo is None:
                        app = app.replace(tzinfo=UTC)
                    now_utc = datetime.now(UTC)
                    # Future timestamp beyond acceptable clock skew (60s) fails closed
                    if app > now_utc + timedelta(seconds=60):
                        return False
                    # Past timestamp: approval cannot be older than PROPOSAL_APPROVAL_TTL_SECONDS
                    if (now_utc - app) > timedelta(seconds=PROPOSAL_APPROVAL_TTL_SECONDS + 5):
                        return False
                    # Relationship check: if expires_at is set, it cannot be farther than PROPOSAL_APPROVAL_TTL_SECONDS from approved_at
                    if self.expires_at is not None:
                        exp = self.expires_at
                        if exp.tzinfo is None:
                            exp = exp.replace(tzinfo=UTC)
                        if (exp - app) > timedelta(seconds=PROPOSAL_APPROVAL_TTL_SECONDS + 5):
                            return False
                except Exception:
                    return False
            try:
                expected_sig = self.compute_signature(key=key)
                return hmac.compare_digest(self.approved_signature, expected_sig)
            except Exception:
                return False
```

```python
# core/executor.py:692-785 (Execution-Boundary Verification)
            if needs_user_confirmation or proposal.status == ProposalStatus.APPROVED:
                # 1. Session binding check
                if context.session_id and proposal.session_id and context.session_id != proposal.session_id:
                    proposal.mark_failed("Execution session does not match approved proposal session")
                    ...
                    return "replan_needed"
                # 2. Tool name binding check
                if step.tool_name != proposal.tool_name:
                    proposal.mark_failed("Execution tool name does not match approved proposal tool name")
                    ...
                    return "replan_needed"
                # 3. Parameter match check (excluding internal transport marker _proposal_id)
                clean_step_params = {k: v for k, v in step.parameters.items() if k != "_proposal_id"}
                clean_prop_args = {k: v for k, v in proposal.arguments.items() if k != "_proposal_id"}
                if clean_step_params != clean_prop_args:
                    proposal.mark_failed("Proposal approval signature verification failed or parameters tampered")
                    ...
                    return "replan_needed"
                # 4. Cryptographic HMAC and TTL verification
                if not proposal.is_valid_approval():
                    proposal.mark_failed("Proposal approval signature verification failed or parameters tampered")
                    ...
                    return "replan_needed"
                # 5. Atomic single-use consumption lock (APPROVED -> EXECUTING)
                if not proposal.consume_for_execution():
                    proposal.mark_failed("Proposal authorization could not be consumed (possible replay or concurrency)")
                    ...
                    return "replan_needed"
```

### Exact Tampering Test (`tests/unit/test_phase_b1_critical_remediation.py:2527–2578`)

```python
def test_sec05_parameter_tampering_across_execution_boundary_blocks_tool(self):
    tool_invocations = 0

    class ParameterProbeTool(BaseTool):
        name = "param_probe"
        category = PermissionCategory.SYSTEM_OPERATION
        input_schema = _GenericMockInput

        def execute(self, params: BaseModel, context: ExecutionContext) -> ToolResult:
            nonlocal tool_invocations
            tool_invocations += 1
            return ToolResult.success()

        @classmethod
        def get_definition(cls):
            return ToolDefinition(
                name=cls.name,
                description=cls.description,
                category=cls.category,
                risk_level=ProposalRiskLevel.HIGH,
                requires_approval=True,
            )

    reg = ToolRegistry()
    reg.register(ParameterProbeTool())
    executor = _build_test_executor(reg)
    step = PlanStep(
        step_id="step_probe",
        description="Probe step",
        step_type=StepType.TOOL_CALL,
        tool_name="param_probe",
        parameters={"action": "clean"},
    )
    ctx = ExecutionContext()
    outcome = executor._execute_plan_step(step, ctx, wait_for_approval=False)
    assert outcome == "waiting_for_approval"
    proposal = step._pending_proposal

    proposal.approve()
    step.parameters["action"] = "tampered"

    outcome_tampered = executor._execute_plan_step(step, ctx, wait_for_approval=False)
    assert outcome_tampered == "replan_needed"
    assert tool_invocations == 0
```
*(Replay probe `test_sec03_replay_attack_tool_never_invoked_twice` is reproduced in SEC-03 above, and `test_24`/`test_25`/`test_26`/`test_04`–`test_09`/`test_22`/`test_32` cover additional tampering vectors.)*

---

## FS-01 — Filesystem Security Evidence

### Claim-by-Claim Evidence Matrix

| Protection / Claim | Source File | Function / Class | Line Range | Relevant Test Name | Evidence Type | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| ADS (`:` in filename), null bytes (`\x00`), UNC paths (`\\`, `//`), and traversal (`..`) blocked | `tools/filesystem/path_security.py` | `PathSecurityService.validate_and_resolve_path` | `302–348, 394–402` | `test_fs01_path_traversal_strictly_blocked`, `test_fs01_alternate_data_stream_strictly_blocked`, `test_fs01_unc_network_share_strictly_blocked`, `test_parent_directory_traversal_blocked`, `test_unc_paths_blocked`, `test_alternate_data_streams_blocked` | Real runtime (`PathSecurityService`) | **VERIFIED** |
| Reparse points / junctions / mount points blocked via `os.path.islink`, Win32 `GetFileAttributesW` (`0x400`), `os.lstat` | `tools/filesystem/path_security.py` | `is_reparse_point`, `validate_and_resolve_path` | `51–80, 404–417` | `test_real_windows_junction_pointing_outside_blocked`, `test_real_windows_nested_junction_blocked`, `test_real_windows_junction_directory_listing_and_search_protection`, `test_real_windows_symlink_behavior_and_privilege_limitation` | Real Win32 `_winapi.CreateJunction` tests PASSED; unprivileged `os.symlink` falls back to `patch` mock on `WinError 1314` | **VERIFIED for Junctions; MOCKED fallback for unprivileged file symlinks** |
| Sensitive file / directory denylists (`.env`, `id_rsa`, `*.key`, `.ssh`, Chrome/Edge profiles, etc.) & private-key content markers | `tools/filesystem/path_security.py` | `PathSecurityService.is_path_sensitive`, `contains_private_key_markers`, `validate_and_resolve_path` | `114–174, 284–300, 418–433` | `test_fs01_sensitive_credential_files_blocked`, `test_sensitive_file_denylist_case_insensitive`, `test_private_key_markers_in_text_file_rejected` | Real runtime (`PathSecurityService`) | **VERIFIED** |
| Handle-based TOCTOU protection (`GetFinalPathNameByHandleW` + `os.fstat` size check) | `tools/filesystem/path_security.py`, `tools/filesystem/file_tools.py` | `PathSecurityService.safe_open_for_reading`, `FileReadTextTool.execute`, `FileSearchTextTool.execute` | `path_security.py:436–520`, `file_tools.py:264–267, 412–415` | `test_safe_open_for_reading_toctou_defense` | Real Win32 handle check (non-race unit test; concurrent TOCTOU write/swap race is untested) | **VERIFIED (Reads only; writes/moves/deletes have no handle-pinned TOCTOU defense)** |
| `FileWriteTextTool` & `FileEditTextTool` catch `PermissionError` and enforce bounded writes (`requires_approval=False`) | `tools/filesystem/file_tools.py`, `tools/filesystem/file_service.py` | `FileWriteTextTool`, `FileEditTextTool`, `FileService.write_text`, `FileService.edit_text` | `file_tools.py:801–906`, `file_service.py:232–421` | `test_fs01_file_write_bounded_within_authorized_directory`, `test_file_write_and_edit_tool` | Real runtime (pollutes tracked `data/authorized_directories.json`) | **VERIFIED WITH CAVEAT (Other modifying `file_tools` do not wrap `PermissionError`; `FilesystemIntegration` bypasses `PathSecurityService`)** |
| Unauthenticated directory writes under Desktop/Documents/Downloads | `tools/filesystem/path_security.py` | `PathSecurityService.validate_and_resolve_path` | `351–381` | `test_allowed_desktop_directory_creation` | Source inspection + test | **BEHAVIOR CONFIRMED: New file `write` (where `not target_path.exists()`) and `create_directory`/`mkdir` inside Desktop, Documents, or Downloads are allowed even when those folders are absent from `authorized_directories.json`** |

### Protections Implemented vs Tested vs Gaps

1. **Implemented & Real-Runtime Tested:**
   - Normalized containment check via `target_path.resolve().relative_to(root_path)` (`tools/filesystem/path_security.py:332–347`).
   - Rejection of `:` (ADS), `\x00` (null byte), `\\` / `//` (UNC) (`lines 321–328`).
   - Reparse point / Windows directory junction detection (`GetFileAttributesW & 0x400`, `os.path.islink`, `os.lstat`) across every path component (`lines 51–80, 404–417`), tested with real `_winapi.CreateJunction` in `test_phase4_security_remediation.py`.
   - Protected credential filename & directory regex denylists (`lines 114–141, 419–432`).
   - Kernel handle path verification for file reads via `GetFinalPathNameByHandleW` (`lines 436–520`).
   - Atomic temp-file write + `os.replace` (`tools/filesystem/file_service.py:282–290`) and Zip Slip / symlink entry / reserved Windows device name checks in archives (`file_service.py:54–77, 946–1016`).
2. **Partially Tested or Mock-Backed:**
   - File `os.symlink` blocking falls back to a mocked `is_reparse_point` on non-Developer-Mode Windows when `os.symlink` raises `WinError 1314`.
   - TOCTOU: `safe_open_for_reading` is verified functionally for handle resolution & size bounding, not under concurrent symlink-swap race stress tests; write/edit/copy/move/delete/extract (`file_service.py:250–615, 929–1028`) perform check-then-use path resolution without pinning an open Win32 directory handle across the filesystem mutation.
3. **Not Implemented / Gaps Observed:**
   - **Desktop/Documents/Downloads Auto-Allow (`path_security.py:370–377`):** `operation == "write" and not target_path.exists()` or `create_directory` under Desktop, Documents, or Downloads is allowed without an `authorized_directories.json` entry.
   - **Exception Consistency (`file_tools.py`):** Only `FileWriteTextTool` (`819–824`) and `FileEditTextTool` (`869–879`) catch `PermissionError`; `FileCopyTool`, `FileMoveTool`, `FileDeleteTool`, `FileArchiveCreateTool`, `FileArchiveInspectTool`, and `FileArchiveExtractTool` let `PermissionError` propagate uncaught.
   - **Integration Bypass:** `integrations/adapters/filesystem_adapter.py:82–106` reads arbitrary `Path(params.get("path")).read_text(...)` directly, completely bypassing `PathSecurityService`.

---

## 8. Test, Collection & Static Analysis Evidence

All outputs below were directly executed and observed in this evidence-extraction session without modifying any source or test file. Test counts per command are reported **strictly separately** (not summed across overlapping runs).

### 8.1 Security & Forensic Suites (Targeted Remediation + Certification)

- **Command:**
  ```powershell
  .venv\Scripts\pytest.exe tests/unit/test_phase_b1_critical_remediation.py tests/unit/test_phase_b1_forensic_certification.py -v --tb=short
  ```
- **Collection:** `collected 137 items` (`123` in `test_phase_b1_critical_remediation.py`, `14` in `test_phase_b1_forensic_certification.py`).
- **Execution Summary:** `137 passed in 4.35s` (`0 failed`, `0 skipped`, `0 xfailed`, exit code `0`).
- **Real Windows Integration Tests Included (Unmocked OS Calls):**
  - `tests/unit/test_phase_b1_critical_remediation.py::TestRealRuntimeForensicIntegrityAndFilesystemSecurity::test_real_windows_acl_on_disposable_file` — **PASSED** (real `icacls` / `whoami`)
  - `tests/unit/test_phase_b1_critical_remediation.py::TestRealRuntimeForensicIntegrityAndFilesystemSecurity::test_real_windows_acl_rejects_inherited_permissions` — **PASSED** (real `icacls`)
- **All 137 Security & Certification Test Names (`test_phase_b1_critical_remediation.py` [123] + `test_phase_b1_forensic_certification.py` [14]):**
  - `TestHMACProposalSecurity`: `test_01_genuine_hmac_generation` .. `test_33_state_transition_checks_strict_terminal_states` (33 tests)
  - `TestReasoningToExecutionIntegration`: `test_scenario_a_two_step_dependent_execution` .. `test_scenario_g_actual_solver_integration_with_executor` (7 tests)
  - `TestEvaluatorCanonicalCriteriaAndIntegrity`: `test_canonical_ten_criteria_evaluated`, `test_truthful_score_provenance_tracking`, `test_weights_nan_inf_negative_handling`, `test_hard_constraint_overrides_high_scores`, `test_deterministic_tie_breaking` (5 tests)
  - `TestGatewayModesAndBoundaries`: `test_agent_modes_strict_balanced_autonomous_and_aggressive_alias` (1 test)
  - `TestSemanticMemoryTransparency`: `test_local_semantic_provider_is_non_neural_hash`, `test_local_neural_provider_honest_diagnostics` (2 tests)
  - `TestConfigurationPersistence`: `test_atomic_config_save_preserves_keys_and_comments` (1 test)
  - `TestPostPushRemediationSuite`: `test_section1_*` (6), `test_section2_*` (3), `test_section3_*` (2), `test_section4_*` (2), `test_section5_*` (6), `test_section6_v1_signature_format_consistency` (1), `test_sec01_a`..`j` (10), `test_sec02_a`..`j` (10), `test_sec03_*` (12), `test_sec04_a`..`l` (12) (64 tests total)
  - `TestRealRuntimeForensicIntegrityAndFilesystemSecurity`: `test_real_windows_acl_on_disposable_file`, `test_real_windows_acl_rejects_inherited_permissions`, `test_fs01_path_traversal_strictly_blocked`, `test_fs01_alternate_data_stream_strictly_blocked`, `test_fs01_unc_network_share_strictly_blocked`, `test_fs01_sensitive_credential_files_blocked`, `test_fs01_file_write_bounded_within_authorized_directory`, `test_sec01_side_effect_verification_blocked_operation_never_executes`, `test_sec05_parameter_tampering_across_execution_boundary_blocks_tool`, `test_sec03_replay_attack_tool_never_invoked_twice` (10 tests)
  - `test_phase_b1_forensic_certification.py`: `test_gateway_blocks_unregistered_tools`, `test_gateway_fails_closed_on_unknown_tool_and_capability`, `test_proposal_signature_tamper_proofing`, `test_proposal_replay_prevention_on_terminal_states`, `test_gateway_enforces_active_read_only_and_prohibition_policies`, `test_risk_classifier_false_positive_prevention`, `test_risk_classifier_agent_modes`, `test_evaluator_ten_canonical_criteria_and_normalization`, `test_evaluator_hard_constraint_cannot_be_overridden_by_high_score`, `test_persian_subjunctive_and_command_negations`, `test_persian_preconditions_and_scope_constraints`, `test_persian_technical_language_and_path_preservation`, `test_reasoning_plan_translation_into_executable_steps`, `test_save_env_settings_atomic_preservation` (14 tests)

### 8.2 Adjacent Security, Filesystem, Approval & Worker Suites

- **Command:**
  ```powershell
  .venv\Scripts\pytest.exe tests/unit/test_workers.py tests/unit/test_filesystem_phase8.py tests/unit/test_filesystem_reliability.py tests/unit/test_phase4_security_remediation.py tests/unit/test_phase3_approval_workflow.py -v --tb=short
  ```
- **Collection:** `collected 97 items`
- **Execution Summary:** `96 passed, 1 failed in 41.43s` (`0 skipped`, `0 xfailed`, exit code `1`).
- **Real Windows Integration Tests Passing Inside `test_phase4_security_remediation.py`:**
  - `test_real_windows_junction_pointing_outside_blocked` — **PASSED** (`_winapi.CreateJunction`)
  - `test_real_windows_nested_junction_blocked` — **PASSED** (`_winapi.CreateJunction`)
  - `test_real_windows_junction_directory_listing_and_search_protection` — **PASSED** (`_winapi.CreateJunction`)
- **Observed Failure:**
  - `tests/unit/test_phase4_security_remediation.py::test_approval_manager_parameter_tampering_rejected` — **FAILED** (`assert decision_ok` evaluated to `False`; log: `WARNING jarvis.approval:approval.py:347 Rejected decision: proposal '...' is not pending.`).
  - **Standalone Reproduction Command:**
    ```powershell
    .venv\Scripts\pytest.exe tests/unit/test_phase4_security_remediation.py::test_approval_manager_parameter_tampering_rejected -v --tb=short
    ```
    Result: `FAILED ... assert False`, `1 failed in 0.40s` (log shows cold-start `request_approval` key/ACL verification exceeded the test's `time.sleep(0.05)` before adding to `_pending_proposals`).

### 8.3 Full Workspace Collection & Full-Suite Status

- **Command:** `.venv\Scripts\pytest.exe --collect-only -q`
- **Result:** `2097 tests collected in 16.86s` (`exit code 0`).
- **Full 2,097-Test Execution in Current Session:** **NOT VERIFIED** (the full workspace suite was not re-executed in this read-only evidence-extraction session; earlier session reports claimed `2093 + 4` passed prior to server restart, but that full run was not reproduced here).

### 8.4 Ruff Lint & Formatting Results

- **Targeted Modified Files:**
  - `.venv\Scripts\ruff.exe check core/approval.py core/executor.py core/permissions.py core/planner.py core/reasoning/solver.py core/tool_proposal.py tools/filesystem/file_tools.py tests/unit/test_phase_b1_critical_remediation.py tests/unit/test_phase_b1_forensic_certification.py` -> `All checks passed!` (`exit code 0`).
  - `.venv\Scripts\ruff.exe format --check ...` -> **`3 files would be reformatted, 6 files already formatted`** (`exit code 1`: `core/executor.py`, `core/planner.py`, `core/tool_proposal.py`).
- **Repository-Wide (`.github/workflows/ci.yml` Parity Check):**
  - `.venv\Scripts\ruff.exe check .` -> `All checks passed!` (`exit code 0`).
  - `.venv\Scripts\ruff.exe format --check .` -> **`3 files would be reformatted, 313 files already formatted`** (`exit code 1`: `core/executor.py:619`, `core/planner.py:899`, `core/tool_proposal.py:542,557,573`).

### 8.5 GitHub CI Status

- Workflow file inspected: `.github/workflows/ci.yml` (`lines 1–79`) runs `lint-and-format` (`ruff check .` + `ruff format --check .`) before `test` (`needs: lint-and-format`).
- **GitHub CI Verification Status:** **NOT VERIFIED** (no remote GitHub workflow run has been executed or verified for local uncommitted changes, and `ruff format --check .` currently fails locally, which would fail the CI `lint-and-format` job if pushed as-is).
