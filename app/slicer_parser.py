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
            "plates_count": 1,
        }
        with zipfile.ZipFile(path, "r") as zf:
            names = zf.namelist()

            # 1. Bambu Studio / OrcaSlicer / PrusaSlicer slice_info.config (mono ou multi-plateaux)
            slice_info_candidates = [n for n in names if n.lower().endswith("slice_info.config")]
            if slice_info_candidates:
                total_sec = 0.0
                total_w = 0.0
                mat_found = None
                plate_count = 0

                for si_name in slice_info_candidates:
                    try:
                        root = ET.fromstring(zf.read(si_name))
                    except ET.ParseError:
                        continue

                    plates = list(root.iter("plate"))
                    sections = plates if plates else [root]
                    for sec in sections:
                        plate_sec = 0.0
                        plate_w = 0.0
                        plate_fil_w = 0.0
                        for meta in sec.iter("metadata"):
                            k = meta.attrib.get("key", "")
                            v = meta.attrib.get("value", "")
                            if k == "prediction" and v:
                                try:
                                    plate_sec += float(v)
                                except ValueError:
                                    pass
                            elif k == "weight" and v:
                                try:
                                    plate_w += float(v)
                                except ValueError:
                                    pass
                        for fil in sec.iter("filament"):
                            if fil.attrib.get("type") and not mat_found:
                                mat_found = fil.attrib["type"]
                            if fil.attrib.get("used_g"):
                                try:
                                    plate_fil_w += float(fil.attrib["used_g"])
                                except ValueError:
                                    pass

                        if plate_sec > 0 or plate_w > 0 or plate_fil_w > 0:
                            plate_count += 1
                        total_sec += plate_sec
                        total_w += plate_w if plate_w > 0 else plate_fil_w

                if plate_count > 0:
                    result["plates_count"] = plate_count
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

            # 2. Fallback : tous les fichiers .gcode embarqués dans le .3mf (ex: plate_1.gcode, plate_2.gcode)
            if result["weight_g"] is None or result["print_hours"] is None:
                gcodes = sorted(n for n in names if n.lower().endswith(".gcode"))
                if gcodes:
                    g_total_w = 0.0
                    g_total_h = 0.0
                    g_has_w = False
                    g_has_h = False
                    g_mat = None
                    for gc in gcodes:
                        g_text = zf.read(gc).decode("utf-8", errors="ignore")
                        parsed_g = parse_gcode_text(g_text, filename=path.name)
                        if parsed_g.get("weight_g") is not None:
                            g_total_w += float(parsed_g["weight_g"])
                            g_has_w = True
                        if parsed_g.get("print_hours") is not None:
                            g_total_h += float(parsed_g["print_hours"]) + float(parsed_g.get("print_minutes") or 0) / 60.0
                            g_has_h = True
                        if not g_mat and parsed_g.get("material"):
                            g_mat = parsed_g["material"]

                    if result["weight_g"] is None and g_has_w:
                        result["weight_g"] = round(g_total_w, 2)
                    if result["print_hours"] is None and g_has_h:
                        h_int = int(g_total_h)
                        m_int = int(round((g_total_h - h_int) * 60))
                        if m_int == 60:
                            h_int += 1
                            m_int = 0
                        result["print_hours"] = h_int
                        result["print_minutes"] = m_int
                    if result["material"] is None and g_mat:
                        result["material"] = g_mat
                    result["plates_count"] = max(result["plates_count"], len(gcodes))
        return result

    raise ValueError("Format non supporté. Utilisez un fichier .gcode ou .3mf.")


import struct


def _signed_tri_volume(
    x1: float, y1: float, z1: float,
    x2: float, y2: float, z2: float,
    x3: float, y3: float, z3: float,
) -> float:
    return (
        x1 * (y2 * z3 - y3 * z2)
        + x2 * (y3 * z1 - y1 * z3)
        + x3 * (y1 * z2 - y2 * z1)
    ) / 6.0


def _parse_stl_triangles(raw: bytes, max_tris: int = 18000) -> tuple[list[list[float]], float]:
    """Parse un fichier STL (binaire ou ASCII) et retourne (triangles_decimes, volume_cm3)."""
    tris: list[list[float]] = []
    vol_mm3 = 0.0
    if len(raw) >= 84:
        tri_count = struct.unpack("<I", raw[80:84])[0]
        expected_size = 84 + tri_count * 50
        if expected_size == len(raw) and tri_count > 0:
            step = max(1, tri_count // max_tris)
            for i in range(tri_count):
                offset = 84 + i * 50
                vals = struct.unpack("<12f", raw[offset : offset + 48])
                v = vals[3:12]
                vol_mm3 += _signed_tri_volume(v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8])
                if i % step == 0:
                    tris.append(list(v))
            return tris, round(abs(vol_mm3) / 1000.0, 2)

    # Fallback ASCII STL
    text = raw.decode("utf-8", errors="ignore")
    verts = re.findall(
        r"vertex\s+([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s+([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s+([+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)",
        text,
    )
    total = len(verts) // 3
    step = max(1, total // max_tris)
    for i in range(total):
        v1 = verts[i * 3]
        v2 = verts[i * 3 + 1]
        v3 = verts[i * 3 + 2]
        t = [
            float(v1[0]), float(v1[1]), float(v1[2]),
            float(v2[0]), float(v2[1]), float(v2[2]),
            float(v3[0]), float(v3[1]), float(v3[2]),
        ]
        vol_mm3 += _signed_tri_volume(t[0], t[1], t[2], t[3], t[4], t[5], t[6], t[7], t[8])
        if i % step == 0:
            tris.append(t)
    return tris, round(abs(vol_mm3) / 1000.0, 2)


def _parse_3mf_triangles(zf: zipfile.ZipFile, max_tris: int = 18000) -> tuple[list[list[float]], float]:
    """Extrait les triangles et le volume (cm³) depuis les fichiers .model d'une archive .3mf."""
    model_files = [n for n in zf.namelist() if n.lower().endswith(".model")]
    all_tris: list[list[float]] = []
    vol_mm3 = 0.0
    for mf in model_files:
        try:
            root = ET.fromstring(zf.read(mf))
        except ET.ParseError:
            continue
        for mesh in root.iter():
            if not mesh.tag.lower().endswith("mesh"):
                continue
            vertices: list[tuple[float, float, float]] = []
            for child in mesh:
                tag_l = child.tag.lower()
                if tag_l.endswith("vertices"):
                    for v in child:
                        vertices.append((
                            float(v.attrib.get("x", 0)),
                            float(v.attrib.get("y", 0)),
                            float(v.attrib.get("z", 0)),
                        ))
                elif tag_l.endswith("triangles") and vertices:
                    tri_elems = list(child)
                    for t in tri_elems:
                        i1 = int(t.attrib.get("v1", 0))
                        i2 = int(t.attrib.get("v2", 0))
                        i3 = int(t.attrib.get("v3", 0))
                        if i1 < len(vertices) and i2 < len(vertices) and i3 < len(vertices):
                            v1, v2, v3 = vertices[i1], vertices[i2], vertices[i3]
                            vol_mm3 += _signed_tri_volume(v1[0], v1[1], v1[2], v2[0], v2[1], v2[2], v3[0], v3[1], v3[2])
                            all_tris.append([v1[0], v1[1], v1[2], v2[0], v2[1], v2[2], v3[0], v3[1], v3[2]])
    if len(all_tris) > max_tris:
        step = max(1, len(all_tris) // max_tris)
        all_tris = all_tris[::step]
    return all_tris, round(abs(vol_mm3) / 1000.0, 2)


def extract_mesh_preview(file_path: str | Path) -> dict[str, Any]:
    """Retourne les triangles décimés, les dimensions (mm) et le volume (cm³) pour .stl / .3mf."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Fichier introuvable : {path}")
    suffix = path.suffix.lower()
    tris: list[list[float]] = []
    volume_cm3 = 0.0

    if suffix == ".stl":
        tris, volume_cm3 = _parse_stl_triangles(path.read_bytes())
    elif suffix == ".3mf":
        with zipfile.ZipFile(path, "r") as zf:
            tris, volume_cm3 = _parse_3mf_triangles(zf)
    else:
        return {"has_mesh": False, "triangles": [], "dimensions": None, "volume_cm3": 0.0}

    if not tris:
        return {"has_mesh": False, "triangles": [], "dimensions": None, "volume_cm3": 0.0}

    xs = [t[i] for t in tris for i in (0, 3, 6)]
    ys = [t[i] for t in tris for i in (1, 4, 7)]
    zs = [t[i] for t in tris for i in (2, 5, 8)]
    dims = {
        "x": round(max(xs) - min(xs), 1),
        "y": round(max(ys) - min(ys), 1),
        "z": round(max(zs) - min(zs), 1),
    }
    return {
        "has_mesh": True,
        "triangles": tris,
        "dimensions": dims,
        "volume_cm3": volume_cm3,
    }
