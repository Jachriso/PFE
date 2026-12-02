import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";

import { logout } from "@/api/auth";

/** Logs out (allauth), forgets every cached data and goes back to the login page. */
export function useLogout() {
  const client = useQueryClient();
  const navigate = useNavigate();
  return async () => {
    await logout();
    client.clear();
    // Unsaved cabas of this browser tab belong to the account that leaves.
    Object.keys(sessionStorage)
      .filter((key) => key.startsWith("cabas.draft."))
      .forEach((key) => sessionStorage.removeItem(key));
    navigate("/connexion");
  };
}
