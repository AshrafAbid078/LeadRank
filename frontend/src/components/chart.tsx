export default function Chart({
  caption,
  rows,
  unit = "share",
}: {
  caption: string;
  rows: { label: string; value: number; reference?: number }[];
  unit?: string;
}) {
  const maximum = Math.max(
    unit === "share" ? 1 : 0,
    ...rows.map((row) => Math.max(row.value, row.reference ?? 0)),
    0.000001,
  );
  const show = (value: number) =>
    unit === "share" ? (value * 100).toFixed(2) + "%" : value.toFixed(6);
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
                <td>
                  {row.reference === undefined
                    ? "Unavailable"
                    : show(row.reference)}
                </td>
              )}
              <td>
                <span className="comparison-bar" aria-hidden="true">
                  <span style={{ width: (row.value / maximum) * 100 + "%" }} />
                  {row.reference !== undefined && (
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
