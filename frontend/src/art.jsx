export const Tree = ({ x, y }) => <g><rect x={x - 2} y={y - 8} width="4" height="12" fill="#8a6242" /><circle cx={x} cy={y - 16} r="11" fill="#6fa858" /></g>;

/** A front-view building standing on the point (x, y). */
export function Building({ x, y, w, h, wall, roof, kind }) {
  const l = x - w / 2, t = y - h, cols = Math.max(2, Math.floor(w / 22)), rows = Math.max(1, Math.floor((h - 26) / 20));
  return <g>
    <ellipse cx={x + 5} cy={y} rx={w / 2 + 8} ry="6" fill="#00000018" />
    <rect x={l} y={t} width={w} height={h} fill={wall} stroke={roof} strokeWidth="1.5" />
    {kind === "columns" ? <><path d={`M${l - 6} ${t}L${x} ${t - 26}L${l + w + 6} ${t}z`} fill={roof} />
      {Array.from({ length: 6 }, (_, i) => <rect key={i} x={l + 8 + i * ((w - 22) / 5)} y={t + 8} width="6" height={h - 8} fill={roof} opacity=".55" />)}</>
      : <><rect x={l - 4} y={t - 9} width={w + 8} height="11" fill={roof} />
        {Array.from({ length: rows * cols }, (_, i) => <rect key={i} x={l + 6 + (i % cols) * ((w - 12) / cols)} y={t + 8 + Math.floor(i / cols) * 20} width={(w - 12) / cols - 6} height="11" fill="#fffaf0" stroke={roof} strokeWidth=".8" />)}
        <rect x={x - 7} y={y - 18} width="14" height="18" fill={roof} /></>}
    {kind === "tower" && <><rect x={x - 16} y={t - 40} width="32" height="40" fill={wall} stroke={roof} /><path d={`M${x - 22} ${t - 40}L${x} ${t - 68}L${x + 22} ${t - 40}z`} fill={roof} /><circle cx={x} cy={t - 22} r="8" fill="#fff" stroke={roof} strokeWidth="2" /></>}
  </g>;
}
