from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import CurrentContext, get_current_context, require_role
from app.models.entities import Anomaly, LeakageFinding, Recommendation, SavedScenario
from app.schemas.api import ForecastRequest, ScenarioCreate, SimulationParams, StatusUpdateRequest
from app.services.analytics_service import get_active_dataset
from app.services.anomaly_service import get_anomalies_report, run_anomaly_scan
from app.services.audit_service import log_audit
from app.services.forecast_service import get_latest_forecast, train_and_forecast
from app.services.leakage_service import get_leakage_report, run_leakage_scan
from app.services.recommendation_service import generate_recommendations, list_recommendations
from app.services.simulator_service import compute_simulation

router = APIRouter(tags=["Intelligence, Forecasting & Simulation"])


# --- Revenue Leakage ---
@router.get("/leakage")
def leakage_list(
    dataset_id: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = get_active_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return {"empty": True, "state": "no_dataset", "summary": {}, "by_category": [], "findings": []}
    return get_leakage_report(db, ctx.workspace_id, ds)


@router.post("/leakage/scan")
def leakage_scan(
    dataset_id: Optional[str] = None,
    ctx: CurrentContext = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
):
    ds = get_active_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="No active dataset.")
    res = run_leakage_scan(db, ctx.workspace_id, ds.id)
    log_audit(db, ctx.workspace_id, "leakage.scanned", ctx.user_id, ctx.user.email, "dataset", ds.id, res)
    db.commit()
    return get_leakage_report(db, ctx.workspace_id, ds)


@router.patch("/leakage/{finding_id}")
def update_leakage_status(
    finding_id: str,
    payload: StatusUpdateRequest,
    ctx: CurrentContext = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
):
    if payload.status not in ("open", "investigating", "resolved"):
        raise HTTPException(status_code=400, detail="Invalid status.")
    row = db.query(LeakageFinding).filter(LeakageFinding.id == finding_id, LeakageFinding.workspace_id == ctx.workspace_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Finding not found.")
    row.status = payload.status
    log_audit(db, ctx.workspace_id, "leakage.status_updated", ctx.user_id, ctx.user.email, "leakage", row.id, {"status": payload.status})
    db.commit()
    return {"id": row.id, "status": row.status}


# --- Anomalies ---
@router.get("/anomalies")
def anomalies_list(
    dataset_id: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = get_active_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return {"empty": True, "state": "no_dataset", "summary": {}, "by_domain": [], "by_method": [], "anomalies": [], "disclaimer": ""}
    return get_anomalies_report(db, ctx.workspace_id, ds)


@router.post("/anomalies/scan")
def anomalies_scan(
    dataset_id: Optional[str] = None,
    ctx: CurrentContext = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
):
    ds = get_active_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="No active dataset.")
    res = run_anomaly_scan(db, ctx.workspace_id, ds.id)
    log_audit(db, ctx.workspace_id, "anomalies.scanned", ctx.user_id, ctx.user.email, "dataset", ds.id, res)
    db.commit()
    return get_anomalies_report(db, ctx.workspace_id, ds)


@router.patch("/anomalies/{anomaly_id}")
def update_anomaly_status(
    anomaly_id: str,
    payload: StatusUpdateRequest,
    ctx: CurrentContext = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
):
    if payload.status not in ("open", "reviewed", "resolved"):
        raise HTTPException(status_code=400, detail="Invalid status.")
    row = db.query(Anomaly).filter(Anomaly.id == anomaly_id, Anomaly.workspace_id == ctx.workspace_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Anomaly not found.")
    row.status = payload.status
    log_audit(db, ctx.workspace_id, "anomaly.status_updated", ctx.user_id, ctx.user.email, "anomaly", row.id, {"status": payload.status})
    db.commit()
    return {"id": row.id, "status": row.status}


# --- Forecasting ---
@router.get("/forecasting/latest")
def forecast_latest(
    dataset_id: Optional[str] = None,
    target: str = Query("revenue", pattern="^(revenue|orders)$"),
    horizon_days: int = Query(90, ge=7, le=365),
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = get_active_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return {"empty": True, "state": "no_dataset", "error": "No active dataset. Import a dated business dataset to enable forecasting."}
    return get_latest_forecast(db, ctx.workspace_id, ds, target=target, horizon_days=horizon_days)


@router.post("/forecasting/train")
def forecast_train(
    payload: ForecastRequest,
    ctx: CurrentContext = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
):
    ds = get_active_dataset(db, ctx.workspace_id, payload.dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="No active dataset.")
    res = train_and_forecast(db, ctx.workspace_id, ds, target=payload.target, horizon_days=payload.horizon_days)
    if "error" not in res:
        log_audit(db, ctx.workspace_id, "forecast.trained", ctx.user_id, ctx.user.email, "forecast", res["run_id"], {"model": res["selected_model"], "horizon": payload.horizon_days})
        db.commit()
    return res


# --- Simulator & Scenarios ---
@router.post("/scenarios/simulate")
def simulate_what_if(
    payload: SimulationParams,
    dataset_id: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = get_active_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="No active dataset.")
    return compute_simulation(db, ctx.workspace_id, ds.id, payload)


@router.get("/scenarios")
def list_scenarios(
    dataset_id: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = get_active_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return []
    rows = (
        db.query(SavedScenario)
        .filter(SavedScenario.workspace_id == ctx.workspace_id, SavedScenario.dataset_id == ds.id)
        .order_by(SavedScenario.created_at.desc())
        .all()
    )
    return [
        {
            "id": r.id,
            "name": r.name,
            "scenario_type": r.scenario_type,
            "description": r.description,
            "parameters": r.parameters,
            "results": r.results,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/scenarios", status_code=201)
def create_scenario(
    payload: ScenarioCreate,
    dataset_id: Optional[str] = None,
    ctx: CurrentContext = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
):
    ds = get_active_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="No active dataset.")
    res = compute_simulation(db, ctx.workspace_id, ds.id, payload.parameters)
    sc = SavedScenario(
        workspace_id=ctx.workspace_id,
        dataset_id=ds.id,
        name=payload.name.strip(),
        scenario_type=payload.scenario_type,
        description=payload.description.strip(),
        parameters=payload.parameters.model_dump(),
        results=res,
        created_by=ctx.user_id,
    )
    db.add(sc)
    log_audit(db, ctx.workspace_id, "scenario.created", ctx.user_id, ctx.user.email, "scenario", sc.name)
    db.commit()
    db.refresh(sc)
    return {
        "id": sc.id,
        "name": sc.name,
        "scenario_type": sc.scenario_type,
        "description": sc.description,
        "parameters": sc.parameters,
        "results": sc.results,
        "created_at": sc.created_at.isoformat(),
    }


@router.delete("/scenarios/{scenario_id}")
def delete_scenario(
    scenario_id: str,
    ctx: CurrentContext = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
):
    sc = db.query(SavedScenario).filter(SavedScenario.id == scenario_id, SavedScenario.workspace_id == ctx.workspace_id).first()
    if not sc:
        raise HTTPException(status_code=404, detail="Scenario not found.")
    db.delete(sc)
    db.commit()
    return {"message": "Scenario deleted."}


# --- Recommendations ---
@router.get("/recommendations")
def recommendations_get(
    dataset_id: Optional[str] = None,
    ctx: CurrentContext = Depends(get_current_context),
    db: Session = Depends(get_db),
):
    ds = get_active_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        return []
    return list_recommendations(db, ctx.workspace_id, ds.id)


@router.post("/recommendations/refresh")
def recommendations_refresh(
    dataset_id: Optional[str] = None,
    ctx: CurrentContext = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
):
    ds = get_active_dataset(db, ctx.workspace_id, dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="No active dataset.")
    generate_recommendations(db, ctx.workspace_id, ds.id)
    return list_recommendations(db, ctx.workspace_id, ds.id)


@router.patch("/recommendations/{rec_id}")
def update_recommendation_status(
    rec_id: str,
    payload: StatusUpdateRequest,
    ctx: CurrentContext = Depends(require_role("analyst")),
    db: Session = Depends(get_db),
):
    if payload.status not in ("active", "accepted", "dismissed"):
        raise HTTPException(status_code=400, detail="Invalid status.")
    row = db.query(Recommendation).filter(Recommendation.id == rec_id, Recommendation.workspace_id == ctx.workspace_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Recommendation not found.")
    row.status = payload.status
    db.commit()
    return {"id": row.id, "status": row.status}
