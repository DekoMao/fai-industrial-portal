"""Pydantic schemas for Portal FAI Industrial."""

from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field

CheckStatus = Literal["ok", "restr", "pend"]
GateDecision = Literal["GO", "GO COM RESTRIÇÃO", "NO-GO"]


class CheckEntry(BaseModel):
    status: CheckStatus = "pend"
    note: str = ""


class PpkInput(BaseModel):
    lie: float
    lse: float
    mean: float
    std: float = Field(..., gt=0, description="Desvio-padrão global s (> 0)")


class EvaluationRequest(BaseModel):
    ctq_total: int = Field(..., ge=1)
    ctq_measured: int = Field(..., ge=0)
    ppk: PpkInput
    checks: Dict[str, CheckEntry]


class EvaluationResult(BaseModel):
    ctq_total: int
    ctq_measured: int
    ctq_coverage_pct: float
    ppu: Optional[float] = None
    ppl: Optional[float] = None
    ppk: Optional[float] = None
    valid_ppk: bool
    block_counts: Dict[str, int]
    decision: GateDecision
    reasons: List[str]


class DossierCreate(BaseModel):
    produto: str = Field(..., min_length=2, max_length=200)
    codigo_ecn: str = Field(..., min_length=2, max_length=100)
    fornecedor_linha: str = Field(..., min_length=2, max_length=160)
    amostra: int = Field(default=30, ge=1)
    responsavel: str = Field(default="Engenharia NPI", max_length=120)
    ctq_total: int = Field(default=20, ge=1)
    ctq_measured: int = Field(default=0, ge=0)
    ppk: PpkInput
    checks: Dict[str, CheckEntry]


class DossierResponse(BaseModel):
    id: int
    produto: str
    codigo_ecn: str
    fornecedor_linha: str
    amostra: int
    responsavel: str
    status_fluxo: str
    created_at: str
    updated_at: str
    evaluation: EvaluationResult
    checks: Dict[str, CheckEntry]
    ppk: PpkInput


class ApprovalAction(BaseModel):
    actor: str = Field(..., min_length=2, max_length=120)
    role: Literal["Engenharia", "Qualidade", "Liderança"]
    comment: str = Field(default="", max_length=500)


class AuditLogItem(BaseModel):
    id: int
    dossier_id: int
    action: str
    actor: str
    role: str
    details: str
    created_at: str
