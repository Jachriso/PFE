import { Link } from "react-router";

import { useMe } from "@/api/queries";
import { Button } from "@/components/ui/button";

// Boxes that drop into the cabas of the hero: real dishes of the demo menu.
const BOXES = ["Curry", "Chili", "Dal", "Mafé", "Bolo", "Gratin", "Nouilles", "Tajine", "Lasagnes", "Brandade"];

const STEPS = [
  {
    title: "Votre profil, une fois",
    text: "Régime, allergies, goûts, budget et nombre de repas par semaine. Il resservira chaque semaine.",
  },
  {
    title: "Vos plats, chaque semaine",
    text: "Choisissez 1 ou 2 plats de 5 portions dans la carte du traiteur, classée selon vos goûts et votre budget.",
  },
  {
    title: "Une commande groupée",
    text: "À la date limite, les commandes de tous les étudiants partent ensemble chez le traiteur, dès 4 plats commandés.",
  },
  {
    title: "Le retrait près de chez vous",
    text: "Le traiteur dépose les plats dans votre résidence Crous ou votre maison étudiante, deux fois par semaine.",
  },
];

/** The hero image: ten meal boxes drop one after the other into the cabas (one orchestrated moment). */
function HeroCabas() {
  return (
    <div className="relative mx-auto w-full max-w-[26rem]" aria-hidden>
      <svg viewBox="0 0 400 140" className="relative z-0 -mb-6 w-full">
        <path d="M120 140V92a80 80 0 0 1 160 0v48" fill="none" stroke="#33203A" strokeWidth="16" strokeLinecap="round" />
      </svg>
      <div className="relative z-10 grid grid-cols-5 gap-2 px-7">
        {BOXES.map((name, index) => (
          <span
            key={name}
            className="animate-drop condensed flex aspect-[4/3] items-start justify-center rounded-[5px] border-2 border-encre bg-curcuma px-1 pt-1.5 text-center text-[0.8rem] leading-tight font-bold"
            style={{ animationDelay: `${150 + index * 90}ms` }}
          >
            {name}
          </span>
        ))}
      </div>
      <div
        className="relative z-20 -mt-6 flex h-56 flex-col items-center justify-end bg-basilic pb-7 text-givre"
        style={{ clipPath: "polygon(0 0, 100% 0, 93% 100%, 7% 100%)", borderRadius: "0 0 18px 18px" }}
      >
        <span className="w-[82%] border-t-2 border-dashed border-givre/40" />
        <p className="display mt-6 text-4xl">10 repas</p>
        <p className="mt-1 text-sm text-givre/85">pour la semaine, dans un seul sac</p>
      </div>
    </div>
  );
}

export default function Landing() {
  const me = useMe();
  const loggedIn = Boolean(me.data);

  return (
    <>
      <section className="mx-auto grid max-w-6xl items-center gap-12 px-4 pt-8 pb-16 md:grid-cols-[1.15fr_1fr] md:pt-16">
        <div>
          <h1 className="display text-[3.25rem] text-balance sm:text-[4.5rem] lg:text-[5.25rem]">
            Vos repas de la semaine, commandés en cinq minutes.
          </h1>
          <p className="mt-6 max-w-[34rem] text-lg text-encre-douce">
            Cabas regroupe les commandes des étudiants et les confie à un traiteur. Vous choisissez vos plats,
            vous les récupérez près de votre école et vous mangez des repas complets toute la semaine, sans
            cuisiner.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            {loggedIn ? (
              <Button asChild size="lg">
                <Link to="/semaine">Voir le menu de la semaine</Link>
              </Button>
            ) : (
              <>
                <Button asChild size="lg">
                  <Link to="/inscription">Créer mon compte</Link>
                </Button>
                <Button asChild size="lg" variant="secondary">
                  <Link to="/connexion">J'ai déjà un compte</Link>
                </Button>
              </>
            )}
          </div>
          <ul className="mt-10 grid max-w-[34rem] gap-3 text-[0.9375rem] sm:grid-cols-3">
            <li className="border-l-4 border-curcuma pl-3">De 3,50 € à 4,60 € le plat</li>
            <li className="border-l-4 border-curcuma pl-3">Moins de 200 € par mois avec le Crous</li>
            <li className="border-l-4 border-curcuma pl-3">Régimes et allergies respectés</li>
          </ul>
        </div>
        <HeroCabas />
      </section>

      <section className="border-y border-ligne-forte bg-papier" aria-labelledby="etapes">
        <div className="mx-auto max-w-6xl px-4 py-14">
          <h2 id="etapes" className="display text-4xl md:text-5xl">
            Comment ça marche
          </h2>
          <ol className="mt-10 grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map((step, index) => (
              <li key={step.title} className="flex flex-col gap-2">
                <span className="display grid size-11 place-items-center rounded-full bg-encre text-xl text-givre">
                  {index + 1}
                </span>
                <h3 className="condensed mt-2 text-xl font-bold">{step.title}</h3>
                <p className="text-encre-douce">{step.text}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-16" aria-labelledby="pourquoi">
        <div className="grid gap-8 md:grid-cols-[1fr_1.4fr]">
          <h2 id="pourquoi" className="display text-4xl md:text-5xl">
            Pourquoi Cabas
          </h2>
          <div className="flex max-w-[40rem] flex-col gap-4 text-lg">
            <p>
              Nous avons interrogé 151 étudiants en septembre 2026. La moitié sautent des repas au moins un jour par
              mois, et ce n'est d'abord pas une question d'argent : deux sur trois citent le manque de temps ou la
              fatigue.
            </p>
            <p className="text-encre-douce">
              Cuisiner pour une seule personne coûte cher et prend du temps. Un traiteur qui cuisine pour tous les
              étudiants inscrits fait baisser le prix du repas, et un point relais dans votre résidence évite la
              livraison.
            </p>
          </div>
        </div>
      </section>

      {!loggedIn && (
        <section className="bg-encre text-givre">
          <div className="mx-auto flex max-w-6xl flex-col items-start gap-6 px-4 py-14 md:flex-row md:items-center md:justify-between">
            <p className="display max-w-2xl text-4xl text-balance">Le menu de la semaine prochaine est déjà en ligne.</p>
            <Button asChild size="lg" className="bg-curcuma text-encre hover:bg-curcuma/90">
              <Link to="/inscription">Créer mon compte</Link>
            </Button>
          </div>
        </section>
      )}
    </>
  );
}
