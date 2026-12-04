"""Tests unitaires pour l'historique, les profils machines et la gestion du stock."""

from pathlib import Path

from app import storage


def test_history_append_and_delete(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "QUOTES_FILE", tmp_path / "quotes_history.json")
    monkeypatch.setattr(storage, "EXPORT_DIR", tmp_path / "pdfs")

    pdf_file = tmp_path / "pdfs" / "DEV-2026-001.pdf"
    pdf_file.parent.mkdir(parents=True, exist_ok=True)
    pdf_file.write_bytes(b"%PDF-test")

    storage.append_quote_history(
        {
            "quote_number": "DEV-2026-001",
            "client_name": "Client A",
            "issue_date": "05/12/2026",
            "total_ttc": 42.0,
            "pdf_path": str(pdf_file),
        }
    )
    history = storage.load_quotes_history()
    assert len(history) == 1
    entry_id = history[0]["id"]

    remaining = storage.delete_quote_history(entry_id=entry_id, delete_pdf=True)
    assert remaining == []
    assert not pdf_file.exists()


def test_machine_profiles_crud(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "PROFILES_FILE", tmp_path / "machine_profiles.json")

    profiles = storage.load_profiles()
    assert len(profiles) == 2

    profiles = storage.save_profile(
        {
            "name": "Bambu Lab P1S",
            "technology": "FDM",
            "avg_power_w": 120.0,
            "machine_price": 750.0,
            "machine_lifetime_h": 5000.0,
            "maintenance_per_h": 0.12,
            "kwh_price": 0.21,
            "labor_rate_per_h": 15.0,
        }
    )
    assert len(profiles) == 3
    p1s = next(p for p in profiles if p["name"] == "Bambu Lab P1S")

    profiles = storage.delete_profile(p1s["id"])
    assert len(profiles) == 2


def test_stock_crud_and_deduction(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "STOCK_FILE", tmp_path / "filament_stock.json")

    stock = storage.save_stock_item(
        {
            "name": "eSUN PLA+ Noir",
            "technology": "FDM",
            "material": "PLA+",
            "color_name": "Noir",
            "color_hex": "#111111",
            "initial_g": 1000.0,
            "remaining_g": 1000.0,
            "price_per_kg": 19.0,
            "alert_g": 200.0,
        }
    )
    assert len(stock) == 1
    sid = stock[0]["id"]

    stock = storage.deduct_stock(sid, 468.18)
    assert stock[0]["remaining_g"] == 531.82

    stock = storage.delete_stock_item(sid)
    assert stock == []
