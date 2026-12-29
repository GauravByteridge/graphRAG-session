// Renders an LLM answer with a tiny Markdown subset (paragraphs, "- " bullets, **bold**)
// and highlights graph IDs (C001, A007, T014, D005).
// It builds React elements only: no dangerouslySetInnerHTML, so model output cannot inject HTML.

const TOKEN = /(\*\*[^*]+\*\*|\b[CADT]\d{3}\b)/g;

function inline(text, keyPrefix) {
  return text.split(TOKEN).filter(Boolean).map((part, i) => {
    const key = `${keyPrefix}-${i}`;
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={key}>{inline(part.slice(2, -2), key)}</strong>;
    }
    if (/^[CADT]\d{3}$/.test(part)) {
      return <span key={key} className={`id id-${part[0]}`}>{part}</span>;
    }
    return part;
  });
}

export default function Answer({ text }) {
  const blocks = [];
  let list = [];
  const flush = () => {
    if (list.length) {
      blocks.push(<ul key={`ul-${blocks.length}`}>{list}</ul>);
      list = [];
    }
  };
  text.split("\n").forEach((raw, i) => {
    const line = raw.trim();
    if (!line) return flush();
    const bullet = line.match(/^[-*•]\s+(.*)$/);
    if (bullet) {
      list.push(<li key={i}>{inline(bullet[1], `li${i}`)}</li>);
    } else {
      flush();
      blocks.push(<p key={i}>{inline(line.replace(/^#+\s*/, ""), `p${i}`)}</p>);
    }
  });
  flush();
  return <div className="answer">{blocks}</div>;
}
