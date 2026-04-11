interface Props {
  status: string | null;
}

const COLORS: Record<string, string> = {
  active: "bg-green-100 text-green-800",
  pending: "bg-yellow-100 text-yellow-800",
  contingent: "bg-orange-100 text-orange-800",
  sold: "bg-red-100 text-red-800",
  closed: "bg-red-100 text-red-800",
  inactive: "bg-gray-100 text-gray-600",
  "off market": "bg-gray-100 text-gray-600",
};

export default function StatusBadge({ status }: Props) {
  if (!status) return <span className="text-gray-400 text-sm">—</span>;
  const key = status.toLowerCase();
  const cls = COLORS[key] ?? "bg-blue-100 text-blue-800";
  return (
    <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-semibold ${cls}`}>
      {status}
    </span>
  );
}
