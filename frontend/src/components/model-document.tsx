import { Fragment } from "react";

function inline(text: string) {
  const plain = text.replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");
  return plain.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((part, i) => {
    if (part.startsWith("**"))
      return <strong key={i}>{part.slice(2, -2)}</strong>;
    if (part.startsWith("`")) return <code key={i}>{part.slice(1, -1)}</code>;
    return <Fragment key={i}>{part}</Fragment>;
  });
}

// Render the headings, paragraphs and tables used by the verified local bundle.
// Links are shown as text, and rendered content always uses React escaping.
export default function ModelDocument({ source }: { source: string }) {
  const blocks = source.trim().split(/\r?\n\s*\r?\n/);
  return (
    <div className="model-document-body">
      {blocks.map((block, index) => {
        const lines = block.split(/\r?\n/);
        const heading = /^#{1,6}\s+(.+)$/.exec(block);
        if (heading) return <h4 key={index}>{inline(heading[1])}</h4>;
        if (lines.length > 1 && lines.every((line) => line.startsWith("|"))) {
          const cells = (line: string) =>
            line
              .slice(1)
              .replace(/\|$/, "")
              .split("|")
              .map((cell) => cell.trim());
          return (
            <div
              className="table-scroll"
              role="region"
              aria-label="Published data table"
              tabIndex={0}
              key={index}
            >
              <table>
                <thead>
                  <tr>
                    {cells(lines[0]).map((cell, i) => (
                      <th scope="col" key={i}>
                        {inline(cell)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {lines.slice(2).map((line, row) => (
                    <tr key={row}>
                      {cells(line).map((cell, i) => (
                        <td key={i}>{inline(cell)}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          );
        }
        if (lines.every((line) => /^[-*]\s/.test(line))) {
          return (
            <ul key={index}>
              {lines.map((line, i) => (
                <li key={i}>{inline(line.slice(2))}</li>
              ))}
            </ul>
          );
        }
        return <p key={index}>{inline(lines.join(" "))}</p>;
      })}
    </div>
  );
}
