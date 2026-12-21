"""FastAPI application for Portal FAI Industrial (On-Premise + Offline-First)."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import List

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import database
from app.fai_engine import BLOCKS, evaluate_fai
from app.schemas import (
    ApprovalAction,
    AuditLogItem,
    DossierCreate,
    DossierResponse,
    EvaluationRequest,
    EvaluationResult,
)

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    database.init_db()
    # Seed one simulated dossier only when database is completely empty
    if not database.list_dossiers():
        sim = DossierCreate(
            produto="Placas PCBAs + painel frontal injetado (Simulação)",
            codigo_ecn="PN-4420-REV03",
            fornecedor_linha="Linha NPI / Fornecedor Tier 2",
            amostra=30,
            responsavel="Wanderley Uchôa",
            ctq_total=20,
            ctq_measured=13,
            ppk={"lie": 11.85, "lse": 12.15, "mean": 12.06, "std": 0.034},
            checks={
                "A1": {"status": "ok", "note": "Revisão 03 confirmada."},
                "A2": {"status": "ok", "note": "20 balões numerados."},
                "A3": {"status": "ok", "note": "ECN congelado."},
                "B1": {"status": "pend", "note": "7 CTQs apenas como OK visual."},
                "B2": {"status": "ok", "note": "Export direto da bancada."},
                "B3": {"status": "ok", "note": "Certificado anexado."},
                "C1": {"status": "ok", "note": "Calibração vigente."},
                "C2": {"status": "ok", "note": "Ranhura principal calculada."},
                "C3": {"status": "pend", "note": "Média deslocada para LSE (12,06 mm)."},
                "D1": {"status": "restr", "note": "IT em revisão provisória."},
                "D2": {"status": "pend", "note": "Trava de revisão não testada no turno."},
                "D3": {"status": "ok", "note": "Plano de reação definido."},
            },
        )
        ev = evaluate_fai(
            EvaluationRequest(
                ctq_total=sim.ctq_total,
                ctq_measured=sim.ctq_measured,
                ppk=sim.ppk,
                checks=sim.checks,
            )
        )
        database.insert_dossier(
            data=sim.model_dump(),
            evaluation=ev.model_dump(),
            actor=sim.responsavel,
            role="Engenharia",
        )
    yield


app = FastAPI(
    title="Portal FAI Industrial API",
    description="API on-premise para controle de Matriz de Prontidão FAI, Cobertura de CTQs, Ppk Preliminar e Trilha de Auditoria.",
    version="1.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_index():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/manifest.json", include_in_schema=False)
def serve_manifest():
    return FileResponse(str(STATIC_DIR / "manifest.json"), media_type="application/manifest+json")


@app.get("/sw.js", include_in_schema=False)
def serve_sw():
    return FileResponse(str(STATIC_DIR / "sw.js"), media_type="application/javascript")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "portal-fai-industrial", "version": "1.0.0"}


@app.get("/api/blocks")
def get_blocks():
    return {"blocks": BLOCKS}


@app.post("/api/evaluate", response_model=EvaluationResult)
def evaluate_only(payload: EvaluationRequest):
    return evaluate_fai(payload)


@app.get("/api/dossiers", response_model=List[DossierResponse])
def list_dossiers():
    return database.list_dossiers()


@app.post("/api/dossiers", response_model=DossierResponse, status_code=201)
def create_dossier(payload: DossierCreate):
    ev = evaluate_fai(
        EvaluationRequest(
            ctq_total=payload.ctq_total,
            ctq_measured=payload.ctq_measured,
            ppk=payload.ppk,
            checks=payload.checks,
        )
    )
    return database.insert_dossier(
        data=payload.model_dump(),
        evaluation=ev.model_dump(),
        actor=payload.responsavel,
        role="Engenharia",
    )


@app.get("/api/dossiers/{dossier_id}", response_model=DossierResponse)
def get_dossier(dossier_id: int):
    item = database.get_dossier(dossier_id)
    if not item:
        raise HTTPException(status_code=404, detail="Pacote FAI não encontrado.")
    return item


@app.post("/api/dossiers/{dossier_id}/approve", response_model=DossierResponse)
def approve_dossier(dossier_id: int, action: ApprovalAction):
    item = database.get_dossier(dossier_id)
    if not item:
        raise HTTPException(status_code=404, detail="Pacote FAI não encontrado.")
    # Revalidate legacy dossiers under the current gate; do not rewrite their history.
    saved = item["evaluation"]
    decision = evaluate_fai(EvaluationRequest(
        ctq_total=saved["ctq_total"],
        ctq_measured=saved["ctq_measured"],
        ppk=item["ppk"],
        checks=item["checks"],
    )).decision
    if decision == "NO-GO":
        raise HTTPException(
            status_code=409,
            detail="Não é permitido aprovar um pacote com decisão NO-GO. Corrija as travas críticas primeiro.",
        )
    new_status = "APROVADO" if decision == "GO" else "APROVADO_COM_RESTRICAO"
    updated = database.record_approval(
        dossier_id=dossier_id,
        new_status=new_status,
        actor=action.actor,
        role=action.role,
        comment=action.comment,
    )
    return updated


@app.post("/api/dossiers/{dossier_id}/hold", response_model=DossierResponse)
def hold_dossier(dossier_id: int, action: ApprovalAction):
    updated = database.record_approval(
        dossier_id=dossier_id,
        new_status="RETIDO_NO_GO",
        actor=action.actor,
        role=action.role,
        comment=action.comment or "Pacote retido para ação corretiva antes do ramp-up.",
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Pacote FAI não encontrado.")
    return updated


@app.get("/api/dossiers/{dossier_id}/audit", response_model=List[AuditLogItem])
def get_audit(dossier_id: int):
    item = database.get_dossier(dossier_id)
    if not item:
        raise HTTPException(status_code=404, detail="Pacote FAI não encontrado.")
    return database.get_audit_logs(dossier_id)


@app.get("/api/dossiers/{dossier_id}/export.csv")
def export_csv(dossier_id: int):
    item = database.get_dossier(dossier_id)
    if not item:
        raise HTTPException(status_code=404, detail="Pacote FAI não encontrado.")
    ev = item["evaluation"]
    lines = [
        "campo,valor",
        f"id,{item['id']}",
        f"produto,\"{item['produto']}\"",
        f"codigo_ecn,\"{item['codigo_ecn']}\"",
        f"fornecedor_linha,\"{item['fornecedor_linha']}\"",
        f"amostra,{item['amostra']}",
        f"decisao,{ev['decision']}",
        f"status_fluxo,{item['status_fluxo']}",
        f"ctq_cobertura_pct,{ev['ctq_coverage_pct']}",
        f"ppk,{ev['ppk']}",
    ]
    for code, entry in item["checks"].items():
        note = entry["note"].replace('"', "'")
        lines.append(f"check_{code},\"{entry['status']} - {note}\"")
    csv_data = "\n".join(lines)
    return Response(
        content=csv_data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="fai_{item["id"]}.csv"'},
    )
