import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { History, KeyRound, Mail, Settings, UserCog, UserPlus, Users } from "lucide-react";
import { appeler } from "./api";
import { LIBELLE_ROLE } from "./roles.js";
import Cadre from "./Cadre.jsx";
import Pagination from "./Pagination.jsx";
import { usePagination } from "./usePagination.js";
import { Alerte, Chargement, Statistique } from "./ui.jsx";

const CATEGORIES = [
  ["toutes", "Tout"],
  ["clients", "Clients"],
  ["comptes", "Comptes"],
  ["acces", "Accès"],
  ["reglages", "Réglages"],
];

const STYLE_CATEGORIE = {
  clients: [UserPlus, "bg-baobab-50 text-baobab"],
  comptes: [UserCog, "bg-marque-50 text-marque-700"],
  acces: [KeyRound, "bg-soleil-50 text-soleil-fonce"],
  reglages: [Settings, "bg-terre-50 text-terre-fonce"],
};

function dateHeure(iso) {
  const d = new Date(iso);
  return d.toLocaleDateString("fr-FR") + " à " + d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
}

// Carte de statistique cliquable quand elle mène à une page où agir.
function CarteLien({ to, ...props }) {
  return (
    <Link to={to} className="rounded-carte focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-marque-700">
      <Statistique {...props} />
    </Link>
  );
}

export default function Activite() {
  const [compteurs, setCompteurs] = useState(null);
  const [categorie, setCategorie] = useState("toutes");
  const [liste, setListe] = useState(null);
  const page = usePagination(liste, 10);
  const [erreur, setErreur] = useState("");

  const charger = useCallback(async () => {
    setErreur("");
    try {
      const [c, l] = await Promise.all([
        appeler("/administration/compteurs"),
        appeler("/administration/activite", { params: { categorie, limite: 200 } }),
      ]);
      setCompteurs(c);
      setListe(l);
    } catch (e) {
      setErreur(e.message);
    }
  }, [categorie]);

  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- chargement depuis l'API (système externe)
    charger();
  }, [charger]);

  return (
    <Cadre titre="Activité récente">
      {compteurs && (
        <div className="mb-7 grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <CarteLien to="/messages" icone={Mail} valeur={compteurs.messages_non_traites} libelle="Message(s) à traiter"
            ton="bg-soleil-50 text-soleil-fonce" />
          <CarteLien to="/reinitialisations" icone={KeyRound} valeur={compteurs.reinitialisations_en_attente}
            libelle="Réinitialisation(s) en attente" ton="bg-terre-50 text-terre-fonce" />
          <Statistique icone={UserPlus} valeur={compteurs.nouveaux_clients_7j} libelle="Nouveaux clients (7 jours)"
            ton="bg-baobab-50 text-baobab" />
          <Statistique icone={Users} valeur={compteurs.espaces_clients_ouverts_7j} libelle="Espaces clients ouverts (7 jours)" />
        </div>
      )}

      <div className="mb-5 inline-flex max-w-full overflow-x-auto rounded-full bg-white p-1 ring-1 ring-inset ring-bord" role="group" aria-label="Filtrer l'activité">
        {CATEGORIES.map(([valeur, libelle]) => (
          <button key={valeur} type="button" aria-pressed={categorie === valeur}
            onClick={() => { if (valeur !== categorie) { setListe(null); setCategorie(valeur); } }}
            className={"min-h-10 shrink-0 whitespace-nowrap rounded-full px-3 text-sm sm:px-4 font-semibold transition duration-200 " +
              (categorie === valeur ? "bg-marque-700 text-white shadow-md" : "bg-transparent text-texte-doux hover:text-encre")}>
            {libelle}
          </button>
        ))}
      </div>

      {erreur && <Alerte>{erreur}</Alerte>}
      {!liste && !erreur && <Chargement />}
      {liste && liste.length === 0 && (
        <div className="flex animate-apparition flex-col items-center rounded-carte border border-dashed border-bord bg-white px-6 py-12 text-center">
          <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-marque-50 text-marque-700">
            <History className="h-7 w-7" aria-hidden="true" />
          </span>
          <p className="mt-3 text-sm text-slate-500">Aucune activité pour l'instant.</p>
        </div>
      )}
      {liste && liste.length > 0 && (
        <ol key={page.page} className="grid animate-apparition divide-y divide-bord overflow-hidden rounded-carte border border-bord bg-white">
          {page.elements.map((e) => {
            const [Icone, ton] = STYLE_CATEGORIE[e.categorie] || [History, "bg-fond text-texte-doux"];
            return (
              <li key={e.id} className="flex items-start gap-4 px-4 py-4 sm:px-5">
                <span className={"mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl " + ton}>
                  <Icone className="h-5 w-5" aria-hidden="true" />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="font-semibold text-encre">
                    {e.libelle}
                    {e.cible && <span className="font-normal text-texte"> : {e.cible}</span>}
                  </p>
                  <p className="mt-0.5 text-sm text-texte-doux">
                    {e.auteur ? <>par {e.auteur} ({LIBELLE_ROLE[e.auteur_role] || e.auteur_role})</> : "par un script du serveur"}
                  </p>
                  <time dateTime={e.horodatage} className="mt-0.5 block text-xs text-texte-doux sm:hidden">
                    {dateHeure(e.horodatage)}
                  </time>
                </div>
                <time dateTime={e.horodatage} className="hidden shrink-0 whitespace-nowrap text-sm text-texte-doux sm:block">
                  {dateHeure(e.horodatage)}
                </time>
              </li>
            );
          })}
        </ol>
      )}
      {liste && <Pagination {...page} />}
    </Cadre>
  );
}
