import { Bike, MapPin } from "lucide-react";
import { useMemo, useState, type FormEvent } from "react";

import { fieldErrors, type ApiError } from "@/api/client";
import { useOptions, useSaveProfile, type Me, type Profile, type ProfileInput } from "@/api/queries";
import { AddressAutocomplete } from "@/components/AddressAutocomplete";
import { PointsMap } from "@/components/PointsMap";
import { Button } from "@/components/ui/button";
import { ChoiceGroup, Chip, Field, FormError, Input, Select } from "@/components/ui/form";
import { PageLoader } from "@/components/ui/misc";
import { euros } from "@/lib/format";
import { cn } from "@/lib/utils";

const KIND_ORDER = ["base", "protein", "cuisine", "style"] as const;

const KIND_LABEL: Record<string, string> = {
  crous: "Résidence Crous",
  student_house: "Maison étudiante",
  school: "École partenaire",
  other: "Point relais",
};

function initialState(profile: Profile | undefined, me: Me): ProfileInput {
  return {
    first_name: me.first_name,
    last_name: me.last_name,
    school: profile?.school ?? "",
    phone: profile?.phone ?? "",
    diet: profile?.diet ?? "none",
    allergens: profile?.allergens ?? [],
    liked_tags: profile?.liked_tags ?? [],
    weekly_budget: profile?.weekly_budget ? String(Number(profile.weekly_budget)) : "45",
    dishes_per_week: profile?.dishes_per_week ?? 2,
    delivery_mode: profile?.delivery_mode ?? "pickup",
    collection_point: profile?.collection_point ?? null,
    address_line: profile?.address_line ?? "",
    postal_code: profile?.postal_code ?? "",
    city: profile?.city ?? "",
    latitude: profile?.latitude ?? null,
    longitude: profile?.longitude ?? null,
  };
}

function toggle(list: number[] | undefined, id: number, on: boolean): number[] {
  const set = new Set(list ?? []);
  if (on) set.add(id);
  else set.delete(id);
  return [...set];
}

/** The preferences of the student, used at sign-up (onboarding) and in the profile page. */
export function ProfileForm({
  me,
  profile,
  submitLabel,
  onSaved,
}: {
  me: Me;
  profile?: Profile;
  submitLabel: string;
  onSaved?: () => void;
}) {
  const options = useOptions();
  const save = useSaveProfile();
  const [form, setForm] = useState<ProfileInput>(() => initialState(profile, me));
  const errors = fieldErrors(save.error);
  const set = <K extends keyof ProfileInput>(key: K, value: ProfileInput[K]) =>
    setForm((current) => ({ ...current, [key]: value }));

  const tagGroups = useMemo(() => {
    const tags = options.data?.tags ?? [];
    return KIND_ORDER.map((kind) => ({
      kind,
      label: tags.find((t) => t.kind === kind)?.kind_label ?? kind,
      tags: tags.filter((t) => t.kind === kind),
    })).filter((group) => group.tags.length > 0);
  }, [options.data]);

  const allergens = useMemo(
    () => [...(options.data?.allergens ?? [])].sort((a, b) => a.name.localeCompare(b.name, "fr")),
    [options.data],
  );

  if (options.isPending) return <PageLoader />;
  if (!options.data) return <FormError message="Impossible de charger les listes de choix. Rechargez la page." />;

  const budget = Number(form.weekly_budget || 0);
  // A dish = 5 portions = 5 meals.
  const meals = Number(form.dishes_per_week || 0) * 5;
  const points = options.data.collection_points;

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate(form, {
      onSuccess: () => onSaved?.(),
      // Bring the first message in red into view (the form is long on a phone).
      onError: () =>
        requestAnimationFrame(() =>
          document.querySelector("[data-field-error]")?.scrollIntoView({ block: "center" }),
        ),
    });
  }

  const sectionClass = "grid gap-6 border-t border-ligne-forte pt-8 md:grid-cols-[14rem_1fr] md:gap-10";
  const sectionTitle = "condensed text-2xl font-bold leading-tight";

  return (
    <form onSubmit={submit} className="flex flex-col gap-10" noValidate>
      <section className={sectionClass} aria-labelledby="profil-vous">
        <div>
          <h2 id="profil-vous" className={sectionTitle}>
            Vous
          </h2>
          <p className="mt-1 text-sm text-encre-douce">Votre nom figure sur le sac remis au point relais.</p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Prénom" htmlFor="first_name" error={errors.first_name}>
            <Input id="first_name" value={form.first_name} onChange={(e) => set("first_name", e.target.value)} autoComplete="given-name" />
          </Field>
          <Field label="Nom" htmlFor="last_name" error={errors.last_name}>
            <Input id="last_name" value={form.last_name} onChange={(e) => set("last_name", e.target.value)} autoComplete="family-name" />
          </Field>
          <Field label="École ou campus" htmlFor="school" error={errors.school}>
            <Input id="school" value={form.school} onChange={(e) => set("school", e.target.value)} placeholder="ECE Paris" />
          </Field>
          <Field label="Téléphone" htmlFor="phone" hint="Facultatif, utile pour la livraison à domicile." error={errors.phone}>
            <Input id="phone" type="tel" value={form.phone} onChange={(e) => set("phone", e.target.value)} autoComplete="tel" />
          </Field>
        </div>
      </section>

      <section className={sectionClass} aria-labelledby="profil-assiette">
        <div>
          <h2 id="profil-assiette" className={sectionTitle}>
            Ce que vous mangez
          </h2>
          <p className="mt-1 text-sm text-encre-douce">
            Les plats qui ne respectent pas votre régime ou vos allergies ne vous sont pas proposés.
          </p>
        </div>
        <div className="flex flex-col gap-7">
          <ChoiceGroup legend="Régime" error={errors.diet}>
            <div className="flex flex-wrap gap-2">
              {options.data.diets.map((diet) => (
                <Chip
                  key={diet.value}
                  type="radio"
                  name="diet"
                  value={diet.value}
                  checked={form.diet === diet.value}
                  onChange={() => set("diet", diet.value as ProfileInput["diet"])}
                >
                  {diet.label}
                </Chip>
              ))}
            </div>
          </ChoiceGroup>
          <ChoiceGroup legend="Allergies" hint="Les 14 allergènes que les traiteurs doivent déclarer." error={errors.allergens}>
            <div className="flex flex-wrap gap-2">
              {allergens.map((allergen) => (
                <Chip
                  key={allergen.id}
                  checked={form.allergens?.includes(allergen.id) ?? false}
                  onChange={(on) => set("allergens", toggle(form.allergens, allergen.id, on))}
                >
                  {allergen.name}
                </Chip>
              ))}
            </div>
          </ChoiceGroup>
          <ChoiceGroup
            legend="Ce que vous aimez"
            hint="Choisissez-en quelques-uns : vos recommandations partent de là, puis s'affinent avec vos notes."
          >
            <div className="flex flex-col gap-4">
              {tagGroups.map((group) => (
                <div key={group.kind}>
                  <p className="mb-2 text-sm text-encre-douce">{group.label}</p>
                  <div className="flex flex-wrap gap-2">
                    {group.tags.map((tag) => (
                      <Chip
                        key={tag.id}
                        checked={form.liked_tags?.includes(tag.id) ?? false}
                        onChange={(on) => set("liked_tags", toggle(form.liked_tags, tag.id, on))}
                      >
                        {tag.name}
                      </Chip>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </ChoiceGroup>
        </div>
      </section>

      <section className={sectionClass} aria-labelledby="profil-semaine">
        <div>
          <h2 id="profil-semaine" className={sectionTitle}>
            Votre semaine
          </h2>
          <p className="mt-1 text-sm text-encre-douce">
            Chaque semaine, vous choisissez 1 ou 2 plats de 5 portions dans la carte du traiteur : 5 ou 10 repas.
          </p>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field
            label="Plats Cabas par semaine"
            htmlFor="dishes_per_week"
            hint="Un plat = 5 portions."
            error={errors.dishes_per_week}
          >
            <Select
              id="dishes_per_week"
              value={form.dishes_per_week ?? 2}
              onChange={(e) => set("dishes_per_week", Number(e.target.value))}
            >
              <option value={1}>1 plat (5 repas)</option>
              <option value={2}>2 plats (10 repas)</option>
            </Select>
          </Field>
          <Field
            label="Budget par semaine (€)"
            htmlFor="weekly_budget"
            hint={
              budget > 0 && meals > 0
                ? `Soit ${euros(budget / meals)} par repas, environ ${euros((budget * 52) / 12)} par mois.`
                : undefined
            }
            error={errors.weekly_budget}
          >
            <Input
              id="weekly_budget"
              type="number"
              inputMode="decimal"
              min={5}
              max={300}
              step={1}
              value={form.weekly_budget ?? ""}
              onChange={(e) => set("weekly_budget", e.target.value)}
            />
          </Field>
        </div>
      </section>

      <section className={sectionClass} aria-labelledby="profil-remise">
        <div>
          <h2 id="profil-remise" className={sectionTitle}>
            Récupérer vos plats
          </h2>
          <p className="mt-1 text-sm text-encre-douce">Votre choix habituel. Vous pouvez le changer à chaque commande.</p>
        </div>
        <div className="flex flex-col gap-5">
          <div className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="Mode de remise">
            {(
              [
                { value: "pickup", label: "Point relais", detail: "Gratuit : résidence Crous ou maison étudiante", Icon: MapPin },
                { value: "home", label: "Livraison à domicile", detail: "Option payante, pas proposée toutes les semaines", Icon: Bike },
              ] as const
            ).map(({ value, label, detail, Icon }) => (
              <label
                key={value}
                className={cn(
                  "flex cursor-pointer items-start gap-3 rounded-label border p-4 has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-curcuma/60",
                  form.delivery_mode === value ? "border-encre bg-papier ring-2 ring-curcuma" : "border-ligne-forte bg-papier",
                )}
              >
                <input
                  type="radio"
                  name="delivery_mode"
                  className="sr-only"
                  checked={form.delivery_mode === value}
                  onChange={() => set("delivery_mode", value)}
                />
                <Icon className="mt-0.5 size-5 text-basilic" aria-hidden />
                <span>
                  <span className="block font-semibold">{label}</span>
                  <span className="text-sm text-encre-douce">{detail}</span>
                </span>
              </label>
            ))}
          </div>

          {form.delivery_mode === "pickup" ? (
            <ChoiceGroup legend="Point relais" error={errors.collection_point}>
              <PointsMap points={points} selectedId={form.collection_point} onSelect={(id) => set("collection_point", id)} />
              <div className="grid gap-2 sm:grid-cols-2">
                {points.map((point) => (
                  <label
                    key={point.id}
                    className={cn(
                      "flex cursor-pointer flex-col rounded-label border bg-papier p-3 text-sm has-[:focus-visible]:ring-3 has-[:focus-visible]:ring-curcuma/60",
                      form.collection_point === point.id ? "border-encre ring-2 ring-curcuma" : "border-ligne-forte",
                    )}
                  >
                    <input
                      type="radio"
                      name="collection_point"
                      className="sr-only"
                      checked={form.collection_point === point.id}
                      onChange={() => set("collection_point", point.id)}
                    />
                    <span className="font-semibold">{point.name}</span>
                    <span className="text-encre-douce">
                      {point.address}, {point.postal_code} {point.city}
                    </span>
                    {point.opening_hours && <span className="text-encre-douce">{point.opening_hours}</span>}
                    <span className="text-encre-douce">
                      {KIND_LABEL[point.kind ?? "other"]}
                      {point.has_fridge ? " · frigo sur place" : " · sans frigo : retrait pendant le créneau"}
                    </span>
                  </label>
                ))}
              </div>
            </ChoiceGroup>
          ) : (
            <div className="grid gap-4 sm:grid-cols-[1fr_9rem_1fr]">
              <Field label="Adresse" htmlFor="address_line" error={errors.address_line} className="sm:col-span-3">
                <AddressAutocomplete
                  id="address_line"
                  value={form.address_line ?? ""}
                  onChange={(value) => set("address_line", value)}
                  onSelect={(address) => setForm((current) => ({ ...current, ...address }))}
                />
              </Field>
              <Field label="Code postal" htmlFor="postal_code" error={errors.postal_code}>
                <Input id="postal_code" value={form.postal_code} onChange={(e) => set("postal_code", e.target.value)} autoComplete="postal-code" />
              </Field>
              <Field label="Ville" htmlFor="city" error={errors.city} className="sm:col-span-2">
                <Input id="city" value={form.city} onChange={(e) => set("city", e.target.value)} autoComplete="address-level2" />
              </Field>
            </div>
          )}
        </div>
      </section>

      <div className="flex flex-col gap-3 border-t border-ligne-forte pt-8 sm:flex-row sm:items-center sm:justify-end">
        {save.isError && Object.keys(errors).length === 0 && <FormError message={(save.error as ApiError).message} />}
        {save.isError && Object.keys(errors).length > 0 && (
          <p role="alert" className="text-sm font-semibold text-piment">
            Corrigez les champs signalés en rouge.
          </p>
        )}
        {save.isSuccess && !onSaved && (
          <p role="status" className="text-sm font-semibold text-basilic">
            Profil enregistré.
          </p>
        )}
        <Button type="submit" size="lg" loading={save.isPending}>
          {submitLabel}
        </Button>
      </div>
    </form>
  );
}
