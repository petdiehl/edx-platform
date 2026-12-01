"""FastAPI application exposing registry-approved metallurgical calculations."""

import os
from datetime import datetime, timezone
from uuid import uuid4
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from edx_core.contracts.schemas import ChemicalComposition, HeatRecord
from edx_core.intelligence.industrial_decision import (
    analyze_thermal_batches,
    compare_forging_tools,
    create_industrial_receipt,
    estimate_recipe_savings,
    parse_thermal_batches,
    parse_thermal_batch_rows,
    rank_steel_candidates,
    sample_thermal_batches_csv,
    validate_austenitizing_window,
)
from edx_core.physics_engine.heat_transfer import (
    MODEL_ID as HEAT_TRANSFER_MODEL_ID,
    solve_heat_transfer_1d,
)
from edx_core.prediction_engine.orchestrator import (
    CorePredictionOrchestrator,
    PredictionOrchestrator,
)
from edx_core.validation_center.guards import DomainValidator, OutOfDomainError


class APIModel(BaseModel):
    """Request contract rejecting unexpected fields."""

    model_config = ConfigDict(extra="forbid")


class CriticalTemperatureRequest(APIModel):
    composition: ChemicalComposition
    heat_id: str = Field(default="HEAT-001", min_length=1)
    tenant_id: str = Field(default="edx-pilot", min_length=1)
    plant_id: str = Field(default="PLANTA-NAO-INFORMADA", min_length=1)
    steel_grade: str = Field(default="Custom steel", min_length=1)
    austenitizing_temp_K: float = Field(default=1123.15, gt=0.0)
    grain_size_astm: float = 8.0
    source_doc: str = Field(default="User-entered composition", min_length=1)
    input_uncertainties: dict[str, float] | None = None


class HeatTransferRequest(APIModel):
    initial_temperature_k: list[float] = Field(min_length=3)
    density_kg_m3: float
    specific_heat_j_kg_k: float
    conductivity_w_m_k: float
    dx_m: float
    dt_s: float
    steps: int = Field(ge=0)
    geometry: Literal["plate", "cylinder"]
    convection_coefficient_w_m2_k: float = 0.0
    ambient_temperature_k: float = 293.15
    emissivity: float = Field(default=0.0, ge=0.0, le=1.0)
    volumetric_heat_generation_w_m3: float = 0.0


class MartensiteTemperingRequest(APIModel):
    tenant_id: str = Field(default="edx-pilot", min_length=1)
    plant_id: str = Field(default="PLANTA-NAO-INFORMADA", min_length=1)
    temperature_k: float = Field(gt=0.0)
    martensite_start_k: float = Field(gt=0.0)
    available_austenite_fraction: float = Field(ge=0.0, le=1.0)
    tempering_temperature_k: float = Field(gt=0.0)
    tempering_duration_s: float = Field(gt=0.0)
    celsius_constant: float


class ThermalBatchAnalysisRequest(APIModel):
    tenant_id: str = Field(min_length=1)
    plant_id: str = Field(min_length=1)
    energy_price_brl_kwh: float = Field(ge=0.0)
    batches_per_month: float = Field(ge=0.0)
    minimum_hardness_hrc: float | None = None
    maximum_temperature_c: float | None = None


class SteelRankingRequest(APIModel):
    tenant_id: str = Field(min_length=1)
    plant_id: str = Field(min_length=1)
    application_id: str = Field(min_length=1)
    proposed_heat_treatment: str = Field(min_length=1)
    supply_condition: str = Field(min_length=1)
    candidates: list[dict[str, Any]] = Field(min_length=1)
    weights: dict[str, float] = Field(min_length=1)
    minimum_hardness_hrc: float
    minimum_service_temperature_c: float
    restrictions: list[str] = Field(default_factory=list)


class ForgeComparisonRequest(APIModel):
    tenant_id: str = Field(min_length=1)
    plant_id: str = Field(min_length=1)
    campaign_id: str = Field(min_length=1)
    campaign_strokes: int = Field(gt=0)
    degradation_mechanism: Literal[
        "Fadiga Térmica", "Desgaste Abrasivo", "Deformação Plástica"
    ]
    tools: list[dict[str, Any]] = Field(min_length=2)


class FailureInvestigationRequest(APIModel):
    tenant_id: str = Field(min_length=1)
    plant_id: str = Field(min_length=1)
    component_id: str = Field(min_length=1)
    component: str = Field(min_length=1)
    material: str = Field(min_length=1)
    expected_life: str = Field(min_length=1)
    obtained_life: str = Field(min_length=1)
    description: str = Field(min_length=1)
    evidence: dict[str, bool]
    hypotheses: list[dict[str, Any]] = Field(default_factory=list)


class ThermalRecipeSimulationRequest(APIModel):
    tenant_id: str = Field(min_length=1)
    plant_id: str = Field(min_length=1)
    furnace_id: str = Field(min_length=1)
    heat_id: str = Field(min_length=1)
    batch_id: str = Field(min_length=1)
    recipe_id: str = Field(min_length=1)
    steel_grade: str = Field(min_length=1)
    composition: ChemicalComposition
    austenitizing_temperature_k: float = Field(gt=0)
    soak_time_min: float = Field(gt=0)
    initial_temperature_k: list[float] = Field(min_length=3)
    density_kg_m3: float = Field(gt=0)
    specific_heat_j_kg_k: float = Field(gt=0)
    conductivity_w_m_k: float = Field(gt=0)
    dx_m: float = Field(gt=0)
    dt_s: float = Field(gt=0)
    steps: int = Field(ge=0)
    geometry: Literal["plate", "cylinder"]
    convection_coefficient_w_m2_k: float = Field(ge=0)
    ambient_temperature_k: float = Field(gt=0)
    emissivity: float = Field(ge=0, le=1)
    cooling_temperature_k: float = Field(gt=0)
    tempering_temperature_k: float = Field(gt=0)
    tempering_duration_s: float = Field(gt=0)
    celsius_constant: float
    baseline_energy_kwh: float = Field(ge=0)
    proposed_energy_kwh: float = Field(ge=0)
    energy_price_brl_kwh: float = Field(ge=0)
    batches_per_month: float = Field(ge=0)


class EngineeringApprovalRequest(APIModel):
    responsible_engineer: str = Field(min_length=3)
    professional_registration: str = Field(min_length=3)
    decision_note: str = Field(min_length=10)


class AuthorizedCalibrationDataRequest(APIModel):
    tenant_id: str = Field(min_length=1)
    plant_id: str = Field(min_length=1)
    dataset_id: str = Field(min_length=1)
    authorization_reference: str = Field(min_length=1)
    record_count: int = Field(gt=0)
    approved_by: str = Field(min_length=3)


validator = DomainValidator()
calculation_receipts: list[dict[str, Any]] = []
thermal_recommendations: dict[str, dict[str, Any]] = {}
failure_investigations: dict[str, dict[str, Any]] = {}
authorized_calibration_data: list[dict[str, Any]] = []


def _record_receipt(
    receipt: dict[str, Any],
    tenant_id: str,
    product: str,
    plant_id: str | None = None,
) -> None:
    """Attach industrial trace identifiers and add a receipt to the process-local trail."""
    snapshot = dict(receipt["input_snapshot"])
    snapshot["industrial_context"] = {
        "tenant_id": tenant_id,
        "plant_id": plant_id,
        "product": product,
    }
    calculation_receipts.append({**receipt, "input_snapshot": snapshot})
app = FastAPI(
    title="EDX Core API",
    description="Registry-governed metallurgical calculations and traceable receipts.",
    version="1.0.0",
)

configured_origins = os.getenv(
    "CORE_API_CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in configured_origins.split(",") if origin.strip()],
    allow_origin_regex=r"https://[a-zA-Z0-9-]+-\d+\.app\.github\.dev",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(OutOfDomainError)
async def out_of_domain_handler(
    _request: Request, error: OutOfDomainError
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "error": "out_of_domain",
            "detail": str(error),
            "model_id": error.model_id,
            "limit": error.limit,
            "value": error.value,
            "allowed": error.bounds,
        },
    )


@app.get("/v1/models")
def list_models() -> dict[str, Any]:
    """Return registered models with their scientific domains and availability."""
    registry = validator.registry
    return {
        "registry_version": registry["registry_version"],
        "models": [
            {
                "model_id": model_id,
                **model,
                "status": "available",
            }
            for model_id, model in registry["models"].items()
        ],
    }


@app.post("/v1/predict/critical-temperatures")
def predict_critical_temperatures(
    request: CriticalTemperatureRequest,
) -> dict[str, Any]:
    """Calculate Andrews Ac1, Ac3, and Ms with a complete provenance receipt."""
    heat = HeatRecord(
        tenant_id=request.tenant_id,
        heat_id=request.heat_id,
        steel_grade=request.steel_grade,
        composition=request.composition,
        austenitizing_temp_K=request.austenitizing_temp_K,
        grain_size_astm=request.grain_size_astm,
        source_doc=request.source_doc,
    )
    receipt = CorePredictionOrchestrator().run_critical_temperatures(
        heat,
        input_uncertainties=request.input_uncertainties,
    )
    result = receipt.model_dump(mode="json")
    _record_receipt(result, request.tenant_id, "core", request.plant_id)
    return result


@app.post("/v1/simulate/heat-transfer")
def simulate_heat_transfer(request: HeatTransferRequest) -> dict[str, Any]:
    """Run the Crank-Nicolson one-dimensional thermal solver."""
    profile = solve_heat_transfer_1d(
        request.initial_temperature_k,
        request.density_kg_m3,
        request.specific_heat_j_kg_k,
        request.conductivity_w_m_k,
        request.dx_m,
        request.dt_s,
        request.steps,
        geometry=request.geometry,
        convection_coefficient_w_m2_k=request.convection_coefficient_w_m2_k,
        ambient_temperature_k=request.ambient_temperature_k,
        emissivity=request.emissivity,
        volumetric_heat_generation_w_m3=request.volumetric_heat_generation_w_m3,
        validator=validator,
    )
    result = {"model_id": HEAT_TRANSFER_MODEL_ID, **profile}
    return result


@app.post("/v1/simulate/martensite-tempering")
def simulate_martensite_tempering(
    request: MartensiteTemperingRequest,
) -> dict[str, Any]:
    """Calculate Koistinen-Marburger fraction and Hollomon-Jaffe parameter."""
    orchestrator = PredictionOrchestrator(validator)
    martensite_receipt = orchestrator.calculate(
        "EDX-MART-KM-1959",
        temperature_k=request.temperature_k,
        martensite_start_k=request.martensite_start_k,
        available_austenite_fraction=request.available_austenite_fraction,
    )
    tempering_receipt = orchestrator.calculate(
        "EDX-TEMP-HJ-1945",
        temperature_k=request.tempering_temperature_k,
        duration_s=request.tempering_duration_s,
        celsius_constant=request.celsius_constant,
    )
    result = {
        "martensite_fraction": martensite_receipt.result_si["martensite_fraction"],
        "hollomon_jaffe_parameter": tempering_receipt.result_si[
            "hollomon_jaffe_parameter"
        ],
        "receipts": {
            "martensite": martensite_receipt.model_dump(mode="json"),
            "tempering": tempering_receipt.model_dump(mode="json"),
        },
    }
    for receipt in result["receipts"].values():
        _record_receipt(receipt, request.tenant_id, "core", request.plant_id)
    return result


@app.get("/v1/thermo/batches/sample.csv")
def download_sample_thermal_batches() -> Any:
    """Provide an explicitly synthetic, 25-lot example in the required CSV format."""
    from fastapi.responses import Response

    return Response(
        content=sample_thermal_batches_csv(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="edx-thermoai-exemplo-25-lotes.csv"'},
    )


@app.post("/v1/thermo/batches/analyze")
async def analyze_thermal_batch_upload(
    request: Request,
    tenant_id: str,
    plant_id: str,
    energy_price_brl_kwh: float = 0.72,
    batches_per_month: float = 20,
    minimum_hardness_hrc: float | None = None,
    maximum_temperature_c: float | None = None,
) -> dict[str, Any]:
    """Accept raw CSV/XLSX upload bytes and calculate lot-level baseline KPIs."""
    try:
        body = await request.body()
        media_type = request.headers.get("content-type", "").split(";", maxsplit=1)[0].strip()
        if media_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":
            from io import BytesIO
            from zipfile import BadZipFile

            try:
                from openpyxl import load_workbook
                from openpyxl.utils.exceptions import InvalidFileException
            except ImportError as error:
                raise HTTPException(
                    status_code=503,
                    detail="Suporte XLSX indisponível; instale as dependências do core-api.",
                ) from error
            try:
                workbook = load_workbook(BytesIO(body), read_only=True, data_only=True)
                worksheet = workbook.active
                row_iterator = worksheet.iter_rows(values_only=True)
                headers = next(row_iterator, None)
                if headers is None:
                    raise ValueError("Planilha sem cabeçalho.")
                batches = parse_thermal_batch_rows(headers, row_iterator)
            except (BadZipFile, InvalidFileException) as error:
                raise ValueError("Arquivo XLSX inválido ou corrompido.") from error
            finally:
                if "workbook" in locals():
                    workbook.close()
        elif media_type in {"text/csv", "text/plain", ""}:
            batches = parse_thermal_batches(body.decode("utf-8-sig"))
        else:
            raise HTTPException(status_code=415, detail="Envie CSV ou planilha XLSX.")
        analysis = analyze_thermal_batches(
            batches,
            energy_price_brl_kwh=energy_price_brl_kwh,
            batches_per_month=batches_per_month,
            minimum_hardness_hrc=minimum_hardness_hrc,
            maximum_temperature_c=maximum_temperature_c,
        )
    except (UnicodeDecodeError, ValueError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    numeric_metrics = {
        key: value
        for key, value in analysis.items()
        if isinstance(value, (int, float)) and not isinstance(value, bool)
    }
    if numeric_metrics:
        units = {
            "batch_count": "count",
            "approved_batch_count": "count",
            "rework_or_scrap_rate_percent": "%",
            "specific_energy_kwh_kg": "kWh/kg",
            "energy_cost_per_approved_kg_brl": "BRL/kg",
            "average_soak_time_min": "min",
            "total_energy_kwh": "kWh",
            "approved_mass_kg": "kg",
        }
        receipt = create_industrial_receipt(
            "EDX-THERMO-BASELINE-V1",
            input_snapshot={"tenant_id": tenant_id, "plant_id": plant_id, "batches": batches},
            result_value_si=numeric_metrics,
            result_unit_si={key: units[key] for key in numeric_metrics},
            assumptions=["Métricas calculadas sobre os dados CSV recebidos."],
            validator=validator,
        )
        _record_receipt(receipt.model_dump(mode="json"), tenant_id, "thermo", plant_id)
    return {
        "tenant_id": tenant_id,
        "plant_id": plant_id,
        "analysis": analysis,
        "batches": batches,
        "data_classification": "customer-provided operational data",
    }


@app.post("/v1/thermo/recipes/simulate")
def simulate_thermal_recipe(
    request: ThermalRecipeSimulationRequest,
) -> dict[str, Any]:
    """Evaluate a proposed recipe only with registered models and return an approval-gated record."""
    prediction = PredictionOrchestrator(validator)
    critical = prediction.calculate(
        "EDX-CRIT-ANDREWS-1965", composition=request.composition
    )
    try:
        validate_austenitizing_window(
            request.austenitizing_temperature_k,
            critical.result_si["Ac3"],
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if request.cooling_temperature_k >= critical.result_si["Ms"]:
        raise HTTPException(
            status_code=422,
            detail="Temperatura de resfriamento deve ser inferior a Ms calculada.",
        )
    martensite = prediction.calculate(
        "EDX-MART-KM-1959",
        temperature_k=request.cooling_temperature_k,
        martensite_start_k=critical.result_si["Ms"],
        available_austenite_fraction=1.0,
    )
    tempering = prediction.calculate(
        "EDX-TEMP-HJ-1945",
        temperature_k=request.tempering_temperature_k,
        duration_s=request.tempering_duration_s,
        celsius_constant=request.celsius_constant,
    )
    profile = solve_heat_transfer_1d(
        request.initial_temperature_k,
        request.density_kg_m3,
        request.specific_heat_j_kg_k,
        request.conductivity_w_m_k,
        request.dx_m,
        request.dt_s,
        request.steps,
        geometry=request.geometry,
        convection_coefficient_w_m2_k=request.convection_coefficient_w_m2_k,
        ambient_temperature_k=request.ambient_temperature_k,
        emissivity=request.emissivity,
        validator=validator,
    )
    heat_receipt = prediction.calculate(
        HEAT_TRANSFER_MODEL_ID,
        initial_temperature_k=request.initial_temperature_k,
        density_kg_m3=request.density_kg_m3,
        specific_heat_j_kg_k=request.specific_heat_j_kg_k,
        conductivity_w_m_k=request.conductivity_w_m_k,
        dx_m=request.dx_m,
        dt_s=request.dt_s,
        steps=request.steps,
        geometry=request.geometry,
        convection_coefficient_w_m2_k=request.convection_coefficient_w_m2_k,
        ambient_temperature_k=request.ambient_temperature_k,
        emissivity=request.emissivity,
    )
    receipts = [critical, martensite, tempering, heat_receipt]
    tagged_receipts = []
    for receipt in receipts:
        body = receipt.model_dump(mode="json")
        snapshot = dict(body["input_snapshot"])
        snapshot["industrial_context"] = {
            "tenant_id": request.tenant_id,
            "plant_id": request.plant_id,
            "product": "thermo",
            "furnace_id": request.furnace_id,
            "heat_id": request.heat_id,
            "batch_id": request.batch_id,
            "recipe_id": request.recipe_id,
            "steel_grade": request.steel_grade,
            "austenitizing_temperature_k": request.austenitizing_temperature_k,
            "soak_time_min": request.soak_time_min,
        }
        tagged_receipts.append({**body, "input_snapshot": snapshot})
        calculation_receipts.append(tagged_receipts[-1])
    try:
        savings = estimate_recipe_savings(
            request.baseline_energy_kwh,
            request.proposed_energy_kwh,
            request.energy_price_brl_kwh,
            request.batches_per_month,
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    recommendation_id = str(uuid4())
    recommendation = {
        "recommendation_id": recommendation_id,
        "tenant_id": request.tenant_id,
        "plant_id": request.plant_id,
        "furnace_id": request.furnace_id,
        "heat_id": request.heat_id,
        "batch_id": request.batch_id,
        "recipe_id": request.recipe_id,
        "domain_status": "in_domain",
        "safety_status": "pending_engineering_approval",
        "projected_savings": savings,
        "thermal_profile": profile,
        "results": {
            "critical_temperatures_k": critical.model_dump(mode="json")["result_value_si"],
            "martensite_fraction": martensite.result_si["martensite_fraction"],
            "hollomon_jaffe_parameter": tempering.result_si["hollomon_jaffe_parameter"],
        },
        "calculation_receipts": tagged_receipts,
        "assumptions": [
            "Economia projetada calculada a partir das energias baseline/proposta informadas; não é otimização automática.",
            "Perfil 1D não substitui instrumentação nem validação experimental no forno.",
            "A simulação não altera CLP, receita de produção ou parâmetros de equipamento.",
        ],
    }
    savings_receipt = create_industrial_receipt(
        "EDX-THERMO-BASELINE-V1",
        input_snapshot={
            "tenant_id": request.tenant_id,
            "plant_id": request.plant_id,
            "furnace_id": request.furnace_id,
            "heat_id": request.heat_id,
            "batch_id": request.batch_id,
            "recipe_id": request.recipe_id,
            "baseline_energy_kwh": request.baseline_energy_kwh,
            "proposed_energy_kwh": request.proposed_energy_kwh,
            "energy_price_brl_kwh": request.energy_price_brl_kwh,
            "batches_per_month": request.batches_per_month,
        },
        result_value_si=savings,
        result_unit_si={key: "BRL" for key in savings},
        assumptions=[
            "Projeção usa energia proposta fornecida, não resulta de otimizador automático."
        ],
        validator=validator,
    )
    savings_receipt_json = savings_receipt.model_dump(mode="json")
    _record_receipt(
        savings_receipt_json, request.tenant_id, "thermo", request.plant_id
    )
    tagged_savings_receipt = dict(savings_receipt_json)
    tagged_savings_snapshot = dict(tagged_savings_receipt["input_snapshot"])
    tagged_savings_snapshot["industrial_context"] = {
        "tenant_id": request.tenant_id,
        "plant_id": request.plant_id,
        "product": "thermo",
        "furnace_id": request.furnace_id,
        "heat_id": request.heat_id,
        "batch_id": request.batch_id,
        "recipe_id": request.recipe_id,
    }
    tagged_savings_receipt["input_snapshot"] = tagged_savings_snapshot
    recommendation["calculation_receipts"].append(tagged_savings_receipt)
    thermal_recommendations[recommendation_id] = recommendation
    return recommendation


@app.post("/v1/thermo/recommendations/{recommendation_id}/approve")
def approve_thermal_recommendation(
    recommendation_id: str,
    request: EngineeringApprovalRequest,
) -> dict[str, Any]:
    """Record the accountable engineering sign-off without writing to a PLC."""
    recommendation = thermal_recommendations.get(recommendation_id)
    if recommendation is None:
        raise HTTPException(status_code=404, detail="Recomendação não encontrada.")
    if recommendation["domain_status"] != "in_domain":
        raise HTTPException(status_code=409, detail="Recomendação fora do domínio bloqueada.")
    if recommendation["safety_status"] == "approved_by_engineering":
        raise HTTPException(status_code=409, detail="Recomendação já aprovada.")
    recommendation["safety_status"] = "approved_by_engineering"
    recommendation["engineering_approval"] = {
        **request.model_dump(),
        "approved_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    recommendation["release_scope"] = (
        "Aprovação registrada para revisão controlada; nenhuma alteração é enviada ao CLP."
    )
    return recommendation


@app.post("/v1/steel/rank")
def rank_steel(request: SteelRankingRequest) -> dict[str, Any]:
    """Apply mandatory material filters before weighted scoring in edx-core."""
    try:
        ranking = rank_steel_candidates(
            request.candidates,
            weights=request.weights,
            minimum_hardness_hrc=request.minimum_hardness_hrc,
            minimum_service_temperature_c=request.minimum_service_temperature_c,
            restrictions=request.restrictions,
        )
    except (TypeError, ValueError, KeyError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    score_results = {
        f"{item['material_id']}_score": item["score"]
        for item in ranking
        if item.get("score") is not None
    }
    if not score_results:
        score_results = {"rankable_candidate_count": 0.0}
    score_receipt = create_industrial_receipt(
        "EDX-STEEL-MCDM-V1",
        input_snapshot=request.model_dump(mode="json"),
        result_value_si=score_results,
        result_unit_si={key: "dimensionless" for key in score_results},
        assumptions=["Ranking comparativo limitado aos candidatos submetidos."],
        validator=validator,
    )
    _record_receipt(
        score_receipt.model_dump(mode="json"),
        request.tenant_id,
        "steel",
        request.plant_id,
    )
    return {
        "tenant_id": request.tenant_id,
        "plant_id": request.plant_id,
        "application_id": request.application_id,
        "ranking": ranking,
        "requirements": {
            "minimum_hardness_hrc": request.minimum_hardness_hrc,
            "minimum_service_temperature_c": request.minimum_service_temperature_c,
            "proposed_heat_treatment": request.proposed_heat_treatment,
            "supply_condition": request.supply_condition,
            "restrictions": request.restrictions,
        },
        "safety_status": "engineering_validation_required",
        "calculation_receipt": score_receipt.model_dump(mode="json"),
    }


@app.post("/v1/forge/compare")
def compare_forge_tools(request: ForgeComparisonRequest) -> dict[str, Any]:
    """Compare forging campaigns with traceable Archard inputs."""
    try:
        comparison = compare_forging_tools(
            request.tools,
            campaign_strokes=request.campaign_strokes,
            degradation_mechanism=request.degradation_mechanism,
        )
    except (TypeError, ValueError, KeyError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    wear_results = {
        f"{item['tool_id']}_life_strokes": float(item["estimated_life_strokes"])
        for item in comparison
    }
    wear_results.update({
        f"{item['tool_id']}_cost_per_stroke_brl": item["cost_per_stroke_brl"]
        for item in comparison
    })
    wear_receipt = create_industrial_receipt(
        "EDX-FORGE-ARCHARD-1953",
        input_snapshot=request.model_dump(mode="json"),
        result_value_si=wear_results,
        result_unit_si={
            key: "stroke" if key.endswith("_life_strokes") else "BRL/stroke"
            for key in wear_results
        },
        assumptions=["Entradas Archard e retenção de dureza são fornecidas pelo solicitante."],
        validator=validator,
    )
    _record_receipt(
        wear_receipt.model_dump(mode="json"),
        request.tenant_id,
        "forge",
        request.plant_id,
    )
    return {
        "tenant_id": request.tenant_id,
        "plant_id": request.plant_id,
        "campaign_id": request.campaign_id,
        "tools": comparison,
        "safety_status": "engineering_validation_required",
        "calculation_receipt": wear_receipt.model_dump(mode="json"),
    }


@app.post("/v1/failure/investigations")
def register_failure_investigation(
    request: FailureInvestigationRequest,
) -> dict[str, Any]:
    """Record an evidence checklist and reviewable, explicitly non-conclusive hypotheses."""
    required_evidence = (
        "Certificado de Corrida",
        "Perfil de Dureza",
        "Metalografia",
        "Fractografia",
        "Gráfico de Tratamento Térmico",
    )
    missing = [item for item in required_evidence if not request.evidence.get(item, False)]
    investigation_id = str(uuid4())
    record = {
        **request.model_dump(),
        "investigation_id": investigation_id,
        "missing_evidence": missing,
        "status": (
            "Inconclusivo — Ensaios Pendentes" if missing
            else "Aguardando revisão técnica"
        ),
        "technical_opinion": {
            "review_status": "pending",
            "statement": (
                "Hipóteses para revisão; não constituem determinação de causa raiz."
            ),
            "hypotheses": request.hypotheses,
        },
    }
    report_receipt = create_industrial_receipt(
        "EDX-FAILURE-RCA-V1",
        input_snapshot={
            "tenant_id": record["tenant_id"],
            "plant_id": record["plant_id"],
            "investigation_id": investigation_id,
            "evidence": record["evidence"],
            "hypotheses": record["hypotheses"],
        },
        result_value_si={
            "evidence_items_received": float(len(required_evidence) - len(missing)),
            "hypothesis_count": float(len(request.hypotheses)),
        },
        result_unit_si={
            "evidence_items_received": "count",
            "hypothesis_count": "count",
        },
        assumptions=["Recibo documenta estrutura da investigação, não determina causa raiz."],
        validator=validator,
    )
    record["calculation_receipt"] = report_receipt.model_dump(mode="json")
    _record_receipt(
        record["calculation_receipt"],
        request.tenant_id,
        "failure",
        request.plant_id,
    )
    failure_investigations[investigation_id] = record
    return record


@app.get("/v1/failure/investigations")
def list_failure_investigations(
    tenant_id: str, plant_id: str | None = None
) -> dict[str, Any]:
    """List failure reports in the requested tenant."""
    return {
        "investigations": [
            record for record in failure_investigations.values()
            if record["tenant_id"] == tenant_id
            and (plant_id is None or record["plant_id"] == plant_id)
        ]
    }


@app.get("/v1/governance/receipts")
def list_calculation_receipts(
    tenant_id: str | None = None, plant_id: str | None = None
) -> dict[str, Any]:
    """Expose the process-local receipt history, optionally filtered by tenant."""
    filtered = [
        receipt for receipt in calculation_receipts
        if tenant_id is None
        or receipt.get("input_snapshot", {}).get("industrial_context", {}).get("tenant_id") == tenant_id
        or receipt.get("input_snapshot", {}).get("heat_record", {}).get("tenant_id") == tenant_id
    ]
    if plant_id is not None:
        filtered = [
            receipt for receipt in filtered
            if receipt.get("input_snapshot", {}).get("industrial_context", {}).get("plant_id") == plant_id
        ]
    return {"receipts": filtered, "storage": "process-local; not durable"}


@app.post("/v1/governance/calibration-data")
def authorize_calibration_data(
    request: AuthorizedCalibrationDataRequest,
) -> dict[str, Any]:
    """Record a dataset as explicitly authorized for future calibration review."""
    record = request.model_dump()
    record["status"] = "authorized_for_review"
    authorized_calibration_data.append(record)
    return record


@app.get("/v1/governance/calibration-data")
def list_authorized_calibration_data(
    tenant_id: str | None = None, plant_id: str | None = None
) -> dict[str, Any]:
    """List data marked authorized for calibration review."""
    return {
        "datasets": [
            record for record in authorized_calibration_data
            if tenant_id is None or record["tenant_id"] == tenant_id
            if plant_id is None or record["plant_id"] == plant_id
        ],
        "storage": "process-local; not durable",
    }
