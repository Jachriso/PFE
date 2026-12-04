/**
 * The three profiles of Cabas and what each one sees in the app.
 * The real protection is in the API (403); this file only decides the pages and the tabs.
 *
 * - student: orders. Ma semaine, Mes commandes, Profil.
 * - provider (caterer): does not order. Commandes reçues, Profil.
 * - admin: does not order. Administration (and the back-office), Profil.
 */
import type { Schemas } from "@/api/client";

export type Role = Schemas["RoleEnum"];

/** The page each profile lands on after logging in. */
export const HOME: Record<Role, string> = {
  student: "/semaine",
  provider: "/prestataire",
  admin: "/admin",
};

export function homeOf(role: Role): string {
  return HOME[role];
}

const ROLE_LABEL: Record<Role, string> = {
  student: "Étudiant",
  provider: "Traiteur",
  admin: "Administrateur",
};

export function roleLabel(role: Role): string {
  return ROLE_LABEL[role];
}
