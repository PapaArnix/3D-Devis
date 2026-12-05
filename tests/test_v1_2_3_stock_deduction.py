"""Tests unitaires pour la déduction automatique du stock lors de l'acceptation d'un devis."""

from pathlib import Path

from app import storage


def test_accept_quote_deducts_single_and_ams_spools_once(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "STOCK_FILE", tmp_path / "filament_stock.json")
    monkeypatch.setattr(storage, "QUOTES_FILE", tmp_path / "quotes_history.json")

    s1 = storage.save_stock_item({"name": "PLA+ Noir", "remaining_g": 1000.0, "initial_g": 1000.0})[0]["id"]
    s2 = storage.save_stock_item({"name": "PLA+ Blanc", "remaining_g": 500.0, "initial_g": 1000.0})[0]["id"]

    storage.append_quote_history(
        {
            "quote_number": "DEV-2026-050",
            "client_name": "Client Stock",
            "issue_date": "05/12/2026",
            "total_ttc": 60.0,
            "status": "En attente",
            "quote_payload": {
                "items": [
                    {
                        "title": "Boitier",
                        "quantity": 2,
                        "stock_usage": [
                            {"spool_id": s1, "grams_per_piece": 50.0},
                            {"spool_id": s2, "grams_per_piece": 15.0},
                        ],
                    }
                ]
            },
        }
    )

    entry_id = storage.load_quotes_history()[0]["id"]

    # Passage en Accepté -> déduit 2*50 = 100g de s1 et 2*15 = 30g de s2
    history, deducted, _ = storage.update_quote_status(entry_id, "Accepté")
    assert deducted == 130.0
    assert history[0]["stock_deducted"] is True

    stock_map = {s["id"]: s["remaining_g"] for s in storage.load_stock()}
    assert stock_map[s1] == 900.0
    assert stock_map[s2] == 470.0

    # Deuxième appel (idempotence) -> ne doit pas déduire une seconde fois
    _, deducted_again, _ = storage.update_quote_status(entry_id, "Accepté")
    assert deducted_again == 0.0
    stock_map_after = {s["id"]: s["remaining_g"] for s in storage.load_stock()}
    assert stock_map_after[s1] == 900.0
    assert stock_map_after[s2] == 470.0


def test_cancel_quote_restocks_spools_and_multiplate_3mf(tmp_path: Path, monkeypatch):
    import zipfile
    from app.slicer_parser import parse_slicer_file

    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "STOCK_FILE", tmp_path / "filament_stock.json")
    monkeypatch.setattr(storage, "QUOTES_FILE", tmp_path / "quotes_history.json")

    s1 = storage.save_stock_item({"name": "PETG Gris", "remaining_g": 800.0, "initial_g": 1000.0})[0]["id"]
    storage.append_quote_history(
        {
            "quote_number": "DEV-2026-051",
            "client_name": "Client Annule",
            "issue_date": "05/12/2026",
            "total_ttc": 30.0,
            "status": "En attente",
            "quote_payload": {
                "items": [{"title": "Piece", "quantity": 3, "stock_usage": [{"spool_id": s1, "grams_per_piece": 40.0}]}]
            },
        }
    )
    entry_id = storage.load_quotes_history()[0]["id"]

    # Accepté -> -120g
    _, ded, rest = storage.update_quote_status(entry_id, "Accepté")
    assert ded == 120.0 and rest == 0.0
    assert storage.load_stock()[0]["remaining_g"] == 680.0

    # Annulé -> +120g remis en stock
    history, ded2, rest2 = storage.update_quote_status(entry_id, "Annulé")
    assert ded2 == 0.0 and rest2 == 120.0
    assert history[0]["stock_deducted"] is False
    assert storage.load_stock()[0]["remaining_g"] == 800.0

    # Multi-plateaux 3MF (2 plateaux : 40g + 25g = 65g, 3600s + 5400s = 2h30)
    multi_3mf = tmp_path / "multi_plate.3mf"
    slice_xml = """<?xml version="1.0" encoding="UTF-8"?>
<config>
  <plate>
    <metadata key="prediction" value="3600"/>
    <metadata key="weight" value="40.0"/>
    <filament id="1" type="PLA+" used_g="40.0"/>
  </plate>
  <plate>
    <metadata key="prediction" value="5400"/>
    <filament id="1" type="PLA+" used_g="25.0"/>
  </plate>
</config>"""
    with zipfile.ZipFile(multi_3mf, "w") as zf:
        zf.writestr("Metadata/slice_info.config", slice_xml)

    parsed = parse_slicer_file(multi_3mf)
    assert parsed["plates_count"] == 2
    assert parsed["weight_g"] == 65.0
    assert parsed["print_hours"] == 2
    assert parsed["print_minutes"] == 30
