"""Parseur léger pour fichiers .gcode et .3mf (Bambu Studio, OrcaSlicer, PrusaSlicer, Cura)."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any


def _parse_time_string(raw: str) -> float:
    """Convertit une durée type '2h 15m 30s', '1d 3h 10m', '45m 12s' en heures décimales."""
    total_seconds = 0.0
    for val, unit in re.findall(r"(\d+(?:\.\d+)?)\s*([dhms])", raw.lower()):
        num = float(val)
        if unit == "d":
            total_seconds += num * 86400
        elif unit == "h":
            total_seconds += num * 3600
        elif unit == "m":
            total_seconds += num * 60
        elif unit == "s":
            total_seconds += num
    return total_seconds / 3600.0


def parse_gcode_text(text: str, filename: str = "") -> dict[str, Any]:
    """Extrait poids (g), durée (h) et matière depuis les commentaires d'un G-code."""
    weight_g: float | None = None
    hours: float | None = None
    material: str | None = None

    # Cherche d'abord dans les 200 premières et 200 dernières lignes (résumé slicer)
    lines = text.splitlines()
    sample = "\n".join(lines[:200] + lines[-200:])

    # Poids (Bambu / Orca / Prusa)
    for pat in [
        r"total filament weight \[g\]\s*[:=]\s*([\d.,]+)",
        r"filament used \[g\]\s*[:=]\s*([\d.,]+)",
        r"total filament used \[g\]\s*[:=]\s*([\d.,]+)",
    ]:
        m = re.search(pat, sample, re.IGNORECASE)
        if m:
            weight_g = float(m.group(1).replace(",", "."))
            break

    # Durée (Bambu / Orca / Prusa)
    for pat in [
        r"estimated printing time \(normal mode\)\s*[:=]\s*([^\r\n;]+)",
        r"total estimated time\s*[:=]\s*([^\r\n;]+)",
        r"estimated printing time\s*[:=]\s*([^\r\n;]+)",
    ]:
        m = re.search(pat, sample, re.IGNORECASE)
        if m:
            parsed_h = _parse_time_string(m.group(1))
            if parsed_h > 0:
                hours = parsed_h
                break

    # Durée Cura (;TIME:8130 en secondes)
    if hours is None:
        m_cura = re.search(r";TIME:(\d+)", sample)
        if m_cura:
            hours = int(m_cura.group(1)) / 3600.0

    # Matière
    m_mat = re.search(r"filament_type\s*[:=]\s*([A-Za-z0-9_+\-]+)", sample, re.IGNORECASE)
    if m_mat:
        material = m_mat.group(1).strip()

    h_int = int(hours) if hours is not None else 0
    m_int = int(round((hours - h_int) * 60)) if hours is not None else 0
    if m_int == 60:
        h_int += 1
        m_int = 0

    return {
        "project_name": Path(filename).stem if filename else "",
        "weight_g": round(weight_g, 2) if weight_g is not None else None,
        "print_hours": h_int if hours is not None else None,
        "print_minutes": m_int if hours is not None else None,
        "material": material,
    }


def parse_slicer_file(file_path: str | Path) -> dict[str, Any]:
    """Analyse un fichier .gcode ou .3mf et retourne les métadonnées trouvées."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {path}")

    suffix = path.suffix.lower()
    if suffix == ".gcode":
        text = path.read_text(encoding="utf-8", errors="ignore")
        return parse_gcode_text(text, filename=path.name)

    if suffix == ".3mf":
        result: dict[str, Any] = {
            "project_name": path.stem,
            "weight_g": None,
            "print_hours": None,
            "print_minutes": None,
            "material": None,
        }
        with zipfile.ZipFile(path, "r") as zf:
            names = zf.namelist()

            # 1. Bambu Studio / OrcaSlicer / PrusaSlicer slice_info.config
            slice_info_candidates = [n for n in names if n.lower().endswith("slice_info.config")]
            if slice_info_candidates:
                xml_bytes = zf.read(slice_info_candidates[0])
                try:
                    root = ET.fromstring(xml_bytes)
                    total_sec = 0.0
                    total_w = 0.0
                    mat_found = None
                    for meta in root.iter("metadata"):
                        k = meta.attrib.get("key", "")
                        v = meta.attrib.get("value", "")
                        if k == "prediction" and v:
                            total_sec += float(v)
                        elif k == "weight" and v:
                            total_w += float(v)
                    for fil in root.iter("filament"):
                        if fil.attrib.get("type") and not mat_found:
                            mat_found = fil.attrib["type"]
                        if fil.attrib.get("used_g") and total_w == 0.0:
                            total_w += float(fil.attrib["used_g"])
                    if total_w > 0:
                        result["weight_g"] = round(total_w, 2)
                    if total_sec > 0:
                        hrs = total_sec / 3600.0
                        h_int = int(hrs)
                        m_int = int(round((hrs - h_int) * 60))
                        if m_int == 60:
                            h_int += 1
                            m_int = 0
                        result["print_hours"] = h_int
                        result["print_minutes"] = m_int
                    if mat_found:
                        result["material"] = mat_found
                except ET.ParseError:
                    pass

            # 2. Fallback : gcode embarqué dans le .3mf
            if result["weight_g"] is None or result["print_hours"] is None:
                gcodes = [n for n in names if n.lower().endswith(".gcode")]
                if gcodes:
                    g_text = zf.read(gcodes[0]).decode("utf-8", errors="ignore")
                    parsed_g = parse_gcode_text(g_text, filename=path.name)
                    for k in ("weight_g", "print_hours", "print_minutes", "material"):
                        if result[k] is None and parsed_g.get(k) is not None:
                            result[k] = parsed_g[k]
        return result

    raise ValueError("Format non supporté. Utilisez un fichier .gcode ou .3mf.")
