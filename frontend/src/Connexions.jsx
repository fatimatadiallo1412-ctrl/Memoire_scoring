import { useCallback, useEffect, useMemo, useState } from "react";
import { LogIn, RefreshCw, Search, Users, Wifi } from "lucide-react";
import { appeler } from "./api";
import { LIBELLE_ROLE } from "./roles.js";
import Cadre from "./Cadre.jsx";
import Pagination from "./Pagination.jsx";
import { usePagination } from "./usePagination.js";
import { Alerte, Avatar, Badge, Bouton, Chargement, Statistique, Tableau, TD, TH, classeSaisie } from "./ui.jsx";

const PERIODES = [["1", "Aujourd'hui et hier"], ["7", "7 derniers jours"], ["30", "30 derniers jours"], ["90", "90 derniers jours"]];

const STATUTS = {
  en_ligne: ["vert", "En ligne"],
  inactive: ["orange", "Inactive (sans déconnexion)"],
  deconnectee: ["neutre", "Déconnecté"],
  expiree: ["rouge", "Expirée (sans déconnexion)"],
};

function heure(iso) {
  return new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
}

function jour(iso) {
  return new Date(iso).toLocaleDateString("fr-FR", { weekday: "short", day: "2-digit", month: "2-digit", year: "numeric" });
}

function duree(minutes) {
  if (minutes < 1) return "moins d'une minute";
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return h ? `${h} h ${String(m).padStart(2, "0")}` : `${m} min`;
}

// Nom lisible du navigateur et du système à partir de l'en-tête User-Agent.
function poste(ua) {
  if (!ua) return null;
  const nav = /Edg\//.test(ua) ? "Edge" : /OPR\//.test(ua) ? "Opera" : /Firefox\//.test(ua) ? "Firefox"
    : /Chrome\//.test(ua) ? "Chrome" : /Safari\//.test(ua) ? "Safari" : null;
  const os = /Android/.test(ua) ? "Android" : /iPhone|iPad/.test(ua) ? "iOS" : /Windows/.test(ua) ? "Windows"
    : /Mac OS X/.test(ua) ? "macOS" : /Linux/.test(ua) ? "Linux" : null;
  return [nav, os].filter(Boolean).join(" · ") || ua.slice(0, 40);
}

function calculerStats(liste) {
  const aujourdhui = new Date().toDateString();
  return {
    enLigne: new Set(liste.filter((s) => s.statut === "en_ligne").map((s) => s.utilisateur_id)).size,
    aujourdhui: liste.filter((s) => new Date(s.connexion).toDateString() === aujourdhui).length,
    personnes: new Set(liste.map((s) => s.utilisateur_id)).size,
  };
}

export default function Connexions() {
  const [role, setRole] = useState("");
  const [jours, setJours] = useState("7");
  const [q, setQ] = useState("");
  const [liste, setListe] = useState(null);
  const [stats, setStats] = useState(null);
  const [erreur, setErreur] = useState("");

  const charger = useCallback(async () => {
    setErreur("");
    try {
      const l = await appeler("/administration/connexions", { params: { role, jours, limite: 1000 } });
      setListe(l);
      setStats(calculerStats(l));
    } catch (e) {
      setErreur(e.message);
    }
  }, [role, jours]);

  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- chargement depuis l'API (système externe)
    charger();
  }, [charger]);

  const filtree = useMemo(() => {
    if (!liste) return null;
    const t = q.trim().toLowerCase();
    return t ? liste.filter((s) => s.utilisateur.toLowerCase().includes(t) || s.email.toLowerCase().includes(t)) : liste;
  }, [liste, q]);
  const page = usePagination(filtree, 15);


  return (
    <Cadre titre="Connexions" actions={
      <Bouton variante="secondaire" className="gap-2" onClick={charger}>
        <RefreshCw className="h-4 w-4" aria-hidden="true" /> Actualiser
      </Bouton>
    }>
      <p className="mb-5 max-w-3xl text-sm text-texte-doux">
        Qui s'est connecté, à quelle heure, et quand il s'est déconnecté. Une session fermée sans clic sur
        « Déconnexion » (onglet fermé) devient « inactive » après 15 minutes sans action, puis « expirée » au bout de 8 heures.
      </p>

      {stats && (
        <div className="mb-6 grid gap-4 sm:grid-cols-3">
          <Statistique icone={Wifi} valeur={stats.enLigne} libelle="Personne(s) en ligne" ton="bg-baobab-50 text-baobab" />
          <Statistique icone={LogIn} valeur={stats.aujourdhui} libelle="Connexion(s) aujourd'hui" />
          <Statistique icone={Users} valeur={stats.personnes} libelle="Personne(s) connectée(s) sur la période"
            ton="bg-soleil-50 text-soleil-fonce" />
        </div>
      )}

      <div className="mb-4 grid gap-3 rounded-carte border border-bord bg-white p-3 sm:grid-cols-4">
        <div className="relative sm:col-span-2">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-texte-doux" aria-hidden="true" />
          <input className={classeSaisie + " pl-10"} type="search" value={q} aria-label="Rechercher une personne"
            placeholder="Rechercher par nom ou e-mail" onChange={(e) => setQ(e.target.value)} />
        </div>
        <select className={classeSaisie} value={role} onChange={(e) => { setListe(null); setRole(e.target.value); }}
          aria-label="Filtrer par rôle">
          <option value="">Tous les rôles</option>
          {Object.entries(LIBELLE_ROLE).map(([cle, libelle]) => <option key={cle} value={cle}>{libelle}</option>)}
        </select>
        <select className={classeSaisie} value={jours} onChange={(e) => { setListe(null); setJours(e.target.value); }}
          aria-label="Période">
          {PERIODES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
      </div>

      {erreur && <Alerte>{erreur}</Alerte>}
      {!filtree && !erreur && <Chargement />}
      {filtree && filtree.length === 0 && (
        <p className="rounded-carte border border-dashed border-bord bg-white px-6 py-10 text-center text-sm text-texte-doux">
          Aucune connexion sur cette période.
        </p>
      )}
      {filtree && filtree.length > 0 && (
        <Tableau>
          <thead>
            <tr>
              <th className={TH}>Personne</th>
              <th className={TH + " hidden md:table-cell"}>Rôle</th>
              <th className={TH}>Connexion</th>
              <th className={TH}>Déconnexion</th>
              <th className={TH + " hidden sm:table-cell"}>Durée</th>
              <th className={TH}>Statut</th>
              <th className={TH + " hidden xl:table-cell"}>Poste</th>
            </tr>
          </thead>
          <tbody key={page.page} className="animate-apparition bg-white">
            {page.elements.map((s) => {
              const [ton, libelle] = STATUTS[s.statut];
              return (
                <tr key={s.id}>
                  <td className={TD}>
                    <div className="flex items-center gap-3">
                      <Avatar nom={s.utilisateur} />
                      <div className="min-w-0">
                        <p className="font-semibold text-encre">{s.utilisateur}</p>
                        <p className="truncate text-xs text-texte-doux">{s.email}</p>
                        <p className="text-xs text-texte-doux md:hidden">{LIBELLE_ROLE[s.role]}</p>
                      </div>
                    </div>
                  </td>
                  <td className={TD + " hidden md:table-cell"}><Badge ton="bleu">{LIBELLE_ROLE[s.role] || s.role}</Badge></td>
                  <td className={TD + " whitespace-nowrap"}>
                    <time dateTime={s.connexion} className="block font-semibold text-encre">{heure(s.connexion)}</time>
                    <span className="text-xs text-texte-doux">{jour(s.connexion)}</span>
                  </td>
                  <td className={TD + " whitespace-nowrap"}>
                    {s.deconnexion ? (
                      <>
                        <time dateTime={s.deconnexion} className="block font-semibold text-encre">{heure(s.deconnexion)}</time>
                        <span className="text-xs text-texte-doux">
                          {s.statut === "expiree" ? "fin du jeton · " : ""}{jour(s.deconnexion)}
                        </span>
                      </>
                    ) : (
                      <span className="text-texte-doux">—</span>
                    )}
                    {s.statut !== "deconnectee" && s.statut !== "en_ligne" && (
                      <span className="block text-xs text-texte-doux">dernière action à {heure(s.derniere_activite)}</span>
                    )}
                  </td>
                  <td className={TD + " hidden whitespace-nowrap text-texte-doux sm:table-cell"}>{duree(s.duree_minutes)}</td>
                  <td className={TD}><Badge ton={ton}>{libelle}</Badge></td>
                  <td className={TD + " hidden text-xs text-texte-doux xl:table-cell"}>
                    <span className="block">{poste(s.navigateur) || "—"}</span>
                    {s.adresse_ip && <span className="block font-mono">{s.adresse_ip}</span>}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </Tableau>
      )}
      {filtree && <Pagination {...page} />}
    </Cadre>
  );
}
