from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ToolCategory(str, Enum):
    READ_ONLY = "read_only"
    REVERSIBLE_WRITE = "reversible_write"
    CONSEQUENTIAL = "consequential"


class ConsequentialReason(str, Enum):
    MESSAGING = "sends_or_publishes_message_or_post"
    FINANCIAL = "spends_money_places_order_paid_service"
    DESTRUCTIVE = "deletes_or_overwrites_user_data"
    PERMISSIONS = "changes_access_permissions_security"
    LEGAL_OFFICIAL = "submits_consequential_legal_financial_form"
    OTHER_HIGH_IMPACT = "significant_external_effect"


class ToolParameter(BaseModel):
    name: str
    type: str = "string"
    description: str
    required: bool = True
    default: Optional[Any] = None


class ToolDefinition(BaseModel):
    name: str
    app: str
    description: str
    category: ToolCategory = ToolCategory.READ_ONLY
    consequential_reason: Optional[ConsequentialReason] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)
    verifier_tool: Optional[str] = None
    requires_approval: bool = False


class ToolExecutionResult(BaseModel):
    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None
    warning: Optional[str] = None
    is_partial_success: bool = False
    requires_retry: bool = False
    verification_hint: Optional[str] = None
