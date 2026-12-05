"""Tests unitaires pour l'onglet Production & Suivi Client (v1.4.0)."""

from pathlib import Path

from app import storage
from app.pdf_quote import generate_quote_pdf


def test_production_auto_created_on_accept_and_removed_on_cancel(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(storage, "DATA_DIR", tmp_path)
    monkeypatch.setattr(storage, "QUOTES_FILE", tmp_path / "quotes_history.json")
    monkeypatch.setattr(storage, "STOCK_FILE", tmp_path / "filament_stock.json")
    monkeypatch.setattr(storage, "PRODUCTION_FILE", tmp_path / "production_orders.json")

    storage.append_quote_history(
        {
            "quote_number": "DEV-2026-200",
            "client_name": "Client Prod",
            "issue_date": "05/12/2026",
            "total_ttc": 55.0,
            "status": "En attente",
            "quote_payload": {
                "client": {"name": "Client Prod", "email": "prod@test.fr"},
                "items": [{"title": "Boitier", "quantity": 2, "unit_ht": 27.5}],
            },
        }
    )
    qid = storage.load_quotes_history()[0]["id"]

    # Passage en Accepté -> crée la commande en production
    storage.update_quote_status(qid, "Accepté")
    orders = storage.load_production()
    assert len(orders) == 1
    assert orders[0]["quote_number"] == "DEV-2026-200"
    assert orders[0]["stage"] == "À imprimer"

    # Mise à jour étape & N° de suivi
    oid = orders[0]["id"]
    orders = storage.update_production_order(oid, stage="Prêt / Expédié", tracking_number="6A123456789")
    assert orders[0]["stage"] == "Prêt / Expédié"
    assert orders[0]["tracking_number"] == "6A123456789"

    # Passage en Annulé -> retire de la file active
    storage.update_quote_status(qid, "Annulé")
    assert storage.load_production() == []


def test_delivery_note_pdf_fr_and_en(tmp_path: Path):
    for lang in ("fr", "en"):
        out = tmp_path / f"BL_{lang}.pdf"
        generate_quote_pdf(
            {
                "doc_type": "BON DE LIVRAISON",
                "quote_number": "BL-DEV-2026-200",
                "source_quote_number": "DEV-2026-200",
                "tracking_number": "MR99887766",
                "language": lang,
                "theme": "cyber",
                "company": {"name": "Atelier 3D"},
                "client": {"name": "Client Livraison"},
                "items": [{"title": "Support", "details": "PETG", "quantity": 3}],
            },
            out,
        )
        assert out.exists()
        assert out.read_bytes().startswith(b"%PDF")
