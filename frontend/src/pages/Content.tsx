import { Link, useParams } from "react-router";

import { usePage } from "@/api/queries";
import { Button } from "@/components/ui/button";
import { EmptyState, PageLoader } from "@/components/ui/misc";

/** Editorial page written in Wagtail (À propos, FAQ, mentions légales...). */
export function ContentPage() {
  const { slug = "" } = useParams();
  const page = usePage(slug);

  if (page.isPending) return <PageLoader />;
  if (page.isError) return <NotFoundPage />;

  return (
    <article className="mx-auto max-w-3xl px-4 pt-8 pb-16">
      <h1 className="display text-[2.75rem] text-balance sm:text-[4rem]">{page.data.title}</h1>
      {page.data.intro && <p className="mt-4 text-xl text-encre-douce">{page.data.intro}</p>}
      {/* HTML written by the team in the Wagtail editor (allow-listed rich text). */}
      <div className="prose-cabas mt-8 text-[1.0625rem]" dangerouslySetInnerHTML={{ __html: page.data.body_html }} />
    </article>
  );
}

export function NotFoundPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-16">
      <EmptyState title="Cette page n'existe pas">
        <p>Le lien est peut-être ancien.</p>
        <Button asChild className="mt-4">
          <Link to="/">Revenir à l'accueil</Link>
        </Button>
      </EmptyState>
    </div>
  );
}
