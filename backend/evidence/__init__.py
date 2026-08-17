"""Evidence collection and flag candidate gating."""

from backend.evidence.gate import CandidateFlag, EvidenceGate, EvidenceResult
from backend.evidence.store import EvidenceStore

__all__ = ["CandidateFlag", "EvidenceGate", "EvidenceResult", "EvidenceStore"]
