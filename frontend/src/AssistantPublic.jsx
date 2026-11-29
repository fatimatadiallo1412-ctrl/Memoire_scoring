import { useEffect, useRef, useState } from "react";
import { MessageCircle, Send, X } from "lucide-react";
import { appeler } from "./api";
import { MARQUE } from "./marque.js";
import { classeSaisie } from "./ui.jsx";

const SUGGESTIONS = ["Quels crédits proposez-vous ?", "Quelles pièces faut-il fournir ?", "Quels sont vos horaires ?", "Où sont vos agences ?"];

// Bulle de discussion du site public : questions générales, aucune donnée de client.
export default function AssistantPublic() {
  const [ouvert, setOuvert] = useState(false);
  const [messages, setMessages] = useState([
    { de: "assistant", texte: `Je réponds aux questions générales sur ${MARQUE.nom}. N'écrivez pas d'informations personnelles.` },
  ]);
  const [saisie, setSaisie] = useState("");
  const [attente, setAttente] = useState(false);
  const fil = useRef(null);

  // Défile dans la conversation seulement, pas dans la page.
  useEffect(() => {
    if (fil.current) fil.current.scrollTop = fil.current.scrollHeight;
  }, [messages, ouvert]);

  async function envoyer(texte) {
    const propre = texte.trim();
    if (!propre || attente) return;
    setMessages((m) => [...m, { de: "moi", texte: propre }]);
    setSaisie("");
    setAttente(true);
    try {
      const r = await appeler("/assistant/public", { methode: "POST", json: { message: propre } });
      setMessages((m) => [...m, { de: "assistant", texte: r.reponse }]);
    } catch {
      setMessages((m) => [...m, { de: "assistant", texte: "Désolé, je ne peux pas répondre pour le moment." }]);
    } finally {
      setAttente(false);
    }
  }

  return (
    <div className="fixed bottom-4 right-4 z-40 flex flex-col items-end gap-3">
      {ouvert && (
        <section aria-label="Assistant" onKeyDown={(e) => e.key === "Escape" && setOuvert(false)}
          className="flex h-[min(32rem,calc(100dvh-7rem))] w-[min(23rem,calc(100vw-2rem))] animate-apparition flex-col overflow-clip rounded-3xl border border-bord bg-white shadow-2xl">
          <header className="flex items-center justify-between gap-3 bg-marque-700 px-4 py-3 text-white">
            <div>
              <h2 className="text-sm font-bold leading-snug">Une question sur nos différents services ?</h2>
              <p className="text-xs text-marque-100">{MARQUE.nom} AI est là pour vous répondre.</p>
            </div>
            <button type="button" aria-label="Fermer l'assistant" onClick={() => setOuvert(false)}
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-transparent p-0 text-white hover:bg-marque-800">
              <X className="h-5 w-5" aria-hidden="true" />
            </button>
          </header>
          <div ref={fil} role="log" aria-live="polite" className="flex-1 space-y-2.5 overflow-y-auto bg-fond p-3 text-sm">
            {messages.map((m, i) => (
              <p key={i} className={"w-fit max-w-[85%] whitespace-pre-line rounded-2xl px-3.5 py-2 " +
                (m.de === "moi" ? "ml-auto bg-marque-700 text-white" : "bg-white text-texte ring-1 ring-inset ring-bord")}>
                {m.texte}
              </p>
            ))}
            {attente && <p className="text-texte-doux">…</p>}
          </div>
          <div className="flex gap-2 overflow-x-auto border-t border-bord px-3 py-2">
            {SUGGESTIONS.map((s) => (
              <button key={s} type="button" disabled={attente} onClick={() => envoyer(s)}
                className="shrink-0 rounded-full bg-marque-50 px-3 py-1.5 text-xs font-medium text-marque-700 ring-1 ring-inset ring-marque-100 hover:bg-marque-100">
                {s}
              </button>
            ))}
          </div>
          <form className="flex gap-2 p-3 pt-1" onSubmit={(e) => { e.preventDefault(); envoyer(saisie); }}>
            <input autoFocus className={classeSaisie} value={saisie} maxLength={300} autoComplete="off"
              aria-label="Votre question" placeholder="Votre question…" onChange={(e) => setSaisie(e.target.value)} />
            <button type="submit" aria-label="Envoyer" disabled={attente || !saisie.trim()}
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-champ bg-marque-700 p-0 text-white hover:bg-marque-800 disabled:opacity-50">
              <Send className="h-4 w-4" aria-hidden="true" />
            </button>
          </form>
        </section>
      )}
      {/* Fermée : la bulle saute, avec un halo. Les animations s'arrêtent
          si le visiteur demande à les réduire (index.css). */}
      <div className={"flex " + (ouvert ? "" : "animate-sautiller hover:[animation-play-state:paused]")}>
        <span className="relative flex h-16 w-16">
          {!ouvert && <span className="absolute inset-0 animate-ping rounded-full bg-soleil opacity-60" aria-hidden="true" />}
          <button type="button" aria-expanded={ouvert} onClick={() => setOuvert(!ouvert)}
            aria-label={ouvert ? "Fermer l'assistant" : "Poser une question à l'assistant"}
            className="relative flex h-16 w-16 items-center justify-center rounded-full bg-soleil p-0 text-encre shadow-xl ring-4 ring-white transition hover:bg-soleil-clair">
            {ouvert ? <X className="h-7 w-7" aria-hidden="true" /> : <MessageCircle className="h-7 w-7" aria-hidden="true" />}
          </button>
        </span>
      </div>
    </div>
  );
}
