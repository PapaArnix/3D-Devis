"""Tests unitaires pour les fonctionnalités v1.1.0 (slicer, CRM, catalogue, facture, logo)."""

import zipfile
from pathlib import Path

from PIL import Image

from app import storage
from app.pdf_quote import generate_quote_pdf
from app.slicer_parser import parse_gcode_text, parse_slicer_file


def test_parse_gcode_bambu_and_cura():
    bambu_gcode = """
; total filament weight [g] : 124.5
; estimated printing time (normal mode) = 3h 45m 10s
; filament_type = PETG
G28
"""
    res = parse_gcode_text(bambu_gcode, "boitier.gcode")
    assert res["project_name"] == "boitier"
    assert res["weight_g"] == 124.5
    assert res["print_hours"] == 3
    assert res["print_minutes"] == 45
    assert res["material"] == "PETG"

    cura_gcode = ";TIME:5400\n; filament used [g] = 42.1\nG1 X0 Y0"
    res_cura = parse_gcode_text(cura_gcode, "support.gcode")
    assert res_cura["weight_g"] == 42.1
    assert res_cura["print_hours"] == 1
    assert res_cura["print_minutes"] == 30


def test_parse_3mf_slice_info(tmp_path: Path):
    threemf_path = tmp_path / "piece_test.3mf"
    slice_xml = """<?xml version="1.0" encoding="UTF-8"?>
<config>
  <plate>
    <metadata key="prediction" value="7200"/>
    <metadata key="weight" value="85.4"/>
    <filament id="1" type="PLA+" used_g="85.4"/>
  </plate>
</config>"""
    with zipfile.ZipFile(threemf_path, "w") as zf:
        zf.writestr("Metadata/slice_info.config", slice_xml)

    res = parse_slicer_file(threemf_path)
    assert res["project_name"] == "piece_test"
    assert res["weight_g"] == 85.4
    assert res["print_hours"] == 2
    assert res["print_minutes"] == 0
    assert res["material"] == "PLA+"


def test_clients_and_catalog_crud(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "CLIENTS_FILE", tmp_path / "clients.json")
    monkeypatch.setattr(storage, "CATALOG_FILE", tmp_path / "parts_catalog.json")

    clients = storage.save_client({"name": "Client Pro", "email": "pro@test.fr"})
    assert len(clients) == 1
    cid = clients[0]["id"]
    assert storage.delete_client(cid) == []

    cat = storage.save_catalog_item({"name": "Support Casque", "inputs": {"quantity": 1}})
    assert len(cat) == 1
    cat_id = cat[0]["id"]
    assert storage.delete_catalog_item(cat_id) == []


def test_invoice_pdf_with_logo(tmp_path: Path):
    logo = tmp_path / "logo.png"
    Image.new("RGB", (64, 64), color=(232, 108, 44)).save(logo)

    out_pdf = tmp_path / "FAC-2026-001.pdf"
    generate_quote_pdf(
        {
            "doc_type": "FACTURE",
            "quote_number": "FAC-2026-001",
            "source_quote_number": "DEV-2026-001",
            "issue_date": "05/12/2026",
            "company": {"name": "Atelier 3D", "logo_path": str(logo)},
            "client": {"name": "Client Test"},
            "items": [{"title": "Pièce A", "quantity": 2, "unit_ht": 15.0, "vat_percent": 20.0}],
        },
        out_pdf,
    )
    assert out_pdf.exists()
    assert out_pdf.read_bytes().startswith(b"%PDF")
