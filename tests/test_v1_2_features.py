"""Tests unitaires pour les fonctionnalités v1.2.0 (STL/3MF mesh, miniature PDF, icône)."""

import base64
import io
from pathlib import Path

from PIL import Image

from app.pdf_quote import generate_quote_pdf
from app.slicer_parser import extract_mesh_preview


def test_extract_ascii_stl_mesh(tmp_path: Path):
    stl_path = tmp_path / "cube.stl"
    stl_path.write_text(
        """solid cube
  facet normal 0 0 1
    outer loop
      vertex 0 0 0
      vertex 10 0 0
      vertex 10 20 30
    endloop
  endfacet
endsolid cube
""",
        encoding="utf-8",
    )
    mesh = extract_mesh_preview(stl_path)
    assert mesh["has_mesh"] is True
    assert len(mesh["triangles"]) == 1
    assert mesh["dimensions"] == {"x": 10.0, "y": 20.0, "z": 30.0}


def test_quote_pdf_with_item_thumbnail(tmp_path: Path):
    buf = io.BytesIO()
    Image.new("RGB", (60, 40), color=(232, 108, 44)).save(buf, format="PNG")
    data_url = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")

    out_pdf = tmp_path / "DEV_thumb.pdf"
    generate_quote_pdf(
        {
            "quote_number": "DEV-2026-010",
            "company": {"name": "Atelier 3D"},
            "client": {"name": "Client Miniature"},
            "items": [
                {
                    "title": "Support 3D",
                    "details": "FDM • PLA+",
                    "quantity": 1,
                    "unit_ht": 25.0,
                    "vat_percent": 0.0,
                    "thumbnail": data_url,
                }
            ],
        },
        out_pdf,
    )
    assert out_pdf.exists()
    assert out_pdf.read_bytes().startswith(b"%PDF")


def test_app_icons_exist():
    assert Path("app/ui/icon.png").exists()
    assert Path("app/ui/icon.ico").exists()


def test_pywebview_file_filters_valid():
    from webview.util import parse_file_type

    assert parse_file_type("Modeles 3D (*.3mf;*.stl;*.gcode)") == ("Modeles 3D", "*.3mf;*.stl;*.gcode")
    assert parse_file_type("Tous les fichiers (*.*)") == ("Tous les fichiers", "*.*")
    assert parse_file_type("Images (*.png;*.jpg;*.jpeg)") == ("Images", "*.png;*.jpg;*.jpeg")


def test_stl_volume_and_estimation(tmp_path: Path):
    import struct
    from main import DesktopAPI

    # Cube fermé de 20x20x20 mm = 8000 mm³ = 8.0 cm³ (12 triangles)
    p = [
        (0, 0, 0), (20, 0, 0), (20, 20, 0), (0, 20, 0),
        (0, 0, 20), (20, 0, 20), (20, 20, 20), (0, 20, 20),
    ]
    faces = [
        (0, 2, 1), (0, 3, 2),
        (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4),
        (2, 3, 7), (2, 7, 6),
        (0, 4, 7), (0, 7, 3),
        (1, 2, 6), (1, 6, 5),
    ]
    buf = bytearray(b"cube".ljust(80, b"\0") + struct.pack("<I", len(faces)))
    for a, b, c in faces:
        buf.extend(struct.pack("<12fH", 0, 0, 0, *p[a], *p[b], *p[c], 0))

    stl_file = tmp_path / "cube_20mm.stl"
    stl_file.write_bytes(bytes(buf))

    res = DesktopAPI().parse_slicer_path(str(stl_file))
    assert res["ok"] is True
    assert res["mesh"]["volume_cm3"] == 8.0
    assert res["data"]["estimated"] is True
    assert res["data"]["weight_g"] == 4.0
    assert res["data"]["print_hours"] == 0
    assert res["data"]["print_minutes"] == 20
