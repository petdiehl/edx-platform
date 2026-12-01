import pytest

from edx_core.intelligence.industrial_decision import (
    analyze_thermal_batches,
    compare_forging_tools,
    estimate_recipe_savings,
    parse_thermal_batches,
    parse_thermal_batch_rows,
    rank_steel_candidates,
    sample_thermal_batches_csv,
)


def test_sample_csv_has_25_parseable_lots_and_baseline_metrics() -> None:
    batches = parse_thermal_batches(sample_thermal_batches_csv())

    assert len(batches) == 25
    result = analyze_thermal_batches(
        batches, energy_price_brl_kwh=0.72, batches_per_month=20
    )
    assert result["batch_count"] == 25
    assert result["approved_batch_count"] == 23
    assert result["energy_cost_per_approved_kg_brl"] > 0
    assert result["rework_or_scrap_rate_percent"] == 8
    assert result["batch_metrics"][0]["specific_energy_kwh_kg"] > 0


def test_spreadsheet_row_adapter_uses_same_thermal_contract() -> None:
    headers = [
        "Lote", "Forno", "Receita", "Aço", "Massa_kg",
        "Temp_Aust_C", "Tempo_Patamar_min", "Consumo_kWh",
        "Dureza_Medida_HRC", "Status_Qualidade",
    ]
    rows = [["HT-01", "FORNO-01", "QT-A", "AISI 4140", 400, 850, 90, 500, 35, "Aprovado"]]

    parsed = parse_thermal_batch_rows(headers, rows)

    assert parsed[0]["batch_id"] == "HT-01"
    assert parsed[0]["measured_hardness_hrc"] == 35


def test_steel_ranking_keeps_unknowns_visible_and_filters_requirements() -> None:
    candidates = [
        {
            "material_id": "STEEL-A",
            "hardness_hrc": 50,
            "service_temperature_c": 450,
            "piece_mass_kg": 2,
            "toughness_mpa_m05": 80,
        },
        {
            "material_id": "STEEL-B",
            "hardness_hrc": 40,
            "service_temperature_c": 450,
            "piece_mass_kg": 2,
            "toughness_mpa_m05": 60,
        },
    ]

    result = rank_steel_candidates(
        candidates,
        weights={"toughness_mpa_m05": 1, "cost_brl_kg": 1},
        minimum_hardness_hrc=45,
        minimum_service_temperature_c=400,
    )

    assert len(result) == 2
    assert result[0]["material_id"] == "STEEL-A"
    assert result[0]["unknown_properties"] == ["cost_brl_kg"]
    assert result[0]["score"] is None
    assert result[1]["eligible"] is False


def test_archard_estimate_requires_measured_hardness_in_pa() -> None:
    tool = {
        "tool_id": "DIE-A",
        "material": "H13",
        "hardness_hrc": 48,
        "tool_cost_brl": 1000,
        "billet_temperature_c": 1100,
        "archard_coefficient": 1e-8,
        "normal_load_n": 1000,
        "sliding_distance_per_stroke_m": 1e-4,
        "allowable_wear_volume_m3": 1e-5,
        "hot_hardness_retention": 0.8,
    }

    with pytest.raises(ValueError, match="hardness_pa medida"):
        compare_forging_tools(
            [tool, {**tool, "tool_id": "DIE-B"}],
            campaign_strokes=10000,
            degradation_mechanism="Desgaste Abrasivo",
        )


def test_recipe_savings_are_based_on_explicit_energy_inputs() -> None:
    result = estimate_recipe_savings(600, 550, 0.72, 20)

    assert result == {
        "projected_savings_brl_month": 720.0,
        "projected_savings_brl_year": 8640.0,
    }
