"""Public API contract surface.

The models live in :mod:`app.models` (one module per domain); this package is the
single import point for consumers that only care about the wire contract — the
frontend, tests or code generation from ``docs/openapi.json``.
"""

from app.models.applications import ApplicationCreate, ApplicationOut, ApplicationUpdate
from app.models.common import ConfigResponse, DeletedResponse, HealthResponse, Page
from app.models.cv import (
    CvDocumentCreate,
    CvDocumentOut,
    CvUploadRequest,
    CvUploadTicket,
    CvVersionCreate,
    CvVersionOut,
    TailoringDecision,
    TailoringOut,
    TailorRequest,
)
from app.models.enums import (
    ApplicationStatus,
    CvVersionStatus,
    LetterStatus,
    RunKind,
    RunState,
    SourceKind,
    StepStatus,
    TailoringStatus,
)
from app.models.jobs import (
    JobOut,
    JobSearchFilters,
    JobSnapshotOut,
    SearchOut,
    SearchResultSet,
    SourceOut,
)
from app.models.letters import CoverLetterCreate, CoverLetterOut, CoverLetterUpdate
from app.models.matching import MatchOut, RankingRequest, ScoreComponent
from app.models.profiles import (
    ProfileExtractionRequest,
    ProfileFactCreate,
    ProfileFactOut,
    ProfileOut,
    ProfilePreferences,
    ProfileUpsert,
)
from app.models.provenance import (
    AgentOutputEnvelope,
    EstimateValue,
    Provenance,
    SalaryFact,
)
from app.models.runs import (
    AgentMessageOut,
    RunApprovalRequest,
    RunDetail,
    RunOut,
    RunResumeRequest,
    RunStartRequest,
    StepOut,
)
from app.orchestration.messages import AgentMessage, ApprovalRequest, Handoff

__all__ = [
    "AgentMessage",
    "AgentMessageOut",
    "AgentOutputEnvelope",
    "ApplicationCreate",
    "ApplicationOut",
    "ApplicationStatus",
    "ApplicationUpdate",
    "ConfigResponse",
    "CoverLetterCreate",
    "CoverLetterOut",
    "CoverLetterUpdate",
    "CvDocumentCreate",
    "CvDocumentOut",
    "CvUploadRequest",
    "CvUploadTicket",
    "CvVersionCreate",
    "CvVersionOut",
    "CvVersionStatus",
    "DeletedResponse",
    "EstimateValue",
    "Handoff",
    "HealthResponse",
    "JobOut",
    "JobSearchFilters",
    "JobSnapshotOut",
    "LetterStatus",
    "MatchOut",
    "Page",
    "ProfileExtractionRequest",
    "ProfileFactCreate",
    "ProfileFactOut",
    "ProfileOut",
    "ProfilePreferences",
    "ProfileUpsert",
    "ApprovalRequest",
    "Provenance",
    "RankingRequest",
    "RunApprovalRequest",
    "RunDetail",
    "RunKind",
    "RunOut",
    "RunResumeRequest",
    "RunStartRequest",
    "RunState",
    "SalaryFact",
    "ScoreComponent",
    "SearchOut",
    "SearchResultSet",
    "SourceKind",
    "SourceOut",
    "StepOut",
    "StepStatus",
    "TailorRequest",
    "TailoringDecision",
    "TailoringOut",
    "TailoringStatus",
]
