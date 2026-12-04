import { Link } from "react-router";

import { useMe } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { homeOf } from "@/lib/roles";

// Boxes that drop into the cabas of the hero: real dishes of the demo menu.
const BOXES = ["Curry", "Chili", "Dal", "Mafé", "Bolo", "Gratin", "Nouilles", "Tajine", "Lasagnes", "Brandade"];

const STEPS = [
  { title: "Choisissez", text: "2 plats maximum, 5 portions chacun." },
  { title: "Payez", text: "En ligne, une semaine avant le retrait." },
  { title: "Retirez", text: "Au point relais, le jour de votre choix." },
];

/** The hero image: ten meal boxes drop one after the other into the cabas (one orchestrated moment). */
function HeroCabas() {
  return (
    <div className="relative mx-auto w-full max-w-[24rem]" aria-hidden>
      <svg viewBox="0 0 400 140" className="relative z-0 -mb-6 w-full">
        <path d="M120 140V92a80 80 0 0 1 160 0v48" fill="none" stroke="currentColor" strokeWidth="14" strokeLinecap="round" />
      </svg>
      <div className="relative z-10 grid grid-cols-5 gap-2 px-7">
        {BOXES.map((name, index) => (
          <span
            key={name}
            className="animate-drop flex aspect-[4/3] items-start justify-center overflow-hidden rounded-lg border-2 border-encre bg-bleu px-0.5 pt-1.5 text-center text-[0.6875rem] leading-tight font-bold sm:text-xs"
            style={{ animationDelay: `${150 + index * 90}ms` }}
          >
            {name}
          </span>
        ))}
      </div>
      <div
        className="relative z-20 -mt-6 flex h-52 flex-col items-center justify-end bg-rouge pb-7 text-encre"
        style={{ clipPath: "polygon(0 0, 100% 0, 93% 100%, 7% 100%)", borderRadius: "0 0 28px 28px" }}
      >
        <span className="w-[82%] border-t-2 border-dashed border-encre/40" />
        <p className="display mt-6 text-4xl">10 repas</p>
        <p className="mt-1 text-sm font-medium">dans un seul sac</p>
      </div>
    </div>
  );
}

/** One sentence, three steps, one button. */
export default function Landing() {
  const me = useMe();

  return (
    <>
      <section className="mx-auto grid max-w-5xl items-center gap-12 px-5 pt-8 pb-16 md:grid-cols-[1.15fr_1fr] md:pt-16">
        <div>
          <h1 className="display text-[3rem] text-balance text-rouge sm:text-[4.25rem]">
            Vos repas de la semaine, sans cuisiner.
          </h1>
          <p className="mt-6 max-w-[30rem] text-xl text-encre-douce">
            Un traiteur cuisine. Vous retirez près de chez vous. Environ 3 € le repas.
          </p>
          <div className="mt-8">
            {me.data ? (
              <Button asChild size="lg">
                <Link to={homeOf(me.data.role)}>Ouvrir mon espace</Link>
              </Button>
            ) : (
              <Button asChild size="lg">
                <Link to="/inscription">Créer mon compte</Link>
              </Button>
            )}
          </div>
        </div>
        <HeroCabas />
      </section>

      <section className="bg-papier" aria-label="Comment ça marche">
        <ol className="mx-auto grid max-w-5xl gap-8 px-5 py-14 sm:grid-cols-3">
          {STEPS.map((step, index) => (
            <li key={step.title} className="flex flex-col gap-2">
              <span className="display grid size-12 place-items-center rounded-full bg-bleu text-xl">{index + 1}</span>
              <h2 className="condensed mt-2 text-2xl font-bold">{step.title}</h2>
              <p className="text-encre-douce">{step.text}</p>
            </li>
          ))}
        </ol>
      </section>
    </>
  );
}
