"""Industrial decision-support calculations that do not bypass the scientific core."""

import csv
import io
import math
from collections.abc import Iterable, Sequence
from typing import Any

from edx_core.contracts.schemas import CalculationReceipt
from edx_core.validation_center.guards import DomainValidator


THERMAL_COLUMNS = {
    "Lote": "batch_id",
    "Forno": "furnace_id",
    "Receita": "recipe_id",
    "Aço": "steel_grade",
    "Massa_kg": "mass_kg",
    "Temp_Aust_C": "austenitizing_temperature_c",
    "Tempo_Patamar_min": "soak_time_min",
    "Consumo_kWh": "energy_kwh",
    "Dureza_Medida_HRC": "measured_hardness_hrc",
    "Status_Qualidade": "quality_status",
}
SAMPLE_BATCHES = [
    ("HT-2601", "FORNO-01", "QT-4140-A", "AISI 4140", 480, 850, 90, 612, 34, "Aprovado"),
    ("HT-2602", "FORNO-01", "QT-4140-A", "AISI 4140", 520, 850, 90, 665, 33, "Aprovado"),
    ("HT-2603", "FORNO-02", "QT-4340-B", "AISI 4340", 450, 845, 105, 598, 36, "Aprovado"),
    ("HT-2604", "FORNO-02", "QT-4340-B", "AISI 4340", 505, 845, 105, 683, 35, "Aprovado"),
    ("HT-2605", "FORNO-03", "QT-1045-C", "AISI 1045", 610, 830, 75, 710, 28, "Aprovado"),
    ("HT-2606", "FORNO-01", "QT-4140-A", "AISI 4140", 490, 850, 90, 625, 34, "Aprovado"),
    ("HT-2607", "FORNO-02", "QT-4340-B", "AISI 4340", 470, 845, 105, 630, 35, "Aprovado"),
    ("HT-2608", "FORNO-03", "QT-1045-C", "AISI 1045", 590, 830, 75, 685, 29, "Aprovado"),
    ("HT-2609", "FORNO-01", "QT-4140-A", "AISI 4140", 515, 850, 90, 662, 31, "Retrabalho"),
    ("HT-2610", "FORNO-02", "QT-4340-B", "AISI 4340", 455, 845, 105, 604, 36, "Aprovado"),
    ("HT-2611", "FORNO-03", "QT-1045-C", "AISI 1045", 620, 830, 75, 735, 28, "Aprovado"),
    ("HT-2612", "FORNO-01", "QT-4140-A", "AISI 4140", 500, 850, 90, 642, 34, "Aprovado"),
    ("HT-2613", "FORNO-02", "QT-4340-B", "AISI 4340", 485, 845, 105, 651, 35, "Aprovado"),
    ("HT-2614", "FORNO-03", "QT-1045-C", "AISI 1045", 605, 830, 75, 702, 29, "Aprovado"),
    ("HT-2615", "FORNO-01", "QT-4140-A", "AISI 4140", 475, 850, 90, 610, 33, "Aprovado"),
    ("HT-2616", "FORNO-02", "QT-4340-B", "AISI 4340", 465, 845, 105, 622, 35, "Aprovado"),
    ("HT-2617", "FORNO-03", "QT-1045-C", "AISI 1045", 580, 830, 75, 672, 28, "Aprovado"),
    ("HT-2618", "FORNO-01", "QT-4140-A", "AISI 4140", 525, 875, 120, 846, 29, "Refugo"),
    ("HT-2619", "FORNO-02", "QT-4340-B", "AISI 4340", 495, 845, 105, 666, 34, "Aprovado"),
    ("HT-2620", "FORNO-03", "QT-1045-C", "AISI 1045", 615, 830, 75, 718, 28, "Aprovado"),
    ("HT-2621", "FORNO-01", "QT-4140-A", "AISI 4140", 485, 850, 90, 618, 34, "Aprovado"),
    ("HT-2622", "FORNO-02", "QT-4340-B", "AISI 4340", 475, 845, 105, 640, 35, "Aprovado"),
    ("HT-2623", "FORNO-03", "QT-1045-C", "AISI 1045", 595, 830, 75, 693, 29, "Aprovado"),
    ("HT-2624", "FORNO-01", "QT-4140-A", "AISI 4140", 510, 850, 90, 657, 33, "Aprovado"),
    ("HT-2625", "FORNO-02", "QT-4340-B", "AISI 4340", 460, 845, 105, 609, 36, "Aprovado"),
]

_NUMERIC_BATCH_FIELDS = (
    "mass_kg",
    "austenitizing_temperature_c",
    "soak_time_min",
    "energy_kwh",
)


def parse_thermal_batches(csv_text: str) -> list[dict[str, Any]]:
    """Parse and validate the industrial lot-cycle CSV contract."""
    reader = csv.DictReader(io.StringIO(csv_text))
    if reader.fieldnames is None:
        raise ValueError("CSV sem cabeçalho.")
    return parse_thermal_batch_rows(
        reader.fieldnames,
        ([row.get(column, "") for column in reader.fieldnames] for row in reader),
    )


def parse_thermal_batch_rows(
    headers: Sequence[Any],
    rows: Iterable[Sequence[Any]],
) -> list[dict[str, Any]]:
    """Validate row-based data from CSV or spreadsheet upload adapters."""
    header_names = [str(header).strip() if header is not None else "" for header in headers]
    missing = [column for column in THERMAL_COLUMNS if column not in header_names]
    if missing:
        raise ValueError(f"Colunas obrigatórias ausentes: {', '.join(missing)}")

    batches: list[dict[str, Any]] = []
    for line_number, cells in enumerate(rows, start=2):
        if not any(value is not None and str(value).strip() for value in cells):
            continue
        source = {
            name: value
            for name, value in zip(header_names, cells, strict=False)
        }
        row: dict[str, Any] = {
            target: str(source[original]).strip() if source[original] is not None else ""
            for original, target in THERMAL_COLUMNS.items()
        }
        try:
            for field in _NUMERIC_BATCH_FIELDS:
                row[field] = float(row[field])
            hardness = row["measured_hardness_hrc"]
            row["measured_hardness_hrc"] = (
                float(hardness) if hardness not in ("", "NA", "N/A") else None
            )
        except (TypeError, ValueError) as error:
            raise ValueError(f"Valor numérico inválido na linha {line_number}.") from error
        if not all(math.isfinite(row[field]) for field in _NUMERIC_BATCH_FIELDS):
            raise ValueError(f"Valor não finito na linha {line_number}.")
        if any(row[field] <= 0 for field in ("mass_kg", "soak_time_min")):
            raise ValueError(f"Massa e tempo de patamar devem ser positivos (linha {line_number}).")
        if row["energy_kwh"] < 0:
            raise ValueError(f"Consumo não pode ser negativo (linha {line_number}).")
        if row["measured_hardness_hrc"] is not None and not math.isfinite(
            row["measured_hardness_hrc"]
        ):
            raise ValueError(f"Dureza não finita na linha {line_number}.")
        if row["measured_hardness_hrc"] is not None and not 0 <= row["measured_hardness_hrc"] <= 100:
            raise ValueError(f"Dureza fora do intervalo 0–100 HRC na linha {line_number}.")
        if not all(row[field] for field in ("batch_id", "furnace_id", "recipe_id", "steel_grade", "quality_status")):
            raise ValueError(f"Identificadores e status são obrigatórios (linha {line_number}).")
        if row["quality_status"].casefold() not in {
            "aprovado", "approved", "ok", "retrabalho", "rework", "refugo", "scrap"
        }:
            raise ValueError(f"Status de qualidade desconhecido na linha {line_number}.")
        batches.append(row)
    if not batches:
        raise ValueError("O CSV deve conter pelo menos um lote.")
    return batches


def sample_thermal_batches_csv() -> str:
    """Return a clearly synthetic 25-lot sample matching the published CSV schema."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(THERMAL_COLUMNS)
    writer.writerows(SAMPLE_BATCHES)
    return output.getvalue()


def analyze_thermal_batches(
    batches: list[dict[str, Any]],
    *,
    energy_price_brl_kwh: float,
    batches_per_month: float,
    minimum_hardness_hrc: float | None = None,
    maximum_temperature_c: float | None = None,
) -> dict[str, Any]:
    """Calculate lot-level energy, quality and robust deviation indicators."""
    if not batches:
        raise ValueError("É necessário informar pelo menos um lote.")
    values = (energy_price_brl_kwh, batches_per_month)
    if any(not math.isfinite(value) or value < 0 for value in values):
        raise ValueError("Tarifa e lotes mensais devem ser valores finitos não negativos.")
    if minimum_hardness_hrc is not None and not math.isfinite(minimum_hardness_hrc):
        raise ValueError("Dureza mínima deve ser finita.")
    if maximum_temperature_c is not None and not math.isfinite(maximum_temperature_c):
        raise ValueError("Temperatura máxima deve ser finita.")
    total_mass = sum(row["mass_kg"] for row in batches)
    approved = [
        row for row in batches if row["quality_status"].strip().casefold() in
        {"aprovado", "approved", "ok"}
    ]
    approved_mass = sum(row["mass_kg"] for row in approved)
    total_energy = sum(row["energy_kwh"] for row in batches)
    energy_per_kg = [row["energy_kwh"] / row["mass_kg"] for row in batches]
    ordered = sorted(energy_per_kg)
    median = ordered[len(ordered) // 2] if len(ordered) % 2 else (
        ordered[len(ordered) // 2 - 1] + ordered[len(ordered) // 2]
    ) / 2
    deviations = sorted(abs(value - median) for value in energy_per_kg)
    mad = deviations[len(deviations) // 2]
    outliers = []
    for row, specific_energy in zip(batches, energy_per_kg, strict=True):
        reasons = []
        if (specific_energy > median + 3 * 1.4826 * mad) if mad else (specific_energy > median * 1.5):
            reasons.append("Consumo específico fora da curva")
        hardness = row["measured_hardness_hrc"]
        if minimum_hardness_hrc is not None and (
            hardness is None or hardness < minimum_hardness_hrc
        ):
            reasons.append("Risco de dureza baixa")
        if maximum_temperature_c is not None and row["austenitizing_temperature_c"] > maximum_temperature_c:
            reasons.append("Temperatura acima do limite operacional informado")
        if reasons:
            outliers.append({"batch_id": row["batch_id"], "reasons": reasons})

    return {
        "batch_count": len(batches),
        "approved_batch_count": len(approved),
        "rework_or_scrap_rate_percent": 100 * (len(batches) - len(approved)) / len(batches),
        "specific_energy_kwh_kg": total_energy / total_mass,
        "energy_cost_per_approved_kg_brl": (
            total_energy * energy_price_brl_kwh / approved_mass
            if approved_mass > 0 else None
        ),
        "average_soak_time_min": sum(row["soak_time_min"] for row in batches) / len(batches),
        "total_energy_kwh": total_energy,
        "approved_mass_kg": approved_mass,
        "deviations": outliers,
        "batch_metrics": [
            {"batch_id": row["batch_id"], "specific_energy_kwh_kg": specific}
            for row, specific in zip(batches, energy_per_kg, strict=True)
        ],
        "calculation_basis": {
            "energy_price_brl_kwh": energy_price_brl_kwh,
            "batches_per_month": batches_per_month,
            "outlier_method": "mediana + 3 × 1,4826 × MAD; fallback 1,5 × mediana quando MAD=0",
        },
    }


def rank_steel_candidates(
    candidates: list[dict[str, Any]],
    *,
    weights: dict[str, float],
    minimum_hardness_hrc: float,
    minimum_service_temperature_c: float,
    restrictions: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Filter candidates by mandatory requirements then score measured properties."""
    if not candidates or not weights:
        raise ValueError("Informe candidatos e pelo menos um critério ponderado.")
    allowed_criteria = {
        "toughness_mpa_m05",
        "conductivity_w_m_k",
        "hot_hardness_hrc",
        "cost_brl_kg",
    }
    if set(weights).difference(allowed_criteria):
        raise ValueError("Critério multicritério não suportado.")
    if any(
        isinstance(weight, bool) or not math.isfinite(weight) or weight < 0
        for weight in weights.values()
    ):
        raise ValueError("Pesos devem ser finitos e não negativos.")
    total_weight = sum(weights.values())
    if not math.isfinite(total_weight) or total_weight <= 0:
        raise ValueError("A soma dos pesos deve ser maior que zero.")
    restrictions = restrictions or []
    criteria = tuple(weights)
    for label, value in (
        ("minimum_hardness_hrc", minimum_hardness_hrc),
        ("minimum_service_temperature_c", minimum_service_temperature_c),
    ):
        if not math.isfinite(value):
            raise ValueError(f"{label} deve ser finito.")
    eligible = []
    exclusion_reasons: dict[str, list[str]] = {}
    unknown_requirements: dict[str, list[str]] = {}
    material_ids = [item.get("material_id") for item in candidates]
    if any(not isinstance(item, str) or not item.strip() for item in material_ids):
        raise ValueError("Cada candidato precisa de um material_id.")
    if len(set(material_ids)) != len(material_ids):
        raise ValueError("material_id deve ser único por candidato.")
    for index, item in enumerate(candidates):
        key = str(item.get("material_id", index))
        for criterion in criteria:
            value = item.get(criterion)
            if value is not None and not math.isfinite(value):
                raise ValueError(f"Propriedade {criterion} de {key} deve ser finita.")
            if criterion.endswith("_brl_kg") and value is not None and value < 0:
                raise ValueError(f"Propriedade {criterion} de {key} não pode ser negativa.")
        reasons: list[str] = []
        unknown: list[str] = []
        hardness = item.get("hardness_hrc")
        service_temperature = item.get("service_temperature_c")
        if hardness is None:
            unknown.append("hardness_hrc")
            reasons.append("Dureza mínima não verificada")
        elif (
            isinstance(hardness, bool) or not math.isfinite(hardness)
            or not 0 <= hardness <= 100
        ):
            raise ValueError(f"Dureza HRC de {key} deve ser finita e estar entre 0 e 100.")
        elif hardness < minimum_hardness_hrc:
            reasons.append("Dureza abaixo do requisito")
        if service_temperature is None:
            unknown.append("service_temperature_c")
            reasons.append("Temperatura de serviço mínima não verificada")
        elif isinstance(service_temperature, bool) or not math.isfinite(service_temperature):
            raise ValueError(f"Temperatura de serviço de {key} deve ser finita.")
        elif service_temperature < minimum_service_temperature_c:
            reasons.append("Temperatura de serviço abaixo do requisito")
        candidate_restrictions = item.get("restrictions", [])
        if not isinstance(candidate_restrictions, list) or not all(
            isinstance(value, str) for value in candidate_restrictions
        ):
            raise ValueError(f"Restrições de {key} devem ser uma lista de identificadores.")
        if set(restrictions).intersection(candidate_restrictions):
            reasons.append("Restrição eliminatória")
        if reasons:
            exclusion_reasons[key] = reasons
            unknown_requirements[key] = unknown
        else:
            eligible.append(item)
    ranges: dict[str, tuple[float, float]] = {}
    for criterion in criteria:
        known = [item[criterion] for item in eligible if item.get(criterion) is not None]
        if known:
            ranges[criterion] = (min(known), max(known))

    ranked = []
    for index, item in enumerate(candidates):
        key = str(item.get("material_id", index))
        reasons = exclusion_reasons.get(key, [])
        unknown = list(unknown_requirements.get(key, []))
        unknown.extend(
            criterion for criterion in criteria
            if item.get(criterion) is None and criterion not in unknown
        )
        eligible_item = not reasons
        score_terms = []
        score_unknown = [
            criterion for criterion in criteria
            if weights[criterion] > 0 and item.get(criterion) is None
        ]
        if eligible_item and not score_unknown:
            for criterion, weight in weights.items():
                if weight == 0:
                    continue
                value = item[criterion]
                lower, upper = ranges[criterion]
                normalized = (
                    1.0 if upper == lower else (value - lower) / (upper - lower)
                )
                if criterion == "cost_brl_kg":
                    normalized = 1 - normalized
                score_terms.append(weight * normalized)
        piece_mass = item.get("piece_mass_kg")
        price = item.get("cost_brl_kg")
        if piece_mass is not None and (
            not math.isfinite(piece_mass) or piece_mass < 0
        ):
            raise ValueError(f"Massa de peça de {key} deve ser finita e não negativa.")
        if price is not None and (
            not math.isfinite(price) or price < 0
        ):
            raise ValueError(f"Custo/kg de {key} deve ser finito e não negativo.")
        if piece_mass is not None and price is not None and not math.isfinite(piece_mass * price):
            raise ValueError(f"Custo estimado por peça de {key} excede o domínio numérico.")
        ranked.append({
            **item,
            "unknown_properties": unknown,
            "score": sum(score_terms) / total_weight if eligible_item and not score_unknown else None,
            "estimated_cost_per_piece_brl": (
                piece_mass * price
                if piece_mass is not None and price is not None
                else None
            ),
            "rankable": eligible_item and not score_unknown,
            "eligible": eligible_item,
            "exclusion_reasons": reasons,
        })
    return sorted(
        ranked,
        key=lambda item: (
            item["eligible"],
            item["rankable"],
            item["score"] if item["score"] is not None else -1,
        ),
        reverse=True,
    )


def compare_forging_tools(
    tools: list[dict[str, Any]],
    *,
    campaign_strokes: int,
    degradation_mechanism: str,
) -> list[dict[str, Any]]:
    """Estimate wear life and cost/stroke using the supplied Archard inputs."""
    if campaign_strokes <= 0 or len(tools) < 2:
        raise ValueError("Informe ao menos duas ferramentas e golpes de campanha positivos.")
    tool_ids = [tool.get("tool_id") for tool in tools]
    if len(set(tool_ids)) != len(tool_ids) or any(not item for item in tool_ids):
        raise ValueError("Cada ferramenta precisa de um ID único.")
    if degradation_mechanism not in {
        "Fadiga Térmica", "Desgaste Abrasivo", "Deformação Plástica"
    }:
        raise ValueError("Mecanismo de degradação inválido.")
    results = []
    for tool in tools:
        required = (
            "tool_id", "material", "hardness_hrc", "tool_cost_brl",
            "billet_temperature_c", "archard_coefficient",
            "normal_load_n", "sliding_distance_per_stroke_m",
            "allowable_wear_volume_m3", "hot_hardness_retention",
        )
        missing = [field for field in required if tool.get(field) is None]
        if missing:
            raise ValueError(f"Dados ausentes para {tool.get('tool_id', 'ferramenta')}: {', '.join(missing)}")
        numeric = [tool[field] for field in required[2:]]
        if any(
            isinstance(value, bool) or not math.isfinite(value)
            for value in numeric
        ):
            raise ValueError("Entradas de desgaste devem ser finitas.")
        coefficient = tool["archard_coefficient"]
        load = tool["normal_load_n"]
        distance = tool["sliding_distance_per_stroke_m"]
        wear_limit = tool["allowable_wear_volume_m3"]
        retention = tool["hot_hardness_retention"]
        if coefficient <= 0 or load <= 0 or distance <= 0 or wear_limit <= 0 or not 0 < retention <= 1:
            raise ValueError("Parâmetros Archard e retenção de dureza devem ser positivos; retenção ≤ 1.")
        # Hardness in Pa must be measured/provided; HRC is retained for traceability.
        hardness_pa = tool.get("hardness_pa")
        if hardness_pa is None or not math.isfinite(hardness_pa) or hardness_pa <= 0:
            raise ValueError("Informe hardness_pa medida; conversão genérica de HRC não é válida.")
        if (
            isinstance(hardness_pa, bool)
            or not 0 <= tool["hardness_hrc"] <= 100
            or tool["tool_cost_brl"] < 0
        ):
            raise ValueError("HRC deve estar entre 0 e 100 e o custo não pode ser negativo.")
        hot_hardness_pa = hardness_pa * retention
        wear_per_stroke_m3 = coefficient * load * distance / hot_hardness_pa
        if not math.isfinite(wear_per_stroke_m3) or wear_per_stroke_m3 <= 0:
            raise ValueError("Desgaste calculado deve ser finito e positivo.")
        life = math.floor(wear_limit / wear_per_stroke_m3)
        if life < 1:
            raise ValueError(f"Parâmetros indicam vida inferior a um golpe para {tool['tool_id']}.")
        cost_per_stroke = tool["tool_cost_brl"] / life
        results.append({
            **tool,
            "effective_hot_hardness_pa": hot_hardness_pa,
            "wear_per_stroke_m3": wear_per_stroke_m3,
            "estimated_life_strokes": life,
            "cost_per_stroke_brl": cost_per_stroke,
            "campaign_tool_cost_brl": math.ceil(campaign_strokes / life) * tool["tool_cost_brl"],
            "dominant_degradation_mechanism": degradation_mechanism,
            "model": "Archard com retenção de dureza a quente fornecida pelo usuário",
        })
    baseline, alternatives = results[0], results[1:]
    for alternative in alternatives:
        alternative["campaign_savings_brl_vs_baseline"] = (
            baseline["campaign_tool_cost_brl"] - alternative["campaign_tool_cost_brl"]
        )
    baseline["campaign_savings_brl_vs_baseline"] = 0.0
    return results


def estimate_recipe_savings(
    baseline_energy_kwh: float,
    proposed_energy_kwh: float,
    energy_price_brl_kwh: float,
    batches_per_month: float,
) -> dict[str, float]:
    """Project savings from explicit measured/proposed energy values, not optimization."""
    values = (baseline_energy_kwh, proposed_energy_kwh, energy_price_brl_kwh, batches_per_month)
    if any(not math.isfinite(value) or value < 0 for value in values):
        raise ValueError("Valores de energia, tarifa e volume devem ser finitos e não negativos.")
    monthly = (baseline_energy_kwh - proposed_energy_kwh) * energy_price_brl_kwh * batches_per_month
    return {"projected_savings_brl_month": monthly, "projected_savings_brl_year": monthly * 12}


def validate_austenitizing_window(
    austenitizing_temperature_k: float,
    ac3_temperature_k: float,
) -> None:
    """Block an austenitizing setpoint that does not exceed the calculated Ac3."""
    if any(
        isinstance(value, bool) or not math.isfinite(value) or value <= 0
        for value in (austenitizing_temperature_k, ac3_temperature_k)
    ):
        raise ValueError("Temperaturas absolutas devem ser finitas e maiores que zero.")
    if austenitizing_temperature_k <= ac3_temperature_k:
        raise ValueError(
            "Bloqueado — setpoint de austenitização não ultrapassa Ac3 calculada."
        )


def create_industrial_receipt(
    model_id: str,
    *,
    input_snapshot: dict[str, Any],
    result_value_si: dict[str, float],
    result_unit_si: dict[str, str],
    assumptions: list[str],
    validator: DomainValidator | None = None,
) -> CalculationReceipt:
    """Create a versioned receipt for non-physics decision calculations."""
    registry = (validator or DomainValidator()).model(model_id)
    if set(result_value_si) != set(result_unit_si):
        raise ValueError("Cada resultado deve declarar sua unidade SI.")
    if any(not math.isfinite(value) for value in result_value_si.values()):
        raise ValueError("Resultados do recibo devem ser finitos.")
    return CalculationReceipt(
        model_id=model_id,
        model_version=registry["version"],
        reference=registry["reference"],
        input_snapshot=input_snapshot,
        assumptions=[*registry.get("assumptions", []), *assumptions],
        result_value_si=result_value_si,
        result_unit_si=result_unit_si,
        uncertainty_std={key: 0.0 for key in result_value_si},
        confidence_interval_95={
            key: (value, value) for key, value in result_value_si.items()
        },
        domain_status="in_domain",
        warnings=["Resultado decisório não substitui homologação de engenharia."],
    )
