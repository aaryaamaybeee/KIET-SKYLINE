export default function Bars({ rows }: { rows: { label: string; value: number; unit: string }[] }) {
  const max = Math.max(...rows.map((r) => r.value));
  return (
    <div style={{ marginTop: 8 }}>
      {rows.map((r) => (
        <div className="bar" key={r.label}>
          <span style={{ width: 52 }}>{r.label}</span>
          <i style={{ width: `${(r.value / max) * 150}px` }} />
          {r.value} {r.unit}
        </div>
      ))}
    </div>
  );
}
