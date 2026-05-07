export interface Property {
  id: number;
  listing_url: string;
  status: string | null;
  address: string | null;
  location: string | null;
  bedrooms: number | null;
  bathrooms: number | null;
  sqft: number | null;
  price: number | null;
  price_per_sqft: number | null;
  draws: string | null;
  detractors: string | null;
  hoa_amount: number | null;
  viewed: number;
  favorite: number;
  visit_date: string | null;
  overall_impressions: string | null;
  previous_price: number | null;
  previous_status: string | null;
  last_checked: string | null;
  scrape_error: string | null;
  created_at: string;
}

export type PropertyUpdate = Partial<
  Pick<
    Property,
    | "status"
    | "address"
    | "location"
    | "bedrooms"
    | "bathrooms"
    | "sqft"
    | "price"
    | "draws"
    | "detractors"
    | "hoa_amount"
    | "viewed"
    | "favorite"
    | "visit_date"
    | "overall_impressions"
  >
>;

const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || res.statusText);
  }
  if (res.status === 204) return undefined as unknown as T;
  return res.json();
}

export const api = {
  getProperties: (viewed?: 0 | 1) =>
    request<Property[]>(viewed !== undefined ? `/properties/?viewed=${viewed}` : "/properties/"),

  getProperty: (id: number) => request<Property>(`/properties/${id}`),

  createProperty: (data: { listing_url: string } & PropertyUpdate) =>
    request<Property>("/properties/", { method: "POST", body: JSON.stringify(data) }),

  updateProperty: (id: number, data: PropertyUpdate) =>
    request<Property>(`/properties/${id}`, { method: "PATCH", body: JSON.stringify(data) }),

  deleteProperty: (id: number) =>
    request<void>(`/properties/${id}`, { method: "DELETE" }),

  previewScrape: (url: string) =>
    request<Partial<Property> & { scrape_error?: string }>("/scrape/preview", {
      method: "POST",
      body: JSON.stringify({ url }),
    }),

  scrapeOne: (id: number) =>
    request<{ message: string }>(`/scrape/${id}`, { method: "POST" }),

  scrapeAll: () =>
    request<{ message: string }>("/scrape/all/run", { method: "POST" }),

  sendTestEmail: () =>
    request<{ message: string }>("/test-email", { method: "POST" }),

  sendDigest: () =>
    request<{ message: string }>("/send-digest", { method: "POST" }),
};
