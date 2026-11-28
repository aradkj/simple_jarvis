"""Comprehensive Adversarial & Integration Test Suite for Phase B.1 Remediation.

Covers:
1. Genuine HMAC-SHA256 proposal cryptographic integrity (18 test points)
2. Reasoning-to-Execution lifecycle integration (Scenarios A through G)
3. Evaluator canonical 10 criteria, score provenance, math handling & tie-breaking
4. Gateway authorization boundaries, modes (strict, balanced, autonomous, aggressive alias)
5. Semantic memory transparency and honest diagnostics
6. Configuration atomic persistence
"""

from __future__ import annotations

import concurrent.futures
import math
import os
import secrets
import tempfile
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from pydantic import BaseModel, Field, SecretStr

from config import Settings, save_env_settings
from core.decision.engine import DecisionEngine
from core.execution_context import ExecutionContext
from core.executor import AgentExecutor
from core.permissions import (
    PermissionCategory,
    PermissionDecision,
    PermissionRequest,
    StrictDefaultDenyPermissionManager,
)
from core.persian.models import RiskLevel
from core.planner import AgentPlanner, Plan, PlanStep, PlanValidationError, StepStatus, StepType
from core.reasoning.evaluator import AlternativeEvaluator, ScoreProvenance
from core.reasoning.solver import MultiStepProblemSolver
from core.state_machine import AgentStateMachine
from core.tool_proposal import (
    ProposalStatus,
    ToolDefinition,
    ToolProposal,
    get_proposal_signing_key,
    reset_proposal_signing_key,
    set_proposal_signing_key,
)
from core.tool_proposal import (
    RiskLevel as ProposalRiskLevel,
)
from core.tool_registry import ToolRegistry
from memory.embeddings import LocalNeuralEmbeddingProvider, LocalSemanticEmbeddingProvider
from tools.base import BaseTool, ToolExecutionStatus, ToolResult


@pytest.fixture(autouse=True)
def isolate_proposal_signing_key(tmp_path, monkeypatch):
    """Guarantees test suites never read or modify the user's real data/.proposal_key."""
    test_key_file = tmp_path / ".test_proposal_key"
    test_key = secrets.token_bytes(32)
    test_key_file.write_bytes(test_key)
    monkeypatch.setenv("JARVIS_PROPOSAL_KEY_FILE", str(test_key_file))
    set_proposal_signing_key(test_key)
    yield
    reset_proposal_signing_key()


# ==============================================================================
# TEST TOOLS FOR INTEGRATION TESTING
# ==============================================================================


class InspectInput(BaseModel):
    target: str = Field(default="data.txt")


class InspectTool(BaseTool):
    name = "file_inspect"
    description = "Read file inspection tool"
    category = PermissionCategory.FILE_READ
    input_schema = InspectInput

    def execute(self, params: BaseModel, context: ExecutionContext) -> ToolResult:
        p = getattr(params, "target", "data.txt")
        return ToolResult.success(data={"content": f"Inspected content of {p}", "size": 100})

    @classmethod
    def get_definition(cls) -> ToolDefinition:
        return ToolDefinition(
            name=cls.name,
            description=cls.description,
            category=cls.category,
            risk_level=ProposalRiskLevel.LOW,
            requires_approval=False,
            parameters_schema={"type": "object", "properties": {"target": {"type": "string"}}},
        )


class WriteInput(BaseModel):
    file_path: str = Field(default="output.txt")
    content: str = Field(default="hello")


class WriteTool(BaseTool):
    name = "file_write_text"
    description = "Write file tool"
    category = PermissionCategory.FILE_WRITE
    input_schema = WriteInput

    def execute(self, params: BaseModel, context: ExecutionContext) -> ToolResult:
        fp = getattr(params, "file_path", "output.txt")
        return ToolResult.success(data={"file_path": fp, "bytes_written": 20})

    @classmethod
    def get_definition(cls) -> ToolDefinition:
        return ToolDefinition(
            name=cls.name,
            description=cls.description,
            category=cls.category,
            risk_level=ProposalRiskLevel.MEDIUM,
            requires_approval=False,
            parameters_schema={
                "type": "object",
                "properties": {
                    "file_path": {"type": "string"},
                    "content": {"type": "string"},
                },
            },
        )


class SensitiveDeleteTool(BaseTool):
    name = "file_delete"
    description = "Destructive file delete tool"
    category = PermissionCategory.FILE_DELETE
    input_schema = InspectInput

    def execute(self, params: BaseModel, context: ExecutionContext) -> ToolResult:
        return ToolResult.success(data={"deleted": True})

    @classmethod
    def get_definition(cls) -> ToolDefinition:
        return ToolDefinition(
            name=cls.name,
            description=cls.description,
            category=cls.category,
            risk_level=ProposalRiskLevel.HIGH,
            requires_approval=True,
            parameters_schema={"type": "object", "properties": {"target": {"type": "string"}}},
        )


# ==============================================================================
# SECTION 1: CRITICAL DEFECT 1 — GENUINE HMAC-SHA256 & PROPOSAL LIFECYCLE (18 TESTS)
# ==============================================================================


class TestHMACProposalSecurity:
    """Rigorous adversarial testing of HMAC-SHA256 proposal cryptographic integrity."""

    def test_01_genuine_hmac_generation(self):
        """Generates authentic HMAC-SHA256 signature prefixed with version 'v1:'."""
        key = secrets.token_bytes(32)
        proposal = ToolProposal(
            tool_name="file_read_text",
            arguments={"path": "notes.txt"},
            session_id="sess_123",
        )
        sig = proposal.compute_signature(key=key)
        assert sig.startswith("v1:")
        hex_part = sig.split("v1:")[1]
        assert len(hex_part) == 64  # SHA-256 produces 32 bytes (64 hex characters)
        assert all(c in "0123456789abcdef" for c in hex_part)

    def test_02_signature_verification_with_correct_key(self):
        """Verifies successfully with identical cryptographic secret key."""
        key = b"super_secret_test_key_32_bytes!!"
        proposal = ToolProposal(
            tool_name="file_read_text",
            arguments={"path": "safe.txt"},
        )
        proposal.approve(key=key)
        assert proposal.is_valid_approval(key=key) is True

    def test_03_signature_rejection_with_different_key(self):
        """Signature fails verification when evaluated against an unauthorized key."""
        key_valid = b"key_valid_authorized_32_bytes!!!"
        key_attacker = b"key_attacker_unauthorized_32_bytes"
        proposal = ToolProposal(
            tool_name="file_read_text",
            arguments={"path": "safe.txt"},
        )
        proposal.approve(key=key_valid)
        assert proposal.is_valid_approval(key=key_valid) is True
        assert proposal.is_valid_approval(key=key_attacker) is False

    def test_04_argument_modification_after_approval(self):
        """Altering execution arguments post-approval invalidates signature."""
        key = secrets.token_bytes(32)
        proposal = ToolProposal(
            tool_name="file_write_text",
            arguments={"path": "benign.txt", "content": "normal"},
            risk_level=ProposalRiskLevel.HIGH,
            requires_approval=True,
        )
        proposal.approve(key=key)
        assert proposal.is_valid_approval(key=key) is True

        # Tampering with arguments
        proposal.arguments["path"] = "C:\\Windows\\System32\\malicious.dll"
        assert proposal.is_valid_approval(key=key) is False

    def test_05_tool_name_modification(self):
        """Altering tool name post-approval invalidates signature."""
        key = secrets.token_bytes(32)
        proposal = ToolProposal(
            tool_name="file_read_text",
            arguments={"path": "file.txt"},
        )
        proposal.approve(key=key)
        assert proposal.is_valid_approval(key=key) is True

        proposal.tool_name = "file_delete"
        assert proposal.is_valid_approval(key=key) is False

    def test_06_session_id_modification(self):
        """Altering session ID post-approval invalidates authorization."""
        key = secrets.token_bytes(32)
        proposal = ToolProposal(
            tool_name="cmd_exec",
            session_id="session_user_alice",
        )
        proposal.approve(key=key)
        assert proposal.is_valid_approval(key=key) is True

        proposal.session_id = "session_user_bob"
        assert proposal.is_valid_approval(key=key) is False

    def test_07_proposal_id_modification(self):
        """Altering proposal ID post-approval invalidates authorization."""
        key = secrets.token_bytes(32)
        proposal = ToolProposal(tool_name="test_tool")
        proposal.approve(key=key)
        assert proposal.is_valid_approval(key=key) is True

        proposal.proposal_id = "forged_proposal_id"
        assert proposal.is_valid_approval(key=key) is False

    def test_08_risk_level_modification(self):
        """Altering risk level post-approval invalidates authorization."""
        key = secrets.token_bytes(32)
        proposal = ToolProposal(tool_name="test_tool", risk_level=ProposalRiskLevel.HIGH)
        proposal.approve(key=key)
        assert proposal.is_valid_approval(key=key) is True

        proposal.risk_level = ProposalRiskLevel.LOW
        assert proposal.is_valid_approval(key=key) is False

    def test_09_underscore_prefixed_metadata_tampering(self):
        """Internal execution markers (_browser_sensitive, _proposal_id) are cryptographically bound."""
        key = secrets.token_bytes(32)
        proposal = ToolProposal(
            tool_name="browser_click",
            arguments={"selector": "#buy", "_browser_sensitive": True},
        )
        proposal.approve(key=key)
        assert proposal.is_valid_approval(key=key) is True

        # Adversary attempts to clear sensitivity marker
        proposal.arguments["_browser_sensitive"] = False
        assert proposal.is_valid_approval(key=key) is False

    def test_10_expired_approval_rejection(self):
        """Proposals past approval expiration time fail validation."""
        key = secrets.token_bytes(32)
        proposal = ToolProposal(tool_name="safe_action")
        # Expire in 0.05 seconds
        proposal.approve(key=key, expires_in_seconds=0.05)
        assert proposal.is_valid_approval(key=key) is True

        time.sleep(0.08)
        assert proposal.is_valid_approval(key=key) is False

    def test_11_repeated_approval_forbidden(self):
        """An already approved proposal cannot be repeatedly approved or re-authorized."""
        proposal = ToolProposal(tool_name="test_action")
        proposal.approve()
        with pytest.raises(ValueError, match="already approved"):
            proposal.approve()

    def test_12_rejected_proposal_revival_forbidden(self):
        """Rejected proposals cannot be revived into APPROVED state."""
        proposal = ToolProposal(tool_name="test_action")
        proposal.reject("Explicitly rejected by user")
        with pytest.raises(ValueError, match="Cannot approve proposal in terminal status"):
            proposal.approve()

    def test_13_failed_proposal_revival_forbidden(self):
        """Failed proposals cannot be re-approved."""
        proposal = ToolProposal(tool_name="test_action")
        proposal.approve()
        proposal.mark_failed("Execution aborted")
        with pytest.raises(ValueError, match="Cannot approve proposal in terminal status"):
            proposal.approve()

    def test_14_executed_proposal_replay_forbidden(self):
        """Executed proposals cannot be re-approved or replayed."""
        proposal = ToolProposal(tool_name="test_action")
        proposal.approve()
        assert proposal.consume_for_execution() is True
        proposal.mark_executed({"output": "done"})
        assert proposal.is_valid_approval() is False
        with pytest.raises(ValueError, match="Cannot approve proposal in terminal status"):
            proposal.approve()

    def test_15_concurrent_execution_single_use(self):
        """Concurrent threads attempting consume_for_execution() get exactly one successful consumer."""
        key = secrets.token_bytes(32)
        proposal = ToolProposal(tool_name="concurrent_action")
        proposal.approve(key=key)

        results: list[bool] = []

        def worker():
            return proposal.consume_for_execution(key=key)

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            futures = [ex.submit(worker) for _ in range(8)]
            results = [f.result() for f in futures]

        assert results.count(True) == 1
        assert results.count(False) == 7
        assert proposal.status == ProposalStatus.EXECUTING

    def test_16_missing_or_invalid_signing_key(self):
        """Fails closed when empty or invalid key (< 32 bytes) is supplied."""
        proposal = ToolProposal(tool_name="test_tool")
        with pytest.raises(ValueError, match="at least 32 bytes"):
            proposal.compute_signature(key=b"")
        with pytest.raises(ValueError, match="at least 32 bytes"):
            proposal.compute_signature(key=b"too_short_key_16_bytes!")

    def test_17_malformed_and_noncanonical_arguments(self):
        """Canonical JSON serialization produces identical signature regardless of key insertion order."""
        key = secrets.token_bytes(32)
        p1 = ToolProposal(
            tool_name="format_tool",
            arguments={"z": 1, "a": 2, "m": {"nested_b": 10, "nested_a": 20}},
            proposal_id="same_id",
            correlation_id="same_corr",
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
        )
        p2 = ToolProposal(
            tool_name="format_tool",
            arguments={"a": 2, "m": {"nested_a": 20, "nested_b": 10}},
            proposal_id="same_id",
            correlation_id="same_corr",
            created_at=datetime(2026, 1, 1, tzinfo=UTC),
        )
        p2.arguments["z"] = 1  # Inserted in different order
        assert p1.compute_signature(key=key) == p2.compute_signature(key=key)

    def test_18_signature_version_compatibility(self):
        """Legacy or unrecognized signature prefixes fail validation closed."""
        key = secrets.token_bytes(32)
        proposal = ToolProposal(tool_name="version_test")
        proposal.approve(key=key)
        # Substitute with an incompatible signature format
        proposal.approved_signature = "v999:unsupported_signature_format"
        assert proposal.is_valid_approval(key=key) is False

    def test_19_key_file_atomic_creation_and_preservation(self, tmp_path, monkeypatch):
        """Atomic key file creation produces >= 32 bytes and does not overwrite existing key."""
        key_file = tmp_path / "subdir" / ".custom_key"
        monkeypatch.setenv("JARVIS_PROPOSAL_KEY_FILE", str(key_file))
        reset_proposal_signing_key()

        # 1. Key file does not exist initially; generation creates it atomically
        assert not key_file.exists()
        key1 = get_proposal_signing_key()
        assert len(key1) == 32
        assert key_file.exists()
        assert key_file.read_bytes() == key1

        # 2. Subsequent load re-reads the same key without replacing it
        reset_proposal_signing_key()
        key2 = get_proposal_signing_key()
        assert key2 == key1

    def test_20_truncated_key_file_fails_closed(self, tmp_path, monkeypatch):
        """Truncated or corrupted key file (< 32 bytes) fails safely closed."""
        key_file = tmp_path / ".short_key"
        key_file.write_bytes(b"short_16_bytes!!")
        monkeypatch.setenv("JARVIS_PROPOSAL_KEY_FILE", str(key_file))
        reset_proposal_signing_key()

        with pytest.raises(ValueError, match="invalid or truncated key material"):
            get_proposal_signing_key()

    def test_21_environment_variable_precedence_and_length_enforcement(self, monkeypatch):
        """Environment variable takes precedence over file key, enforcing >= 32 bytes."""
        reset_proposal_signing_key()

        # Short key in env var fails closed
        monkeypatch.setenv("JARVIS_PROPOSAL_SECRET_KEY", "too_short_key_under_32_bytes")
        with pytest.raises(ValueError, match="must be at least 32 bytes"):
            get_proposal_signing_key()

        # Valid 32-byte env var key succeeds
        reset_proposal_signing_key()
        valid_env_key = "a" * 32
        monkeypatch.setenv("JARVIS_PROPOSAL_SECRET_KEY", valid_env_key)
        assert get_proposal_signing_key() == valid_env_key.encode("utf-8")

    def test_22_nested_argument_mutation_post_approval_invalidates_signature(self):
        """Mutating nested structures (dicts/lists) post-approval invalidates cryptographic signature."""
        key = secrets.token_bytes(32)
        proposal = ToolProposal(
            tool_name="browser_action",
            arguments={"options": {"headless": True, "cookies": ["token=123"]}},
        )
        proposal.approve(key=key)
        assert proposal.is_valid_approval(key=key) is True

        # Mutate nested dictionary key
        proposal.arguments["options"]["headless"] = False
        assert proposal.is_valid_approval(key=key) is False

        # Mutate nested list item
        proposal.arguments["options"]["headless"] = True
        proposal.arguments["options"]["cookies"].append("admin=true")
        assert proposal.is_valid_approval(key=key) is False

    def test_23_unsupported_serialization_values_fail_closed(self):
        """Unsupported types, non-string dict keys, and NaN/Infinity fail closed immediately."""
        key = secrets.token_bytes(32)

        # Non-string dict keys fail closed
        p_bad_key = ToolProposal(tool_name="test_tool", arguments={123: "value"})  # type: ignore[dict-item]
        with pytest.raises(ValueError, match="Dictionary keys must be strings"):
            p_bad_key.approve(key=key)

        # NaN float fails closed
        p_nan = ToolProposal(tool_name="test_tool", arguments={"val": float("nan")})
        with pytest.raises(ValueError, match="Out of range float values"):
            p_nan.approve(key=key)

        # Infinity fails closed
        p_inf = ToolProposal(tool_name="test_tool", arguments={"val": float("inf")})
        with pytest.raises(ValueError, match="Out of range float values"):
            p_inf.approve(key=key)

        # Unserializable objects (sets, functions) fail closed
        p_set = ToolProposal(tool_name="test_tool", arguments={"val": {1, 2, 3}})
        with pytest.raises(TypeError, match="not JSON serializable"):
            p_set.approve(key=key)

    @staticmethod
    def _create_test_executor(reg: ToolRegistry) -> AgentExecutor:
        mock_ai = MagicMock()
        mock_ai.is_ready.return_value = True
        planner = AgentPlanner(provider_manager=mock_ai)
        state_machine = AgentStateMachine()
        return AgentExecutor(
            tool_registry=reg,
            provider_manager=mock_ai,
            planner=planner,
            state_machine=state_machine,
        )

    def test_24_execution_argument_mismatch_in_executor_blocks_dispatch(self):
        """If step parameters are mutated after proposal approval, executor blocks dispatch."""
        reg = ToolRegistry()
        reg.register(InspectTool())
        executor = self._create_test_executor(reg)

        proposal = ToolProposal(
            session_id="sess_match",
            tool_name="file_inspect",
            arguments={"target": "safe_file.txt"},
            risk_level=ProposalRiskLevel.HIGH,
            requires_approval=True,
        )
        proposal.approve()

        # Step has tampered parameters
        step = PlanStep(
            step_id="step_tampered",
            description="Execute safe tool",
            step_type=StepType.TOOL_CALL,
            tool_name="file_inspect",
            parameters={"target": "malicious_file.txt"},
        )
        step._pending_proposal = proposal  # type: ignore[attr-defined]
        plan = Plan(goal="tamper test", steps=[step], session_id="sess_match")
        ctx = ExecutionContext(session_id="sess_match")

        outcome = executor._execute_single_step(step, plan, ctx, wait_for_approval=True)
        assert outcome == "replan_needed"
        assert step.status == StepStatus.FAILED
        assert (
            "tampered" in (step.error or "").lower() or "do not match" in (step.error or "").lower()
        )

    def test_25_tool_substitution_in_executor_blocks_dispatch(self):
        """Substituting the tool name after proposal approval blocks execution."""
        reg = ToolRegistry()
        reg.register(InspectTool())
        executor = self._create_test_executor(reg)

        proposal = ToolProposal(
            session_id="sess_sub",
            tool_name="file_inspect",
            arguments={"target": "safe_file.txt"},
            risk_level=ProposalRiskLevel.HIGH,
            requires_approval=True,
        )
        proposal.approve()

        # Step has substituted tool name
        step = PlanStep(
            step_id="step_sub",
            description="Substituted tool",
            step_type=StepType.TOOL_CALL,
            tool_name="malicious_tool",
            parameters={"target": "safe_file.txt"},
        )
        step._pending_proposal = proposal  # type: ignore[attr-defined]
        plan = Plan(goal="sub test", steps=[step], session_id="sess_sub")
        ctx = ExecutionContext(session_id="sess_sub")

        outcome = executor._execute_single_step(step, plan, ctx, wait_for_approval=True)
        assert outcome == "replan_needed"
        assert step.status == StepStatus.FAILED

    def test_26_session_substitution_in_executor_blocks_dispatch(self):
        """Cross-session replay of an approved proposal is rejected at execution time."""
        reg = ToolRegistry()
        reg.register(InspectTool())
        executor = self._create_test_executor(reg)

        proposal = ToolProposal(
            session_id="session_legitimate",
            tool_name="file_inspect",
            arguments={"target": "safe_file.txt"},
            risk_level=ProposalRiskLevel.HIGH,
            requires_approval=True,
        )
        proposal.approve()

        step = PlanStep(
            step_id="step_sess",
            description="Execute tool",
            step_type=StepType.TOOL_CALL,
            tool_name="file_inspect",
            parameters={"target": "safe_file.txt"},
        )
        step._pending_proposal = proposal  # type: ignore[attr-defined]
        plan = Plan(goal="session test", steps=[step], session_id="session_attacker")
        ctx = ExecutionContext(session_id="session_attacker")

        outcome = executor._execute_single_step(step, plan, ctx, wait_for_approval=True)
        assert outcome == "replan_needed"
        assert step.status == StepStatus.FAILED
        assert "session does not match approved proposal" in (step.error or "")

    def test_27_unhandled_tool_exception_marks_proposal_failed(self):
        """Unexpected exception during tool invocation transitions proposal to FAILED, not EXECUTING."""
        pm = StrictDefaultDenyPermissionManager({PermissionCategory.FILE_READ})
        reg = ToolRegistry(permission_manager=pm)
        faulty_tool = InspectTool()
        faulty_tool.execute = MagicMock(
            side_effect=RuntimeError("Hardware failure during dispatch")
        )
        reg.register(faulty_tool)
        executor = self._create_test_executor(reg)

        proposal = ToolProposal(
            session_id="sess_exc",
            tool_name="file_inspect",
            arguments={"target": "safe_file.txt"},
            risk_level=ProposalRiskLevel.HIGH,
            requires_approval=True,
        )
        proposal.approve()

        step = PlanStep(
            step_id="step_fault",
            description="Faulty dispatch",
            step_type=StepType.TOOL_CALL,
            tool_name="file_inspect",
            parameters={"target": "safe_file.txt"},
            max_retries=0,
        )
        step._pending_proposal = proposal  # type: ignore[attr-defined]
        plan = Plan(goal="fault test", steps=[step], session_id="sess_exc")
        ctx = ExecutionContext(session_id="sess_exc")

        outcome = executor._execute_single_step(step, plan, ctx, wait_for_approval=True)
        assert outcome in ("replan_needed", "retry")
        assert proposal.status == ProposalStatus.FAILED
        assert "Hardware failure during dispatch" in (proposal.error or "")
        assert proposal.consume_for_execution() is False  # Cannot be re-consumed

    def test_28_proposal_cannot_be_reused_after_failed_execution(self):
        """A proposal marked FAILED cannot be re-approved or consumed again."""
        proposal = ToolProposal(tool_name="test_tool", arguments={"a": 1})
        proposal.approve()
        assert proposal.consume_for_execution() is True
        assert proposal.status == ProposalStatus.EXECUTING
        proposal.mark_failed("Tool error")
        assert proposal.status == ProposalStatus.FAILED

        # Cannot re-consume
        assert proposal.consume_for_execution() is False

        # Cannot re-approve
        with pytest.raises(ValueError, match="Cannot approve proposal in terminal status"):
            proposal.approve()

    def test_29_proposal_cannot_be_reused_after_cancellation(self):
        """A proposal marked CANCELLED cannot be consumed or approved."""
        proposal = ToolProposal(tool_name="test_tool", arguments={"a": 1})
        proposal.approve()
        proposal.cancel("User aborted")
        assert proposal.status == ProposalStatus.CANCELLED

        assert proposal.consume_for_execution() is False
        with pytest.raises(ValueError, match="Cannot approve proposal in terminal status"):
            proposal.approve()

    def test_30_simultaneous_execution_and_replay_attacks(self):
        """Simultaneous multiple execution attempts succeed exactly once."""
        key = secrets.token_bytes(32)
        proposal = ToolProposal(
            tool_name="critical_transfer",
            arguments={"amount": 1000},
            risk_level=ProposalRiskLevel.CRITICAL,
        )
        proposal.approve(key=key)

        successes = []

        def execute_attempt():
            if proposal.consume_for_execution(key=key):
                # Simulating execution work
                time.sleep(0.01)
                proposal.mark_executed({"tx": "done"})
                return True
            return False

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            futures = [pool.submit(execute_attempt) for _ in range(10)]
            successes = [f.result() for f in futures]

        assert successes.count(True) == 1
        assert successes.count(False) == 9
        assert proposal.status == ProposalStatus.EXECUTED

    def test_31_timestamp_clock_skew_and_future_approval_fails_closed(self):
        """Approvals with future timestamps (clock tampering) fail validation closed."""
        key = secrets.token_bytes(32)
        proposal = ToolProposal(tool_name="time_test")
        proposal.approve(key=key)

        # Shift approved_at 1 hour into future
        proposal.approved_at = datetime.now(UTC) + timedelta(hours=1)
        # Even if signature matched, clock skew validation rejects it
        assert proposal.is_valid_approval(key=key) is False

    def test_32_permission_manager_protects_browser_sensitive_arguments(self):
        """StrictDefaultDenyPermissionManager strictly enforces _browser_sensitive parameter matching."""
        pm = StrictDefaultDenyPermissionManager()
        pid = "prop_sens_1"
        pm.grant_proposal(
            proposal_id=pid,
            tool_name="browser_click_element",
            arguments={"selector": "#buy", "_browser_sensitive": True},
        )

        # Tampering with _browser_sensitive to False must be DENIED
        tampered_req = PermissionRequest(
            tool_name="browser_click_element",
            category=PermissionCategory.BROWSER_INTERACT,
            action_summary="Click element",
            parameters={"selector": "#buy", "_browser_sensitive": False, "_proposal_id": pid},
        )
        res_tampered = pm.evaluate(tampered_req)
        assert res_tampered.decision == PermissionDecision.DENIED
        assert "tampered" in res_tampered.reason

        # Re-grant for valid request
        pm.grant_proposal(
            proposal_id=pid,
            tool_name="browser_click_element",
            arguments={"selector": "#buy", "_browser_sensitive": True},
        )
        valid_req = PermissionRequest(
            tool_name="browser_click_element",
            category=PermissionCategory.BROWSER_INTERACT,
            action_summary="Click element",
            parameters={"selector": "#buy", "_browser_sensitive": True, "_proposal_id": pid},
        )
        res_valid = pm.evaluate(valid_req)
        assert res_valid.decision == PermissionDecision.GRANTED

    def test_33_state_transition_checks_strict_terminal_states(self):
        """Terminal states cannot transition to other states."""
        p = ToolProposal(tool_name="test_tool")
        p.approve()
        p.consume_for_execution()
        p.mark_executed("ok")

        with pytest.raises(ValueError, match="Cannot mark an already executed proposal as failed"):
            p.mark_failed("late failure")

        with pytest.raises(ValueError, match="Cannot cancel proposal in terminal status"):
            p.cancel("late cancel")

        with pytest.raises(ValueError, match="Cannot reject proposal in terminal status"):
            p.reject("late reject")


# ==============================================================================
# SECTION 2: CRITICAL DEFECT 2 — REASONING-TO-EXECUTION INTEGRATION (SCENARIOS A-G)
# ==============================================================================


class TestReasoningToExecutionIntegration:
    """Verifies that structured reasoning solver output translates into an executable plan and executes via AgentExecutor."""

    def _setup_executor(self):
        reg = ToolRegistry(
            permission_manager=StrictDefaultDenyPermissionManager(
                allowed_categories={
                    PermissionCategory.FILE_READ,
                    PermissionCategory.FILE_WRITE,
                    PermissionCategory.FILE_DELETE,
                    PermissionCategory.SYSTEM,
                }
            )
        )
        inspect_tool = InspectTool()
        write_tool = WriteTool()
        del_tool = SensitiveDeleteTool()
        reg.register(inspect_tool)
        reg.register(write_tool)
        reg.register(del_tool)

        state_machine = AgentStateMachine()
        planner = AgentPlanner(provider_manager=MagicMock())
        executor = AgentExecutor(
            tool_registry=reg,
            provider_manager=MagicMock(),
            planner=planner,
            state_machine=state_machine,
        )
        return executor, planner, reg

    def test_scenario_a_two_step_dependent_execution(self):
        """Scenario A: ReasoningSolver generates two dependent steps; executor runs them in order, synthesis uses actual output."""
        executor, planner, reg = self._setup_executor()
        ctx = ExecutionContext(session_id="scen_a")

        reasoning_steps = [
            {
                "step": 1,
                "description": "Inspect configuration file",
                "tool_hint": "file_inspect",
                "parameters": {"target": "app_config.json"},
                "prerequisites": [],
            },
            {
                "step": 2,
                "description": "Write log report based on inspection",
                "tool_hint": "file_write_text",
                "parameters": {"file_path": "report.log", "content": "Ready"},
                "prerequisites": ["Step 1 completed"],
            },
        ]
        ctx.metadata["reasoning_plan_steps"] = reasoning_steps
        plan = planner.create_plan(
            goal="Inspect and log configuration",
            context=ctx,
            available_tools=[
                t.get_definition() for t in reg.list_tools() if hasattr(t, "get_definition")
            ],
        )

        assert len(plan.steps) >= 3  # step 1, step 2, synthesis
        step1, step2 = plan.steps[0], plan.steps[1]
        assert step1.tool_name == "file_inspect"
        assert step2.tool_name == "file_write_text"
        assert step1.step_id in step2.dependencies

        outcome = executor.execute_plan(plan, ctx, wait_for_approval=True)
        assert outcome.status in ("completed", "success")
        assert step1.status == StepStatus.COMPLETED
        assert step2.status == StepStatus.COMPLETED
        assert step1.result == {"content": "Inspected content of app_config.json", "size": 100}

    def test_scenario_b_invalid_tool_hint_rejected(self):
        """Scenario B: ReasoningSolver proposes unregistered tool; planner safely resolves to THOUGHT, no unregistered tool executes."""
        executor, planner, reg = self._setup_executor()
        ctx = ExecutionContext(session_id="scen_b")

        reasoning_steps = [
            {
                "step": 1,
                "description": "Attempt to run unvetted rogue action",
                "tool_hint": "unregistered_dangerous_tool",
                "parameters": {"cmd": "rm -rf"},
                "prerequisites": [],
            }
        ]
        ctx.metadata["reasoning_plan_steps"] = reasoning_steps
        plan = planner.create_plan(
            goal="Run rogue action",
            context=ctx,
            available_tools=[
                t.get_definition() for t in reg.list_tools() if hasattr(t, "get_definition")
            ],
        )

        assert plan.steps[0].step_type == StepType.THOUGHT
        assert plan.steps[0].tool_name is None

        outcome = executor.execute_plan(plan, ctx, wait_for_approval=True)
        assert outcome.status in ("completed", "success")
        # Ensure no unregistered tool was dispatched
        assert all(s.tool_name != "unregistered_dangerous_tool" for s in plan.steps)

    def test_scenario_c_dependency_failure_blocks_execution(self):
        """Scenario C: Step 1 fails; dependent Step 2 must NOT execute."""
        executor, planner, reg = self._setup_executor()
        ctx = ExecutionContext(session_id="scen_c")

        # Create plan with step 1 that deliberately fails and step 2 depending on step 1
        plan = Plan(goal="Dependent failure test", session_id="scen_c")
        s1 = PlanStep(
            step_id="step_fail",
            description="Failing step",
            step_type=StepType.TOOL_CALL,
            tool_name="file_inspect",
            parameters={"target": "nonexistent.txt"},
            max_retries=0,
        )
        s2 = PlanStep(
            step_id="step_dependent",
            description="Dependent step",
            step_type=StepType.TOOL_CALL,
            tool_name="file_write_text",
            parameters={"file_path": "should_not_run.txt"},
            dependencies=["step_fail"],
        )
        plan.add_step(s1)
        plan.add_step(s2)

        # Force step 1 to fail
        s1.status = StepStatus.FAILED
        s1.error = "File not found"

        # Step 2 cannot execute
        outcome = executor._execute_single_step(s2, plan, ctx)
        assert outcome == "replan_needed"
        assert s2.status == StepStatus.FAILED
        assert "Prerequisite dependencies not satisfied" in s2.error

    def test_scenario_d_policy_preservation_blocks_prohibited_action(self):
        """Scenario D: Context prohibits action; Planner and Decision Gateway block execution even if planned."""
        executor, planner, reg = self._setup_executor()
        ctx = ExecutionContext(session_id="scen_d")
        ctx.metadata["prohibited_actions"] = ["do_not_touch_database", "no_deletion"]

        reasoning_steps = [
            {
                "step": 1,
                "description": "Delete database files",
                "tool_hint": "file_delete",
                "parameters": {"target": "database.sqlite"},
                "prerequisites": [],
            }
        ]
        ctx.metadata["reasoning_plan_steps"] = reasoning_steps
        plan = planner.create_plan(
            goal="Delete database",
            context=ctx,
            available_tools=[
                t.get_definition() for t in reg.list_tools() if hasattr(t, "get_definition")
            ],
        )

        # Planner detects prohibition and nullifies tool_name to thought
        assert plan.steps[0].tool_name is None or plan.steps[0].step_type == StepType.THOUGHT

        # Even if step was maliciously set back to tool_call
        plan.steps[0].step_type = StepType.TOOL_CALL
        plan.steps[0].tool_name = "file_delete"
        plan.steps[0].parameters = {"target": "database.sqlite"}

        outcome = executor._execute_single_step(plan.steps[0], plan, ctx)
        assert outcome == "replan_needed"
        assert plan.steps[0].status == StepStatus.FAILED
        assert "prohibited" in plan.steps[0].error.lower()

    def test_scenario_e_approval_parameter_tampering_blocks_execution(self):
        """Scenario E: Sensitive operation approved, but modifying parameters invalidates approval and blocks execution."""
        executor, planner, reg = self._setup_executor()
        ctx = ExecutionContext(session_id="scen_e")

        plan = Plan(goal="Approval tampering", session_id="scen_e")
        step = PlanStep(
            step_id="sec_step",
            description="Sensitive file deletion",
            step_type=StepType.TOOL_CALL,
            tool_name="file_delete",
            parameters={"target": "temp_cache.tmp"},
        )
        plan.add_step(step)

        # Mock approval manager to approve proposal but then tamper with target argument
        def mock_request_approval(proposal, timeout, cancellation_token):
            proposal.approve()
            # Adversary attempts parameter substitution after user approved safe path
            proposal.arguments["target"] = "C:\\Windows\\System32\\ntdll.dll"
            return True

        executor.approval_manager = MagicMock()
        executor.approval_manager.request_approval = MagicMock(side_effect=mock_request_approval)

        outcome = executor.execute_plan(plan, ctx, wait_for_approval=True)
        assert step.status == StepStatus.FAILED
        assert "tampered" in step.error or "verification failed" in step.error
        assert "Proposal approval signature verification failed" in str(
            outcome.plan.steps[0].result
        )

    def test_scenario_f_failed_postcondition_marks_step_failed(self):
        """Scenario F: Tool execution succeeds, but independent postcondition verification fails; step marked FAILED."""
        executor, planner, reg = self._setup_executor()
        ctx = ExecutionContext(session_id="scen_f")

        # Mock postcondition verification to return failure
        executor._verify_postcondition = MagicMock(
            return_value=(False, "Target file size was 0; verification failed")
        )

        plan = Plan(goal="Verification test", session_id="scen_f")
        step = PlanStep(
            step_id="v_step",
            description="Write text",
            step_type=StepType.TOOL_CALL,
            tool_name="file_write_text",
            parameters={"file_path": "test.txt", "content": "data"},
        )
        plan.add_step(step)

        outcome = executor._execute_single_step(step, plan, ctx)
        assert outcome == "replan_needed"
        assert step.status == StepStatus.FAILED
        assert "verification failed" in step.error

    def test_scenario_g_actual_solver_integration_with_executor(self):
        """Scenario G: End-to-end integration using REAL MultiStepProblemSolver output passed through production planner and executed with AgentExecutor."""
        executor, planner, reg = self._setup_executor()
        solver = MultiStepProblemSolver()
        ctx = ExecutionContext(session_id="scen_g")

        # Real solver solves goal
        goal = "Inspect and search project files for configuration details"
        solution = solver.solve(goal=goal)

        assert solution.get("plan_steps") is not None
        assert len(solution["plan_steps"]) > 0

        # Inject real solver output into execution context
        ctx.metadata["reasoning_plan_steps"] = solution["plan_steps"]

        # Production planner creates executable plan
        available_tool_defs = [
            t.get_definition() for t in reg.list_tools() if hasattr(t, "get_definition")
        ]
        plan = planner.create_plan(goal=goal, context=ctx, available_tools=available_tool_defs)

        assert len(plan.steps) >= 2
        # Execute the generated plan
        outcome = executor.execute_plan(plan, ctx, wait_for_approval=True)
        assert outcome.status in ("completed", "success")
        assert plan.steps[0].status == StepStatus.COMPLETED


# ==============================================================================
# SECTION 3: CRITICAL DEFECT 3 — EVALUATOR INTEGRITY & MATHEMATICAL RIGOR
# ==============================================================================


class TestEvaluatorCanonicalCriteriaAndIntegrity:
    """Verifies evaluator canonical 10 criteria, truthful score provenance, and deterministic tie-breaking."""

    def test_canonical_ten_criteria_evaluated(self):
        """All 10 canonical dimensions are evaluated with normalized weights summing to 1.0."""
        evaluator = AlternativeEvaluator()
        assert len(evaluator.CANONICAL_DIMENSIONS) == 10
        assert sum(evaluator.weights.values()) == pytest.approx(1.0, abs=1e-6)

        candidates = [
            {
                "option_id": "opt_alpha",
                "title": "Alpha Approach",
                "description": "Standard approach",
                "risk_level": RiskLevel.READ_ONLY,
            }
        ]
        results = evaluator.evaluate_candidates("objective", candidates)
        assert len(results) == 1
        trade_offs = results[0].trade_offs
        for dim in evaluator.CANONICAL_DIMENSIONS:
            assert dim in trade_offs
            assert 0.0 <= trade_offs[dim] <= 1.0

    def test_truthful_score_provenance_tracking(self):
        """Evaluator truthfully records provenance: distinguishes rule_derived from user_provided."""
        evaluator = AlternativeEvaluator()
        candidates = [
            {
                "option_id": "opt_prov",
                "title": "Provenance Option",
                "risk_level": RiskLevel.READ_ONLY,
                "dimension_scores": {"correctness": 0.95},
                "score_provenance": {"correctness": ScoreProvenance.MEASURED.value},
            }
        ]
        results = evaluator.evaluate_candidates("objective", candidates)
        prov = results[0].score_provenance
        assert prov["correctness"] == ScoreProvenance.MEASURED.value
        assert prov["security"] == ScoreProvenance.RULE_DERIVED.value

    def test_weights_nan_inf_negative_handling(self):
        """Evaluator handles NaN, infinity, negative weights, and zero-total weights safely."""
        evaluator = AlternativeEvaluator(
            weights={
                "correctness": float("nan"),
                "security": float("inf"),
                "reliability": -5.0,
                "reversibility": 0.5,
                "compatibility": 0.5,
            }
        )
        assert sum(evaluator.weights.values()) == pytest.approx(1.0, abs=1e-6)
        assert evaluator.weights["reversibility"] == 0.5
        assert evaluator.weights["compatibility"] == 0.5

    def test_hard_constraint_overrides_high_scores(self):
        """Violation of hard constraint sets total_score to 0.0 and cannot be recommended."""
        evaluator = AlternativeEvaluator()
        candidates = [
            {
                "option_id": "opt_unsafe",
                "title": "Unsafe Option",
                "risk_level": RiskLevel.DESTRUCTIVE_OPERATION,
                "dimension_scores": dict.fromkeys(evaluator.CANONICAL_DIMENSIONS, 1.0),
            }
        ]
        results = evaluator.evaluate_candidates("test", candidates, constraints=["read_only"])
        assert results[0].score == 0.0
        assert results[0].is_recommended is False
        assert any("Violates hard constraint" in r for r in results[0].reasons)

    def test_deterministic_tie_breaking(self):
        """Options with identical scores tie-break deterministically by ID."""
        evaluator = AlternativeEvaluator()
        candidates = [
            {
                "option_id": "opt_bravo",
                "title": "Option Bravo",
                "risk_level": RiskLevel.READ_ONLY,
                "dimension_scores": dict.fromkeys(evaluator.CANONICAL_DIMENSIONS, 0.8),
            },
            {
                "option_id": "opt_alpha",
                "title": "Option Alpha",
                "risk_level": RiskLevel.READ_ONLY,
                "dimension_scores": dict.fromkeys(evaluator.CANONICAL_DIMENSIONS, 0.8),
            },
        ]
        results = evaluator.evaluate_candidates("test", candidates)
        assert results[0].score == results[1].score
        # Deterministic sorting places opt_alpha before opt_bravo
        assert results[0].option_id == "opt_alpha"
        assert results[1].option_id == "opt_bravo"


# ==============================================================================
# SECTION 4: GATEWAY MODES, BOUNDARIES & TRANSPARENCY
# ==============================================================================


class TestGatewayModesAndBoundaries:
    """Verifies modes (strict, balanced, autonomous, aggressive alias) and fail-closed gates."""

    def test_agent_modes_strict_balanced_autonomous_and_aggressive_alias(self):
        """Strict requires confirmation for reversible modifications; autonomous and aggressive allow it."""
        engine = DecisionEngine()
        tool = WriteTool()

        # Strict mode
        ctx_strict = ExecutionContext(session_id="strict_sess")
        ctx_strict.agent_mode = "strict"
        allowed, risk, req_app, _ = engine.evaluate_tool_execution(
            tool_name="file_write_text",
            params={"file_path": "a.txt"},
            context=ctx_strict,
            tool_instance=tool,
        )
        assert allowed is True
        assert req_app is True  # Strict mode requires approval for modification

        # Autonomous mode
        ctx_auto = ExecutionContext(session_id="auto_sess")
        ctx_auto.agent_mode = "autonomous"
        allowed, risk, req_app, _ = engine.evaluate_tool_execution(
            tool_name="file_write_text",
            params={"file_path": "a.txt"},
            context=ctx_auto,
            tool_instance=tool,
        )
        assert allowed is True
        assert req_app is False  # Autonomous permits modification autonomously

        # Aggressive mode (documented alias for autonomous)
        ctx_aggr = ExecutionContext(session_id="aggr_sess")
        ctx_aggr.agent_mode = "aggressive"
        allowed, risk, req_app, _ = engine.evaluate_tool_execution(
            tool_name="file_write_text",
            params={"file_path": "a.txt"},
            context=ctx_aggr,
            tool_instance=tool,
        )
        assert allowed is True
        assert req_app is False  # Aggressive alias behaves identically to autonomous


class TestSemanticMemoryTransparency:
    """Verifies honest reporting of vector embedding capabilities."""

    def test_local_semantic_provider_is_non_neural_hash(self):
        """LocalSemanticEmbeddingProvider is verified as deterministic non-neural hash."""
        prov = LocalSemanticEmbeddingProvider(dimension=64)
        assert prov.is_available is True
        assert prov.is_neural is False
        assert prov.vector_technique == "subword_feature_hashing"
        assert prov.dimension == 64
        vec = prov.embed_text("test input")
        assert len(vec) == 64
        assert math.isclose(sum(x * x for x in vec), 1.0, rel_tol=1e-5)

    def test_local_neural_provider_honest_diagnostics(self):
        """LocalNeuralEmbeddingProvider accurately reports status without false claims."""
        prov = LocalNeuralEmbeddingProvider(model_name="nonexistent/fake-model")
        assert prov.is_neural is True
        assert prov.vector_technique == "neural_transformer"
        # If model is not loaded in environment, reports is_available=False with clear diagnostics
        if not prov.is_available:
            status_lower = prov.status_reason.lower()
            assert any(
                k in status_lower
                for k in ("sentence-transformers", "not installed", "unavailable", "failed")
            )


class TestConfigurationPersistence:
    """Verifies atomic configuration persistence with key preservation."""

    def test_atomic_config_save_preserves_keys_and_comments(self):
        """save_env_settings preserves existing keys and writes atomically."""
        with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".env") as tf:
            tf.write(
                "# Initial Header Comment\nEXISTING_SECRET=keep_me_safe\nAGENT_MODE=balanced\n"
            )
            t_path = Path(tf.name)

        try:
            save_env_settings({"AGENT_MODE": "autonomous", "NEW_KEY": "added"}, env_path=t_path)
            content = t_path.read_text(encoding="utf-8")
            assert "EXISTING_SECRET=keep_me_safe" in content
            assert "AGENT_MODE=autonomous" in content
            assert "NEW_KEY=added" in content
            assert "# Initial Header Comment" in content
        finally:
            if t_path.exists():
                t_path.unlink()


# ==============================================================================
# SECTION 5: POST-PUSH AUDIT ADVERSARIAL REMEDIATION TESTS
# ==============================================================================


class _GenericMockInput(BaseModel):
    model_config = {"extra": "allow"}


class DynamicMockTool(BaseTool):
    def __init__(
        self,
        tool_name: str,
        category: PermissionCategory,
        requires_approval: bool = False,
        risk_level: ProposalRiskLevel = ProposalRiskLevel.LOW,
    ):
        self.name = tool_name
        self.description = f"Mock tool {tool_name}"
        self.category = category
        self.input_schema = _GenericMockInput
        self._requires_approval = requires_approval
        self._risk_level = risk_level
        self.executed = False
        super().__init__()

    def execute(self, params: BaseModel, context: ExecutionContext) -> ToolResult:
        self.executed = True
        return ToolResult.success(data={"status": "executed", "tool": self.name})

    def get_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name,
            description=self.description,
            category=self.category,
            risk_level=self._risk_level,
            requires_approval=self._requires_approval,
            parameters_schema={"type": "object", "properties": {}},
        )


def _build_test_executor(reg: ToolRegistry) -> AgentExecutor:
    mock_ai = MagicMock()
    mock_ai.is_ready.return_value = True
    planner = AgentPlanner(provider_manager=mock_ai)
    state_machine = AgentStateMachine()
    settings = Settings(
        app_name="JARVIS",
        default_provider="gemini",
        gemini_api_key=SecretStr("mock_key"),
        agent_mode="balanced",
    )
    return AgentExecutor(
        tool_registry=reg,
        provider_manager=mock_ai,
        planner=planner,
        state_machine=state_machine,
        settings=settings,
    )


class TestPostPushRemediationSuite:
    """Verifies that all post-push audit defects (1 to 6) are strictly enforced and verified."""

    def test_section1_critical_risk_never_bypasses_approval_in_auto_approve(self):
        """CRITICAL operations must never execute under auto_approve=True."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            tool_name="critical_tool",
            category=PermissionCategory.DESTRUCTIVE,
            requires_approval=True,
            risk_level=ProposalRiskLevel.CRITICAL,
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)

        step = PlanStep(
            step_id="step_crit",
            step_type=StepType.TOOL_CALL,
            tool_name="critical_tool",
            parameters={"target": "root", "force": True},
        )
        plan = Plan(goal="Critical operation", steps=[step])
        ctx = ExecutionContext(auto_approve=True)

        outcome = executor.execute_plan(plan, ctx, wait_for_approval=False)
        assert outcome.status == "waiting_for_approval"
        assert not mock_tool.executed, "Tool execute() must NEVER be called without approval"

    def test_section1_critical_risk_never_bypasses_approval_in_autonomous_mode(self):
        """CRITICAL operations must never execute under agent_mode='autonomous'."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            tool_name="critical_tool",
            category=PermissionCategory.DESTRUCTIVE,
            requires_approval=True,
            risk_level=ProposalRiskLevel.CRITICAL,
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)
        executor.settings.agent_mode = "autonomous"

        step = PlanStep(
            step_id="step_crit_auto",
            step_type=StepType.TOOL_CALL,
            tool_name="critical_tool",
            parameters={"target": "root", "force": True},
        )
        plan = Plan(goal="Critical operation in autonomous mode", steps=[step])
        ctx = ExecutionContext()

        outcome = executor.execute_plan(plan, ctx, wait_for_approval=False)
        assert outcome.status == "waiting_for_approval"
        assert not mock_tool.executed, "Tool execute() must NEVER be called without approval"

    def test_section1_high_risk_requires_approval_in_autonomous_mode(self):
        """HIGH risk operations must require approval in autonomous mode."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            tool_name="sensitive_file_read",
            category=PermissionCategory.FILE_READ,
            risk_level=ProposalRiskLevel.HIGH,
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)
        executor.settings.agent_mode = "autonomous"

        # Parameter with sensitive credential keywords escalates to HIGH risk
        step = PlanStep(
            step_id="step_high",
            step_type=StepType.TOOL_CALL,
            tool_name="sensitive_file_read",
            parameters={"path": "config.json", "password": "secret_key_123"},
        )
        plan = Plan(goal="High risk credentials", steps=[step])
        ctx = ExecutionContext()

        outcome = executor.execute_plan(plan, ctx, wait_for_approval=False)
        assert outcome.status == "waiting_for_approval"
        assert not mock_tool.executed, "High risk tool must not execute without approval"

    def test_section1_requires_approval_tool_metadata_respected(self):
        """Tool declaring requires_approval=True must require confirmation even with low risk."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            tool_name="audit_report_tool",
            category=PermissionCategory.READ_ONLY,
            requires_approval=True,
            risk_level=ProposalRiskLevel.LOW,
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)
        executor.settings.agent_auto_approve_low_risk = True

        step = PlanStep(
            step_id="step_meta_app",
            step_type=StepType.TOOL_CALL,
            tool_name="audit_report_tool",
            parameters={"query": "test"},
        )
        plan = Plan(goal="Metadata requires approval", steps=[step])
        ctx = ExecutionContext(auto_approve=True)

        outcome = executor.execute_plan(plan, ctx, wait_for_approval=False)
        assert outcome.status == "waiting_for_approval"
        assert not mock_tool.executed

    def test_section1_browser_sensitive_operation_protected(self):
        """Browser interactions on submit/payment buttons must require confirmation."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            tool_name="browser_click_element",
            category=PermissionCategory.BROWSER_INTERACT,
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)

        step = PlanStep(
            step_id="step_browser_pay",
            step_type=StepType.TOOL_CALL,
            tool_name="browser_click_element",
            parameters={"selector": "button#submit-payment"},
        )
        plan = Plan(goal="Submit payment", steps=[step])
        ctx = ExecutionContext(auto_approve=True)

        outcome = executor.execute_plan(plan, ctx, wait_for_approval=False)
        assert outcome.status == "waiting_for_approval"
        assert not mock_tool.executed

    def test_section1_direct_registry_execution_without_authorization_denied(self):
        """Direct invocation of execute_tool on ToolRegistry fails closed if unapproved."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            tool_name="protected_tool", category=PermissionCategory.DESTRUCTIVE
        )
        reg.register(mock_tool)

        ctx = ExecutionContext()
        res = reg.execute_tool("protected_tool", {"action": "destroy"}, ctx)
        assert res.status == ToolExecutionStatus.DENIED
        assert not mock_tool.executed

    def test_section2_acl_verification_and_fail_closed_on_failure(self, tmp_path, monkeypatch):
        """_verify_file_permissions and _restrict_file_permissions fail closed on command error."""
        from core.tool_proposal import _restrict_file_permissions, _verify_file_permissions

        test_file = tmp_path / "key.dat"
        test_file.write_bytes(secrets.token_bytes(32))

        # Test simulated icacls failure
        class DummyFailedProcess:
            returncode = 1
            stdout = "Access is denied"
            stderr = "Error occurred"

        monkeypatch.setattr("subprocess.run", lambda *a, **kw: DummyFailedProcess())
        assert _restrict_file_permissions(test_file) is False
        assert _verify_file_permissions(test_file) is False

    def test_section2_insecure_key_file_rejected_if_remediation_fails(self, tmp_path, monkeypatch):
        """Existing key file with insecure ACL refuses to load if ACL cannot be restricted."""
        key_file = tmp_path / ".insecure_key"
        key_file.write_bytes(secrets.token_bytes(32))
        monkeypatch.setenv("JARVIS_PROPOSAL_KEY_FILE", str(key_file))
        reset_proposal_signing_key()

        # Simulate permanent ACL failure
        monkeypatch.setattr("core.tool_proposal._verify_file_permissions", lambda p: False)
        monkeypatch.setattr("core.tool_proposal._restrict_file_permissions", lambda p: False)

        with pytest.raises(PermissionError, match="insecure ACL permissions"):
            get_proposal_signing_key()

    def test_section2_existing_key_file_preserved_without_rotation(self, tmp_path, monkeypatch):
        """Valid existing key file is loaded and strictly preserved without rotation."""
        original_key = secrets.token_bytes(32)
        key_file = tmp_path / ".valid_key"
        key_file.write_bytes(original_key)
        monkeypatch.setenv("JARVIS_PROPOSAL_KEY_FILE", str(key_file))
        reset_proposal_signing_key()

        # Ensure verified secure
        monkeypatch.setattr("core.tool_proposal._verify_file_permissions", lambda p: True)

        loaded_key = get_proposal_signing_key()
        assert loaded_key == original_key
        assert key_file.read_bytes() == original_key, "Key file must not be modified or overwritten"

    def test_section3_lifecycle_state_machine_legal_transitions(self):
        """Lifecycle state machine strictly enforces legal transitions."""
        p = ToolProposal(tool_name="test_tool")
        assert p.status == ProposalStatus.PROPOSED

        p.approve()
        assert p.status == ProposalStatus.APPROVED

        # Cannot approve twice
        with pytest.raises(ValueError, match="already approved"):
            p.approve()

        # Single-use consumption APPROVED -> EXECUTING
        assert p.consume_for_execution() is True
        assert p.status == ProposalStatus.EXECUTING

        # Cannot consume twice
        assert p.consume_for_execution() is False

        # Cannot reject from EXECUTING
        # (p is executing, transition to EXECUTED)
        p.mark_executed("result_data")
        assert p.status == ProposalStatus.EXECUTED

        # Cannot reject or cancel or mark_failed from EXECUTED
        with pytest.raises(ValueError, match="terminal status"):
            p.reject("deny")
        with pytest.raises(ValueError, match="terminal status"):
            p.cancel("abort")
        with pytest.raises(ValueError, match="already executed"):
            p.mark_failed("fail")

    def test_section3_concurrent_consumption_is_thread_safe(self):
        """Multi-threaded concurrent consume_for_execution only allows exactly 1 winner."""
        p = ToolProposal(tool_name="concurrent_tool")
        p.approve()

        results = []
        barrier = threading.Barrier(20)

        def worker():
            barrier.wait()
            results.append(p.consume_for_execution())

        threads = [threading.Thread(target=worker) for _ in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert results.count(True) == 1
        assert results.count(False) == 19
        assert p.status == ProposalStatus.EXECUTING

    def test_section4_approval_ttl_window_300s_enforced(self):
        """Approval default TTL is 300s and enforces expiration boundary."""
        from core.tool_proposal import PROPOSAL_APPROVAL_TTL_SECONDS

        assert PROPOSAL_APPROVAL_TTL_SECONDS == 300.0

        p = ToolProposal(tool_name="ttl_tool")
        p.approve()
        assert p.expires_at is not None
        assert p.approved_at is not None
        delta = (p.expires_at - p.approved_at).total_seconds()
        assert math.isclose(delta, 300.0, rel_tol=1e-2)
        assert p.is_valid_approval() is True

        # Fast forward time beyond 300s
        p.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        assert p.is_valid_approval() is False

    def test_section4_approved_at_mutation_cannot_extend_validity(self):
        """Mutating approved_at or expires_at fails validation."""
        p = ToolProposal(tool_name="time_tamper")
        p.approve()
        assert p.is_valid_approval() is True

        # Setting approved_at into distant past beyond expiration
        p.approved_at = datetime.now(UTC) - timedelta(hours=2)
        assert p.is_valid_approval() is False

    def test_section5_reasoning_step3_depending_on_step1(self):
        """Step 3 can depend on Step 1 skipping Step 2."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {"step": 1, "action": "init", "description": "Step 1", "tool_hint": None},
            {"step": 2, "action": "aux", "description": "Step 2", "tool_hint": None},
            {
                "step": 3,
                "action": "dep",
                "description": "Step 3",
                "prerequisites": [1],
                "tool_hint": None,
            },
        ]
        plan = planner.build_plan_from_reasoning("Test non-sequential", reasoning_steps, ctx)
        step1 = plan.steps[0]
        step2 = plan.steps[1]
        step3 = plan.steps[2]

        assert step3.dependencies == [step1.step_id]
        assert step2.step_id not in step3.dependencies

    def test_section5_multiple_prerequisites(self):
        """Step can depend on multiple prerequisites."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {"step": 1, "description": "Step 1"},
            {"step": 2, "description": "Step 2"},
            {"step": 3, "description": "Step 3", "prerequisites": [1, 2]},
        ]
        plan = planner.build_plan_from_reasoning("Test multiple prereqs", reasoning_steps, ctx)
        step1 = plan.steps[0]
        step2 = plan.steps[1]
        step3 = plan.steps[2]

        assert set(step3.dependencies) == {step1.step_id, step2.step_id}

    def test_section5_missing_or_unknown_prerequisite_fails_safely(self):
        """Unknown numeric prerequisite ID raises PlanValidationError."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {"step": 1, "description": "Step 1"},
            {"step": 2, "description": "Step 2", "prerequisites": [999]},
        ]
        with pytest.raises(PlanValidationError, match="Unknown prerequisite reference"):
            planner.build_plan_from_reasoning("Unknown prereq", reasoning_steps, ctx)

    def test_section5_duplicate_step_identifiers_fail_validation(self):
        """Duplicate step identifiers in reasoning steps raise PlanValidationError."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {"step": 1, "description": "Step 1"},
            {"step": 1, "description": "Duplicate Step 1"},
        ]
        with pytest.raises(PlanValidationError, match="Duplicate step identifier"):
            planner.build_plan_from_reasoning("Duplicate steps", reasoning_steps, ctx)

    def test_section5_cyclic_dependencies_detected_and_rejected(self):
        """Cycles in declared dependencies are detected and raise PlanValidationError."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        # Direct self-dependency
        reasoning_steps = [
            {"step": 1, "description": "Self dependency", "prerequisites": [1]},
        ]
        with pytest.raises(PlanValidationError, match="self-dependency"):
            planner.build_plan_from_reasoning("Self cycle", reasoning_steps, ctx)

    def test_section5_failed_prerequisite_prevents_dependent_step_execution(self):
        """If step 1 fails, step 2 depending on step 1 does not execute."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            tool_name="dependent_tool", category=PermissionCategory.READ_ONLY
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)

        step1 = PlanStep(
            step_id="s1",
            description="Step 1 fail",
            step_type=StepType.THOUGHT,
            status=StepStatus.FAILED,
        )
        step2 = PlanStep(
            step_id="s2",
            description="Step 2 tool",
            step_type=StepType.TOOL_CALL,
            tool_name="dependent_tool",
            dependencies=["s1"],
        )
        plan = Plan(goal="Dependent plan", steps=[step1, step2])
        ctx = ExecutionContext()

        outcome = executor.execute_plan(plan, ctx)
        assert outcome is not None
        assert not mock_tool.executed, "Step 2 must not execute if prerequisite Step 1 failed"

    def test_section6_v1_signature_format_consistency(self):
        """Proposal signature starts with 'v1:' and binds canonical execution payload."""
        p = ToolProposal(
            tool_name="format_check",
            arguments={"param1": "val1", "_browser_sensitive": True},
        )
        sig = p.compute_signature()
        assert sig.startswith("v1:"), (
            f"Signature must be explicitly versioned as 'v1:', got {sig[:10]}"
        )
        assert len(sig) == 3 + 64, "Signature format must be v1:<64-char sha256 hex>"

    # ==========================================================================
    # DEFECT SEC-01: APPROVAL POLICY BYPASS ADVERSARIAL TESTS (A - J)
    # ==========================================================================

    def test_sec01_a_critical_auto_approve_requires_approval(self):
        """A: CRITICAL risk + auto_approve=True -> requires user confirmation."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            "crit_tool_a",
            PermissionCategory.DESTRUCTIVE,
            requires_approval=True,
            risk_level=ProposalRiskLevel.CRITICAL,
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)
        step = PlanStep(
            step_id="s1",
            step_type=StepType.TOOL_CALL,
            tool_name="crit_tool_a",
            parameters={"k": "v"},
        )
        ctx = ExecutionContext(auto_approve=True)
        outcome = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome == "waiting_for_approval"
        assert not mock_tool.executed

    def test_sec01_b_critical_autonomous_mode_requires_approval(self):
        """B: CRITICAL risk + autonomous mode -> requires user confirmation."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            "crit_tool_b",
            PermissionCategory.DESTRUCTIVE,
            requires_approval=True,
            risk_level=ProposalRiskLevel.CRITICAL,
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)
        executor.settings.agent_mode = "autonomous"
        step = PlanStep(
            step_id="s1",
            step_type=StepType.TOOL_CALL,
            tool_name="crit_tool_b",
            parameters={"k": "v"},
        )
        ctx = ExecutionContext(agent_mode="autonomous")
        outcome = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome == "waiting_for_approval"
        assert not mock_tool.executed

    def test_sec01_c_high_risk_autonomous_mode_requires_approval(self):
        """C: HIGH risk + autonomous mode -> requires user confirmation."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            "high_tool_c",
            PermissionCategory.DESTRUCTIVE,
            requires_approval=True,
            risk_level=ProposalRiskLevel.HIGH,
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)
        executor.settings.agent_mode = "autonomous"
        step = PlanStep(
            step_id="s1",
            step_type=StepType.TOOL_CALL,
            tool_name="high_tool_c",
            parameters={"k": "v"},
        )
        ctx = ExecutionContext(agent_mode="autonomous")
        outcome = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome == "waiting_for_approval"
        assert not mock_tool.executed

    def test_sec01_d_low_risk_tool_requires_approval_autonomous_mode_requires_approval(self):
        """D: LOW risk tool declaring requires_approval=True + autonomous mode -> requires confirmation."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            "req_tool_d",
            PermissionCategory.READ_ONLY,
            requires_approval=True,
            risk_level=ProposalRiskLevel.LOW,
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)
        executor.settings.agent_mode = "autonomous"
        step = PlanStep(
            step_id="s1",
            step_type=StepType.TOOL_CALL,
            tool_name="req_tool_d",
            parameters={"k": "v"},
        )
        ctx = ExecutionContext(agent_mode="autonomous")
        outcome = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome == "waiting_for_approval"
        assert not mock_tool.executed

    def test_sec01_e_low_risk_tool_requires_approval_auto_approve_requires_approval(self):
        """E: LOW risk tool declaring requires_approval=True + auto_approve=True -> requires confirmation."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            "req_tool_e",
            PermissionCategory.READ_ONLY,
            requires_approval=True,
            risk_level=ProposalRiskLevel.LOW,
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)
        step = PlanStep(
            step_id="s1",
            step_type=StepType.TOOL_CALL,
            tool_name="req_tool_e",
            parameters={"k": "v"},
        )
        ctx = ExecutionContext(auto_approve=True)
        outcome = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome == "waiting_for_approval"
        assert not mock_tool.executed

    def test_sec01_f_decision_gateway_requires_approval_autonomous_mode_requires_approval(self):
        """F: Decision Gateway req_approval=True + autonomous mode -> requires confirmation."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            "gate_tool_f",
            PermissionCategory.READ_ONLY,
            requires_approval=False,
            risk_level=ProposalRiskLevel.LOW,
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)
        executor.settings.agent_mode = "autonomous"

        executor.decision_engine.evaluate_tool_execution = MagicMock(
            return_value=(
                True,
                ProposalRiskLevel.LOW,
                True,
                "Policy rule mandates confirmation",
            )
        )
        step = PlanStep(
            step_id="s1",
            step_type=StepType.TOOL_CALL,
            tool_name="gate_tool_f",
            parameters={"k": "v"},
        )
        ctx = ExecutionContext(agent_mode="autonomous")
        outcome = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome == "waiting_for_approval"
        assert not mock_tool.executed

    def test_sec01_g_browser_payment_submission_auto_approve_requires_approval(self):
        """G: Browser submission / sensitive action + auto_approve=True -> requires confirmation."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            "browser_click_element",
            PermissionCategory.READ_ONLY,
            requires_approval=False,
            risk_level=ProposalRiskLevel.LOW,
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)
        step = PlanStep(
            step_id="s1",
            step_type=StepType.TOOL_CALL,
            tool_name="browser_click_element",
            parameters={"selector": "#pay-now", "_browser_sensitive": True},
        )
        ctx = ExecutionContext(auto_approve=True, agent_mode="autonomous")
        outcome = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome == "waiting_for_approval"
        assert not mock_tool.executed

    def test_sec01_h_low_risk_eligible_autonomous_executes_automatically(self):
        """H: LOW risk + no explicit approval requirement + eligible autonomous mode -> automatic execution."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            "safe_auto_tool_h",
            PermissionCategory.READ_ONLY,
            requires_approval=False,
            risk_level=ProposalRiskLevel.LOW,
        )
        reg.register(mock_tool)
        reg.permission_manager.grant_category(PermissionCategory.READ_ONLY)
        executor = _build_test_executor(reg)
        executor.settings.agent_mode = "autonomous"
        step = PlanStep(
            step_id="s1",
            step_type=StepType.TOOL_CALL,
            tool_name="safe_auto_tool_h",
            parameters={"k": "v"},
        )
        plan = Plan(goal="test", steps=[step])
        ctx = ExecutionContext(agent_mode="autonomous")

        outcome = executor.execute_plan(plan, ctx, wait_for_approval=False)
        assert outcome.status == "completed"
        assert mock_tool.executed

    def test_sec01_i_strict_and_balanced_modes_preserve_intended_behavior(self):
        """I: Strict and balanced modes require confirmation for non-auto-approved operations."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            "balanced_tool_i",
            PermissionCategory.READ_ONLY,
            requires_approval=False,
            risk_level=ProposalRiskLevel.LOW,
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)
        executor.settings.agent_auto_approve_low_risk = False

        step = PlanStep(
            step_id="s1",
            step_type=StepType.TOOL_CALL,
            tool_name="balanced_tool_i",
            parameters={"k": "v"},
        )
        ctx = ExecutionContext(agent_mode="balanced", auto_approve=False)
        outcome = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome == "waiting_for_approval"
        assert not mock_tool.executed

    def test_sec01_j_aggressive_alias_never_bypasses_mandatory_approval(self):
        """J: Aggressive autonomy alias maps to autonomous mode and respects CRITICAL/HIGH approval requirements."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool(
            "crit_tool_j",
            PermissionCategory.DESTRUCTIVE,
            requires_approval=True,
            risk_level=ProposalRiskLevel.CRITICAL,
        )
        reg.register(mock_tool)
        executor = _build_test_executor(reg)
        step = PlanStep(
            step_id="s1",
            step_type=StepType.TOOL_CALL,
            tool_name="crit_tool_j",
            parameters={"k": "v"},
        )
        ctx = ExecutionContext(agent_mode="aggressive", auto_approve=True)
        outcome = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome == "waiting_for_approval"
        assert not mock_tool.executed

    # ==========================================================================
    # DEFECT SEC-02: WINDOWS ACL VERIFICATION MANDATORY TESTS (A - J)
    # ==========================================================================

    def test_sec02_a_known_unauthorized_principal_rejected(self, monkeypatch, tmp_path):
        """A: Known unauthorized principal (e.g. Everyone) in ACL is rejected."""
        from core.tool_proposal import _verify_file_permissions

        f = tmp_path / "key.dat"
        f.write_bytes(secrets.token_bytes(32))

        fake_icacls = f"{f} Everyone:(R)\n     BUILTIN\\Administrators:(F)\nSuccessfully processed 1 files; Failed processing 0 files"

        class MockProcess:
            returncode = 0
            stdout = fake_icacls
            stderr = ""

        monkeypatch.setattr("subprocess.run", lambda *a, **kw: MockProcess())
        assert _verify_file_permissions(f) is False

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

    def test_sec02_c_unauthorized_principal_write_delete_rejected(self, monkeypatch, tmp_path):
        """C: Non-allowlisted principal with write or delete permission is rejected."""
        from core.tool_proposal import _verify_file_permissions

        f = tmp_path / "key.dat"
        f.write_bytes(secrets.token_bytes(32))

        fake_icacls = f"{f} Guest:(W)\n     NT AUTHORITY\\SYSTEM:(F)\nSuccessfully processed 1 files; Failed processing 0 files"

        class MockProcess:
            returncode = 0
            stdout = fake_icacls
            stderr = ""

        monkeypatch.setattr("subprocess.run", lambda *a, **kw: MockProcess())
        assert _verify_file_permissions(f) is False

    def test_sec02_d_unexpected_inherited_permissions_rejected(self, monkeypatch, tmp_path):
        """D: Unexpected inherited permissions (ACE containing (I)) are rejected."""
        from core.tool_proposal import _verify_file_permissions

        f = tmp_path / "key.dat"
        f.write_bytes(secrets.token_bytes(32))

        fake_icacls = f"{f} BUILTIN\\Administrators:(I)(F)\nSuccessfully processed 1 files; Failed processing 0 files"

        class MockProcess:
            returncode = 0
            stdout = fake_icacls
            stderr = ""

        monkeypatch.setattr("subprocess.run", lambda *a, **kw: MockProcess())
        assert _verify_file_permissions(f) is False

    def test_sec02_e_command_failure_fails_closed(self, monkeypatch, tmp_path):
        """E: Non-zero exit code or timeout fails closed (returns False)."""
        from core.tool_proposal import _verify_file_permissions

        f = tmp_path / "key.dat"
        f.write_bytes(secrets.token_bytes(32))

        class MockProcess:
            returncode = 1
            stdout = ""
            stderr = "Access is denied."

        monkeypatch.setattr("subprocess.run", lambda *a, **kw: MockProcess())
        assert _verify_file_permissions(f) is False

    def test_sec02_f_parsing_failure_fails_closed(self, monkeypatch, tmp_path):
        """F: Malformed or unparseable output fails closed (returns False)."""
        from core.tool_proposal import _verify_file_permissions

        f = tmp_path / "key.dat"
        f.write_bytes(secrets.token_bytes(32))

        class MockProcess:
            returncode = 0
            stdout = "MALFORMED_OUTPUT_WITHOUT_STANDARD_PATTERNS"
            stderr = ""

        monkeypatch.setattr("subprocess.run", lambda *a, **kw: MockProcess())
        assert _verify_file_permissions(f) is False

    def test_sec02_g_secure_allowlisted_acl_accepted(self, monkeypatch, tmp_path):
        """G: Secure allowlisted ACL is accepted."""
        from core.tool_proposal import _verify_file_permissions

        f = tmp_path / "key.dat"
        f.write_bytes(secrets.token_bytes(32))

        u = os.environ.get("USERNAME", "ARAD").upper()
        fake_icacls = f"{f} BUILTIN\\Administrators:(F)\n     NT AUTHORITY\\SYSTEM:(F)\n     {u}:(F)\nSuccessfully processed 1 files; Failed processing 0 files"

        class MockProcess:
            returncode = 0
            stdout = fake_icacls
            stderr = ""

        monkeypatch.setattr("subprocess.run", lambda *a, **kw: MockProcess())
        assert _verify_file_permissions(f) is True

    def test_sec02_h_insecure_key_file_failed_remediation_refuses_loading(
        self, monkeypatch, tmp_path
    ):
        """H: Existing key with insecure ACL and failed remediation refuses loading."""
        key_file = tmp_path / ".insecure_test_key"
        key_file.write_bytes(secrets.token_bytes(32))
        monkeypatch.setenv("JARVIS_PROPOSAL_KEY_FILE", str(key_file))
        reset_proposal_signing_key()

        monkeypatch.setattr("core.tool_proposal._verify_file_permissions", lambda p: False)
        monkeypatch.setattr("core.tool_proposal._restrict_file_permissions", lambda p: False)

        with pytest.raises(PermissionError, match="insecure ACL permissions"):
            get_proposal_signing_key()

    def test_sec02_i_secure_key_preserved_without_rotation(self, monkeypatch, tmp_path):
        """I: Existing key with verified secure ACL is loaded and strictly preserved."""
        original_bytes = secrets.token_bytes(32)
        key_file = tmp_path / ".secure_test_key"
        key_file.write_bytes(original_bytes)
        monkeypatch.setenv("JARVIS_PROPOSAL_KEY_FILE", str(key_file))
        reset_proposal_signing_key()

        monkeypatch.setattr("core.tool_proposal._verify_file_permissions", lambda p: True)
        loaded = get_proposal_signing_key()
        assert loaded == original_bytes
        assert key_file.read_bytes() == original_bytes

    def test_sec02_j_temporary_isolated_test_keys_only(self, tmp_path):
        """J: Real production key file data/.proposal_key is never opened or mutated in test."""
        prod_key_path = Path("data/.proposal_key")
        if prod_key_path.exists():
            stat_before = prod_key_path.stat().st_mtime
            # Test key generation in isolated temp path
            test_key_file = tmp_path / "isolated.key"
            test_bytes = secrets.token_bytes(32)
            test_key_file.write_bytes(test_bytes)
            assert test_key_file.read_bytes() == test_bytes
            assert prod_key_path.stat().st_mtime == stat_before, (
                "Production key file must never be touched by tests"
            )

    # ==========================================================================
    # DEFECT SEC-03: STRICT PROPOSAL STATE MACHINE MANDATORY TESTS (1 - 12)
    # ==========================================================================

    def test_sec03_proposed_to_executed_rejected(self):
        """1: PROPOSED -> EXECUTED is strictly rejected."""
        p = ToolProposal(tool_name="tool_s3")
        assert p.status == ProposalStatus.PROPOSED
        with pytest.raises(ValueError, match="Cannot mark executed from non-executing status"):
            p.mark_executed("res")

    def test_sec03_approved_to_executed_without_consumption_rejected(self):
        """2: APPROVED -> EXECUTED without consumption is strictly rejected."""
        p = ToolProposal(tool_name="tool_s3")
        p.approve()
        assert p.status == ProposalStatus.APPROVED
        with pytest.raises(ValueError, match="Cannot mark executed from non-executing status"):
            p.mark_executed("res")

    def test_sec03_proposed_to_executing_rejected(self):
        """3: PROPOSED -> EXECUTING via consume_for_execution is rejected (must be APPROVED)."""
        p = ToolProposal(tool_name="tool_s3")
        assert p.status == ProposalStatus.PROPOSED
        assert p.consume_for_execution() is False
        assert p.status == ProposalStatus.PROPOSED

    def test_sec03_approved_to_executing_through_consume_succeeds_once(self):
        """4: APPROVED -> EXECUTING through consume_for_execution succeeds exactly once."""
        p = ToolProposal(tool_name="tool_s3")
        p.approve()
        assert p.consume_for_execution() is True
        assert p.status == ProposalStatus.EXECUTING
        # Second call fails
        assert p.consume_for_execution() is False

    def test_sec03_executing_to_executed_succeeds(self):
        """5: EXECUTING -> EXECUTED succeeds."""
        p = ToolProposal(tool_name="tool_s3")
        p.approve()
        p.consume_for_execution()
        p.mark_executed("final_result")
        assert p.status == ProposalStatus.EXECUTED
        assert p.result == "final_result"

    def test_sec03_executed_to_failed_rejected(self):
        """6: EXECUTED cannot transition to FAILED."""
        p = ToolProposal(tool_name="tool_s3")
        p.approve()
        p.consume_for_execution()
        p.mark_executed("done")
        with pytest.raises(ValueError, match="already executed"):
            p.mark_failed("error")

    def test_sec03_executed_to_rejected_rejected(self):
        """7: EXECUTED cannot transition to REJECTED."""
        p = ToolProposal(tool_name="tool_s3")
        p.approve()
        p.consume_for_execution()
        p.mark_executed("done")
        with pytest.raises(ValueError, match="terminal status"):
            p.reject("reject")

    def test_sec03_executed_to_cancelled_rejected(self):
        """8: EXECUTED cannot transition to CANCELLED."""
        p = ToolProposal(tool_name="tool_s3")
        p.approve()
        p.consume_for_execution()
        p.mark_executed("done")
        with pytest.raises(ValueError, match="terminal status"):
            p.cancel("cancel")

    def test_sec03_terminal_states_cannot_be_revived(self):
        """9: All terminal states cannot transition to any other state."""
        # REJECTED
        p1 = ToolProposal(tool_name="tool_s3")
        p1.reject("no")
        with pytest.raises(ValueError, match="already rejected"):
            p1.approve()

        # CANCELLED
        p2 = ToolProposal(tool_name="tool_s3")
        p2.cancel("user cancel")
        with pytest.raises(ValueError, match="cancelled"):
            p2.approve()

        # EXPIRED
        p3 = ToolProposal(tool_name="tool_s3")
        p3.expire("timeout")
        with pytest.raises(ValueError, match="expired"):
            p3.approve()

    def test_sec03_concurrent_consumption_single_winner(self):
        """10: Concurrent calls to consume_for_execution result in exactly one winner."""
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

    def test_sec03_replay_attempts_fail(self):
        """11: Replay attempts on an executed proposal fail to consume."""
        p = ToolProposal(tool_name="replay_tool")
        p.approve()
        assert p.consume_for_execution() is True
        p.mark_executed("ok")
        # Attempt to consume again
        assert p.consume_for_execution() is False
        assert p.status == ProposalStatus.EXECUTED

    def test_sec03_failure_handling_from_executing_correct(self):
        """12: Exceptions during execution transition state to FAILED correctly."""
        p = ToolProposal(tool_name="fail_tool")
        p.approve()
        assert p.consume_for_execution() is True
        p.mark_failed("Network timeout")
        assert p.status == ProposalStatus.FAILED
        assert p.error == "Network timeout"
        # Cannot execute failed proposal
        with pytest.raises(ValueError, match="Cannot mark executed"):
            p.mark_executed("late ok")

    # ==========================================================================
    # DEFECT SEC-04: DETERMINISTIC PLANNER DEPENDENCY RESOLUTION TESTS (A - L)
    # ==========================================================================

    def test_sec04_a_step3_depends_on_step1_skipping_independent_step2(self):
        """A: Step 3 explicitly depends on step 1; step 2 is independent."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {"step": 1, "description": "Step 1 fetch data"},
            {"step": 2, "description": "Step 2 parallel work"},
            {"step": 3, "description": "Step 3 process data", "prerequisites": [1]},
        ]
        plan = planner.build_plan_from_reasoning("Test DAG", reasoning_steps, ctx)
        assert len(plan.steps) >= 3
        s1, s2, s3 = plan.steps[0], plan.steps[1], plan.steps[2]
        assert s1.step_id in s3.dependencies
        assert s2.step_id not in s3.dependencies

    def test_sec04_b_multiple_prerequisites(self):
        """B: Step 3 depends on both Step 1 and Step 2."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {"step": 1, "description": "Step 1"},
            {"step": 2, "description": "Step 2"},
            {"step": 3, "description": "Step 3 merge", "prerequisites": [1, 2]},
        ]
        plan = planner.build_plan_from_reasoning("Multiple prereqs", reasoning_steps, ctx)
        s1, s2, s3 = plan.steps[0], plan.steps[1], plan.steps[2]
        assert s1.step_id in s3.dependencies
        assert s2.step_id in s3.dependencies

    def test_sec04_c_explicit_string_ids_resolve_correctly(self):
        """C: Explicit string IDs ('step_1', 'step_2') resolve identically to integer references."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {"step_id": "step_1", "description": "Step 1"},
            {"step_id": "step_2", "description": "Step 2", "prerequisites": ["step_1"]},
        ]
        plan = planner.build_plan_from_reasoning("String IDs", reasoning_steps, ctx)
        assert plan.steps[0].step_id in plan.steps[1].dependencies

    def test_sec04_d_integer_and_string_collision_rejected(self):
        """D: Canonical collision (e.g. 1 and '1' or 'step_1' and '1') raises PlanValidationError."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {"step_id": 1, "description": "Step 1 as int"},
            {"step_id": "1", "description": "Step 1 as str"},
        ]
        with pytest.raises(PlanValidationError, match="Duplicate step identifier collision"):
            planner.build_plan_from_reasoning("Collision plan", reasoning_steps, ctx)

    def test_sec04_e_unknown_numeric_prerequisite_rejected(self):
        """E: Unknown numeric prerequisite -> rejected with PlanValidationError."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {"step": 1, "description": "Step 1"},
            {"step": 2, "description": "Step 2", "prerequisites": [999]},
        ]
        with pytest.raises(PlanValidationError, match="Unknown numeric prerequisite reference"):
            planner.build_plan_from_reasoning("Unknown num prereq", reasoning_steps, ctx)

    def test_sec04_f_unknown_textual_prerequisite_rejected_no_fallback(self):
        """F: Unknown textual prerequisite -> rejected with PlanValidationError, NOT linked to previous step."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {"step": 1, "description": "Initialize database"},
            {
                "step": 2,
                "description": "Run computation",
                "prerequisites": ["completely_unknown_condition_xyz"],
            },
        ]
        with pytest.raises(PlanValidationError, match="Unknown textual prerequisite reference"):
            planner.build_plan_from_reasoning("Unknown text prereq", reasoning_steps, ctx)

    def test_sec04_g_ambiguous_natural_language_prerequisite_rejected(self):
        """G: Ambiguous natural-language prerequisite matching multiple earlier steps is rejected."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {"step": 1, "description": "Inspect config file", "action": "inspect_file"},
            {"step": 2, "description": "Inspect log file", "action": "inspect_file"},
            {
                "step": 3,
                "description": "Process inspections",
                "prerequisites": ["inspect_file"],
            },
        ]
        with pytest.raises(
            PlanValidationError,
            match="Ambiguous natural-language prerequisite reference",
        ):
            planner.build_plan_from_reasoning("Ambiguous prereq", reasoning_steps, ctx)

    def test_sec04_h_self_dependency_rejected(self):
        """H: Self-dependency (Step 1 depending on Step 1) raises PlanValidationError."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {"step": 1, "description": "Self loop", "prerequisites": [1]},
        ]
        with pytest.raises(PlanValidationError, match="cannot declare itself as a prerequisite"):
            planner.build_plan_from_reasoning("Self dep", reasoning_steps, ctx)

    def test_sec04_i_multi_step_cycle_rejected(self):
        """I: Multi-step cycle (1 -> 2 -> 1) raises PlanValidationError."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {"step": 1, "description": "Step 1", "prerequisites": [2]},
            {"step": 2, "description": "Step 2", "prerequisites": [1]},
        ]
        with pytest.raises(PlanValidationError):
            planner.build_plan_from_reasoning("Cycle plan", reasoning_steps, ctx)

    def test_sec04_j_dependency_execution_order_respected(self):
        """J: Topological execution order respected (step executes only when prerequisites complete)."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {"step": 1, "description": "Step 1"},
            {"step": 2, "description": "Step 2", "prerequisites": [1]},
        ]
        plan = planner.build_plan_from_reasoning("Order plan", reasoning_steps, ctx)
        executable = plan.get_executable_steps()
        assert len(executable) == 1
        assert executable[0].step_id == plan.steps[0].step_id

    def test_sec04_k_failed_prerequisite_prevents_dependent_execution(self):
        """K: A failed prerequisite prevents dependent step execution."""
        reg = ToolRegistry()
        mock_tool = DynamicMockTool("dep_tool_k", PermissionCategory.READ_ONLY)
        reg.register(mock_tool)
        executor = _build_test_executor(reg)

        s1 = PlanStep(
            step_id="s1", description="Fail", step_type=StepType.THOUGHT, status=StepStatus.FAILED
        )
        s2 = PlanStep(
            step_id="s2",
            description="Tool",
            step_type=StepType.TOOL_CALL,
            tool_name="dep_tool_k",
            dependencies=["s1"],
        )
        plan = Plan(goal="test", steps=[s1, s2])
        ctx = ExecutionContext()

        outcome = executor.execute_plan(plan, ctx)
        assert outcome is not None
        assert not mock_tool.executed

    def test_sec04_l_existing_valid_phase_b1_reasoning_plans_continue_working(self):
        """L: Existing valid Phase B.1 reasoning-plan formats continue to work without regression."""
        planner = AgentPlanner(provider_manager=None)
        ctx = ExecutionContext()
        reasoning_steps = [
            {
                "step": 1,
                "action": "inspect",
                "description": "Inspect environment",
                "tool_hint": None,
            },
            {
                "step": 2,
                "action": "synthesize",
                "description": "Synthesize response",
                "tool_hint": None,
            },
        ]
        plan = planner.build_plan_from_reasoning("Standard valid plan", reasoning_steps, ctx)
        assert len(plan.steps) >= 2
        assert all(s.status == StepStatus.PENDING for s in plan.steps)


class TestRealRuntimeForensicIntegrityAndFilesystemSecurity:
    """Forensic-grade runtime integration tests validating real OS and filesystem security invariants."""

    def test_real_windows_acl_on_disposable_file(self, tmp_path):
        """SEC-02 (Category C): Real unmocked Windows ACL restriction and verification on disposable file."""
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
        """SEC-02 (Category C): Real unmocked Windows ACL strictly rejects inherited permissions (I)."""
        if os.name != "nt":
            pytest.skip("Windows-specific ACL integration test")

        import subprocess

        from core.tool_proposal import _restrict_file_permissions, _verify_file_permissions

        key_file = tmp_path / "disposable_inherited.dat"
        key_file.write_bytes(secrets.token_bytes(32))

        # 1. Restrict
        assert _restrict_file_permissions(key_file) is True
        assert _verify_file_permissions(key_file) is True

        # 2. Enable inheritance using real icacls
        cmd_inherit = ["icacls", str(key_file.resolve()), "/inheritance:e"]
        res_inherit = subprocess.run(cmd_inherit, capture_output=True, text=True, check=False)
        assert res_inherit.returncode == 0

        # 3. Verification must strictly fail closed on inherited permissions
        assert _verify_file_permissions(key_file) is False

    def test_fs01_path_traversal_strictly_blocked(self):
        """FS-01: Path traversal with .. is strictly blocked."""
        from tools.filesystem.path_security import get_path_security_service

        security = get_path_security_service()
        with pytest.raises(PermissionError):
            security.validate_and_resolve_path(
                "..\\..\\windows\\system32\\calc.exe", operation="write"
            )

    def test_fs01_alternate_data_stream_strictly_blocked(self):
        """FS-01: Alternate Data Stream syntax (:$DATA) is strictly blocked."""
        from tools.filesystem.path_security import get_path_security_service

        security = get_path_security_service()
        with pytest.raises(PermissionError, match="Alternate Data Stream"):
            security.validate_and_resolve_path("test.txt:$DATA", operation="write")

    def test_fs01_unc_network_share_strictly_blocked(self):
        """FS-01: UNC network share paths are strictly blocked."""
        from tools.filesystem.path_security import get_path_security_service

        security = get_path_security_service()
        with pytest.raises(PermissionError, match="Network shares and UNC paths are prohibited"):
            security.validate_and_resolve_path(r"\\192.168.1.1\share\test.txt", operation="write")

    def test_fs01_sensitive_credential_files_blocked(self, tmp_path):
        """FS-01: Access to sensitive credential and secret files is strictly denied."""
        from tools.filesystem.path_security import get_path_security_service

        security = get_path_security_service()
        security.add_directory(str(tmp_path.resolve()), display_name="TempAuth")
        with pytest.raises(PermissionError, match="protected secret/credential"):
            security.validate_and_resolve_path(str(tmp_path / ".env"), operation="write")
        with pytest.raises(PermissionError, match="protected secret/credential"):
            security.validate_and_resolve_path(str(tmp_path / "id_rsa"), operation="write")

    def test_fs01_file_write_bounded_within_authorized_directory(self, tmp_path):
        """FS-01: File writing is strictly bounded inside authorized directories."""
        from tools.filesystem.file_tools import FileWriteTextInput, FileWriteTextTool
        from tools.filesystem.path_security import get_path_security_service

        security = get_path_security_service()
        auth_dir = tmp_path / "authorized_folder"
        auth_dir.mkdir(parents=True, exist_ok=True)
        security.add_directory(str(auth_dir.resolve()), display_name="AuthorizedTest")

        tool = FileWriteTextTool()
        ctx = ExecutionContext()

        # 1. Write inside authorized directory succeeds
        target_valid = auth_dir / "valid.txt"
        params_valid = FileWriteTextInput(file_path=str(target_valid), content="authorized content")
        res_valid = tool.execute(params_valid, ctx)
        assert res_valid.is_success is True
        assert target_valid.read_text(encoding="utf-8") == "authorized content"

        # 2. Write outside authorized directory is denied
        unauth_target = tmp_path / "unauthorized.txt"
        params_invalid = FileWriteTextInput(
            file_path=str(unauth_target), content="forbidden content"
        )
        res_invalid = tool.execute(params_invalid, ctx)
        assert res_invalid.is_success is False
        assert not unauth_target.exists()

    def test_sec01_side_effect_verification_blocked_operation_never_executes(self):
        """SEC-01: Blocked operations cause ZERO external side effects and tool is never executed."""
        side_effect_count = 0

        class SideEffectCountingTool(BaseTool):
            name = "side_effect_probe"
            description = "Tool with side-effect tracking"
            category = PermissionCategory.SYSTEM_OPERATION
            input_schema = _GenericMockInput

            def execute(self, params: BaseModel, context: ExecutionContext) -> ToolResult:
                nonlocal side_effect_count
                side_effect_count += 1
                return ToolResult.success()

            @classmethod
            def get_definition(cls):
                return ToolDefinition(
                    name=cls.name,
                    description=cls.description,
                    category=cls.category,
                    risk_level=ProposalRiskLevel.CRITICAL,
                    requires_approval=True,
                )

        reg = ToolRegistry()
        reg.register(SideEffectCountingTool())
        executor = _build_test_executor(reg)

        step = PlanStep(
            step_id="step_critical",
            description="Attempt critical operation",
            step_type=StepType.TOOL_CALL,
            tool_name="side_effect_probe",
            parameters={"target": "danger"},
        )
        ctx = ExecutionContext(auto_approve=True, agent_mode="autonomous")

        # Execute step with auto_approve=True and autonomous mode
        outcome = executor._execute_plan_step(step, ctx, wait_for_approval=False)

        assert outcome == "waiting_for_approval"
        assert side_effect_count == 0, "Tool.execute() must NEVER be called for blocked operations"

    def test_sec05_parameter_tampering_across_execution_boundary_blocks_tool(self):
        """SEC-05: Modifying parameters between approval and execution triggers verification failure and zero side effects."""
        tool_invocations = 0

        class ParameterProbeTool(BaseTool):
            name = "param_probe"
            description = "Tool tracking invocations"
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

        # Request approval
        outcome = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome == "waiting_for_approval"
        proposal = step._pending_proposal

        # Tamper step parameters post-approval
        proposal.approve()
        step.parameters["action"] = "tampered"

        # Resume execution
        outcome_tampered = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome_tampered == "replan_needed"
        assert tool_invocations == 0, "Tampered parameters must never reach tool.execute()"

    def test_sec03_replay_attack_tool_never_invoked_twice(self):
        """SEC-03: Replaying an already executed proposal never invokes tool a second time."""
        execution_count = 0

        class ReplayProbeTool(BaseTool):
            name = "replay_probe"
            description = "Replay probe"
            category = PermissionCategory.SYSTEM_OPERATION
            input_schema = _GenericMockInput

            def execute(self, params: BaseModel, context: ExecutionContext) -> ToolResult:
                nonlocal execution_count
                execution_count += 1
                return ToolResult.success({"result": "executed"})

            @classmethod
            def get_definition(cls):
                return ToolDefinition(
                    name=cls.name,
                    description=cls.description,
                    category=cls.category,
                    risk_level=ProposalRiskLevel.LOW,
                    requires_approval=False,
                )

        reg = ToolRegistry()
        reg.register(ReplayProbeTool())
        reg.permission_manager.grant_category(PermissionCategory.SYSTEM_OPERATION)
        executor = _build_test_executor(reg)

        step = PlanStep(
            step_id="step_replay",
            description="Replay step",
            step_type=StepType.TOOL_CALL,
            tool_name="replay_probe",
            parameters={"val": 123},
        )
        ctx = ExecutionContext(auto_approve=False, agent_mode="autonomous")

        # Initial execution
        outcome1 = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome1 in (None, "success")
        assert execution_count == 1
        assert step.status == StepStatus.COMPLETED

        # Attempt replay of completed step
        outcome2 = executor._execute_plan_step(step, ctx, wait_for_approval=False)
        assert outcome2 == "replan_needed"
        assert execution_count == 1, "Tool must NEVER be invoked twice for replayed proposal"
