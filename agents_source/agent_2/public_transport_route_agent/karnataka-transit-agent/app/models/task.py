from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
import uuid


class StepStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    SKIPPED = "skipped"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    FAILED = "failed"


class VerificationStatus(str, Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    FAILED = "failed"


class ApprovalRequest(BaseModel):
    step_id: int
    action: str
    target: Optional[str] = None
    recipient: Optional[str] = None
    amount: Optional[str] = None
    content: Optional[str] = None
    impact_description: str
    proposed_tool: str
    proposed_parameters: Dict[str, Any] = Field(default_factory=dict)
    prompt_for_approval: str = "Do you approve this action? Please respond with Yes or No."


class ApprovalDecision(BaseModel):
    approved: bool
    feedback: Optional[str] = None


class VerificationState(BaseModel):
    status: VerificationStatus = VerificationStatus.PENDING
    evidence: Optional[str] = None
    verifier_tool: Optional[str] = None
    checked_at: Optional[datetime] = None


class TaskStep(BaseModel):
    step_id: int
    description: str
    tool_name: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)
    status: StepStatus = StepStatus.PENDING
    result: Optional[Any] = None
    error: Optional[str] = None
    retry_count: int = 0
    is_consequential: bool = False
    approval_granted: Optional[bool] = None


class TaskCreateRequest(BaseModel):
    goal: str
    explicit_constraints: List[str] = Field(default_factory=list)
    auto_execute: bool = True
    pre_authorized_actions: List[str] = Field(
        default_factory=list,
        description="List of action signatures already authorized explicitly by the user in this session"
    )
    llm_provider: Optional[str] = Field(default=None, description="Optional LLM provider override: deterministic, gemini, openai, anthropic")
    llm_api_key: Optional[str] = Field(default=None, description="Optional API key for live LLM providers")


class TaskState(BaseModel):
    task_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    goal: str
    explicit_constraints: List[str] = Field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    steps: List[TaskStep] = Field(default_factory=list)
    approval_required: bool = False
    pending_approval: Optional[ApprovalRequest] = None
    verification: VerificationState = Field(default_factory=VerificationState)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    drafts: List[Dict[str, Any]] = Field(default_factory=list)
    final_response: Optional[str] = None
    event_log: List[Dict[str, Any]] = Field(default_factory=list)

    def log_event(self, event_type: str, message: str, payload: Optional[Dict[str, Any]] = None):
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "event_type": event_type,
            "message": message,
            "payload": payload or {}
        }
        self.event_log.append(entry)
        self.updated_at = datetime.now(timezone.utc)
