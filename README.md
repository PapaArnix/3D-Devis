# 3D Devis

Logiciel PC Windows pour calculer le coût de revient d'une impression 3D (FDM & Résine), estimer le prix de revente, suivre son stock de filament/résine et générer des devis PDF professionnels.

## Fonctionnalités
- **Calculateur complet** : matière + pertes, électricité, amortissement machine, maintenance, main d'œuvre, emballage/frais fixes, risque d'échec, marge, TVA et arrondis.
- **Profils machines** : enregistrement et changement rapide entre plusieurs imprimantes.
- **Stock Filament / Résine** : suivi des bobines/bouteilles avec alertes de stock bas et déduction directe depuis le calculateur.
- **Devis PDF** : génération automatique de devis numérotés avec historique et suppression.

## Utilisation (Version compilée)
Téléchargez `3D_Devis.exe` depuis la page **Releases** et lancez-le directement (aucune installation Python requise).

## Développement
```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python main.py
```

Compiler l'exécutable :
```powershell
.\build_exe.bat
```
