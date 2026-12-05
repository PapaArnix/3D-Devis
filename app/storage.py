"""Persistance locale (profil entreprise, historique des devis, compteur)."""

from __future__ import annotations

import json
import os
import shutil
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any


def _app_base_dir() -> Path:
    """Dossier unique de stockage (Documents\\3D Devis si installé/compilé, sinon racine du projet)."""
    if getattr(sys, "frozen", False):
        docs = Path.home() / "Documents"
        if docs.exists():
            return docs / "3D Devis"
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            return Path(local_app_data) / "3D Devis"
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


_BASE_DIR = _app_base_dir()
DATA_DIR = _BASE_DIR / "data"
CONFIG_FILE = DATA_DIR / "config.json"
QUOTES_FILE = DATA_DIR / "quotes_history.json"
PROFILES_FILE = DATA_DIR / "machine_profiles.json"
STOCK_FILE = DATA_DIR / "filament_stock.json"
CLIENTS_FILE = DATA_DIR / "clients.json"
CATALOG_FILE = DATA_DIR / "parts_catalog.json"
PRODUCTION_FILE = DATA_DIR / "production_orders.json"
EXPORT_DIR = _BASE_DIR / "devis_pdf"


DEFAULT_CONFIG: dict[str, Any] = {
    "company": {
        "name": "Mon Atelier 3D",
        "address": "12 Rue de l'Impression, 75000 Paris",
        "phone": "06 00 00 00 00",
        "email": "contact@monatelier3d.fr",
        "siret": "",
        "vat_mention": "TVA non applicable, art. 293 B du CGI",
        "payment_terms": "Paiement à réception de facture ou 30% d'acompte à la commande.",
        "validity_days": 30,
        "logo_path": "",
        "iban": "",
        "payment_link": "",
    },
    "defaults": {
        "kwh_price": 0.21,
        "machine_price": 680.0,
        "machine_lifetime_h": 4000.0,
        "maintenance_per_h": 0.15,
        "labor_rate_per_h": 15.0,
    },
    "language": "fr",
    "theme": "ember",
    "last_quote_seq": 0,
    "last_invoice_seq": 0,
}


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)


def load_config() -> dict[str, Any]:
    ensure_dirs()
    if not CONFIG_FILE.exists():
        save_config(DEFAULT_CONFIG)
        return json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        # Merge missing keys from DEFAULT_CONFIG
        for key, val in DEFAULT_CONFIG.items():
            if key not in data:
                data[key] = val
            elif isinstance(val, dict) and isinstance(data[key], dict):
                for sub_k, sub_v in val.items():
                    data[key].setdefault(sub_k, sub_v)
        return data
    except (json.JSONDecodeError, OSError):
        return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(config: dict[str, Any]) -> None:
    ensure_dirs()
    CONFIG_FILE.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")


def next_quote_number(increment: bool = False) -> str:
    config = load_config()
    seq = int(config.get("last_quote_seq", 0)) + 1
    if increment:
        config["last_quote_seq"] = seq
        save_config(config)
    year = datetime.now().year
    return f"DEV-{year}-{seq:03d}"


def load_quotes_history() -> list[dict[str, Any]]:
    ensure_dirs()
    if not QUOTES_FILE.exists():
        return []
    try:
        return json.loads(QUOTES_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def append_quote_history(entry: dict[str, Any]) -> None:
    ensure_dirs()
    entry.setdefault("id", str(uuid.uuid4())[:8])
    history = load_quotes_history()
    history.insert(0, entry)
    QUOTES_FILE.write_text(json.dumps(history[:100], indent=2, ensure_ascii=False), encoding="utf-8")



def delete_quote_history(entry_id: str | None = None, index: int | None = None, delete_pdf: bool = False) -> list[dict[str, Any]]:
    """Supprime un devis de l'historique (par id ou index) et optionnellement son PDF."""
    ensure_dirs()
    history = load_quotes_history()
    removed: dict[str, Any] | None = None

    if entry_id:
        new_history = []
        for item in history:
            if item.get("id") == entry_id and removed is None:
                removed = item
            else:
                new_history.append(item)
        history = new_history
    elif index is not None and 0 <= index < len(history):
        removed = history.pop(index)

    if removed and delete_pdf and removed.get("pdf_path"):
        pdf_file = Path(removed["pdf_path"])
        if pdf_file.exists():
            try:
                pdf_file.unlink()
            except OSError:
                pass

    QUOTES_FILE.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")
    return history


DEFAULT_PROFILES: list[dict[str, Any]] = [
    {
        "id": "default-fdm",
        "name": "FDM Standard (ex: Bambu / Prusa)",
        "technology": "FDM",
        "avg_power_w": 180.0,
        "machine_price": 680.0,
        "machine_lifetime_h": 4000.0,
        "maintenance_per_h": 0.15,
        "kwh_price": 0.21,
        "labor_rate_per_h": 15.0,
    },
    {
        "id": "default-resin",
        "name": "Résine SLA / MSLA",
        "technology": "RESIN",
        "avg_power_w": 90.0,
        "machine_price": 450.0,
        "machine_lifetime_h": 2500.0,
        "maintenance_per_h": 0.25,
        "kwh_price": 0.21,
        "labor_rate_per_h": 18.0,
    },
]


def load_profiles() -> list[dict[str, Any]]:
    ensure_dirs()
    if not PROFILES_FILE.exists():
        PROFILES_FILE.write_text(json.dumps(DEFAULT_PROFILES, indent=2, ensure_ascii=False), encoding="utf-8")
        return json.loads(json.dumps(DEFAULT_PROFILES))
    try:
        data = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return json.loads(json.dumps(DEFAULT_PROFILES))


def save_profile(profile: dict[str, Any]) -> list[dict[str, Any]]:
    ensure_dirs()
    profiles = load_profiles()
    pid = profile.get("id") or str(uuid.uuid4())[:8]
    profile["id"] = pid

    for idx, existing in enumerate(profiles):
        if existing.get("id") == pid:
            profiles[idx] = profile
            break
    else:
        profiles.append(profile)

    PROFILES_FILE.write_text(json.dumps(profiles, indent=2, ensure_ascii=False), encoding="utf-8")
    return profiles


def delete_profile(profile_id: str) -> list[dict[str, Any]]:
    ensure_dirs()
    profiles = [p for p in load_profiles() if p.get("id") != profile_id]
    PROFILES_FILE.write_text(json.dumps(profiles, indent=2, ensure_ascii=False), encoding="utf-8")
    return profiles


def load_stock() -> list[dict[str, Any]]:
    ensure_dirs()
    if not STOCK_FILE.exists():
        return []
    try:
        data = json.loads(STOCK_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_stock_item(item: dict[str, Any]) -> list[dict[str, Any]]:
    ensure_dirs()
    stock = load_stock()
    sid = item.get("id") or str(uuid.uuid4())[:8]
    item["id"] = sid

    for idx, existing in enumerate(stock):
        if existing.get("id") == sid:
            stock[idx] = item
            break
    else:
        stock.insert(0, item)

    STOCK_FILE.write_text(json.dumps(stock, indent=2, ensure_ascii=False), encoding="utf-8")
    return stock


def delete_stock_item(item_id: str) -> list[dict[str, Any]]:
    ensure_dirs()
    stock = [s for s in load_stock() if s.get("id") != item_id]
    STOCK_FILE.write_text(json.dumps(stock, indent=2, ensure_ascii=False), encoding="utf-8")
    return stock


def deduct_stock(item_id: str, amount: float) -> list[dict[str, Any]]:
    ensure_dirs()
    stock = load_stock()
    for item in stock:
        if item.get("id") == item_id:
            remaining = max(0.0, float(item.get("remaining_g", 0.0)) - max(0.0, float(amount)))
            item["remaining_g"] = round(remaining, 2)
            break
    STOCK_FILE.write_text(json.dumps(stock, indent=2, ensure_ascii=False), encoding="utf-8")
    return stock


def restock_stock(item_id: str, amount: float) -> list[dict[str, Any]]:
    """Remet en stock une quantité de filament/résine (ex: devis annulé)."""
    ensure_dirs()
    stock = load_stock()
    for item in stock:
        if item.get("id") == item_id:
            remaining = float(item.get("remaining_g", 0.0)) + max(0.0, float(amount))
            item["remaining_g"] = round(remaining, 2)
            break
    STOCK_FILE.write_text(json.dumps(stock, indent=2, ensure_ascii=False), encoding="utf-8")
    return stock


def next_invoice_number(increment: bool = False) -> str:
    config = load_config()
    seq = int(config.get("last_invoice_seq", 0)) + 1
    if increment:
        config["last_invoice_seq"] = seq
        save_config(config)
    year = datetime.now().year
    return f"FAC-{year}-{seq:03d}"


def save_company_logo(src_path: str | Path) -> str:
    """Copie le logo dans DATA_DIR et met à jour la configuration."""
    ensure_dirs()
    src = Path(src_path)
    if not src.exists():
        raise FileNotFoundError(f"Logo introuvable : {src}")
    ext = src.suffix.lower() or ".png"
    dest = DATA_DIR / f"company_logo{ext}"
    shutil.copy2(src, dest)
    cfg = load_config()
    cfg["company"]["logo_path"] = str(dest)
    save_config(cfg)
    return str(dest)


def update_quote_status(entry_id: str, status: str) -> tuple[list[dict[str, Any]], float, float]:
    """Met à jour le statut d'un devis : déduit le stock sur 'Accepté', restocke sur 'Annulé'."""
    ensure_dirs()
    history = load_quotes_history()
    deducted_total_g = 0.0
    restocked_total_g = 0.0

    for item in history:
        if item.get("id") == entry_id:
            item["status"] = status
            payload = item.get("quote_payload") or {}
            if status == "Accepté" and not item.get("stock_deducted"):
                for line in payload.get("items", []):
                    qty = max(1, int(line.get("quantity", 1)))
                    for usage in line.get("stock_usage", []):
                        spool_id = usage.get("spool_id")
                        grams = float(usage.get("grams_per_piece", 0.0)) * qty
                        if spool_id and grams > 0:
                            deduct_stock(spool_id, grams)
                            deducted_total_g += grams
                item["stock_deducted"] = True
            elif status == "Annulé" and item.get("stock_deducted"):
                for line in payload.get("items", []):
                    qty = max(1, int(line.get("quantity", 1)))
                    for usage in line.get("stock_usage", []):
                        spool_id = usage.get("spool_id")
                        grams = float(usage.get("grams_per_piece", 0.0)) * qty
                        if spool_id and grams > 0:
                            restock_stock(spool_id, grams)
                            restocked_total_g += grams
                item["stock_deducted"] = False
            if status == "Accepté":
                add_production_from_quote(item)
            elif status in ("Annulé", "Refusé"):
                remove_production_by_quote_id(entry_id)
            break

    QUOTES_FILE.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")
    return history, round(deducted_total_g, 2), round(restocked_total_g, 2)


def load_clients() -> list[dict[str, Any]]:
    ensure_dirs()
    if not CLIENTS_FILE.exists():
        return []
    try:
        data = json.loads(CLIENTS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_client(client: dict[str, Any]) -> list[dict[str, Any]]:
    ensure_dirs()
    clients = load_clients()
    cid = client.get("id") or str(uuid.uuid4())[:8]
    client["id"] = cid
    for idx, existing in enumerate(clients):
        if existing.get("id") == cid:
            clients[idx] = client
            break
    else:
        clients.append(client)
    CLIENTS_FILE.write_text(json.dumps(clients, indent=2, ensure_ascii=False), encoding="utf-8")
    return clients


def delete_client(client_id: str) -> list[dict[str, Any]]:
    ensure_dirs()
    clients = [c for c in load_clients() if c.get("id") != client_id]
    CLIENTS_FILE.write_text(json.dumps(clients, indent=2, ensure_ascii=False), encoding="utf-8")
    return clients


def load_catalog() -> list[dict[str, Any]]:
    ensure_dirs()
    if not CATALOG_FILE.exists():
        return []
    try:
        data = json.loads(CATALOG_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def save_catalog_item(item: dict[str, Any]) -> list[dict[str, Any]]:
    ensure_dirs()
    catalog = load_catalog()
    cid = item.get("id") or str(uuid.uuid4())[:8]
    item["id"] = cid
    for idx, existing in enumerate(catalog):
        if existing.get("id") == cid:
            catalog[idx] = item
            break
    else:
        catalog.insert(0, item)
    CATALOG_FILE.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    return catalog


def delete_catalog_item(item_id: str) -> list[dict[str, Any]]:
    ensure_dirs()
    catalog = [c for c in load_catalog() if c.get("id") != item_id]
    CATALOG_FILE.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    return catalog


def load_production() -> list[dict[str, Any]]:
    ensure_dirs()
    if not PRODUCTION_FILE.exists():
        return []
    try:
        data = json.loads(PRODUCTION_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def _save_production(orders: list[dict[str, Any]]) -> None:
    ensure_dirs()
    PRODUCTION_FILE.write_text(json.dumps(orders, indent=2, ensure_ascii=False), encoding="utf-8")


def add_production_from_quote(quote_entry: dict[str, Any]) -> list[dict[str, Any]]:
    """Crée une commande de production depuis un devis accepté (sans doublon)."""
    orders = load_production()
    qid = quote_entry.get("id")
    if qid and any(o.get("quote_id") == qid for o in orders):
        return orders

    payload = quote_entry.get("quote_payload") or {}
    client = payload.get("client") or {}
    order = {
        "id": str(uuid.uuid4())[:8],
        "quote_id": qid or "",
        "quote_number": quote_entry.get("quote_number") or "",
        "client_name": client.get("name") or quote_entry.get("client_name") or "Client",
        "client_email": client.get("email") or "",
        "client": client,
        "items": payload.get("items") or [],
        "stage": "À imprimer",
        "tracking_number": "",
        "notes": payload.get("notes") or "",
        "created_at": datetime.now().strftime("%d/%m/%Y"),
    }
    orders.insert(0, order)
    _save_production(orders)
    return orders


def remove_production_by_quote_id(quote_id: str) -> list[dict[str, Any]]:
    orders = [o for o in load_production() if o.get("quote_id") != quote_id]
    _save_production(orders)
    return orders


def update_production_order(
    order_id: str,
    stage: str | None = None,
    tracking_number: str | None = None,
    notes: str | None = None,
) -> list[dict[str, Any]]:
    orders = load_production()
    for o in orders:
        if o.get("id") == order_id:
            if stage is not None:
                o["stage"] = stage
            if tracking_number is not None:
                o["tracking_number"] = tracking_number
            if notes is not None:
                o["notes"] = notes
            break
    _save_production(orders)
    return orders


def delete_production_order(order_id: str) -> list[dict[str, Any]]:
    orders = [o for o in load_production() if o.get("id") != order_id]
    _save_production(orders)
    return orders
