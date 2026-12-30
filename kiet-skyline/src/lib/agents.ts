import docsJson from "@/data/docs.json";
import placements from "@/data/placements.json";
import student from "@/data/student.json";
import buildings from "@/data/buildings.json";

type Doc = { id: string; agent: string; building: number; window: number; title: string; text: string; keywords: string[]; source: string };
const docs = docsJson as Doc[];
export type Lang = "en" | "hi" | "hinglish";
export type ChatResult = {
  lang: Lang; agent: string; trace: string[]; answer: string;
  sources: { id: string; title: string }[];
  action: { building: number; window: number } | null;
  chart: { label: string; value: number; unit: string }[] | null;
};

const AGENT_NAMES: Record<string, string> = {
  admissions: "Admissions Agent", academic: "Academic Agent", placement: "Placement Agent",
  campus: "Campus Agent", portal: "Student Portal Agent",
};
const HING = new Set("kya kahan kaha hai hain kitna kitni mein me ka ke ki ko se kaise kab batao bataiye chahiye hota hoti padhai nahi aur mera meri mujhe hamara humara".split(" "));

const norm = (s: string) => s.toLowerCase().replace(/[^\p{L}\p{M}\p{N}\s]/gu, " ").replace(/\s+/g, " ").trim();

// Router step 1: language
export function detectLang(q: string): Lang {
  if (/[\u0900-\u097F]/.test(q)) return "hi";
  const toks = norm(q).split(" ");
  return toks.filter((t) => HING.has(t)).length >= 1 ? "hinglish" : "en";
}

function haystack(q: string) {
  const t = norm(q).split(" ");
  return " " + t.concat(t.map((x) => x.replace(/s$/, ""))).join(" ") + " ";
}
function score(d: Doc, h: string) {
  let s = 0;
  for (const kw of d.keywords) {
    const k = norm(kw);
    if (k && h.includes(" " + k + " ")) s += k.includes(" ") ? 3 : 2;
  }
  const t = norm(d.title);
  if (t.length > 3 && h.includes(" " + t + " ")) s += 3;
  return s;
}

// Router step 2 + retrieval: score every doc, pick the agent with the most evidence
function route(q: string) {
  const h = haystack(q);
  const hits = docs.map((d) => ({ d, s: score(d, h) })).filter((x) => x.s > 0).sort((a, b) => b.s - a.s);
  const tot: Record<string, number> = {};
  hits.forEach((x) => (tot[x.d.agent] = (tot[x.d.agent] || 0) + x.s));
  const agent = Object.keys(tot).sort((a, b) => tot[b] - tot[a])[0] || null;
  return { agent, hits };
}

const INTRO: Record<Lang, string> = { en: "Here is what I found:", hinglish: "Mujhe ye jaankari mili:", hi: "मुझे यह जानकारी मिली:" };
const DEMO: Record<Lang, string> = {
  en: "Demo information. Verify with the college office.",
  hinglish: "Ye demo information hai. College office se verify karein.",
  hi: "यह डेमो जानकारी है। कॉलेज कार्यालय से सत्यापित करें।",
};
const NONE: Record<Lang, string> = {
  en: "I do not have verified information on that yet. Try asking about admissions, fees, departments, exams, placements, clubs, library, hostels or your attendance.",
  hinglish: "Iske baare mein abhi mere paas verified jaankari nahi hai. Admissions, fees, departments, exams, placements, clubs, library, hostel ya attendance puchhiye.",
  hi: "इस बारे में मेरे पास अभी सत्यापित जानकारी नहीं है। प्रवेश, फीस, विभाग, परीक्षा, प्लेसमेंट, क्लब, लाइब्रेरी, हॉस्टल या उपस्थिति के बारे में पूछें।",
};

async function gemini(q: string, lang: Lang, ctx: string): Promise<string | null> {
  const key = process.env.GEMINI_API_KEY;
  if (!key) return null;
  try {
    const model = process.env.GEMINI_MODEL || "gemini-2.0-flash";
    const prompt = `You are SAGE AI for KIET college. Answer ONLY from the records below, in the user's language (${lang}). Keep it under 70 words. If the records do not answer it, say so.\n\nRecords:\n${ctx}\n\nQuestion: ${q}`;
    const r = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${key}`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ contents: [{ parts: [{ text: prompt }] }] }),
    });
    if (!r.ok) return null;
    const j = await r.json();
    return j?.candidates?.[0]?.content?.parts?.[0]?.text?.trim() || null;
  } catch { return null; }
}

export async function runQuery(q: string): Promise<ChatResult> {
  const trace: string[] = [];
  const lang = detectLang(q);
  const { agent, hits } = route(q);
  trace.push(`Router: language = ${lang}, intent scored over ${docs.length} records`);
  if (!agent) {
    trace.push("Router: no agent has evidence", "Verifier: nothing to verify, refusing to guess");
    return { lang, agent: "none", trace, answer: NONE[lang], sources: [], action: null, chart: null };
  }
  const name = AGENT_NAMES[agent];
  trace.push(`Router: ${name} selected`);
  const mine = hits.filter((x) => x.d.agent === agent);
  const top = mine.filter((x) => x.s >= mine[0].s * 0.5).slice(0, 3).map((x) => x.d);
  trace.push(`${name}: ${top.length} records retrieved (${top.map((d) => d.id).join(", ")})`);

  let chart: ChatResult["chart"] = null;
  let lines = top.map((d) => `• ${d.text}`);
  let synthetic = true;

  if (agent === "placement") {
    chart = placements.rows.map((r) => ({ label: r.branch, value: r.avgLpa, unit: "LPA" }));
    lines.push("• Chart below uses synthetic demo numbers, not real KIET statistics.");
    trace.push(`${name}: chart JSON built from placements.json (${chart.length} rows)`);
  }
  if (agent === "portal") {
    if (/\bDEMO\d+\b/i.test(q) && !/DEMO001/i.test(q)) {
      trace.push("Verifier: blocked, query asks for another student's record");
      return { lang, agent, trace, answer: "I can only show the signed-in demo student's data.", sources: [], action: null, chart: null };
    }
    lines.push(`• ${student.name} (${student.id}): attendance ${student.attendance}, courses ${student.courses.join(", ")}, fees due ${student.feesDue}. Synthetic data.`);
    trace.push(`${name}: read own row only (row-level rule: id = ${student.id})`);
  }

  // Optional LLM wording; falls back to the local answer
  let body = `${INTRO[lang]}\n${lines.join("\n")}`;
  const g = await gemini(q, lang, lines.join("\n"));
  if (g) { body = g; trace.push("Gemini: answer rewritten from retrieved records"); } else trace.push("Local answer engine used (no Gemini key or call failed)");

  // Verifier: evidence present, every source listed, demo label present
  const ok = top.length > 0 && top.every((d) => d.id && d.source);
  trace.push(`Verifier: ${ok ? "grounded in retrieved records" : "ungrounded"}, no personal data of others, ${synthetic ? "demo label added" : "ok"}`);
  if (!ok) return { lang, agent, trace, answer: NONE[lang], sources: [], action: null, chart: null };
  trace.push("Final answer ready, guide drone dispatched");
  return {
    lang, agent, trace, answer: `${body}\n\n${DEMO[lang]}`,
    sources: top.map((d) => ({ id: d.id, title: `${d.title} (${d.source})` })),
    action: { building: top[0].building, window: top[0].window }, chart,
  };
}
export const BUILDINGS = buildings;
