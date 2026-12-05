# 🧊 3D Devis — Calculateur de Coûts, Devis PDF & Gestion d'Atelier 3D

**3D Devis** est un logiciel PC Windows tout-en-un conçu pour les makers, auto-entrepreneurs et ateliers d'impression 3D (**FDM & Résine**).  
Calculez votre coût de revient réel au centime près, suivez votre stock, gérez votre production et générez des devis, factures et bons de livraison PDF professionnels en quelques clics.

---

## ✨ Fonctionnalités principales

### 🧮 Calculateur complet & précis
- Prise en compte de tous les postes : **matière + pertes/supports**, **électricité**, **amortissement machine**, **maintenance & usure**, **main d'œuvre** (préparation + post-traitement), **emballage & expédition**, **risque d'échec (%)**, **marge**, **TVA**, **commissions plateformes** (Etsy, Vinted, Shopify, PayPal…) et **arrondis commerciaux** (ou tarifs dégressifs par quantité).
- **Multi-profils machines** : enregistrez toutes vos imprimantes et basculez d'un profil à l'autre instantanément.

### 📂 Import Slicer & Aperçu 3D WebGL
- Import **1 par 1** ou par **glisser-déposer** de vos fichiers `.gcode`, `.3mf` (mono et multi-plateaux) et `.stl` (Creality Print, OrcaSlicer, Bambu Studio, PrusaSlicer, Cura).
- **Visualiseur 3D interactif** hors-ligne avec dimensions, volume ($\text{cm}^3$) et capture de **miniature** intégrée directement dans vos devis PDF et votre catalogue.

### 📄 Devis, Factures & Bons de livraison PDF
- Devis multi-lignes personnalisés avec votre **logo**, coordonnées, **SIRET**, mentions TVA, **IBAN / lien de paiement**, carnet de clients (CRM) et envoi par email pré-rempli en 1 clic.
- Conversion d'un devis en **Facture PDF** ou **Bon de livraison PDF** en un clic.

### 🧵 Stock Filament / Résine intelligent (Simple & AMS)
- Inventaire visuel avec seuils d'alerte de stock bas et support du mode **multi-couleurs (AMS / MMU)**.
- **Déduction automatique** du stock lorsqu'un devis passe en **Accepté**, et **remise en stock automatique** s'il passe en **Annulé**.

### 🏭 Production, Statistiques & Personnalisation
- **Onglet Production & Suivi client** : file d'attente (*À imprimer → En cours → Post-traitement → Prêt / Expédié*), N° de suivi colis et notification client par email en 1 clic.
- **Tableau de bord Statistiques** : chiffre d'affaires accepté, en attente, taux de conversion et Top Clients.
- **5 Thèmes visuels** (synchronisés avec la couleur des PDF générés) + interface et PDF **bilingues Français / Anglais**.

---

## 📥 Téléchargement & Installation
1. Téléchargez **`3D_Devis_Setup_v1.4.0.exe`** (ou la version portable **`3D_Devis.exe`**) depuis la page [**Releases**](https://github.com/PapaArnix/3D-Devis/releases/latest).
2. Aucune installation de Python n'est requise.
3. Vos données (devis PDF, profils, stock, clients, catalogue) sont sauvegardées localement dans `Documents\3D Devis\`.

---

## 🛠️ Développement
```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python main.py
```

Lancer les tests :
```powershell
.\.venv\Scripts\python -m pytest -v
```

Compiler l'exécutable et l'installeur Windows :
```powershell
.\build_exe.bat
```
