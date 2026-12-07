import { ArrowUpRight } from "lucide-react";
import { useNavigate } from "react-router";

import { API_URL } from "@/api/client";
import { useMe, useProfile, type Me } from "@/api/queries";
import { ProfileForm } from "@/components/ProfileForm";
import { Button } from "@/components/ui/button";
import { Card, Page, PageLoader, PageTitle } from "@/components/ui/misc";
import { useLogout } from "@/hooks/useLogout";
import { roleLabel } from "@/lib/roles";

export function OnboardingPage() {
  const me = useMe();
  const profile = useProfile();
  const navigate = useNavigate();
  if (me.isPending || profile.isPending || !me.data) return <PageLoader />;

  return (
    <Page wide>
      <PageTitle intro="Une seule fois. Tout reste modifiable.">Bienvenue</PageTitle>
      <div className="mt-10">
        <ProfileForm
          me={me.data}
          profile={profile.data}
          submitLabel="Voir le menu"
          onSaved={() => navigate("/semaine", { replace: true })}
        />
      </div>
    </Page>
  );
}

/** One profile page per role: the student's preferences, the caterer's company, the team account. */
export function ProfilePage() {
  const me = useMe();
  if (me.isPending || !me.data) return <PageLoader />;
  if (me.data.role === "student") return <StudentProfile me={me.data} />;
  return <AccountProfile me={me.data} />;
}

function StudentProfile({ me }: { me: Me }) {
  // Only students have this profile: the API answers 403 to the other roles.
  const profile = useProfile();
  if (profile.isPending) return <PageLoader />;
  return (
    <Page wide>
      <PageTitle intro={me.email}>Mon profil</PageTitle>
      <div className="mt-10">
        <ProfileForm me={me} profile={profile.data} submitLabel="Enregistrer" />
      </div>
    </Page>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  if (!children) return null;
  return (
    <div className="flex flex-wrap justify-between gap-x-6 gap-y-0.5 py-3">
      <dt className="text-encre-douce">{label}</dt>
      <dd className="font-semibold">{children}</dd>
    </div>
  );
}

/** Caterer and administrator: who is connected, and for the caterer the company seen by Cabas. */
function AccountProfile({ me }: { me: Me }) {
  const logout = useLogout();
  const name = [me.first_name, me.last_name].filter(Boolean).join(" ");

  return (
    <Page>
      <PageTitle>Mon profil</PageTitle>
      <div className="mt-8 flex flex-col gap-5">
        <Card>
          <h2 className="condensed text-xl font-bold">Compte</h2>
          <dl className="mt-2 divide-y divide-ligne">
            <Row label="Profil">{roleLabel(me.role)}</Row>
            <Row label="Nom">{name}</Row>
            <Row label="E-mail">{me.email}</Row>
          </dl>
        </Card>

        {me.providers.map((provider) => (
          <Card key={provider.id}>
            <h2 className="condensed text-xl font-bold">{provider.name}</h2>
            <dl className="mt-2 divide-y divide-ligne">
              <Row label="Contact">{provider.contact_name}</Row>
              <Row label="E-mail">{provider.email}</Row>
              <Row label="Téléphone">{provider.phone}</Row>
              <Row label="Adresse">{provider.address}</Row>
            </dl>
            <p className="mt-3 text-sm text-encre-douce">Une erreur ? L'équipe Cabas corrige ces informations.</p>
          </Card>
        ))}

        <div className="flex flex-wrap gap-3">
          {me.admin_url && (
            <Button asChild size="lg">
              <a href={`${API_URL}${me.admin_url}`}>
                Ouvrir le back-office
                <ArrowUpRight aria-hidden />
              </a>
            </Button>
          )}
          <Button variant="secondary" size="lg" onClick={logout}>
            Se déconnecter
          </Button>
        </div>
      </div>
    </Page>
  );
}
