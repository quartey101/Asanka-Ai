import secrets
from html import escape

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from fastapi.responses import HTMLResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db


def staff(authorization: str = Header("")) -> None:
    token = get_settings().metrics_token
    if (
        not token
        or not token.get_secret_value()
        or not secrets.compare_digest(
            authorization.encode(), ("Bearer " + token.get_secret_value()).encode()
        )
    ):
        raise HTTPException(401)


router = APIRouter(dependencies=[Depends(staff)])


def stats(db: Session) -> dict:
    row = (
        db.execute(
            text("""
    WITH turns AS (
        SELECT sid,bool_or(kind IN ('correct','change','modify','replace','remove')) corrected
        FROM events GROUP BY sid
    )
    SELECT count(*) calls, count(o.id)::float/nullif(count(*),0) completion,
        avg(o.total)/100 avg_order_usd, avg(extract(epoch from ended-started)) avg_duration_s,
        avg((c.state='handoff')::int) handoff,
        avg(coalesce(t.corrected,false)::int) correction,
        count(*) FILTER (WHERE o.status IN ('review','failed')) needs_review,
        count(*) FILTER (WHERE o.status='accepted' AND destination='sandbox') sandbox_receipts,
        count(*) FILTER (WHERE o.status='accepted' AND destination='mock') mock_receipts,
        (SELECT percentile_cont(0.95) WITHIN GROUP(ORDER BY ms) FROM events WHERE ms IS NOT NULL) turn_p95_ms
    FROM calls c LEFT JOIN orders o USING(sid) LEFT JOIN turns t USING(sid)
    """)
        )
        .mappings()
        .one()
    )
    result = {
        k: round(float(v), 4) if v is not None and not isinstance(v, int) else v
        for k, v in row.items()
    }
    result["languages"] = dict(
        db.execute(
            text(
                "SELECT language,count(*) FROM calls GROUP BY language ORDER BY language"
            )
        ).all()
    )
    return result


@router.get("/metrics")
def metrics(response: Response, db: Session = Depends(get_db)) -> dict:
    response.headers["Cache-Control"] = "no-store"
    return stats(db)


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)) -> HTMLResponse:
    data = stats(db)
    langs = data.pop("languages")

    def rows(values: dict) -> str:
        return "".join(
            f"<tr><th>{escape(k.replace('_', ' ').capitalize())}</th><td>{escape(str(v)) if v is not None else '—'}</td></tr>"
            for k, v in values.items()
        )

    return HTMLResponse(
        """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1">
<title>Asanka Delight · Calls</title><style>
body{background:#fcfaf4;color:#16342d;font:17px system-ui;max-width:44rem;margin:6vh auto;padding:0 5%}
h1{font: bold 2.4rem Georgia}small{color:#9a421d;letter-spacing:.12em;font-weight:bold}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:.7em 0;border-bottom:1px solid #dbdfd7}
td{text-align:right;font-variant-numeric:tabular-nums}p{line-height:1.5}
</style><small>ASANKA DELIGHT / ALL TIME</small><h1>Telephone orders</h1>
<p>Completion counts locally confirmed orders. Rates are fractions of all calls.
Turn time spans speech segmentation to synthesized audio. Kitchen delivery requires a separate check.</p>"""
        + f"<table>{rows(data)}</table><h2>Calls by language</h2><table>{rows(langs)}</table></html>",
        headers={"Cache-Control": "no-store"},
    )
