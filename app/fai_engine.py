"""Pure engineering engine for FAI Readiness Matrix, CTQ coverage, and Ppk."""

from typing import Dict, List, Tuple
from app.schemas import CheckEntry, EvaluationRequest, EvaluationResult, GateDecision

BLOCKS: Dict[str, List[Tuple[str, str]]] = {
    "A": [
        ("A1", "Revisão vigente alinhada"),
        ("A2", "Balão de desenho completo"),
        ("A3", "Fluxo de ECN congelado"),
    ],
    "B": [
        ("B1", "CTQs com medição objetiva"),
        ("B2", "Laudos exportados da bancada"),
        ("B3", "Certificados de lote/material"),
    ],
    "C": [
        ("C1", "Calibração e MSA verificados"),
        ("C2", "Ppk preliminar registrado"),
        ("C3", "Centragem da média avaliada"),
    ],
    "D": [
        ("D1", "Instrução validada no turno"),
        ("D2", "Poka-yoke ou trava no MES"),
        ("D3", "Plano de reação e ramp-up"),
    ],
}


def evaluate_fai(req: EvaluationRequest) -> EvaluationResult:
    """Calculate CTQ coverage, preliminary Ppk, block counts, and GO/NO-GO decision."""
    total = max(1, req.ctq_total)
    measured = max(0, min(total, req.ctq_measured))
    ctq_pct = round((measured / total) * 100.0, 2)

    valid_ppk = req.ppk.std > 0 and req.ppk.lse > req.ppk.lie
    ppu = ppl = ppk = None
    if valid_ppk:
        ppu = round((req.ppk.lse - req.ppk.mean) / (3.0 * req.ppk.std), 4)
        ppl = round((req.ppk.mean - req.ppk.lie) / (3.0 * req.ppk.std), 4)
        ppk = round(min(ppu, ppl), 4)

    counts = {"A": 0, "B": 0, "C": 0, "D": 0, "ok": 0, "restr": 0, "pend": 0}
    a_pend: List[str] = []
    b_pend: List[str] = []
    other_pend: List[str] = []
    restr_list: List[str] = []

    for block_id, items in BLOCKS.items():
        for item_id, title in items:
            entry: CheckEntry = req.checks.get(item_id, CheckEntry(status="pend", note=""))
            if entry.status == "ok":
                counts[block_id] += 1
                counts["ok"] += 1
            elif entry.status == "restr":
                counts["restr"] += 1
                restr_list.append(f"{item_id} ({title})")
            else:
                counts["pend"] += 1
                if block_id == "A":
                    a_pend.append(f"{item_id} ({title})")
                elif block_id == "B":
                    b_pend.append(f"{item_id} ({title})")
                else:
                    other_pend.append(f"{item_id} ({title})")

    reasons: List[str] = []
    decision: GateDecision = "GO"

    # NO-GO triggers
    # D2 is the mandatory floor control of this simulated gate, not a generic industrial rule.
    if req.checks.get("D2", CheckEntry()).status != "ok":
        decision = "NO-GO"
        reasons.append("Trava obrigatória D2 ainda não validada (poka-yoke ou MES).")
    if a_pend:
        decision = "NO-GO"
        reasons.append(f"Bloco A incompleto (documentação/revisão): {', '.join(a_pend)}.")
    if b_pend or measured < total:
        decision = "NO-GO"
        if measured < total:
            reasons.append(
                f"Cobertura de CTQs incompleta: {measured}/{total} ({ctq_pct:.1f}%). "
                f"Faltam {total - measured} medições objetivas."
            )
        if b_pend:
            reasons.append(f"Bloco B com pendências: {', '.join(b_pend)}.")
    if not valid_ppk or ppk is None:
        decision = "NO-GO"
        reasons.append("Parâmetros de Ppk inválidos (verifique LIE < LSE e s > 0).")
    elif ppk < 1.0:
        decision = "NO-GO"
        reasons.append(
            f"Ppk preliminar crítico ({ppk:.2f} < 1,00): risco elevado de fuga/retrabalho na escala."
        )

    # GO com restrição triggers
    non_crit = counts["restr"] + len(other_pend)
    if decision != "NO-GO":
        if ppk is not None and ppk < 1.33:
            decision = "GO COM RESTRIÇÃO"
            reasons.append(
                f"Ppk preliminar entre 1,00 e 1,32 ({ppk:.2f}): exige contenção reforçada e plano para >= 1,33."
            )
        if non_crit > 2:
            decision = "NO-GO"
            reasons.append(
                f"Mais de 2 pendências/restrições abertas nos blocos C/D ({non_crit} itens)."
            )
        elif non_crit > 0:
            decision = "GO COM RESTRIÇÃO"
            combined = restr_list + other_pend
            reasons.append(
                f"Pendências/restrições com ação obrigatória antes de subir cadência: {', '.join(combined)}."
            )
    elif other_pend:
        reasons.append(f"Blocos C/D também possuem itens pendentes: {', '.join(other_pend)}.")

    if decision == "GO":
        reasons.append(
            "100% dos blocos A e B concluídos, cobertura CTQ de 100%, Ppk >= 1,33 e travas do bloco D validadas."
        )

    return EvaluationResult(
        ctq_total=total,
        ctq_measured=measured,
        ctq_coverage_pct=ctq_pct,
        ppu=ppu,
        ppl=ppl,
        ppk=ppk,
        valid_ppk=valid_ppk,
        block_counts=counts,
        decision=decision,
        reasons=reasons,
    )
