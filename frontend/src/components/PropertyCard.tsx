import { useState } from "react";
import { api, Property, PropertyUpdate } from "../services/api";
import StatusBadge from "./StatusBadge";

interface Props {
  property: Property;
  onUpdated: (p: Property) => void;
  onDeleted: (id: number) => void;
  onClose: () => void;
}

export default function PropertyCard({ property: initial, onUpdated, onDeleted, onClose }: Props) {
  const [prop, setProp] = useState(initial);
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<PropertyUpdate>({});
  const [saving, setSaving] = useState(false);
  const [scraping, setScraping] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  const fmt = (n: number | null | undefined, prefix = "") =>
    n != null ? `${prefix}${n.toLocaleString()}` : "—";
  const fmtPrice = (n: number | null | undefined) =>
    n != null ? `$${n.toLocaleString()}` : "—";

  const startEdit = () => {
    setForm({
      address: prop.address ?? "",
      location: prop.location ?? "",
      status: prop.status ?? "",
      price: prop.price ?? undefined,
      sqft: prop.sqft ?? undefined,
      bedrooms: prop.bedrooms ?? undefined,
      bathrooms: prop.bathrooms ?? undefined,
      hoa_amount: prop.hoa_amount ?? undefined,
      draws: prop.draws ?? "",
      detractors: prop.detractors ?? "",
      overall_impressions: prop.overall_impressions ?? "",
      visit_date: prop.visit_date ?? "",
    });
    setEditing(true);
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      const updated = await api.updateProperty(prop.id, form);
      setProp(updated);
      onUpdated(updated);
      setEditing(false);
      setMsg("Saved.");
      setTimeout(() => setMsg(null), 2000);
    } catch (e: any) {
      setMsg(e.message);
    } finally {
      setSaving(false);
    }
  };

  const handleToggleFavorite = async () => {
    try {
      const updated = await api.updateProperty(prop.id, { favorite: prop.favorite ? 0 : 1 });
      setProp(updated);
      onUpdated(updated);
    } catch (e: any) {
      setMsg(e.message);
    }
  };

  const handleMarkViewed = async () => {
    const today = new Date().toISOString().split("T")[0];
    try {
      const updated = await api.updateProperty(prop.id, { viewed: 1, visit_date: today });
      setProp(updated);
      onUpdated(updated);
      setMsg("Marked as viewed.");
      setTimeout(() => setMsg(null), 2000);
    } catch (e: any) {
      setMsg(e.message);
    }
  };

  const handleScrape = async () => {
    setScraping(true);
    setMsg("Scraping…");
    try {
      await api.scrapeOne(prop.id);
      setMsg("Scrape started — refresh in a moment.");
    } catch (e: any) {
      setMsg(e.message);
    } finally {
      setScraping(false);
    }
  };

  const handleDelete = async () => {
    try {
      await api.deleteProperty(prop.id);
      onDeleted(prop.id);
      onClose();
    } catch (e: any) {
      setMsg(e.message);
    }
  };

  const tf = (label: string, key: keyof PropertyUpdate, type: "text" | "number" | "textarea" = "text") => (
    <div className="flex flex-col gap-1">
      <label className="text-xs font-medium text-gray-500">{label}</label>
      {type === "textarea" ? (
        <textarea
          rows={3}
          className="border border-gray-200 rounded px-2 py-1 text-sm resize-none"
          value={(form[key] as string | undefined) ?? ""}
          onChange={(e) => setForm((f) => ({ ...f, [key]: e.target.value }))}
        />
      ) : (
        <input
          type={type}
          className="border border-gray-200 rounded px-2 py-1 text-sm"
          value={(form[key] as string | number | undefined) ?? ""}
          onChange={(e) =>
            setForm((f) => ({
              ...f,
              [key]: type === "number" ? (e.target.value ? Number(e.target.value) : undefined) : e.target.value,
            }))
          }
        />
      )}
    </div>
  );

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-2xl max-h-[90vh] overflow-y-auto">
        {/* Header */}
        <div className="flex items-start justify-between p-5 border-b border-gray-100">
          <div>
            <h2 className="text-lg font-bold text-gray-900">
              {prop.address || "Unknown address"}
            </h2>
            <p className="text-sm text-gray-500">{prop.location}</p>
          </div>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-2xl leading-none">&times;</button>
        </div>

        <div className="p-5 space-y-5">
          {!editing ? (
            <>
              {/* Key stats */}
              <div className="grid grid-cols-3 gap-3 sm:grid-cols-4">
                <Stat label="Status"><StatusBadge status={prop.status} /></Stat>
                <Stat label="Price">{fmtPrice(prop.price)}</Stat>
                <Stat label="$/Sqft">{fmtPrice(prop.price_per_sqft)}</Stat>
                <Stat label="Sqft">{fmt(prop.sqft)}</Stat>
                <Stat label="Beds">{fmt(prop.bedrooms)}</Stat>
                <Stat label="Baths">{fmt(prop.bathrooms)}</Stat>
                <Stat label="HOA">{prop.hoa_amount ? fmtPrice(prop.hoa_amount) + "/mo" : "—"}</Stat>
                <Stat label="Viewed">{prop.viewed ? `Yes${prop.visit_date ? ` (${prop.visit_date})` : ""}` : "No"}</Stat>
              </div>

              {prop.draws && (
                <Note label="Draws (positives)" text={prop.draws} color="green" />
              )}
              {prop.detractors && (
                <Note label="Detractors (negatives)" text={prop.detractors} color="red" />
              )}
              {prop.overall_impressions && (
                <Note label="Overall impressions" text={prop.overall_impressions} color="blue" />
              )}

              {prop.scrape_error && (
                <p className="text-xs text-yellow-700 bg-yellow-50 rounded p-2">
                  Last scrape error: {prop.scrape_error}
                </p>
              )}
              {prop.last_checked && (
                <p className="text-xs text-gray-400">
                  Last checked: {new Date(prop.last_checked).toLocaleString()}
                </p>
              )}

              <div className="flex flex-wrap gap-2 pt-1">
                <a
                  href={prop.listing_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm bg-blue-600 text-white px-3 py-1.5 rounded-lg hover:bg-blue-700"
                >
                  View Listing
                </a>
                <button onClick={startEdit} className="text-sm border border-gray-200 px-3 py-1.5 rounded-lg hover:bg-gray-50">
                  Edit
                </button>
                <button
                  onClick={handleToggleFavorite}
                  title={prop.favorite ? "Remove from favorites" : "Mark as favorite"}
                  className={`text-sm px-3 py-1.5 rounded-lg border transition-colors ${
                    prop.favorite
                      ? "bg-amber-50 border-amber-300 text-amber-600 hover:bg-amber-100"
                      : "border-gray-200 text-gray-600 hover:bg-amber-50 hover:text-amber-500 hover:border-amber-200"
                  }`}
                >
                  {prop.favorite ? "★ Favorite" : "☆ Favorite"}
                </button>
                {!prop.viewed && (
                  <button onClick={handleMarkViewed} className="text-sm border border-green-200 text-green-700 px-3 py-1.5 rounded-lg hover:bg-green-50">
                    Mark as Viewed
                  </button>
                )}
                <button onClick={handleScrape} disabled={scraping} className="text-sm border border-gray-200 px-3 py-1.5 rounded-lg hover:bg-gray-50 disabled:opacity-50">
                  Refresh Data
                </button>
                {!confirmDelete ? (
                  <button onClick={() => setConfirmDelete(true)} className="text-sm text-red-500 px-3 py-1.5 rounded-lg hover:bg-red-50">
                    Delete
                  </button>
                ) : (
                  <span className="flex items-center gap-1 text-sm">
                    <span className="text-red-600">Sure?</span>
                    <button onClick={handleDelete} className="text-red-600 font-semibold hover:underline">Yes</button>
                    <button onClick={() => setConfirmDelete(false)} className="text-gray-500 hover:underline">No</button>
                  </span>
                )}
              </div>
            </>
          ) : (
            <div className="space-y-3">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                {tf("Address", "address")}
                {tf("Location", "location")}
                {tf("Status", "status")}
                {tf("Price ($)", "price", "number")}
                {tf("Sq Ft", "sqft", "number")}
                {tf("Bedrooms", "bedrooms", "number")}
                {tf("Bathrooms", "bathrooms", "number")}
                {tf("HOA ($/mo)", "hoa_amount", "number")}
                {tf("Visit Date", "visit_date")}
              </div>
              {tf("Draws (positives)", "draws", "textarea")}
              {tf("Detractors (negatives)", "detractors", "textarea")}
              {tf("Overall Impressions", "overall_impressions", "textarea")}

              <div className="flex gap-2">
                <button onClick={handleSave} disabled={saving} className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50">
                  {saving ? "Saving…" : "Save"}
                </button>
                <button onClick={() => setEditing(false)} className="text-gray-500 px-4 py-2 rounded-lg text-sm hover:bg-gray-100">
                  Cancel
                </button>
              </div>
            </div>
          )}

          {msg && <p className="text-sm text-gray-600 bg-gray-50 rounded p-2">{msg}</p>}
        </div>
      </div>
    </div>
  );
}

function Stat({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="bg-gray-50 rounded-lg p-3">
      <p className="text-xs text-gray-400 mb-0.5">{label}</p>
      <div className="text-sm font-semibold text-gray-800">{children}</div>
    </div>
  );
}

function Note({ label, text, color }: { label: string; text: string; color: "green" | "red" | "blue" }) {
  const cls = {
    green: "bg-green-50 border-green-100 text-green-900",
    red: "bg-red-50 border-red-100 text-red-900",
    blue: "bg-blue-50 border-blue-100 text-blue-900",
  }[color];
  return (
    <div className={`rounded-lg border p-3 ${cls}`}>
      <p className="text-xs font-semibold mb-1 opacity-70">{label}</p>
      <p className="text-sm">{text}</p>
    </div>
  );
}
