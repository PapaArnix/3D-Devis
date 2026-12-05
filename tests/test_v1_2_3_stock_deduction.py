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


def test_multiplate_gcode_3mf_time_and_3d_layout(tmp_path: Path):
    import zipfile
    from app.slicer_parser import extract_mesh_preview, parse_slicer_file

    multi_path = tmp_path / "multi_gcode.3mf"
    gcode_1 = "; model printing time: 1h 10m 0s; total estimated time: 1h 25m 0s\n; total filament weight [g] : 30.5\n; filament_type = PLA\n"
    gcode_2 = "; model printing time: 2h 0m 0s; total estimated time: 2h 20m 0s\n; total filament weight [g] : 45.5\n"

    # Deux objets centrés en (0..10, 0..10, 0..10) sur deux fichiers .model -> doivent être décalés côte à côte
    model_xml = """<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
  <resources>
    <object id="1" type="model">
      <mesh>
        <vertices>
          <vertex x="0" y="0" z="0"/>
          <vertex x="10" y="0" z="0"/>
          <vertex x="10" y="10" z="0"/>
          <vertex x="0" y="0" z="10"/>
        </vertices>
        <triangles>
          <triangle v1="0" v2="1" v3="2"/>
          <triangle v1="0" v2="1" v3="3"/>
        </triangles>
      </mesh>
    </object>
  </resources>
</model>"""

    with zipfile.ZipFile(multi_path, "w") as zf:
        zf.writestr("Metadata/plate_1.gcode", gcode_1)
        zf.writestr("Metadata/plate_2.gcode", gcode_2)
        zf.writestr("3D/Objects/object_1.model", model_xml)
        zf.writestr("3D/Objects/object_2.model", model_xml)

    parsed = parse_slicer_file(multi_path)
    assert parsed["plates_count"] == 2
    assert parsed["weight_g"] == 76.0
    # 1h25 + 2h20 = 3h45
    assert parsed["print_hours"] == 3
    assert parsed["print_minutes"] == 45

    mesh = extract_mesh_preview(multi_path)
    assert mesh["has_mesh"] is True
    # Les 2 objets de 10mm décalés de 15mm donnent une largeur X >= 25mm
    assert mesh["dimensions"]["x"] >= 25.0


def test_gcode_comma_separated_weights():
    from app.slicer_parser import parse_gcode_text

    gc = "; filament used [g] = 48.17, 2.98\n; total estimated time: 2h 25m 0s\n"
    res = parse_gcode_text(gc, "evolie.gcode")
    assert res["weight_g"] == 51.15
    assert res["print_hours"] == 2
    assert res["print_minutes"] == 25


def test_multi_gcode_files_aggregation(tmp_path: Path):
    from main import DesktopAPI

    g1 = tmp_path / "plateau_1.gcode"
    g2 = tmp_path / "plateau_2.gcode"
    g1.write_text("; total estimated time: 1h 15m 0s\n; total filament weight [g] : 22.5\n", encoding="utf-8")
    g2.write_text("; total estimated time: 2h 30m 0s\n; total filament weight [g] : 37.5\n", encoding="utf-8")

    res = DesktopAPI().parse_slicer_paths([str(g1), str(g2)])
    assert res["ok"] is True
    assert res["data"]["weight_g"] == 60.0
    assert res["data"]["print_hours"] == 3
    assert res["data"]["print_minutes"] == 45
    assert res["data"]["plates_count"] == 2


def test_creality_print_gcode_formats():
    from app.slicer_parser import parse_gcode_text

    # 1. Creality / Cura avec espaces + mètres + gros bloc config à la fin (>300 lignes)
    big_footer = "\n".join([f"; config_line_{i} = 1" for i in range(350)])
    gc1 = f"; TIME: 10800\n; Filament used: 10.0m\nG1 X10 Y10\n; total filament weight [g] : 31.2\n{big_footer}"
    r1 = parse_gcode_text(gc1, "Rack_PLA_3h0m.gcode")
    assert r1["weight_g"] == 31.2
    assert r1["print_hours"] == 3
    assert r1["print_minutes"] == 0

    # 2. Fallback nom de fichier si aucune durée dans les commentaires
    gc2 = "; filament_weight = 18.5\nG1 X0 Y0\n"
    r2 = parse_gcode_text(gc2, "Lid_PLA_2h33m.gcode")
    assert r2["weight_g"] == 18.5
    assert r2["print_hours"] == 2
    assert r2["print_minutes"] == 33
