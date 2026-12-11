function scheduleParts(body = "") {
  const lines = body.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  if (!lines.length) return { intro: "", entries: [] };
  const intro = lines[0].startsWith("•") || lines[0].startsWith("·") ? "" : lines.shift();
  const entries = lines.flatMap((line) => line.split(/\s*[•·]\s*/)).map((line) => line.trim()).filter(Boolean);
  return { intro, entries };
}

export default function SectionBody({ section }) {
  if (section.section_type === "schedule") {
    const { intro, entries } = scheduleParts(section.body);
    if (entries.length) return <div className="section-body section-body-schedule">
      {intro && <p>{intro}</p>}
      <ul>{entries.map((entry, index) => <li key={`${index}-${entry}`}>{entry}</li>)}</ul>
    </div>;
  }
  return <div className="section-body">{section.body}</div>;
}
