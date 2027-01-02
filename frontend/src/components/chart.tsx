export default function Chart({
  caption,
  rows,
  unit = "share",
}: {
  caption: string;
  rows: { label: string; value: number | null; reference?: number | null }[];
  unit?: string;
}) {
  const maximum = Math.max(
    unit === "share" ? 1 : 0,
    ...rows.map((row) => Math.max(row.value ?? 0, row.reference ?? 0)),
    0.000001,
  );
  const show = (value: number | null | undefined) =>
    value == null
      ? "Unavailable"
      : unit === "share"
        ? (value * 100).toFixed(2) + "%"
        : value.toFixed(6);
  return (
    <div
      className="table-scroll"
      role="region"
      aria-label={caption}
      tabIndex={0}
    >
      <table>
        <caption>{caption}</caption>
        <thead>
          <tr>
            <th>Label</th>
            <th>Current ({unit})</th>
            {rows.some((row) => row.reference !== undefined) && (
              <th>Reference ({unit})</th>
            )}
            <th>Relative magnitude</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.label}>
              <th scope="row">{row.label}</th>
              <td>{show(row.value)}</td>
              {rows.some((item) => item.reference !== undefined) && (
                <td>{show(row.reference)}</td>
              )}
              <td>
                <span className="comparison-bar" aria-hidden="true">
                  {row.value !== null && (
                    <span
                      style={{ width: (row.value / maximum) * 100 + "%" }}
                    />
                  )}
                  {row.reference != null && (
                    <span
                      className="reference-bar"
                      style={{ width: (row.reference / maximum) * 100 + "%" }}
                    />
                  )}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
