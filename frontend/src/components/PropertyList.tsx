import { useEffect, useState } from "react";
import { api, Property } from "../services/api";
import StatusBadge from "./StatusBadge";
import PropertyCard from "./PropertyCard";
import AddProperty from "./AddProperty";

type Tab = "all" | "active" | "not-viewed" | "viewed";

export default function PropertyList() {
  const [properties, setProperties] = useState<Property[]>([]);
  const [tab, setTab] = useState<Tab>("all");
  const [selected, setSelected] = useState<Property | null>(null);
  const [loading, setLoading] = useState(true);
  const [scraping, setScraping] = useState(false);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [sortKey, setSortKey] = useState<keyof Property>("created_at");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  const load = async () => {
    setLoading(true);
    try {
      const data = await api.getProperties();
      setProperties(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const filtered = properties.filter((p) => {
    if (tab === "viewed") return p.viewed === 1;
    if (tab === "not-viewed") return p.viewed === 0;
    if (tab === "active") return p.status?.toLowerCase() === "active";
    return true;
  });

  const sorted = [...filtered].sort((a, b) => {
    const av = a[sortKey] ?? "";
    const bv = b[sortKey] ?? "";
    const cmp = av < bv ? -1 : av > bv ? 1 : 0;
    return sortDir === "asc" ? cmp : -cmp;
  });

  const handleSort = (key: keyof Property) => {
    if (sortKey === key) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    else { setSortKey(key); setSortDir("asc"); }
  };

  const sortIcon = (key: keyof Property) =>
    sortKey !== key ? " ↕" : sortDir === "asc" ? " ↑" : " ↓";

  const handleScrapeAll = async () => {
    setScraping(true);
    setActionMsg(null);
    try {
      const r = await api.scrapeAll();
      setActionMsg(r.message + " Refresh in a few minutes.");
    } catch (e: any) {
      setActionMsg(e.message);
    } finally {
      setScraping(false);
    }
  };

  const handleSendDigest = async () => {
    try {
      const r = await api.sendDigest();
      setActionMsg(r.message);
    } catch (e: any) {
      setActionMsg(e.message);
    }
    setTimeout(() => setActionMsg(null), 4000);
  };

  const fmtPrice = (n: number | null) => (n != null ? `$${n.toLocaleString()}` : "—");

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-100 px-6 py-4 flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-gray-900">Real Estate Monitor</h1>
          <p className="text-xs text-gray-400">Track and monitor your property listings</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={handleScrapeAll}
            disabled={scraping}
            className="text-sm border border-gray-200 px-3 py-1.5 rounded-lg hover:bg-gray-50 disabled:opacity-50"
          >
            {scraping ? "Refreshing…" : "Refresh All"}
          </button>
          <button
            onClick={handleSendDigest}
            className="text-sm border border-blue-200 text-blue-700 px-3 py-1.5 rounded-lg hover:bg-blue-50"
          >
            Send Digest Email
          </button>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 py-6 space-y-5">
        <AddProperty
          onAdded={(p) => {
            setProperties((prev) => [p, ...prev]);
          }}
        />

        {actionMsg && (
          <div className="bg-blue-50 border border-blue-100 rounded-lg px-4 py-2 text-sm text-blue-800">
            {actionMsg}
          </div>
        )}

        {/* Tabs */}
        <div className="flex gap-1 bg-white rounded-xl border border-gray-100 p-1 w-fit shadow-sm">
          {(["all", "active", "not-viewed", "viewed"] as Tab[]).map((t) => {
            const counts: Record<Tab, number> = {
              all: properties.length,
              active: properties.filter(p => p.status?.toLowerCase() === "active").length,
              "not-viewed": properties.filter(p => !p.viewed).length,
              viewed: properties.filter(p => p.viewed).length,
            };
            const labels: Record<Tab, string> = {
              all: "All",
              active: "Active",
              "not-viewed": "Not Viewed",
              viewed: "Viewed",
            };
            return (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                  tab === t ? "bg-blue-600 text-white" : "text-gray-500 hover:text-gray-800"
                }`}
              >
                {labels[t]} ({counts[t]})
              </button>
            );
          })}
        </div>

        {/* Table */}
        <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
          {loading ? (
            <p className="text-center py-12 text-gray-400">Loading…</p>
          ) : sorted.length === 0 ? (
            <p className="text-center py-12 text-gray-400">No properties found.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-gray-50 text-left">
                  <tr>
                    <Th label="Address" col="address" onSort={handleSort} icon={sortIcon("address")} />
                    <Th label="Location" col="location" onSort={handleSort} icon={sortIcon("location")} />
                    <Th label="Status" col="status" onSort={handleSort} icon={sortIcon("status")} />
                    <Th label="Price" col="price" onSort={handleSort} icon={sortIcon("price")} />
                    <Th label="$/Sqft" col="price_per_sqft" onSort={handleSort} icon={sortIcon("price_per_sqft")} />
                    <Th label="Sqft" col="sqft" onSort={handleSort} icon={sortIcon("sqft")} />
                    <Th label="Beds" col="bedrooms" onSort={handleSort} icon={sortIcon("bedrooms")} />
                    <Th label="Baths" col="bathrooms" onSort={handleSort} icon={sortIcon("bathrooms")} />
                    <Th label="HOA" col="hoa_amount" onSort={handleSort} icon={sortIcon("hoa_amount")} />
                    <th className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase tracking-wide">Viewed</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-50">
                  {sorted.map((p) => (
                    <tr
                      key={p.id}
                      onClick={() => setSelected(p)}
                      className={`cursor-pointer transition-colors ${
                        p.favorite ? "bg-amber-50 hover:bg-amber-100" : "hover:bg-blue-50"
                      }`}
                    >
                      <td className="px-4 py-3 font-medium text-gray-900 max-w-[180px] truncate">
                        {p.address || <span className="text-gray-400 italic">No address</span>}
                      </td>
                      <td className="px-4 py-3 text-gray-600 whitespace-nowrap">{p.location || "—"}</td>
                      <td className="px-4 py-3"><StatusBadge status={p.status} /></td>
                      <td className="px-4 py-3 text-gray-800 whitespace-nowrap">
                        {fmtPrice(p.price)}
                        {p.previous_price && p.previous_price !== p.price && (
                          <span className="ml-1 text-xs text-gray-400 line-through">{fmtPrice(p.previous_price)}</span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-gray-600">{p.price_per_sqft ? `$${p.price_per_sqft.toFixed(0)}` : "—"}</td>
                      <td className="px-4 py-3 text-gray-600">{p.sqft?.toLocaleString() ?? "—"}</td>
                      <td className="px-4 py-3 text-gray-600">{p.bedrooms ?? "—"}</td>
                      <td className="px-4 py-3 text-gray-600">{p.bathrooms ?? "—"}</td>
                      <td className="px-4 py-3 text-gray-600">{p.hoa_amount ? `$${p.hoa_amount}/mo` : "—"}</td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-1.5">
                          {p.viewed ? (
                            <span className="inline-block w-2 h-2 rounded-full bg-green-500" title="Viewed" />
                          ) : (
                            <span className="inline-block w-2 h-2 rounded-full bg-gray-300" title="Not viewed" />
                          )}
                          {p.favorite ? (
                            <span className="text-amber-400 text-sm leading-none" title="Favorite">★</span>
                          ) : null}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </main>

      {selected && (
        <PropertyCard
          property={selected}
          onUpdated={(p) => {
            setSelected(p);
            setProperties((prev) => prev.map((x) => (x.id === p.id ? p : x)));
          }}
          onDeleted={(id) => setProperties((prev) => prev.filter((x) => x.id !== id))}
          onClose={() => setSelected(null)}
        />
      )}
    </div>
  );
}

function Th({
  label, col, onSort, icon,
}: {
  label: string;
  col: keyof Property;
  onSort: (k: keyof Property) => void;
  icon: string;
}) {
  return (
    <th
      className="px-4 py-3 text-xs font-semibold text-gray-500 uppercase tracking-wide cursor-pointer select-none whitespace-nowrap hover:text-gray-800"
      onClick={() => onSort(col)}
    >
      {label}{icon}
    </th>
  );
}
