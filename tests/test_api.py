"""Automated API & calculation tests for Portal FAI Industrial."""

import os
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

# Isolate DB per test run
tmp_dir = tempfile.mkdtemp()
os.environ["FAI_DB_PATH"] = str(Path(tmp_dir) / "test_fai.db")

from app.main import app  # noqa: E402
from app import database  # noqa: E402


def run_all_tests() -> None:
    with TestClient(app) as client:
        # 1. Health check
        r = client.get("/api/health")
        assert r.status_code == 200 and r.json()["status"] == "ok", r.text

        # 2. Seeded simulation dossier exists (NO-GO: 13/20 = 65%, Ppk = 0.88)
        r = client.get("/api/dossiers")
        assert r.status_code == 200
        items = r.json()
        assert len(items) == 1
        sim = items[0]
        assert sim["evaluation"]["decision"] == "NO-GO"
        assert sim["evaluation"]["ctq_coverage_pct"] == 65.0
        assert round(sim["evaluation"]["ppk"], 2) == 0.88

        # 3. Blocking approval on NO-GO dossier must return 409
        r = client.post(
            f"/api/dossiers/{sim['id']}/approve",
            json={"actor": "Auditor", "role": "Qualidade", "comment": "Tentativa"},
        )
        assert r.status_code == 409, f"Expected 409, got {r.status_code}"

        # 4. Create a GO dossier
        all_ok = {f"{b}{i}": {"status": "ok", "note": "Validado"} for b in ("A", "B", "C", "D") for i in (1, 2, 3)}
        r = client.post(
            "/api/dossiers",
            json={
                "produto": "Placa PCBA Rev04",
                "codigo_ecn": "PN-4420-REV04",
                "fornecedor_linha": "SMT-02",
                "amostra": 30,
                "responsavel": "Eng. NPI",
                "ctq_total": 20,
                "ctq_measured": 20,
                "ppk": {"lie": 11.85, "lse": 12.15, "mean": 12.00, "std": 0.032},
                "checks": all_ok,
            },
        )
        assert r.status_code == 201, r.text
        go_item = r.json()
        assert go_item["evaluation"]["decision"] == "GO"
        assert round(go_item["evaluation"]["ppk"], 2) == 1.56

        # 5. Approve GO dossier and confirm audit log
        r = client.post(
            f"/api/dossiers/{go_item['id']}/approve",
            json={"actor": "Líder Qualidade", "role": "Qualidade", "comment": "Aprovado para ramp-up."},
        )
        assert r.status_code == 200 and r.json()["status_fluxo"] == "APROVADO"

        r = client.get(f"/api/dossiers/{go_item['id']}/audit")
        assert r.status_code == 200 and len(r.json()) == 2

        # 6. Export CSV
        r = client.get(f"/api/dossiers/{go_item['id']}/export.csv")
        assert r.status_code == 200 and "text/csv" in r.headers["content-type"]

        # 7. Serve static UI & PWA assets
        assert client.get("/").status_code == 200
        assert client.get("/manifest.json").status_code == 200
        assert client.get("/sw.js").status_code == 200

        # 8. Mandatory D2 cannot be approved as pending, restricted or omitted.
        valid = {
            "produto": "Placa de teste", "codigo_ecn": "REV04", "fornecedor_linha": "SMT-02",
            "ctq_total": 20, "ctq_measured": 20,
            "ppk": {"lie": 11.85, "lse": 12.15, "mean": 12.00, "std": 0.032},
            "checks": all_ok,
        }
        approver = {"actor": "Líder Qualidade", "role": "Qualidade"}
        for d2 in ("pend", "restr", None):
            checks = dict(all_ok)
            if d2 is None:
                del checks["D2"]
            else:
                checks["D2"] = {"status": d2}
            r = client.post("/api/dossiers", json={**valid, "checks": checks})
            assert r.status_code == 201, r.text
            data = r.json()
            assert data["evaluation"]["decision"] == "NO-GO", (d2, data)
            assert any("D2" in reason for reason in data["evaluation"]["reasons"])
            r = client.post(f"/api/dossiers/{data['id']}/approve", json=approver)
            assert r.status_code == 409, r.text

        # 9. A noncritical restriction can still be accepted with a validated D2.
        checks = {**all_ok, "D3": {"status": "pend"}}
        r = client.post("/api/dossiers", json={**valid, "checks": checks})
        assert r.status_code == 201, r.text
        data = r.json()
        assert data["evaluation"]["decision"] == "GO COM RESTRIÇÃO", data
        r = client.post(f"/api/dossiers/{data['id']}/approve", json=approver)
        assert r.status_code == 200 and r.json()["status_fluxo"] == "APROVADO_COM_RESTRICAO", r.text

        # 10. Reapproval must not trust a legacy verdict saved before the D2 rule.
        legacy_eval = {**go_item["evaluation"], "decision": "GO COM RESTRIÇÃO"}
        legacy = database.insert_dossier(
            {**valid, "responsavel": "Engenharia NPI", "amostra": 30,
             "checks": {**all_ok, "D2": {"status": "pend", "note": ""}}},
            evaluation=legacy_eval, actor="Engenharia NPI",
        )
        r = client.post(f"/api/dossiers/{legacy['id']}/approve", json=approver)
        assert r.status_code == 409, r.text
        preserved = client.get(f"/api/dossiers/{legacy['id']}").json()
        assert preserved["status_fluxo"] == "EM_AVALIACAO"
        assert preserved["evaluation"]["decision"] == "GO COM RESTRIÇÃO"
        assert len(client.get(f"/api/dossiers/{legacy['id']}/audit").json()) == 1

    print("ALL 10 TEST GROUPS PASSED!")


if __name__ == "__main__":
    run_all_tests()
