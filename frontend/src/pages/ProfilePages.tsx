import { useNavigate } from "react-router";

import { useMe, useProfile } from "@/api/queries";
import { ProfileForm } from "@/components/ProfileForm";
import { Button } from "@/components/ui/button";
import { PageLoader } from "@/components/ui/misc";
import { useLogout } from "@/hooks/useLogout";

export function OnboardingPage() {
  const me = useMe();
  const profile = useProfile();
  const navigate = useNavigate();
  if (me.isPending || profile.isPending || !me.data) return <PageLoader />;

  return (
    <div className="mx-auto max-w-5xl px-4 pt-8 pb-28">
      <h1 className="display text-[2.75rem] text-balance sm:text-[4rem]">Bienvenue sur Cabas</h1>
      <p className="mt-4 mb-10 max-w-[38rem] text-lg text-encre-douce">
        Quelques réponses, une seule fois, pour que le menu de chaque semaine soit classé pour vous. Vous pourrez
        tout modifier dans votre profil.
      </p>
      <ProfileForm
        me={me.data}
        profile={profile.data}
        submitLabel="Voir le menu de la semaine"
        onSaved={() => navigate("/semaine", { replace: true })}
      />
    </div>
  );
}

export function ProfilePage() {
  const me = useMe();
  const profile = useProfile();
  const logout = useLogout();
  if (me.isPending || profile.isPending || !me.data) return <PageLoader />;

  return (
    <div className="mx-auto max-w-5xl px-4 pt-8 pb-28">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="display text-[2.75rem] sm:text-[4rem]">Mon profil</h1>
          <p className="mt-2 text-encre-douce">Connecté avec {me.data.email}</p>
        </div>
        <Button variant="secondary" onClick={logout}>
          Se déconnecter
        </Button>
      </div>
      <div className="mt-10">
        <ProfileForm me={me.data} profile={profile.data} submitLabel="Enregistrer mon profil" />
      </div>
    </div>
  );
}
