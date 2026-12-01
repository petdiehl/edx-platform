"""Integration tests for the public REST API."""

import csv
from io import BytesIO, StringIO

import pytest
from fastapi.testclient import TestClient

from core_api.main import app


client = TestClient(app)


def test_model_catalog_exposes_registered_domains() -> None:
    response = client.get("/v1/models")

    assert response.status_code == 200
    models = response.json()["models"]
    critical = next(
        model for model in models if model["model_id"] == "EDX-CRIT-ANDREWS-1965"
    )
    assert critical["status"] == "available"
    assert critical["valid_domain"]["composition_mass_percent"]["Cr"] == [0.0, 3.0]


def test_api_allows_portal_origin_through_cors() -> None:
    response = client.options(
        "/v1/models",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_critical_temperature_prediction_returns_traceable_receipt() -> None:
    response = client.post(
        "/v1/predict/critical-temperatures",
        json={
            "heat_id": "CORRIDA-API-001",
            "steel_grade": "AISI 4140",
            "composition": {"C": 0.42, "Mn": 0.75, "Si": 0.25, "Cr": 1.05, "Mo": 0.2},
        },
    )

    assert response.status_code == 200
    receipt = response.json()
    assert receipt["input_snapshot"]["heat_record"]["heat_id"] == "CORRIDA-API-001"
    assert set(receipt["result_value_si"]) == {"Ac1", "Ac3", "Ms"}
    assert set(receipt["confidence_interval_95"]) == {"Ac1", "Ac3", "Ms"}


def test_out_of_domain_composition_returns_structured_422() -> None:
    response = client.post(
        "/v1/predict/critical-temperatures",
        json={"composition": {"C": 0.4, "Cr": 5.0}},
    )

    assert response.status_code == 422
    detail = response.json()
    assert detail["error"] == "out_of_domain"
    assert detail["limit"] == "composition_mass_percent.Cr"
    assert detail["value"] == 5.0
    assert detail["allowed"] == [0.0, 3.0]


def test_heat_transfer_and_martensite_endpoints_return_calculation_results() -> None:
    thermal = client.post(
        "/v1/simulate/heat-transfer",
        json={
            "initial_temperature_k": [900.0] * 5,
            "density_kg_m3": 7800.0,
            "specific_heat_j_kg_k": 500.0,
            "conductivity_w_m_k": 35.0,
            "dx_m": 0.01,
            "dt_s": 1.0,
            "steps": 2,
            "geometry": "plate",
            "ambient_temperature_k": 400.0,
            "convection_coefficient_w_m2_k": 10.0,
        },
    )
    transformation = client.post(
        "/v1/simulate/martensite-tempering",
        json={
            "temperature_k": 500.0,
            "martensite_start_k": 700.0,
            "available_austenite_fraction": 1.0,
            "tempering_temperature_k": 773.15,
            "tempering_duration_s": 3600.0,
            "celsius_constant": 20.0,
        },
    )

    assert thermal.status_code == 200
    assert len(thermal.json()["surface_temperature_k"]) == 3
    assert len(thermal.json()["core_temperature_k"]) == 3
    assert transformation.status_code == 200
    assert 0.0 < transformation.json()["martensite_fraction"] < 1.0
    assert transformation.json()["receipts"]["martensite"]["confidence_interval_95"]


def test_thermo_sample_upload_analyzes_25_lots_with_tenant_scope() -> None:
    sample = client.get("/v1/thermo/batches/sample.csv")
    response = client.post(
        "/v1/thermo/batches/analyze",
        params={
            "tenant_id": "TENANT-THERMO-TEST",
            "plant_id": "PLANT-THERMO-TEST",
            "energy_price_brl_kwh": 0.72,
            "batches_per_month": 20,
        },
        content=sample.content,
        headers={"Content-Type": "text/csv"},
    )

    assert sample.status_code == 200
    assert response.status_code == 200
    assert response.json()["tenant_id"] == "TENANT-THERMO-TEST"
    assert response.json()["analysis"]["batch_count"] == 25
    assert len(response.json()["batches"]) == 25


def test_steel_ranking_returns_unknown_properties_and_receipt() -> None:
    response = client.post(
        "/v1/steel/rank",
        json={
            "tenant_id": "TENANT-STEEL-TEST",
            "plant_id": "PLANT-STEEL-TEST",
            "application_id": "DIE-01",
            "proposed_heat_treatment": "Têmpera e revenimento a qualificar",
            "supply_condition": "Recozido esferoidizado",
            "candidates": [
                {
                    "material_id": "STEEL-A",
                    "hardness_hrc": 50,
                    "service_temperature_c": 450,
                    "piece_mass_kg": 2,
                    "toughness_mpa_m05": 80,
                }
            ],
            "weights": {"toughness_mpa_m05": 1, "cost_brl_kg": 1},
            "minimum_hardness_hrc": 45,
            "minimum_service_temperature_c": 400,
        },
    )

    assert response.status_code == 200
    result = response.json()
    assert result["ranking"][0]["unknown_properties"] == ["cost_brl_kg"]
    assert result["ranking"][0]["score"] is None
    assert result["calculation_receipt"]["model_id"] == "EDX-STEEL-MCDM-V1"


def test_thermo_accepts_xlsx_upload() -> None:
    Workbook = pytest.importorskip("openpyxl").Workbook
    sample = client.get("/v1/thermo/batches/sample.csv").text
    workbook = Workbook()
    worksheet = workbook.active
    for row in csv.reader(StringIO(sample)):
        worksheet.append(row)
    content = BytesIO()
    workbook.save(content)

    response = client.post(
        "/v1/thermo/batches/analyze",
        params={"tenant_id": "TENANT-XLSX-TEST", "plant_id": "PLANT-XLSX-TEST"},
        content=content.getvalue(),
        headers={
            "Content-Type": (
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )
        },
    )

    assert response.status_code == 200
    assert response.json()["analysis"]["batch_count"] == 25
    assert response.json()["analysis"]["batch_metrics"][0]["specific_energy_kwh_kg"] > 0


def test_forge_comparator_requires_measured_hardness_and_emits_receipt() -> None:
    tool = {
        "tool_id": "MATRIZ-A",
        "material": "H13",
        "hardness_hrc": 48,
        "hardness_pa": 5_000_000_000,
        "tool_cost_brl": 1000,
        "billet_temperature_c": 1100,
        "archard_coefficient": 1e-8,
        "normal_load_n": 1000,
        "sliding_distance_per_stroke_m": 1e-4,
        "allowable_wear_volume_m3": 1e-5,
        "hot_hardness_retention": 0.8,
    }
    response = client.post(
        "/v1/forge/compare",
        json={
            "tenant_id": "TENANT-FORGE-TEST",
            "plant_id": "PLANT-FORGE-TEST",
            "campaign_id": "CAMPAIGN-01",
            "campaign_strokes": 10000,
            "degradation_mechanism": "Desgaste Abrasivo",
            "tools": [tool, {**tool, "tool_id": "MATRIZ-B", "tool_cost_brl": 1200}],
        },
    )

    assert response.status_code == 200
    assert response.json()["tools"][0]["estimated_life_strokes"] > 0
    assert response.json()["calculation_receipt"]["model_id"] == "EDX-FORGE-ARCHARD-1953"


def test_failure_report_stays_inconclusive_until_required_evidence_exists() -> None:
    response = client.post(
        "/v1/failure/investigations",
        json={
            "tenant_id": "TENANT-FAILURE-TEST",
            "plant_id": "PLANT-FAILURE-TEST",
            "component_id": "MATRIX-08",
            "component": "Matriz",
            "material": "H13",
            "expected_life": "50000 golpes",
            "obtained_life": "28000 golpes",
            "description": "Trinca térmica observada após campanha.",
            "evidence": {"Certificado de Corrida": True},
            "hypotheses": [{"type": "Fadiga Térmica"}],
        },
    )

    assert response.status_code == 200
    report = response.json()
    assert report["status"] == "Inconclusivo — Ensaios Pendentes"
    assert len(report["missing_evidence"]) == 4
    assert report["calculation_receipt"]["model_id"] == "EDX-FAILURE-RCA-V1"


def test_recipe_recommendation_requires_and_records_engineering_approval() -> None:
    request_data = {
        "tenant_id": "TENANT-APPROVAL-TEST",
        "plant_id": "PLANT-APPROVAL-TEST",
        "furnace_id": "FORNO-01",
        "heat_id": "HEAT-01",
        "batch_id": "BATCH-01",
        "recipe_id": "QT-4140-A",
        "steel_grade": "AISI 4140",
        "composition": {"C": 0.42, "Mn": 0.75, "Si": 0.25, "Cr": 1.05, "Mo": 0.2},
        "austenitizing_temperature_k": 1123.15,
        "soak_time_min": 90,
        "initial_temperature_k": [1123.15] * 5,
        "density_kg_m3": 7800,
        "specific_heat_j_kg_k": 500,
        "conductivity_w_m_k": 35,
        "dx_m": 0.01,
        "dt_s": 1,
        "steps": 2,
        "geometry": "plate",
        "convection_coefficient_w_m2_k": 10,
        "ambient_temperature_k": 400,
        "emissivity": 0,
        "cooling_temperature_k": 473.15,
        "tempering_temperature_k": 773.15,
        "tempering_duration_s": 3600,
        "celsius_constant": 20,
        "baseline_energy_kwh": 600,
        "proposed_energy_kwh": 550,
        "energy_price_brl_kwh": 0.72,
        "batches_per_month": 20,
    }
    simulated = client.post("/v1/thermo/recipes/simulate", json=request_data)

    assert simulated.status_code == 200
    blocked = client.post(
        "/v1/thermo/recipes/simulate",
        json={**request_data, "austenitizing_temperature_k": 700},
    )
    assert blocked.status_code == 422
    assert "Ac3" in blocked.json()["detail"]
    recommendation = simulated.json()
    assert recommendation["safety_status"] == "pending_engineering_approval"
    assert len(recommendation["calculation_receipts"]) == 5
    approval = client.post(
        f"/v1/thermo/recommendations/{recommendation['recommendation_id']}/approve",
        json={
            "responsible_engineer": "Engenheiro de Processo",
            "professional_registration": "CREA-12345",
            "decision_note": "Revisão documental concluída antes de teste acompanhado.",
        },
    )
    assert approval.status_code == 200
    assert approval.json()["engineering_approval"]["professional_registration"] == "CREA-12345"
    assert "nenhuma alteração" in approval.json()["release_scope"]
