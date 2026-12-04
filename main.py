"""Point d'entrée du logiciel PC 3D Devis (PyWebView)."""

from __future__ import annotations

import os
import re
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

import webview

from app.calculator import (
    MATERIAL_PRESETS,
    PrintInputs,
    calculate_print_cost,
    example_inputs,
)
from app.pdf_quote import generate_quote_pdf
from app.storage import (
    EXPORT_DIR,
    append_quote_history,
    deduct_stock,
    delete_profile,
    delete_quote_history,
    delete_stock_item,
    ensure_dirs,
    load_config,
    load_profiles,
    load_quotes_history,
    load_stock,
    next_quote_number,
    save_config,
    save_profile,
    save_stock_item,
)


def _safe_filename(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_") or "Devis"


class DesktopAPI:
    """API exposée à l'interface HTML/JS via window.pywebview.api."""

    def bootstrap(self) -> dict[str, Any]:
        ensure_dirs()
        return {
            "presets": MATERIAL_PRESETS,
            "config": load_config(),
            "profiles": load_profiles(),
            "stock": load_stock(),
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
                    "pdf_path": str(output_path),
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
