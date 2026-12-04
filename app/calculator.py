"""Moteur de calcul des coûts d'impression 3D, marges, taxes et arrondis."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass


MATERIAL_PRESETS: dict[str, dict[str, float | str]] = {
    "PLA+": {"tech": "FDM", "price": 18.0, "density": 1.0, "power_w": 180.0},
    "PLA Standard": {"tech": "FDM", "price": 15.0, "density": 1.0, "power_w": 180.0},
    "PETG": {"tech": "FDM", "price": 20.0, "density": 1.0, "power_w": 200.0},
    "ABS / ASA": {"tech": "FDM", "price": 24.0, "density": 1.0, "power_w": 240.0},
    "TPU (Flexible)": {"tech": "FDM", "price": 32.0, "density": 1.0, "power_w": 180.0},
    "PLA Carbone / Bois": {"tech": "FDM", "price": 35.0, "density": 1.0, "power_w": 190.0},
    "Résine Standard": {"tech": "RESIN", "price": 28.0, "density": 1.10, "power_w": 90.0},
    "Résine ABS-Like": {"tech": "RESIN", "price": 35.0, "density": 1.12, "power_w": 90.0},
    "Résine Tough / Technique": {"tech": "RESIN", "price": 55.0, "density": 1.15, "power_w": 100.0},
}


@dataclass
class PrintInputs:
    """Paramètres d'entrée pour le calcul d'une impression 3D."""

    project_name: str = "Nouveau projet 3D"
    quantity: int = 1
    technology: str = "FDM"  # "FDM" | "RESIN"

    # Matière
    material_name: str = "PLA+"
    material_price: float = 18.0  # €/kg ou €/L
    resin_density: float = 1.0    # 1.0 pour FDM en grammes, ~1.10 pour résine

    # Consommation matière
    weight_used: float = 100.0    # g ou ml
    waste_percent: float = 5.0    # %

    # Électricité
    avg_power_w: float = 180.0
    print_hours: float = 4.0
    print_minutes: float = 0.0
    kwh_price: float = 0.21

    # Amortissement machine
    machine_price: float = 680.0
    machine_lifetime_h: float = 4000.0

    # Maintenance & usure
    maintenance_per_h: float = 0.15

    # Temps de travail
    prep_minutes: float = 15.0
    post_minutes: float = 20.0
    labor_rate_per_h: float = 15.0

    # Autres coûts
    packaging_cost: float = 0.0
    fixed_fees: float = 0.0
    failure_risk_percent: float = 2.0

    # Marge & Taxes
    margin_percent: float = 30.0
    vat_percent: float = 0.0
    rounding_mode: str = "none"  # "none", "0.10", "0.50", "1.00", "0.99", "0.90"


@dataclass
class PrintCalculation:
    """Résultat détaillé du calcul pour une pièce et pour le lot."""

    corrected_weight: float
    total_print_hours: float

    material_cost: float
    electricity_cost: float
    depreciation_cost: float
    maintenance_cost: float
    labor_cost: float
    other_costs: float
    failure_risk_cost: float

    total_cost_per_piece: float
    margin_amount_per_piece: float
    price_ht_per_piece: float
    vat_amount_per_piece: float
    price_ttc_per_piece: float

    quantity: int
    total_cost_batch: float
    total_ht_batch: float
    total_vat_batch: float
    total_ttc_batch: float

    break_even_units: int | None

    def to_dict(self) -> dict:
        return asdict(self)


def apply_rounding(price: float, mode: str) -> float:
    """Arrondit un prix TTC selon le mode choisi."""
    if price <= 0 or mode == "none":
        return round(price, 2)
    if mode == "0.10":
        return round(math.ceil(price * 10.0 - 1e-9) / 10.0, 2)
    if mode == "0.50":
        return round(math.ceil(price * 2.0 - 1e-9) / 2.0, 2)
    if mode == "1.00":
        return float(math.ceil(price - 1e-9))
    if mode == "0.99":
        base = math.floor(price)
        candidate = base + 0.99
        return round(candidate if candidate >= price - 1e-9 else base + 1.99, 2)
    if mode == "0.90":
        base = math.floor(price)
        candidate = base + 0.90
        return round(candidate if candidate >= price - 1e-9 else base + 1.90, 2)
    return round(price, 2)


def calculate_print_cost(data: PrintInputs) -> PrintCalculation:
    """Calcule l'ensemble des coûts, marges, TVA et seuils de rentabilité."""
    qty = max(1, int(data.quantity))
    density = max(0.01, float(data.resin_density))

    corrected_weight = max(0.0, float(data.weight_used)) * (1.0 + max(0.0, float(data.waste_percent)) / 100.0)
    material_cost = (corrected_weight * density / 1000.0) * max(0.0, float(data.material_price))

    total_print_hours = max(0.0, float(data.print_hours)) + max(0.0, float(data.print_minutes)) / 60.0
    electricity_cost = (max(0.0, float(data.avg_power_w)) / 1000.0) * total_print_hours * max(0.0, float(data.kwh_price))

    lifetime = float(data.machine_lifetime_h)
    depreciation_cost = (max(0.0, float(data.machine_price)) / lifetime * total_print_hours) if lifetime > 0 else 0.0

    maintenance_cost = max(0.0, float(data.maintenance_per_h)) * total_print_hours

    work_hours = (max(0.0, float(data.prep_minutes)) + max(0.0, float(data.post_minutes))) / 60.0
    labor_cost = work_hours * max(0.0, float(data.labor_rate_per_h))

    other_costs = max(0.0, float(data.packaging_cost)) + max(0.0, float(data.fixed_fees))

    base_cost = (
        material_cost
        + electricity_cost
        + depreciation_cost
        + maintenance_cost
        + labor_cost
        + other_costs
    )
    failure_risk_cost = base_cost * (max(0.0, float(data.failure_risk_percent)) / 100.0)
    total_cost_per_piece = base_cost + failure_risk_cost

    margin_rate = max(0.0, float(data.margin_percent)) / 100.0
    vat_rate = max(0.0, float(data.vat_percent)) / 100.0

    raw_margin = total_cost_per_piece * margin_rate
    raw_ht = total_cost_per_piece + raw_margin
    raw_ttc = raw_ht * (1.0 + vat_rate)

    price_ttc_per_piece = apply_rounding(raw_ttc, data.rounding_mode)

    if data.rounding_mode != "none":
        price_ht_per_piece = round(price_ttc_per_piece / (1.0 + vat_rate), 2) if vat_rate > 0 else price_ttc_per_piece
        vat_amount_per_piece = round(price_ttc_per_piece - price_ht_per_piece, 2)
        margin_amount_per_piece = round(price_ht_per_piece - total_cost_per_piece, 2)
    else:
        price_ht_per_piece = round(raw_ht, 2)
        vat_amount_per_piece = round(raw_ttc - raw_ht, 2)
        margin_amount_per_piece = round(raw_margin, 2)

    break_even_units = (
        math.ceil(data.machine_price / margin_amount_per_piece)
        if data.machine_price > 0 and margin_amount_per_piece > 0
        else None
    )

    total_cost_batch = round(total_cost_per_piece * qty, 2)
    total_ht_batch = round(price_ht_per_piece * qty, 2)
    total_ttc_batch = round(price_ttc_per_piece * qty, 2)
    total_vat_batch = round(total_ttc_batch - total_ht_batch, 2)

    return PrintCalculation(
        corrected_weight=round(corrected_weight, 2),
        total_print_hours=round(total_print_hours, 2),
        material_cost=round(material_cost, 2),
        electricity_cost=round(electricity_cost, 2),
        depreciation_cost=round(depreciation_cost, 2),
        maintenance_cost=round(maintenance_cost, 2),
        labor_cost=round(labor_cost, 2),
        other_costs=round(other_costs, 2),
        failure_risk_cost=round(failure_risk_cost, 2),
        total_cost_per_piece=round(total_cost_per_piece, 2),
        margin_amount_per_piece=margin_amount_per_piece,
        price_ht_per_piece=price_ht_per_piece,
        vat_amount_per_piece=vat_amount_per_piece,
        price_ttc_per_piece=price_ttc_per_piece,
        quantity=qty,
        total_cost_batch=total_cost_batch,
        total_ht_batch=total_ht_batch,
        total_vat_batch=total_vat_batch,
        total_ttc_batch=total_ttc_batch,
        break_even_units=break_even_units,
    )


def example_inputs() -> PrintInputs:
    """Retourne l'exemple de référence (projet 'Manège BTS')."""
    return PrintInputs(
        project_name="Manège BTS",
        quantity=1,
        technology="FDM",
        material_name="PLA+",
        material_price=9.0,
        resin_density=1.0,
        weight_used=459.0,
        waste_percent=2.0,
        avg_power_w=200.0,
        print_hours=14.19,
        print_minutes=0.0,
        kwh_price=0.21,
        machine_price=680.0,
        machine_lifetime_h=4000.0,
        maintenance_per_h=0.15,
        prep_minutes=15.0,
        post_minutes=25.0,
        labor_rate_per_h=10.0,
        packaging_cost=0.0,
        fixed_fees=0.0,
        failure_risk_percent=0.0,
        margin_percent=20.0,
        vat_percent=0.0,
        rounding_mode="none",
    )
