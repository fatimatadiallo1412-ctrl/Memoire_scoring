import { useEffect, useState } from "react";
import { appeler } from "./api";
import { dateFr, fcfa } from "./formats.js";
import { GARANTIES } from "./listes.js";
import { Alerte, Badge, Bouton, Case, Champ, Info, Infos, Squelette, classeSaisie } from "./ui.jsx";

const APPRECIATIONS = { favorable: ["Favorable", "vert"], reserve: ["Réservé", "orange"], defavorable: ["Défavorable", "rouge"] };
const ALERTES = {
  bic_non_consulte: "Le Bureau d'Information sur le Crédit (BIC) n'a pas été consulté.",
  impaye_bic: "Le BIC signale un impayé.",
  endettement_total: "Toutes mensualités comprises, l'endettement dépasse le maximum autorisé.",
};

const VIDE = {
  infos_verifiees: false, bic_consulte: "", bic_accord_client: false, bic_date: "", bic_prets_en_cours: "",
  bic_impaye: "", bic_motif_non_consultation: "", mensualites_externes: "", autres_dettes: "",
  visite_effectuee: "", activite_constatee: "", revenu_justifie: "", garantie_montant: "",
  appreciation: "", avis: "", justification_alertes: "",
};

const nombre = (x) => (x === "" ? null : parseInt(x, 10));
const pourcent = (x) => (x == null ? "non calculable" : Math.round(x * 100) + " %");
const ouiNon = (x) => (x == null ? "—" : x ? "Oui" : "Non");
const libelleGarantie = (code) => (GARANTIES.find(([c]) => c === code) || [null, "Non renseignée"])[1];
const aujourdhui = () => new Date().toLocaleDateString("en-CA");

function Rubrique({ titre, children }) {
  return (
    <fieldset className="grid gap-3 border-t border-bord pt-4 sm:grid-cols-2">
      <legend className="pr-3 text-sm font-semibold text-encre">{titre}</legend>
      {children}
    </fieldset>
  );
}

// Oui / Non sans réponse par défaut : l'agent doit choisir.
function OuiNon({ label, valeur, onChange }) {
  return (
    <Champ label={label}>
      <select className={classeSaisie} value={valeur} required onChange={(e) => onChange(e.target.value)}>
        <option value="">Choisir…</option>
        <option value="oui">Oui</option>
        <option value="non">Non</option>
      </select>
    </Champ>
  );
}

function Montant({ label, valeur, onChange, requis }) {
  return (
    <Champ label={label}>
      <input className={classeSaisie} type="number" min="0" step="1" value={valeur} required={requis}
        onChange={(e) => onChange(e.target.value)} />
    </Champ>
  );
}

export function FormulaireInstruction({ demande, client, occupe, onEnvoyer }) {
  const [contexte, setContexte] = useState(null);
  const [erreur, setErreur] = useState("");
  const [f, setF] = useState(VIDE);
  const champ = (cle) => (valeur) => setF((a) => ({ ...a, [cle]: valeur }));
  const saisie = (cle) => (e) => champ(cle)(e.target.value);

  useEffect(() => {
    appeler("/demandes/" + demande.id + "/instruction-contexte").then(setContexte).catch((e) => setErreur(e.message));
  }, [demande.id]);

  if (erreur) return <Alerte>{erreur}</Alerte>;
  if (!contexte) return <Squelette />;

  if (contexte.prets_non_soldes.length > 0) {
    return (
      <Alerte>
        Ce client a un prêt non soldé (dossier {contexte.prets_non_soldes.join(", ")}). Il doit être soldé avant
        que ce dossier puisse être instruit.
      </Alerte>
    );
  }

  const bic = f.bic_consulte === "oui";
  const endettement = contexte.revenu_mensuel > 0
    ? (contexte.mensualite_demandee + (nombre(f.mensualites_externes) || 0)) / contexte.revenu_mensuel : null;
  const alertes = [];
  if (f.bic_consulte === "non") alertes.push("bic_non_consulte");
  if (bic && f.bic_impaye === "oui") alertes.push("impaye_bic");
  if (endettement == null || endettement > contexte.endettement_max) alertes.push("endettement_total");
  const h = contexte.historique;

  function envoyer(evenement) {
    evenement.preventDefault();
    onEnvoyer({
      infos_verifiees: f.infos_verifiees,
      bic_consulte: bic,
      bic_accord_client: bic && f.bic_accord_client,
      bic_date: bic ? f.bic_date : null,
      bic_prets_en_cours: bic ? nombre(f.bic_prets_en_cours) : null,
      bic_impaye: bic ? f.bic_impaye === "oui" : null,
      bic_motif_non_consultation: bic ? null : f.bic_motif_non_consultation,
      mensualites_externes: nombre(f.mensualites_externes),
      autres_dettes: nombre(f.autres_dettes) || 0,
      visite_effectuee: f.visite_effectuee === "oui",
      activite_constatee: f.activite_constatee || null,
      revenu_justifie: f.revenu_justifie === "oui",
      garantie_montant: nombre(f.garantie_montant),
      appreciation: f.appreciation,
      avis: f.avis,
      justification_alertes: alertes.length ? f.justification_alertes : null,
    });
  }

  return (
    <form className="mt-4 grid gap-5" onSubmit={envoyer}>
      <Rubrique titre="Client">
        <div className="sm:col-span-2">
          {client && (
            <Infos>
              <Info libelle="Client">{client.prenom} {client.nom}</Info>
              <Info libelle="Profession">{client.profession || "—"}</Info>
              <Info libelle="Ancienneté de l'activité">{client.anciennete_activite_mois} mois</Info>
              <Info libelle="Revenu mensuel">{fcfa(client.revenu_mensuel)}</Info>
              <Info libelle="Téléphone">{client.telephone || "—"}</Info>
              <Info libelle="Adresse">{client.adresse || "—"}</Info>
            </Infos>
          )}
          <Case libelle="J'ai vérifié ces informations avec le client" checked={f.infos_verifiees}
            onChange={champ("infos_verifiees")} />
        </div>
      </Rubrique>

      <Rubrique titre="Historique dans l'institution">
        <p className="text-sm text-texte sm:col-span-2">
          {h.nb_credits_anterieurs === 0 ? "Aucun prêt antérieur."
            : `${h.nb_credits_anterieurs} prêt(s) antérieur(s), dont ${h.nb_credits_soldes} soldé(s). Pire retard : ${h.pire_retard_anterieur_jours} jour(s).`}
        </p>
      </Rubrique>

      <Rubrique titre="Bureau d'Information sur le Crédit (BIC)">
        <OuiNon label="BIC consulté" valeur={f.bic_consulte} onChange={champ("bic_consulte")} />
        {bic && (
          <>
            <Champ label="Date de consultation">
              <input className={classeSaisie} type="date" max={aujourdhui()} value={f.bic_date} required onChange={saisie("bic_date")} />
            </Champ>
            <Montant label="Prêts en cours ailleurs (nombre)" valeur={f.bic_prets_en_cours} requis onChange={champ("bic_prets_en_cours")} />
            <OuiNon label="Impayé signalé" valeur={f.bic_impaye} onChange={champ("bic_impaye")} />
            <div className="sm:col-span-2">
              <Case libelle="Le client a donné son accord écrit pour la consultation" checked={f.bic_accord_client}
                onChange={champ("bic_accord_client")} />
            </div>
          </>
        )}
        {f.bic_consulte === "non" && (
          <Champ label="Pourquoi le BIC n'a pas été consulté">
            <input className={classeSaisie} value={f.bic_motif_non_consultation} required maxLength={500}
              onChange={saisie("bic_motif_non_consultation")} />
          </Champ>
        )}
      </Rubrique>

      <Rubrique titre="Autres dettes">
        <Montant label="Mensualités hors institution (FCFA, 0 si aucune)" valeur={f.mensualites_externes} requis
          onChange={champ("mensualites_externes")} />
        <Montant label="Autres dettes déclarées : tontine, proches (FCFA)" valeur={f.autres_dettes} onChange={champ("autres_dettes")} />
        <p className="text-sm text-texte sm:col-span-2" aria-live="polite">
          Endettement total :{" "}
          <span className={"font-semibold " + (alertes.includes("endettement_total") ? "text-risque-eleve" : "text-texte")}>
            {pourcent(endettement)}
          </span>{" "}
          <span className="text-texte-doux">
            (mensualité demandée {fcfa(contexte.mensualite_demandee)} comprise, maximum {pourcent(contexte.endettement_max)})
          </span>
        </p>
      </Rubrique>

      <Rubrique titre="Visite et garantie">
        <OuiNon label="Visite de terrain effectuée" valeur={f.visite_effectuee} onChange={champ("visite_effectuee")} />
        <OuiNon label="Revenu justifié" valeur={f.revenu_justifie} onChange={champ("revenu_justifie")} />
        <div className="sm:col-span-2">
          <Champ label="Activité constatée (facultatif)">
            <input className={classeSaisie} value={f.activite_constatee} maxLength={500} onChange={saisie("activite_constatee")} />
          </Champ>
        </div>
        <Info libelle="Garantie proposée">{libelleGarantie(demande.garantie)}</Info>
        <Montant label="Valeur de la garantie (FCFA, facultatif)" valeur={f.garantie_montant} onChange={champ("garantie_montant")} />
      </Rubrique>

      <Rubrique titre="Avis de l'agent de crédit">
        {alertes.length > 0 && (
          <div className="sm:col-span-2">
            <Alerte ton="attention">{alertes.map((a) => <p key={a}>{ALERTES[a]}</p>)}</Alerte>
            <Champ label="Justification des alertes (obligatoire)">
              <textarea className={classeSaisie} rows={2} value={f.justification_alertes} required maxLength={1000}
                onChange={saisie("justification_alertes")} />
            </Champ>
          </div>
        )}
        <Champ label="Appréciation">
          <select className={classeSaisie} value={f.appreciation} required onChange={saisie("appreciation")}>
            <option value="">Choisir…</option>
            {Object.entries(APPRECIATIONS).map(([cle, [libelle]]) => <option key={cle} value={cle}>{libelle}</option>)}
          </select>
        </Champ>
        <div className="sm:col-span-2">
          <Champ label="Commentaire (10 caractères minimum)">
            <textarea className={classeSaisie} rows={4} value={f.avis} required minLength={10} maxLength={2000} onChange={saisie("avis")} />
          </Champ>
        </div>
      </Rubrique>

      <div><Bouton type="submit" disabled={occupe}>Enregistrer l'instruction</Bouton></div>
    </form>
  );
}

// Lecture seule : ce que l'agent a constaté, tel qu'enregistré.
export function SyntheseInstruction({ demande }) {
  const i = demande.instruction;
  const [appreciation, ton] = (i && APPRECIATIONS[i.appreciation]) || [];
  return (
    <div className="space-y-4">
      {i && (
        <>
          {i.alertes.length > 0 && (
            <Alerte ton="attention">
              {i.alertes.map((a) => <p key={a}>{ALERTES[a] || a}</p>)}
              <p className="mt-1"><span className="font-semibold">Justification :</span> {i.justification_alertes}</p>
            </Alerte>
          )}
          <Infos>
            <Info libelle="BIC consulté">{i.bic_consulte ? "Oui, le " + dateFr(i.bic_date) : "Non : " + i.bic_motif_non_consultation}</Info>
            <Info libelle="Prêts en cours ailleurs">{i.bic_prets_en_cours ?? "—"}</Info>
            <Info libelle="Impayé au BIC">{ouiNon(i.bic_impaye)}</Info>
            <Info libelle="Mensualités hors institution">{fcfa(i.mensualites_externes)}</Info>
            <Info libelle="Autres dettes">{fcfa(i.autres_dettes)}</Info>
            <Info libelle="Endettement total">{pourcent(i.endettement_total)} (maximum {pourcent(i.endettement_max)})</Info>
            <Info libelle="Revenu mensuel retenu">{fcfa(i.revenu_mensuel)}</Info>
            <Info libelle="Revenu justifié">{ouiNon(i.revenu_justifie)}</Info>
            <Info libelle="Visite de terrain">{ouiNon(i.visite_effectuee)}</Info>
            <Info libelle="Activité constatée">{i.activite_constatee || "—"}</Info>
            <Info libelle="Valeur de la garantie">{i.garantie_montant == null ? "—" : fcfa(i.garantie_montant)}</Info>
            <Info libelle="Prêts antérieurs ici">
              {i.historique.nb_credits_anterieurs} (pire retard : {i.historique.pire_retard_anterieur_jours} j)
            </Info>
          </Infos>
        </>
      )}
      <div>
        <h3 className="mb-1 flex items-center gap-2 text-sm font-semibold text-slate-700">
          Avis de l'agent de crédit {appreciation && <Badge ton={ton}>{appreciation}</Badge>}
        </h3>
        <p className="whitespace-pre-line text-sm">{demande.avis_instruction}</p>
      </div>
    </div>
  );
}
