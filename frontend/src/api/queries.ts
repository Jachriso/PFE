/** Data of the app (TanStack Query): one hook per API resource. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, ApiError, unwrap, type Schemas } from "./client";

export type Me = Schemas["Me"];
export type Options = Schemas["Options"];
export type Profile = Schemas["StudentProfile"];
export type ProfileInput = Schemas["StudentProfileRequest"];
export type Week = Schemas["Week"];
export type WeekItem = Schemas["WeekItem"];
export type Order = Schemas["Order"];
export type OrderInput = Schemas["OrderWriteRequest"];
export type Rating = Schemas["Rating"];
export type CollectionPoint = Schemas["CollectionPoint"];
export type OrderLine = Schemas["OrderLine"];
export type Menu = Schemas["Menu"];
export type ProviderMenu = Schemas["ProviderMenu"];
export type Schedule = Schemas["Schedule"];
export type ScheduleDay = Schemas["ScheduleDay"];
export type SchedulePoint = Schemas["SchedulePoint"];
export type AdminSummary = Schemas["AdminSummary"];

export const keys = {
  me: ["me"] as const,
  options: ["options"] as const,
  profile: ["profile"] as const,
  week: ["week"] as const,
  orders: ["orders"] as const,
  order: (id: number) => ["orders", id] as const,
  ratings: ["ratings"] as const,
  pages: ["pages"] as const,
  page: (slug: string) => ["pages", slug] as const,
  providerMenus: ["provider", "menus"] as const,
  schedule: (id: number) => ["provider", "schedule", id] as const,
  adminSummary: ["admin", "summary"] as const,
};

/** The connected account, or null when nobody is logged in. */
export function useMe() {
  return useQuery({
    queryKey: keys.me,
    queryFn: async (): Promise<Me | null> => {
      try {
        return await unwrap(api.GET("/api/me/"));
      } catch (error) {
        if (error instanceof ApiError && (error.status === 401 || error.status === 403)) return null;
        throw error;
      }
    },
    staleTime: 60_000,
  });
}

export function useOptions() {
  return useQuery({ queryKey: keys.options, queryFn: () => unwrap(api.GET("/api/options/")), staleTime: 3_600_000 });
}

export function useProfile() {
  return useQuery({ queryKey: keys.profile, queryFn: () => unwrap(api.GET("/api/me/profile/")) });
}

export function useSaveProfile() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: ProfileInput) => unwrap(api.PUT("/api/me/profile/", { body })),
    onSuccess: (profile) => {
      client.setQueryData(keys.profile, profile);
      // Update the account at once: the onboarding redirects right after saving.
      client.setQueryData<Me | null>(keys.me, (me) =>
        me
          ? { ...me, profile_completed: true, first_name: profile.first_name ?? me.first_name, last_name: profile.last_name ?? me.last_name }
          : me,
      );
      client.invalidateQueries({ queryKey: keys.me });
      client.invalidateQueries({ queryKey: keys.week });
    },
  });
}

export function useWeek() {
  return useQuery({ queryKey: keys.week, queryFn: () => unwrap(api.GET("/api/week/")) });
}

/**
 * Places the order of the week and pays it (demo payment: the server marks it "paid", no money
 * is taken). The body only holds the dishes and the point relais: the card form is checked in
 * the browser and is never sent.
 */
export function usePlaceOrder() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: OrderInput) => unwrap(api.POST("/api/orders/", { body })),
    onSuccess: (order) => {
      client.setQueryData(keys.order(order.id), order);
      client.invalidateQueries({ queryKey: keys.week });
      client.invalidateQueries({ queryKey: keys.orders, exact: true });
    },
  });
}

export function useOrders() {
  return useQuery({ queryKey: keys.orders, queryFn: () => unwrap(api.GET("/api/orders/")) });
}

export function useOrder(id: number) {
  return useQuery({
    queryKey: keys.order(id),
    queryFn: () => unwrap(api.GET("/api/orders/{id}/", { params: { path: { id } } })),
    enabled: Number.isFinite(id),
  });
}

export function useCancelOrder() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => unwrap(api.POST("/api/orders/{id}/cancel/", { params: { path: { id } } })),
    onSuccess: (order) => {
      client.setQueryData(keys.order(order.id), order);
      client.invalidateQueries({ queryKey: keys.week });
      client.invalidateQueries({ queryKey: keys.orders, exact: true });
    },
  });
}

export function useReportIssue() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ orderId, ...body }: { orderId: number } & Schemas["IssueRequest"]) =>
      unwrap(api.POST("/api/orders/{id}/issues/", { params: { path: { id: orderId } }, body })),
    onSuccess: () => client.invalidateQueries({ queryKey: keys.orders }),
  });
}

export function useRatings() {
  return useQuery({ queryKey: keys.ratings, queryFn: () => unwrap(api.GET("/api/ratings/")) });
}

export function useRateDish() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["RatingRequest"]) => unwrap(api.POST("/api/ratings/", { body })),
    onSuccess: () => {
      client.invalidateQueries({ queryKey: keys.ratings });
      client.invalidateQueries({ queryKey: keys.week });
    },
  });
}

export function usePages() {
  return useQuery({ queryKey: keys.pages, queryFn: () => unwrap(api.GET("/api/pages/")), staleTime: 600_000 });
}

export function usePage(slug: string) {
  return useQuery({
    queryKey: keys.page(slug),
    queryFn: () => unwrap(api.GET("/api/pages/{slug}/", { params: { path: { slug } } })),
  });
}

export function useProviderMenus() {
  return useQuery({ queryKey: keys.providerMenus, queryFn: () => unwrap(api.GET("/api/provider/menus/")) });
}

/** Orders received for a menu: dishes to prepare per pickup day and per point relais. */
export function useSchedule(menuId: number | undefined) {
  return useQuery({
    queryKey: keys.schedule(menuId ?? 0),
    queryFn: () => unwrap(api.GET("/api/provider/menus/{id}/schedule/", { params: { path: { id: menuId! } } })),
    enabled: menuId !== undefined,
  });
}

/** The caterer finished a dish for a pickup day (and a point relais): its orders become "ready". */
export function useMarkReady(menuId: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (body: Schemas["MarkReadyRequest"]) =>
      unwrap(api.POST("/api/provider/menus/{id}/mark-ready/", { params: { path: { id: menuId } }, body })),
    onSuccess: (schedule) => client.setQueryData(keys.schedule(menuId), schedule),
  });
}

/** The caterer moves one dish of one order: ready, handed over, or back after a wrong click. */
export function useSetLineStatus(menuId: number) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ lineId, status }: { lineId: number; status: Schemas["LineStatusEnum"] }) =>
      unwrap(api.POST("/api/provider/lines/{id}/status/", { params: { path: { id: lineId } }, body: { status } })),
    onSuccess: (schedule) => client.setQueryData(keys.schedule(menuId), schedule),
  });
}

/** Key figures of the week, for the administrator. */
export function useAdminSummary() {
  return useQuery({ queryKey: keys.adminSummary, queryFn: () => unwrap(api.GET("/api/admin/summary/")) });
}

/** Downloads the CSV export of a week (works with the cookie and with the mobile token). */
export async function downloadExport(menuId: number, kind: "production" | "distribution", weekStart: string) {
  const blob = await unwrap(
    api.GET("/api/provider/menus/{id}/export/", {
      params: { path: { id: menuId }, query: { kind } },
      parseAs: "blob",
    }),
  );
  const url = URL.createObjectURL(blob as Blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `cabas_${kind}_${weekStart}.csv`;
  link.click();
  URL.revokeObjectURL(url);
}
