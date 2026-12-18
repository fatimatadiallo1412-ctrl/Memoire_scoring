import { useCallback, useEffect, useState } from "react";
import { appeler, ecrireJeton, lireJeton } from "./api";
import { Contexte } from "./useAuth.js";


export function AuthProvider({ children }) {
  const [utilisateur, setUtilisateur] = useState(null);
  const [chargement, setChargement] = useState(Boolean(lireJeton()));

  // Session expirée côté serveur : on oublie simplement le jeton.
  const oublier = useCallback(() => {
    ecrireJeton(null);
    setUtilisateur(null);
  }, []);

  // Déconnexion volontaire : le serveur note l'heure et ferme la session (le jeton est lu avant d'être effacé).
  const deconnecter = useCallback(() => {
    if (lireJeton()) appeler("/auth/logout", { methode: "POST" }).catch(() => {});
    oublier();
  }, [oublier]);

  const rafraichir = useCallback(async () => {
    const moi = await appeler("/auth/me");
    setUtilisateur(moi);
    return moi;
  }, []);

  useEffect(() => {
    if (!lireJeton()) return;
    appeler("/auth/me")
      .then((moi) => { if (lireJeton()) setUtilisateur(moi); })
      .catch(() => ecrireJeton(null))
      .finally(() => setChargement(false));
  }, []);

  useEffect(() => {
    window.addEventListener("session-expiree", oublier);
    return () => window.removeEventListener("session-expiree", oublier);
  }, [oublier]);

  async function connecter(email, motDePasse) {
    const jeton = await appeler("/auth/login", {
      methode: "POST",
      formulaire: { username: email, password: motDePasse },
    });
    ecrireJeton(jeton.access_token);
    const moi = await appeler("/auth/me");
    setUtilisateur(moi);
    return moi;
  }

  return (
    <Contexte.Provider value={{ utilisateur, chargement, connecter, deconnecter, rafraichir }}>
      {children}
    </Contexte.Provider>
  );
}
