"""Point d'entrée du logiciel PC 3D Devis (PyWebView)."""

from __future__ import annotations

import base64
import json
import os
import re
import sys
import tempfile
import urllib.request
import webbrowser
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Any

import webview

from app import APP_VERSION, GITHUB_REPO
from app.calculator import (
    MATERIAL_PRESETS,
    PrintInputs,
    calculate_print_cost,
    example_inputs,
)
from app.pdf_quote import generate_quote_pdf
from app.slicer_parser import extract_mesh_preview, parse_slicer_file
from app.storage import (
    EXPORT_DIR,
    append_quote_history,
    deduct_stock,
    delete_catalog_item,
    delete_client,
    delete_production_order,
    delete_profile,
    delete_quote_history,
    delete_stock_item,
    ensure_dirs,
    load_catalog,
    load_clients,
    load_config,
    load_production,
    load_profiles,
    load_quotes_history,
    load_stock,
    next_invoice_number,
    next_quote_number,
    save_catalog_item,
    save_client,
    save_company_logo,
    save_config,
    save_profile,
    save_stock_item,
    update_production_order,
    update_quote_status,
)


def _safe_filename(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_") or "Devis"


class DesktopAPI:
    """API exposée à l'interface HTML/JS via window.pywebview.api."""

    def bootstrap(self) -> dict[str, Any]:
        ensure_dirs()
        return {
            "app_version": APP_VERSION,
            "presets": MATERIAL_PRESETS,
            "config": load_config(),
            "profiles": load_profiles(),
            "stock": load_stock(),
            "clients": load_clients(),
            "catalog": load_catalog(),
            "production": load_production(),
            "next_quote_number": next_quote_number(increment=False),
        }

    def calculate(self, raw_inputs: dict[str, Any]) -> dict[str, Any]:
        allowed = set(PrintInputs.__dataclass_fields__.keys())
        filtered = {k: v for k, v in raw_inputs.items() if k in allowed}
        inputs = PrintInputs(**filtered)
        return calculate_print_cost(inputs).to_dict()

    def get_example(self) -> dict[str, Any]:
        return asdict(example_inputs())

    def save_company(self, company_data: dict[str, Any]) -> dict[str, Any]:
        cfg = load_config()
        existing_logo = (cfg.get("company") or {}).get("logo_path", "")
        if "logo_path" not in company_data:
            company_data["logo_path"] = existing_logo
        cfg["company"] = company_data
        save_config(cfg)
        return {"ok": True}

    def get_history(self) -> list[dict[str, Any]]:
        return load_quotes_history()

    def delete_history_item(
        self,
        entry_id: str | None = None,
        index: int | None = None,
        delete_pdf: bool = False,
    ) -> list[dict[str, Any]]:
        return delete_quote_history(entry_id=entry_id, index=index, delete_pdf=delete_pdf)

    def get_profiles(self) -> list[dict[str, Any]]:
        return load_profiles()

    def save_machine_profile(self, profile: dict[str, Any]) -> list[dict[str, Any]]:
        return save_profile(profile)

    def delete_machine_profile(self, profile_id: str) -> list[dict[str, Any]]:
        return delete_profile(profile_id)

    def get_stock(self) -> list[dict[str, Any]]:
        return load_stock()

    def save_stock_item(self, item: dict[str, Any]) -> list[dict[str, Any]]:
        return save_stock_item(item)

    def delete_stock_item(self, item_id: str) -> list[dict[str, Any]]:
        return delete_stock_item(item_id)

    def deduct_stock_item(self, item_id: str, amount: float) -> list[dict[str, Any]]:
        return deduct_stock(item_id, amount)

    def pick_slicer_file(self) -> dict[str, Any]:
        if not webview.windows:
            return {"ok": False, "error": "Fenêtre non disponible"}
        try:
            paths = webview.windows[0].create_file_dialog(
                webview.FileDialog.OPEN,
                allow_multiple=True,
                file_types=("Modeles 3D (*.3mf;*.stl;*.gcode)", "Tous les fichiers (*.*)"),
            )
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        if not paths:
            return {"ok": False, "cancelled": True}

        items: list[dict[str, Any]] = []
        for p in paths:
            res = self.parse_slicer_path(p)
            if not res.get("ok"):
                return res
            items.append(res)
        return {"ok": True, "items": items}

    def parse_slicer_paths(self, path_strs: list[str]) -> dict[str, Any]:
        """Agrège plusieurs fichiers (.gcode, .3mf, .stl) sélectionnés ensemble."""
        try:
            total_w = 0.0
            total_h = 0.0
            has_w = False
            has_h = False
            any_estimated = False
            material = None
            total_plates = 0
            total_vol = 0.0
            combined_tris: list[list[float]] = []
            names: list[str] = []

            for p_str in path_strs:
                single = self.parse_slicer_path(p_str)
                if not single.get("ok"):
                    return single
                d = single.get("data") or {}
                m = single.get("mesh") or {}

                if d.get("project_name"):
                    names.append(d["project_name"])
                if d.get("weight_g") is not None:
                    total_w += float(d["weight_g"])
                    has_w = True
                if d.get("print_hours") is not None:
                    total_h += float(d["print_hours"]) + float(d.get("print_minutes") or 0) / 60.0
                    has_h = True
                if d.get("estimated"):
                    any_estimated = True
                if not material and d.get("material"):
                    material = d["material"]
                total_plates += int(d.get("plates_count") or 1)
                total_vol += float(m.get("volume_cm3") or 0.0)
                if m.get("has_mesh") and m.get("triangles"):
                    combined_tris.extend(m["triangles"])

            h_int = int(total_h)
            m_int = int(round((total_h - h_int) * 60))
            if m_int == 60:
                h_int += 1
                m_int = 0

            # Décimation globale si cumul > 80 000 triangles
            if len(combined_tris) > 80000:
                step = max(1, len(combined_tris) // 80000)
                combined_tris = combined_tris[::step]

            dims = None
            if combined_tris:
                xs = [t[i] for t in combined_tris for i in (0, 3, 6)]
                ys = [t[i] for t in combined_tris for i in (1, 4, 7)]
                zs = [t[i] for t in combined_tris for i in (2, 5, 8)]
                dims = {
                    "x": round(max(xs) - min(xs), 1),
                    "y": round(max(ys) - min(ys), 1),
                    "z": round(max(zs) - min(zs), 1),
                }

            proj_name = names[0] if len(names) == 1 else f"{names[0]} (+{len(names) - 1})" if names else "Projet multi-fichiers"
            return {
                "ok": True,
                "data": {
                    "project_name": proj_name,
                    "weight_g": round(total_w, 2) if has_w else None,
                    "print_hours": h_int if has_h else None,
                    "print_minutes": m_int if has_h else None,
                    "material": material,
                    "plates_count": max(total_plates, len(path_strs)),
                    "estimated": any_estimated,
                    "volume_cm3": round(total_vol, 2),
                },
                "mesh": {
                    "has_mesh": bool(combined_tris),
                    "triangles": combined_tris,
                    "dimensions": dims,
                    "volume_cm3": round(total_vol, 2),
                },
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def parse_slicer_path(self, path_str: str) -> dict[str, Any]:
        try:
            p = Path(path_str)
            suffix = p.suffix.lower()
            data: dict[str, Any] = {
                "filename": p.name,
                "project_name": p.stem,
                "weight_g": None,
                "print_hours": None,
                "print_minutes": None,
                "material": None,
                "estimated": False,
            }
            if suffix in (".gcode", ".3mf"):
                data = parse_slicer_file(p)
                data["filename"] = p.name
                data.setdefault("estimated", False)
            mesh = {"has_mesh": False, "triangles": [], "dimensions": None, "volume_cm3": 0.0}
            if suffix in (".stl", ".3mf"):
                mesh = extract_mesh_preview(p)

            # Si STL brut ou 3MF non slicé : estimation automatique depuis le volume 3D
            vol_cm3 = float(mesh.get("volume_cm3") or 0.0)
            if vol_cm3 > 0 and (data.get("weight_g") is None or data.get("print_hours") is None):
                if data.get("weight_g") is None:
                    data["weight_g"] = max(1.0, round(vol_cm3 * 0.50, 1))
                if data.get("print_hours") is None:
                    est_total_h = max(10.0 / 60.0, float(data["weight_g"]) / 12.0)
                    h_int = int(est_total_h)
                    m_int = int(round((est_total_h - h_int) * 60))
                    if m_int == 60:
                        h_int += 1
                        m_int = 0
                    data["print_hours"] = h_int
                    data["print_minutes"] = m_int
                data["estimated"] = True
                data["volume_cm3"] = vol_cm3

            return {"ok": True, "data": data, "mesh": mesh}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def parse_slicer_bytes(self, filename: str, b64_data: str) -> dict[str, Any]:
        """Analyse un fichier déposé en glisser-déposer (encodé en base64)."""
        try:
            raw = base64.b64decode(b64_data)
            suffix = Path(filename).suffix.lower()
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_path = Path(tmpdir) / Path(filename).name
                tmp_path.write_bytes(raw)
                res = self.parse_slicer_path(str(tmp_path))
                if res.get("ok") and res.get("data"):
                    res["data"]["filename"] = Path(filename).name
                    res["data"]["project_name"] = Path(filename).stem
                return res
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def save_preferences(self, language: str | None = None, theme: str | None = None) -> dict[str, Any]:
        cfg = load_config()
        if language in ("fr", "en"):
            cfg["language"] = language
        if theme in ("ember", "cyber", "emerald", "royal", "light"):
            cfg["theme"] = theme
        save_config(cfg)
        return {"ok": True, "language": cfg.get("language", "fr"), "theme": cfg.get("theme", "ember")}

    def get_dashboard_stats(self) -> dict[str, Any]:
        history = load_quotes_history()
        stock = load_stock()
        total_quotes = len(history)
        accepted = [h for h in history if h.get("status") == "Accepté"]
        pending = [h for h in history if h.get("status", "En attente") == "En attente"]
        cancelled = [h for h in history if h.get("status") in ("Annulé", "Refusé")]

        ca_accepted = round(sum(float(h.get("total_ttc") or 0.0) for h in accepted), 2)
        ca_pending = round(sum(float(h.get("total_ttc") or 0.0) for h in pending), 2)
        conv_rate = round((len(accepted) / total_quotes * 100.0), 1) if total_quotes > 0 else 0.0

        by_month: dict[str, float] = {}
        by_client: dict[str, float] = {}
        for h in accepted:
            ttc = float(h.get("total_ttc") or 0.0)
            date_str = str(h.get("issue_date") or "")
            parts = date_str.split("/")
            month_key = f"{parts[1]}/{parts[2]}" if len(parts) == 3 else "Autre"
            by_month[month_key] = round(by_month.get(month_key, 0.0) + ttc, 2)
            cname = str(h.get("client_name") or "Client")
            by_client[cname] = round(by_client.get(cname, 0.0) + ttc, 2)

        top_clients = sorted(by_client.items(), key=lambda x: x[1], reverse=True)[:5]
        stock_value = round(
            sum((float(s.get("remaining_g") or 0.0) / 1000.0) * float(s.get("price_per_kg") or 0.0) for s in stock),
            2,
        )

        return {
            "total_quotes": total_quotes,
            "accepted_count": len(accepted),
            "pending_count": len(pending),
            "cancelled_count": len(cancelled),
            "ca_accepted": ca_accepted,
            "ca_pending": ca_pending,
            "conversion_rate": conv_rate,
            "stock_value": stock_value,
            "by_month": [{"month": k, "total": v} for k, v in list(by_month.items())[-6:]],
            "top_clients": [{"name": k, "total": v} for k, v in top_clients],
        }

    def pick_logo_file(self) -> dict[str, Any]:
        if not webview.windows:
            return {"ok": False, "error": "Fenêtre non disponible"}
        try:
            paths = webview.windows[0].create_file_dialog(
                webview.FileDialog.OPEN,
                file_types=("Images (*.png;*.jpg;*.jpeg)",),
            )
        except Exception as exc:
            return {"ok": False, "error": str(exc)}
        if not paths:
            return {"ok": False, "cancelled": True}
        try:
            dest = save_company_logo(paths[0])
            return {"ok": True, "logo_path": dest}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def clear_company_logo(self) -> dict[str, Any]:
        cfg = load_config()
        cfg["company"]["logo_path"] = ""
        save_config(cfg)
        return {"ok": True}

    def get_clients(self) -> list[dict[str, Any]]:
        return load_clients()

    def save_client_entry(self, client: dict[str, Any]) -> list[dict[str, Any]]:
        return save_client(client)

    def delete_client_entry(self, client_id: str) -> list[dict[str, Any]]:
        return delete_client(client_id)

    def get_catalog(self) -> list[dict[str, Any]]:
        return load_catalog()

    def save_catalog_entry(self, item: dict[str, Any]) -> list[dict[str, Any]]:
        return save_catalog_item(item)

    def delete_catalog_entry(self, item_id: str) -> list[dict[str, Any]]:
        return delete_catalog_item(item_id)

    def set_quote_status(self, entry_id: str, status: str) -> dict[str, Any]:
        history, deducted_g, restocked_g = update_quote_status(entry_id, status)
        return {
            "history": history,
            "stock": load_stock(),
            "production": load_production(),
            "deducted_g": deducted_g,
            "restocked_g": restocked_g,
        }

    def get_production(self) -> list[dict[str, Any]]:
        return load_production()

    def update_production_item(
        self,
        order_id: str,
        stage: str | None = None,
        tracking_number: str | None = None,
        notes: str | None = None,
    ) -> list[dict[str, Any]]:
        return update_production_order(order_id, stage=stage, tracking_number=tracking_number, notes=notes)

    def delete_production_item(self, order_id: str) -> list[dict[str, Any]]:
        return delete_production_order(order_id)

    def export_delivery_note_pdf(self, order_id: str) -> dict[str, Any]:
        try:
            orders = load_production()
            order = next((o for o in orders if o.get("id") == order_id), None)
            if not order:
                return {"ok": False, "error": "Commande introuvable."}

            cfg = load_config()
            src_num = order.get("quote_number") or "001"
            bl_num = f"BL-{src_num}"
            client_name = order.get("client_name") or "Client"
            filename = f"{_safe_filename(bl_num)}_{_safe_filename(client_name)}.pdf"
            output_path = EXPORT_DIR / filename

            bl_data = {
                "doc_type": "BON DE LIVRAISON",
                "quote_number": bl_num,
                "source_quote_number": src_num,
                "tracking_number": order.get("tracking_number") or "",
                "issue_date": datetime.now().strftime("%d/%m/%Y"),
                "company": cfg.get("company", {}),
                "client": order.get("client") or {"name": client_name, "email": order.get("client_email", "")},
                "items": order.get("items") or [],
                "language": cfg.get("language", "fr"),
                "theme": cfg.get("theme", "ember"),
            }
            generate_quote_pdf(bl_data, output_path)
            os.startfile(str(output_path))
            return {"ok": True, "filename": filename, "path": str(output_path)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def convert_quote_to_invoice(self, entry_id: str) -> dict[str, Any]:
        try:
            history = load_quotes_history()
            entry = next((h for h in history if h.get("id") == entry_id), None)
            if not entry:
                return {"ok": False, "error": "Devis introuvable dans l'historique."}
            payload = entry.get("quote_payload")
            if not payload:
                return {"ok": False, "error": "Ce devis ancien ne contient pas les lignes détaillées."}

            cfg = load_config()
            inv_num = next_invoice_number(increment=True)
            client_name = (payload.get("client") or {}).get("name") or entry.get("client_name") or "Client"
            filename = f"{_safe_filename(inv_num)}_{_safe_filename(client_name)}.pdf"
            output_path = EXPORT_DIR / filename

            invoice_data = dict(payload)
            invoice_data["doc_type"] = "FACTURE"
            invoice_data["source_quote_number"] = payload.get("quote_number") or entry.get("quote_number")
            invoice_data["quote_number"] = inv_num
            invoice_data["issue_date"] = datetime.now().strftime("%d/%m/%Y")
            invoice_data["company"] = cfg.get("company", {})
            invoice_data["language"] = cfg.get("language", "fr")
            invoice_data["theme"] = cfg.get("theme", "ember")

            generate_quote_pdf(invoice_data, output_path)
            _, deducted_g, _ = update_quote_status(entry_id, "Accepté")
            os.startfile(str(output_path))
            return {
                "ok": True,
                "filename": filename,
                "path": str(output_path),
                "stock": load_stock(),
                "production": load_production(),
                "deducted_g": deducted_g,
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def check_for_updates(self) -> dict[str, Any]:
        try:
            url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
            req = urllib.request.Request(url, headers={"User-Agent": "3D-Devis-Updater"})
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            tag = str(data.get("tag_name") or "").lstrip("v")
            html_url = str(data.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases")
            if tag and tuple(int(x) for x in tag.split(".")[:3]) > tuple(int(x) for x in APP_VERSION.split(".")[:3]):
                return {"available": True, "latest_version": tag, "url": html_url}
            return {"available": False, "latest_version": tag or APP_VERSION, "url": html_url}
        except Exception:
            return {"available": False}

    def open_url(self, url: str) -> bool:
        webbrowser.open(url)
        return True

    def open_path(self, path_str: str) -> bool:
        path = Path(path_str)
        if not path.exists():
            return False
        os.startfile(str(path))
        return True

    def open_export_folder(self) -> bool:
        ensure_dirs()
        os.startfile(str(EXPORT_DIR))
        return True

    def export_quote_pdf(self, payload: dict[str, Any]) -> dict[str, Any]:
        try:
            cfg = load_config()
            quote_num = payload.get("quote_number") or next_quote_number(increment=True)
            # Incrémente le compteur si c'est le prochain numéro séquentiel
            if quote_num == next_quote_number(increment=False):
                next_quote_number(increment=True)

            client_name = (payload.get("client") or {}).get("name") or "Client"
            filename = f"{_safe_filename(quote_num)}_{_safe_filename(client_name)}.pdf"
            output_path = EXPORT_DIR / filename

            quote_data = {
                "quote_number": quote_num,
                "issue_date": payload.get("issue_date"),
                "discount_percent": payload.get("discount_percent", 0),
                "delivery_delay": payload.get("delivery_delay", ""),
                "notes": payload.get("notes", ""),
                "company": cfg.get("company", {}),
                "client": payload.get("client", {}),
                "items": payload.get("items", []),
                "language": cfg.get("language", "fr"),
                "theme": cfg.get("theme", "ember"),
            }

            generate_quote_pdf(quote_data, output_path)

            # Calcul du total TTC pour l'historique
            subtotal_ht = sum(
                max(1, int(i.get("quantity", 1))) * float(i.get("unit_ht", 0.0))
                for i in quote_data["items"]
            )
            total_vat = sum(
                max(1, int(i.get("quantity", 1)))
                * float(i.get("unit_ht", 0.0))
                * (float(i.get("vat_percent", 0.0)) / 100.0)
                for i in quote_data["items"]
            )
            disc = max(0.0, float(quote_data.get("discount_percent", 0.0) or 0.0)) / 100.0
            total_ttc = round((subtotal_ht + total_vat) * (1.0 - disc), 2)

            append_quote_history(
                {
                    "quote_number": quote_num,
                    "client_name": client_name,
                    "issue_date": quote_data["issue_date"],
                    "total_ttc": total_ttc,
                    "status": "En attente",
                    "pdf_path": str(output_path),
                    "quote_payload": quote_data,
                }
            )

            os.startfile(str(output_path))
            return {
                "ok": True,
                "filename": filename,
                "path": str(output_path),
                "next_quote_number": next_quote_number(increment=False),
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}


def _resource_path(relative_path: str) -> Path:
    """Résout le chemin des ressources (compatible PyInstaller _MEIPASS)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative_path


def main() -> None:
    ui_index = _resource_path("app/ui/index.html")
    api = DesktopAPI()
    webview.create_window(
        title="3D Devis — Calculateur & Devis Impression 3D",
        url=ui_index.as_uri(),
        js_api=api,
        width=1340,
        height=880,
        min_size=(960, 680),
        background_color="#0c0c0e",
    )
    webview.start()


if __name__ == "__main__":
    main()
