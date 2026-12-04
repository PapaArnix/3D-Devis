"""Tests unitaires pour le moteur de calcul et la génération de devis PDF."""

from pathlib import Path

from app.calculator import (
    PrintInputs,
    apply_rounding,
    calculate_print_cost,
    example_inputs,
)
from app.pdf_quote import generate_quote_pdf


def test_reference_example_matches_expected_values():
    res = calculate_print_cost(example_inputs())
    assert res.corrected_weight == 468.18
    assert res.material_cost == 4.21
    assert res.electricity_cost == 0.60
    assert res.depreciation_cost == 2.41
    assert res.maintenance_cost == 2.13
    assert res.labor_cost == 6.67
    assert res.total_cost_per_piece == 16.02
    assert res.margin_amount_per_piece == 3.20
    assert res.price_ht_per_piece == 19.22
    assert res.vat_amount_per_piece == 0.00
    assert res.price_ttc_per_piece == 19.22
    assert res.break_even_units == 213


def test_rounding_modes():
    assert apply_rounding(19.22, "none") == 19.22
    assert apply_rounding(19.22, "0.10") == 19.30
    assert apply_rounding(19.22, "0.50") == 19.50
    assert apply_rounding(19.22, "1.00") == 20.00
    assert apply_rounding(19.22, "0.99") == 19.99
    assert apply_rounding(19.95, "0.90") == 20.90


def test_batch_and_failure_risk():
    inputs = PrintInputs(
        quantity=4,
        weight_used=100.0,
        waste_percent=0.0,
        material_price=20.0,
        avg_power_w=0.0,
        machine_price=0.0,
        maintenance_per_h=0.0,
        prep_minutes=0.0,
        post_minutes=0.0,
        failure_risk_percent=10.0,
        margin_percent=50.0,
        vat_percent=20.0,
    )
    res = calculate_print_cost(inputs)
    assert res.material_cost == 2.00
    assert res.failure_risk_cost == 0.20
    assert res.total_cost_per_piece == 2.20
    assert res.price_ht_per_piece == 3.30
    assert res.vat_amount_per_piece == 0.66
    assert res.price_ttc_per_piece == 3.96
    assert res.total_ttc_batch == 15.84


def test_generate_quote_pdf(tmp_path: Path):
    out_pdf = tmp_path / "DEV-2026-001_Test.pdf"
    quote_data = {
        "quote_number": "DEV-2026-001",
        "issue_date": "04/12/2026",
        "discount_percent": 10,
        "delivery_delay": "5 jours ouvrés",
        "notes": "Impression en PLA+ noir mat.",
        "company": {
            "name": "Atelier 3D Pro",
            "address": "10 Rue des Makers, 69000 Lyon",
            "phone": "06 11 22 33 44",
            "email": "contact@atelier3d.fr",
            "siret": "123 456 789 00010",
            "vat_mention": "TVA non applicable, art. 293 B du CGI",
            "payment_terms": "Paiement à réception.",
            "validity_days": 30,
        },
        "client": {
            "name": "Entreprise Demo",
            "address": "25 Avenue du Client, 75001 Paris",
            "phone": "01 23 45 67 89",
            "email": "client@demo.fr",
        },
        "items": [
            {
                "title": "Manège BTS",
                "details": "FDM • PLA+ • 468,18 g • 14,19 h",
                "quantity": 2,
                "unit_ht": 19.22,
                "vat_percent": 0.0,
            }
        ],
    }

    result_path = generate_quote_pdf(quote_data, out_pdf)
    assert result_path.exists()
    content = result_path.read_bytes()
    assert content.startswith(b"%PDF")
    assert len(content) > 2000
