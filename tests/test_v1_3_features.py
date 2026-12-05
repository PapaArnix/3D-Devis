"""Tests unitaires pour les fonctionnalités v1.3.0 (5 thèmes PDF, EN/FR, dashboard, drag-drop)."""

import base64
from pathlib import Path

from app import storage
from app.pdf_quote import PDF_THEMES, generate_quote_pdf
from main import DesktopAPI


def test_pdf_all_5_themes_and_english(tmp_path: Path):
    for theme_name in PDF_THEMES:
        out = tmp_path / f"quote_{theme_name}.pdf"
        generate_quote_pdf(
            {
                "quote_number": "DEV-2026-100",
                "language": "en" if theme_name == "cyber" else "fr",
                "theme": theme_name,
                "company": {
                    "name": "Studio 3D",
                    "iban": "FR761234567890",
                    "payment_link": "https://paypal.me/studio3d",
                },
                "client": {"name": "Client Theme"},
                "items": [{"title": "Part X", "quantity": 2, "unit_ht": 12.5, "vat_percent": 20.0}],
            },
            out,
        )
        assert out.exists()
        assert out.read_bytes().startswith(b"%PDF")


def test_dashboard_stats_and_drag_drop_bytes(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "QUOTES_FILE", tmp_path / "quotes_history.json")
    monkeypatch.setattr(storage, "STOCK_FILE", tmp_path / "filament_stock.json")

    storage.append_quote_history(
        {
            "quote_number": "DEV-2026-001",
            "client_name": "Alice",
            "issue_date": "05/12/2026",
            "total_ttc": 120.0,
            "status": "Accepté",
        }
    )
    storage.append_quote_history(
        {
            "quote_number": "DEV-2026-002",
            "client_name": "Bob",
            "issue_date": "05/12/2026",
            "total_ttc": 80.0,
            "status": "En attente",
        }
    )

    api = DesktopAPI()
    stats = api.get_dashboard_stats()
    assert stats["total_quotes"] == 2
    assert stats["accepted_count"] == 1
    assert stats["ca_accepted"] == 120.0
    assert stats["ca_pending"] == 80.0
    assert stats["conversion_rate"] == 50.0

    gc = b"; total estimated time: 1h 10m 0s\n; total filament weight [g] : 25.0\n"
    b64 = base64.b64encode(gc).decode("ascii")
    parsed = api.parse_slicer_bytes("dropped_part.gcode", b64)
    assert parsed["ok"] is True
    assert parsed["data"]["weight_g"] == 25.0
    assert parsed["data"]["print_hours"] == 1
    assert parsed["data"]["print_minutes"] == 10
