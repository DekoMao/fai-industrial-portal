"""SQLite persistence layer (on-premise, zero external DB required) for Portal FAI."""

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_DB = Path(os.getenv("FAI_DB_PATH", "data/fai_portal.db"))


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_conn(db_path: Optional[Path] = None) -> sqlite3.Connection:
    path = Path(db_path or DEFAULT_DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db(db_path: Optional[Path] = None) -> None:
    conn = get_conn(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS dossiers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                produto TEXT NOT NULL,
                codigo_ecn TEXT NOT NULL,
                fornecedor_linha TEXT NOT NULL,
                amostra INTEGER NOT NULL,
                responsavel TEXT NOT NULL,
                status_fluxo TEXT NOT NULL DEFAULT 'EM_AVALIACAO',
                ctq_total INTEGER NOT NULL,
                ctq_measured INTEGER NOT NULL,
                ppk_json TEXT NOT NULL,
                checks_json TEXT NOT NULL,
                evaluation_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dossier_id INTEGER NOT NULL,
                action TEXT NOT NULL,
                actor TEXT NOT NULL,
                role TEXT NOT NULL,
                details TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (dossier_id) REFERENCES dossiers(id) ON DELETE CASCADE
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def insert_dossier(
    data: Dict[str, Any],
    evaluation: Dict[str, Any],
    actor: str,
    role: str = "Engenharia",
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    now = _utc_now()
    conn = get_conn(db_path)
    try:
        cur = conn.execute(
            """
            INSERT INTO dossiers (
                produto, codigo_ecn, fornecedor_linha, amostra, responsavel,
                status_fluxo, ctq_total, ctq_measured, ppk_json, checks_json,
                evaluation_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["produto"],
                data["codigo_ecn"],
                data["fornecedor_linha"],
                data["amostra"],
                data["responsavel"],
                "EM_AVALIACAO",
                data["ctq_total"],
                data["ctq_measured"],
                json.dumps(data["ppk"], ensure_ascii=False),
                json.dumps(data["checks"], ensure_ascii=False),
                json.dumps(evaluation, ensure_ascii=False),
                now,
                now,
            ),
        )
        dossier_id = cur.lastrowid
        conn.execute(
            """
            INSERT INTO audit_logs (dossier_id, action, actor, role, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                dossier_id,
                "CRIACAO_PACOTE_FAI",
                actor,
                role,
                f"Decisão inicial calculada: {evaluation['decision']} (CTQ {evaluation['ctq_coverage_pct']}%, Ppk={evaluation['ppk']}).",
                now,
            ),
        )
        conn.commit()
        return get_dossier(dossier_id, db_path=db_path)  # type: ignore[return-value]
    finally:
        conn.close()


def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
    return {
        "id": row["id"],
        "produto": row["produto"],
        "codigo_ecn": row["codigo_ecn"],
        "fornecedor_linha": row["fornecedor_linha"],
        "amostra": row["amostra"],
        "responsavel": row["responsavel"],
        "status_fluxo": row["status_fluxo"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "ppk": json.loads(row["ppk_json"]),
        "checks": json.loads(row["checks_json"]),
        "evaluation": json.loads(row["evaluation_json"]),
    }


def list_dossiers(db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    conn = get_conn(db_path)
    try:
        rows = conn.execute("SELECT * FROM dossiers ORDER BY id DESC").fetchall()
        return [_row_to_dict(r) for r in rows]
    finally:
        conn.close()


def get_dossier(dossier_id: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    conn = get_conn(db_path)
    try:
        row = conn.execute("SELECT * FROM dossiers WHERE id = ?", (dossier_id,)).fetchone()
        return _row_to_dict(row) if row else None
    finally:
        conn.close()


def record_approval(
    dossier_id: int,
    new_status: str,
    actor: str,
    role: str,
    comment: str,
    db_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    now = _utc_now()
    conn = get_conn(db_path)
    try:
        existing = conn.execute("SELECT id FROM dossiers WHERE id = ?", (dossier_id,)).fetchone()
        if not existing:
            return None
        conn.execute(
            "UPDATE dossiers SET status_fluxo = ?, updated_at = ? WHERE id = ?",
            (new_status, now, dossier_id),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (dossier_id, action, actor, role, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                dossier_id,
                f"STATUS_{new_status}",
                actor,
                role,
                comment or f"Status alterado para {new_status}.",
                now,
            ),
        )
        conn.commit()
        return get_dossier(dossier_id, db_path=db_path)
    finally:
        conn.close()


def get_audit_logs(dossier_id: int, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    conn = get_conn(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM audit_logs WHERE dossier_id = ? ORDER BY id DESC",
            (dossier_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
