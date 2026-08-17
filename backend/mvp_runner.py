"""End-to-end offline single-challenge orchestration."""

from __future__ import annotations

from dataclasses import dataclass

from backend.classifier import Classification, classify_challenge
from backend.confirmation import ConfirmationPolicy, ConfirmationResult
from backend.evidence.gate import CandidateFlag, EvidenceGate, EvidenceResult
from backend.evidence.store import EvidenceStore
from backend.mvp_solver import SingleSolver, SolverRun, ToolExecutor
from backend.platform.base import Platform
from backend.platform.models import SubmissionResult
from backend.providers.base import Provider
from backend.skills.loader import SkillLoader
from backend.tracing import SolverTracer


@dataclass(frozen=True)
class MockSolveResult:
    accepted: bool
    flag: str | None
    submission_attempted: bool
    solver_run: SolverRun
    classification: Classification
    evidence: EvidenceResult | None
    confirmation: ConfirmationResult | None
    submission: SubmissionResult | None
    candidate: CandidateFlag | None


def run_mock_challenge(
    platform: Platform,
    challenge_id: str,
    provider: Provider,
    tools: ToolExecutor,
    confirmation_mode: str = "manual",
    skill_loader: SkillLoader | None = None,
    tracer: SolverTracer | None = None,
) -> MockSolveResult:
    """Run one challenge through the complete offline MVP pipeline."""
    challenge = platform.get_challenge(challenge_id)
    competition = platform.get_competition_info()

    if tracer is not None:
        tracer.event("challenge_loaded", challenge_id=challenge_id, title=challenge.title)

    classification = classify_challenge(challenge)
    if tracer is not None:
        tracer.event(
            "classification",
            category=classification.category,
            confidence=classification.confidence,
            reason=classification.reason,
        )

    loader = skill_loader or SkillLoader()
    skill_text = loader.load(classification.category)
    if tracer is not None:
        tracer.event("skill_loaded", category=classification.category)

    solver = SingleSolver(
        challenge=challenge,
        classification=classification,
        skill_text=skill_text,
        provider=provider,
        tools=tools,
        tracer=tracer,
    )
    solver_run = solver.solve()

    evidence = EvidenceStore()
    for observation in solver_run.observations:
        evidence.add(observation.output)

    flag_pattern = challenge.flag_pattern or competition.flag_pattern
    gate = EvidenceGate(flag_pattern=flag_pattern)
    claim = solver_run.final_claim or ""
    evidence_result = gate.evaluate(claim, evidence, challenge_id)

    candidate = evidence_result.candidate
    confirmation: ConfirmationResult | None = None
    submission: SubmissionResult | None = None
    submission_attempted = False

    if evidence_result.accepted and candidate is not None:
        if tracer is not None:
            tracer.event(
                "candidate_flag",
                flag=candidate.value,
                source=candidate.source,
                challenge_id=candidate.challenge_id,
            )

        confirmation = ConfirmationPolicy(mode=confirmation_mode).confirm(candidate)
        if tracer is not None:
            tracer.event(
                "confirmation_result",
                approved=confirmation.approved,
                reason=confirmation.reason,
            )

        if confirmation.approved:
            submission_attempted = True
            submission = platform.submit_flag(challenge_id, candidate.value)
            if tracer is not None:
                tracer.event(
                    "mock_submission_result",
                    accepted=submission.accepted,
                    message=submission.message,
                    submission_id=submission.submission_id,
                )
    elif tracer is not None:
        tracer.event("evidence_result", accepted=False, reason=evidence_result.reason)

    return MockSolveResult(
        accepted=bool(submission and submission.accepted),
        flag=candidate.value if candidate else None,
        submission_attempted=submission_attempted,
        solver_run=solver_run,
        classification=classification,
        evidence=evidence_result,
        confirmation=confirmation,
        submission=submission,
        candidate=candidate,
    )
