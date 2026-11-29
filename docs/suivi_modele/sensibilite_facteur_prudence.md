# Sensibilité du facteur de prudence (incident passé régularisé)

Produit par `python -m src.sensibilite_prudence`. Règle étudiée : seuil × facteur si le client a eu un retard de plus de 90 jours, régularisé (`app/scoring.py`).

## 1. Home Credit : historique interne des crédits précédents (validation, modèle v4)

| Groupe | Dossiers | Défaut observé | Défaut prévu par v4 |
|---|---|---|---|
| incident régularisé (> 90 jours) | 1287 | 8,55 % | 8,00 % |
| historique sans incident | 51825 | 8,45 % | 8,39 % |
| aucun historique chez Home Credit | 2535 | 6,04 % | 8,32 % |

Rapport de cotes de l'incident, à score v4 égal : **1,05** (IC à 95 % par bootstrap : 0,90 à 1,30).

Référence : clients sans incident, seuil de 12 % : 82,0 % acceptés, défaut observé chez les acceptés 6,83 %.

Clients avec incident régularisé, selon le facteur :

| Facteur | Seuil appliqué | Acceptés | Part acceptée | Défaut observé chez les acceptés (IC 95 %) | Risque réel estimé du dernier accepté |
|---|---|---|---|---|---|
| 0,3 | 3,6 % | 109 | 8,5 % | 0,00 % (0,0 % à 3,4 %) | 3,8 % |
| 0,4 | 4,8 % | 216 | 16,8 % | 2,31 % (1,0 % à 5,3 %) | 5,0 % |
| 0,5 | 6,0 % | 485 | 37,7 % | 4,33 % (2,8 % à 6,5 %) | 6,3 % |
| 0,6 | 7,2 % | 669 | 52,0 % | 5,53 % (4,0 % à 7,5 %) | 7,5 % |
| 0,7 | 8,4 % | 808 | 62,8 % | 5,82 % (4,4 % à 7,6 %) | 8,8 % |
| 0,8 | 9,6 % | 919 | 71,4 % | 5,77 % (4,4 % à 7,5 %) | 10,0 % |
| 0,9 | 10,8 % | 1019 | 79,2 % | 6,58 % (5,2 % à 8,3 %) | 11,3 % |
| 1,0 | 12,0 % | 1086 | 84,4 % | 7,00 % (5,6 % à 8,7 %) | 12,5 % |

Facteurs justifiés par ces données :

- critère marginal (le dernier accepté avec incident a un risque réel de 12 %) : **0,96** (IC à 95 % : 0,79 à 1,10) ;
- critère de portefeuille (défaut observé des acceptés avec incident ≤ 6,83 %) : **0,95**.

## 2. Contrôle : Credit Risk Dataset (antécédent enregistré au bureau de crédit)

| Groupe | Dossiers | Défaut observé | Défaut prévu sans l'antécédent |
|---|---|---|---|
| avec antécédent | 1135 | 37,5 % | 23,4 % |
| sans antécédent | 5347 | 18,6 % | 20,9 % |

Rapport de cotes à score égal : **3,35** (IC à 95 % : 2,85 à 3,96) ; facteur marginal correspondant : 0,33 (0,28 à 0,38).

## Limites

- Home Credit : l'incident est un paiement d'échéance arrivé plus de 90 jours après son terme sur un crédit précédent chez Home Credit. La règle de l'application porte sur le pire retard d'un crédit de l'institution : la définition est proche, pas identique (une échéance jamais payée n'apparaît pas comme un paiement en retard).
- Credit Risk Dataset : l'antécédent est un défaut connu du bureau de crédit, plus grave qu'un retard régularisé. Il sert de contrôle, pas de mesure principale.
- Les deux jeux viennent d'autres pays. Seul le suivi des premiers clients concernés dans l'institution permettra de mesurer l'effet réel.
- La base simulée ne contient aucun incident régularisé : la règle n'y a jamais été déclenchée.
