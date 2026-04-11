import { useState } from "react";
import { api, Property, PropertyUpdate } from "../services/api";

interface Props {
  onAdded: (p: Property) => void;
}

type PreviewData = Partial<Property> & { scrape_error?: string };

export default function AddProperty({ onAdded }: Props) {
  const [url, setUrl] = useState("");
  const [preview, setPreview] = useState<PreviewData | null>(null);
  const [editableFields, setEditableFields] = useState<PropertyUpdate>({});
  const [step, setStep] = useState<"input" | "preview" | "saving">("input");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handlePreview = async () => {
    if (!url.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const data = await api.previewScrape(url.trim());
      setPreview(data);
      setEditableFields({
        status: data.status ?? undefined,
        address: data.address ?? undefined,
        location: data.location ?? undefined,
        bedrooms: data.bedrooms ?? undefined,
        bathrooms: data.bathrooms ?? undefined,
        sqft: data.sqft ?? undefined,
        price: data.price ?? undefined,
      });
      setStep("preview");
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleSave = async () => {
    setStep("saving");
    setError(null);
    try {
      const created = await api.createProperty({ listing_url: url.trim(), ...editableFields });
      onAdded(created);
      setUrl("");
      setPreview(null);
      setEditableFields({});
      setStep("input");
    } catch (e: any) {
      setError(e.message);
      setStep("preview");
    }
  };

  const field = (label: string, key: keyof PropertyUpdate, type: "text" | "number" = "text") => (
    <div className="flex flex-col gap-1">
      <label className="text-xs font-medium text-gray-500">{label}</label>
      <input
        type={type}
        className="border border-gray-200 rounded px-2 py-1 text-sm"
        value={(editableFields[key] as string | number | undefined) ?? ""}
        onChange={(e) =>
          setEditableFields((prev) => ({
            ...prev,
            [key]: type === "number" ? (e.target.value ? Number(e.target.value) : undefined) : e.target.value,
          }))
        }
      />
    </div>
  );

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-5">
      <h2 className="text-lg font-semibold text-gray-800 mb-4">Add New Listing</h2>

      {step === "input" && (
        <div className="flex gap-3">
          <input
            type="url"
            placeholder="Paste listing URL here…"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handlePreview()}
            className="flex-1 border border-gray-200 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            onClick={handlePreview}
            disabled={loading || !url.trim()}
            className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 disabled:opacity-50"
          >
            {loading ? "Fetching…" : "Fetch Details"}
          </button>
        </div>
      )}

      {step === "preview" && preview && (
        <div>
          {preview.scrape_error && (
            <div className="mb-3 p-3 bg-yellow-50 border border-yellow-200 rounded text-sm text-yellow-800">
              <strong>Note:</strong> Some fields could not be scraped automatically ({preview.scrape_error}). Please fill them in manually.
            </div>
          )}
          <p className="text-xs text-gray-500 mb-3">
            Review and edit the scraped data before saving.
          </p>
          <div className="grid grid-cols-2 gap-3 mb-4 sm:grid-cols-3">
            {field("Address", "address")}
            {field("Location / City", "location")}
            {field("Status", "status")}
            {field("Price ($)", "price", "number")}
            {field("Sq Ft", "sqft", "number")}
            {field("Bedrooms", "bedrooms", "number")}
            {field("Bathrooms", "bathrooms", "number")}
          </div>
          <div className="flex gap-2">
            <button
              onClick={handleSave}
              className="bg-green-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-green-700"
            >
              Save Property
            </button>
            <button
              onClick={() => { setStep("input"); setPreview(null); }}
              className="text-gray-500 px-4 py-2 rounded-lg text-sm hover:bg-gray-100"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {step === "saving" && (
        <p className="text-sm text-gray-500">Saving…</p>
      )}

      {error && (
        <p className="mt-2 text-sm text-red-600">{error}</p>
      )}
    </div>
  );
}
