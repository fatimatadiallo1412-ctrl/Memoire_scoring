"""Analyse de sensibilité du facteur de prudence (incident passé régularisé).

La règle (app/scoring.py, seuil_applicable) : si le client a eu un crédit en retard de plus de
90 jours, aujourd'hui régularisé, le seuil de risque est multiplié par un facteur f (0,8 par
défaut) : 12 % devient 9,6 %. La probabilité du modèle n'est pas modifiée.

La base simulée ne contient aucun incident régularisé (chaque client n'y a qu'une demande) :
la règle n'y est jamais déclenchée. L'analyse s'appuie donc sur des données réelles.

1. Home Credit, historique interne (analyse principale). installments_payments.csv donne les
   échéances des crédits PRÉCÉDENTS de chaque client chez Home Credit. Un client a un
   « incident régularisé » si l'une de ces échéances a été payée avec plus de 90 jours de
   retard, avant la date de la demande (même seuil que app/historique.py). Le modèle v4 ne
   voit pas cet historique : on mesure, sur la validation, l'effet de l'incident À SCORE ÉGAL,
   logit(défaut) = b0 + b1 × logit(p_v4) + a × incident, et ce que donne chaque facteur sur
   les clients concernés (part acceptée, défaut observé chez les acceptés).
2. Credit Risk Dataset (contrôle) : même mesure avec l'antécédent de défaut enregistré au
   bureau de crédit, à partir d'un modèle appris sans cet antécédent.

Deux critères donnent un facteur « justifié » :
  - marginal : le dernier client accepté avec incident a un risque réel de 12 %, comme le
    dernier accepté sans incident : f = expit(logit(0,12) − a) / 0,12 ;
  - portefeuille : le taux de défaut des acceptés avec incident ne dépasse pas celui des
    acceptés sans incident au seuil de 12 %.

    python -m src.sensibilite_prudence
Sorties : docs/suivi_modele/sensibilite_facteur_prudence.json et .md
"""
import json

import joblib
import numpy as np
import pandas as pd
from scipy.special import expit, logit
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier

from src.modeling import COLONNES, RACINE, separer

SEUIL = 0.12
SEUIL_JOURS = 90
FACTEURS = [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
N_BOOT = 1000
ECHEANCES = RACINE.parent / "home-credit-default-risk" / "installments_payments.csv"
SORTIE = RACINE / "docs" / "suivi_modele" / "sensibilite_facteur_prudence"


# ---- Outils -----------------------------------------------------------------------------

def effet_a_score_egal(p, incident, y, graine=42):
    """a (log du rapport de cotes de l'incident à score égal) et son IC bootstrap."""
    p = np.clip(p, 1e-6, 1 - 1e-6)

    def ajuster(idx):
        Z = np.column_stack([logit(p[idx]), incident[idx]])
        r = LogisticRegression(C=1e6, max_iter=1000).fit(Z, y[idx])
        return r.coef_[0][1]

    a = ajuster(np.arange(len(y)))
    rng = np.random.default_rng(graine)
    boot = np.array([ajuster(rng.integers(0, len(y), len(y))) for _ in range(N_BOOT)])
    return float(a), boot


def facteur_marginal(a: float) -> float:
    return float(expit(logit(SEUIL) - a) / SEUIL)


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    ph = k / n
    centre = (ph + z * z / (2 * n)) / (1 + z * z / n)
    demi = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [float(centre - demi), float(centre + demi)]


# ---- 1. Home Credit : historique interne ------------------------------------------------

def incidents_home_credit() -> pd.DataFrame:
    """Par client : a-t-il un historique de remboursement chez Home Credit, et un incident
    de plus de 90 jours (échéance payée en retard, donc régularisée) avant sa demande ?"""
    e = pd.read_csv(ECHEANCES, usecols=["SK_ID_CURR", "DAYS_INSTALMENT", "DAYS_ENTRY_PAYMENT"],
                    dtype="float32")
    e = e[e["DAYS_ENTRY_PAYMENT"] <= 0]                 # paiements connus à la date de la demande
    e["retard"] = e["DAYS_ENTRY_PAYMENT"] - e["DAYS_INSTALMENT"]
    pire = e.groupby("SK_ID_CURR")["retard"].max()
    return pd.DataFrame({"SK_ID_CURR": pire.index.astype("int64"),
                         "pire_retard": pire.to_numpy(),
                         "incident": (pire > SEUIL_JOURS).to_numpy().astype(int)})


def analyse_home_credit() -> dict:
    df = pd.read_parquet(RACINE / "data" / "processed" / "home_credit_features.parquet")
    _, val, _ = separer(df)
    modele = joblib.load(RACINE / "models" / "xgb_home_credit_v4.joblib")
    val = val.assign(p=modele.predict_proba(val[COLONNES])[:, 1])
    hist = incidents_home_credit()
    val = val.merge(hist, on="SK_ID_CURR", how="left")
    val["historique"] = val["incident"].notna()
    val["incident"] = val["incident"].fillna(0).astype(int)

    groupes = {}
    for nom, m in [("incident régularisé (> 90 jours)", val["incident"] == 1),
                   ("historique sans incident", val["historique"] & (val["incident"] == 0)),
                   ("aucun historique chez Home Credit", ~val["historique"])]:
        groupes[nom] = {"n": int(m.sum()), "defaut_observe": float(val.loc[m, "TARGET"].mean()),
                        "defaut_prevu_v4": float(val.loc[m, "p"].mean())}

    p, inc, y = val["p"].to_numpy(), val["incident"].to_numpy(), val["TARGET"].to_numpy()
    a, boot = effet_a_score_egal(p, inc, y)

    sans = inc == 0
    ref_acc = sans & (p <= SEUIL)
    reference = {"part_acceptee": float(ref_acc.sum() / sans.sum()),
                 "defaut_observe_acceptes": float(y[ref_acc].mean()),
                 "defaut_prevu_acceptes": float(p[ref_acc].mean())}

    avec = inc == 1
    lignes = []
    for f in FACTEURS:
        acc = avec & (p <= SEUIL * f)
        k, n = int(y[acc].sum()), int(acc.sum())
        lignes.append({"facteur": f, "seuil_applique": SEUIL * f,
                       "acceptes": n, "part_acceptee": n / int(avec.sum()),
                       "defaut_observe_acceptes": k / n if n else None,
                       "ic95": wilson(k, n),
                       "risque_reel_du_dernier_accepte": float(expit(logit(SEUIL * f) + a))})

    # Critère de portefeuille, sur les défauts observés (pas de 0,01)
    portefeuille = None
    for f in np.arange(0.20, 1.0001, 0.01):
        acc = avec & (p <= SEUIL * f)
        if acc.sum() >= 30 and y[acc].mean() <= reference["defaut_observe_acceptes"]:
            portefeuille = float(round(f, 2))

    marg_boot = np.array([facteur_marginal(x) for x in boot])
    return {"n_validation": int(len(val)), "groupes": groupes,
            "rapport_cotes": float(np.exp(a)),
            "rapport_cotes_ic95": [float(np.exp(np.percentile(boot, 2.5))),
                                   float(np.exp(np.percentile(boot, 97.5)))],
            "facteur_marginal": facteur_marginal(a),
            "facteur_marginal_ic95": [float(np.percentile(marg_boot, 2.5)),
                                      float(np.percentile(marg_boot, 97.5))],
            "reference_sans_incident_seuil_12": reference,
            "facteur_portefeuille": portefeuille,
            "par_facteur": lignes}


# ---- 2. Credit Risk Dataset : contrôle --------------------------------------------------

RENOMMAGE = {"person_age": "age_ans", "person_home_ownership": "statut_logement",
             "person_emp_length": "anciennete_emploi_ans", "loan_intent": "objet_credit",
             "loan_status": "defaut", "loan_percent_income": "credit_sur_revenu",
             "cb_person_default_on_file": "defaut_anterieur",
             "cb_person_cred_hist_length": "anciennete_historique_ans"}
NUM_CR = ["age_ans", "anciennete_emploi_ans", "anciennete_historique_ans", "credit_sur_revenu"]
CAT_CR = ["statut_logement", "objet_credit"]          # SANS l'antécédent


def analyse_credit_risk() -> dict:
    cr = pd.read_parquet(RACINE / "data" / "processed" / "credit_risk_clean.parquet")
    cr = cr.rename(columns=RENOMMAGE)
    X, y = cr[NUM_CR + CAT_CR + ["defaut_anterieur"]], cr["defaut"]
    X_tmp, _, y_tmp, _ = train_test_split(X, y, test_size=0.20, stratify=y, random_state=42)
    X_tr, X_va, y_tr, y_va = train_test_split(X_tmp, y_tmp, test_size=0.25, stratify=y_tmp,
                                              random_state=42)
    prep = ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median")),
                          ("sc", StandardScaler())]), NUM_CR),
        ("cat", OneHotEncoder(handle_unknown="ignore"), CAT_CR)])
    Xt = prep.fit_transform(X_tr)
    contraintes = tuple(1 if c == "credit_sur_revenu" else 0 for c in NUM_CR) + \
        (0,) * (Xt.shape[1] - len(NUM_CR))
    # Réglages de la variante « sans antécédent » du notebook 04 (283 arbres)
    m = XGBClassifier(n_estimators=283, learning_rate=0.05, max_depth=4, min_child_weight=10,
                      subsample=0.8, colsample_bytree=0.8, monotone_constraints=contraintes,
                      tree_method="hist", n_jobs=-1, random_state=42)
    m.fit(Xt, y_tr)
    p = m.predict_proba(prep.transform(X_va))[:, 1]
    inc = (X_va["defaut_anterieur"] == "Y").to_numpy().astype(int)
    yv = y_va.to_numpy()
    a, boot = effet_a_score_egal(p, inc, yv)
    groupes = {nom: {"n": int(msk.sum()), "defaut_observe": float(yv[msk].mean()),
                     "defaut_prevu": float(p[msk].mean())}
               for nom, msk in [("avec antécédent", inc == 1), ("sans antécédent", inc == 0)]}
    marg_boot = np.array([facteur_marginal(x) for x in boot])
    return {"n_validation": int(len(yv)), "groupes": groupes,
            "rapport_cotes": float(np.exp(a)),
            "rapport_cotes_ic95": [float(np.exp(np.percentile(boot, 2.5))),
                                   float(np.exp(np.percentile(boot, 97.5)))],
            "facteur_marginal": facteur_marginal(a),
            "facteur_marginal_ic95": [float(np.percentile(marg_boot, 2.5)),
                                      float(np.percentile(marg_boot, 97.5))]}


# ---- Rapport ----------------------------------------------------------------------------

def pct(x, d=1):
    return "–" if x is None else f"{100 * x:.{d}f} %".replace(".", ",")


def num(x, d=2):
    return "–" if x is None else f"{x:.{d}f}".replace(".", ",")


def en_markdown(r: dict) -> str:
    h, c = r["home_credit"], r["credit_risk"]
    ref = h["reference_sans_incident_seuil_12"]
    l = ["# Sensibilité du facteur de prudence (incident passé régularisé)", "",
         "Produit par `python -m src.sensibilite_prudence`. Règle étudiée : seuil × facteur "
         "si le client a eu un retard de plus de 90 jours, régularisé (`app/scoring.py`).", "",
         "## 1. Home Credit : historique interne des crédits précédents (validation, modèle v4)",
         "", "| Groupe | Dossiers | Défaut observé | Défaut prévu par v4 |", "|---|---|---|---|"]
    l += [f"| {k} | {v['n']} | {pct(v['defaut_observe'], 2)} | {pct(v['defaut_prevu_v4'], 2)} |"
          for k, v in h["groupes"].items()]
    l += ["", f"Rapport de cotes de l'incident, à score v4 égal : **{num(h['rapport_cotes'])}** "
          f"(IC à 95 % par bootstrap : {num(h['rapport_cotes_ic95'][0])} à "
          f"{num(h['rapport_cotes_ic95'][1])}).", "",
          f"Référence : clients sans incident, seuil de 12 % : {pct(ref['part_acceptee'])} "
          f"acceptés, défaut observé chez les acceptés {pct(ref['defaut_observe_acceptes'], 2)}.",
          "", "Clients avec incident régularisé, selon le facteur :", "",
          "| Facteur | Seuil appliqué | Acceptés | Part acceptée | Défaut observé chez les "
          "acceptés (IC 95 %) | Risque réel estimé du dernier accepté |",
          "|---|---|---|---|---|---|"]
    for x in h["par_facteur"]:
        ic = x["ic95"]
        l.append(f"| {num(x['facteur'], 1)} | {pct(x['seuil_applique'])} | {x['acceptes']} | "
                 f"{pct(x['part_acceptee'])} | {pct(x['defaut_observe_acceptes'], 2)} "
                 f"({pct(ic[0])} à {pct(ic[1])}) | {pct(x['risque_reel_du_dernier_accepte'])} |")
    l += ["", "Facteurs justifiés par ces données :", "",
          f"- critère marginal (le dernier accepté avec incident a un risque réel de 12 %) : "
          f"**{num(h['facteur_marginal'])}** (IC à 95 % : {num(h['facteur_marginal_ic95'][0])} "
          f"à {num(h['facteur_marginal_ic95'][1])}) ;",
          f"- critère de portefeuille (défaut observé des acceptés avec incident ≤ "
          f"{pct(ref['defaut_observe_acceptes'], 2)}) : **{num(h['facteur_portefeuille'])}**.",
          "", "## 2. Contrôle : Credit Risk Dataset (antécédent enregistré au bureau de crédit)",
          "", "| Groupe | Dossiers | Défaut observé | Défaut prévu sans l'antécédent |",
          "|---|---|---|---|"]
    l += [f"| {k} | {v['n']} | {pct(v['defaut_observe'])} | {pct(v['defaut_prevu'])} |"
          for k, v in c["groupes"].items()]
    l += ["", f"Rapport de cotes à score égal : **{num(c['rapport_cotes'])}** (IC à 95 % : "
          f"{num(c['rapport_cotes_ic95'][0])} à {num(c['rapport_cotes_ic95'][1])}) ; facteur "
          f"marginal correspondant : {num(c['facteur_marginal'])} "
          f"({num(c['facteur_marginal_ic95'][0])} à {num(c['facteur_marginal_ic95'][1])}).",
          "", "## Limites", "",
          "- Home Credit : l'incident est un paiement d'échéance arrivé plus de 90 jours après "
          "son terme sur un crédit précédent chez Home Credit. La règle de l'application porte "
          "sur le pire retard d'un crédit de l'institution : la définition est proche, pas "
          "identique (une échéance jamais payée n'apparaît pas comme un paiement en retard).",
          "- Credit Risk Dataset : l'antécédent est un défaut connu du bureau de crédit, plus "
          "grave qu'un retard régularisé. Il sert de contrôle, pas de mesure principale.",
          "- Les deux jeux viennent d'autres pays. Seul le suivi des premiers clients concernés "
          "dans l'institution permettra de mesurer l'effet réel.",
          "- La base simulée ne contient aucun incident régularisé : la règle n'y a jamais été "
          "déclenchée."]
    return "\n".join(l) + "\n"


def main():
    resultat = {"home_credit": analyse_home_credit(), "credit_risk": analyse_credit_risk()}
    SORTIE.with_suffix(".json").write_text(json.dumps(resultat, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
    SORTIE.with_suffix(".md").write_text(en_markdown(resultat), encoding="utf-8")
    print(en_markdown(resultat))


if __name__ == "__main__":
    main()
