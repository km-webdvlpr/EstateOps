import json
from sqlmodel import select, Session, func
from app.db import engine
from app.models import Case, CaseStatus, KpiSnapshot

with Session(engine) as session:
    total = session.exec(select(func.count()).select_from(Case)).one()
    print(json.dumps({"total_cases": int(total)}))
    rows = session.exec(select(Case).limit(10)).all()
    out = []
    for c in rows:
        out.append({
            "case_ref": c.case_ref,
            "province": c.province,
            "city": c.city,
        })
    print(json.dumps(out, indent=2))
