import { afterEach, beforeEach, expect, it, vi } from "vitest";
import handler, { configureRuntime } from "../../shared-api/src/domain.js";

beforeEach(() => {
  vi.spyOn(Math, "random").mockReturnValue(0);
});
afterEach(() => vi.restoreAllMocks());

// Same neuter haiku fixture as Render's V101. Keep PostgREST offline.
const neuter = [
  { type: "N", word: "calculator", gender: "N", articulated: "calculatorul", articulated_syllables: 5 },
  { type: "N", word: "televizor", gender: "N", articulated: "televizorul", articulated_syllables: 5 },
  { type: "A", word: "miraculos", feminine: "miraculoasă", syllables: 4, feminine_syllables: 5 },
  { type: "V", word: "respira", syllables: 3 },
  { type: "V", word: "citi", syllables: 2 },
  { tense: "imperfect", word: "citea", syllables: 2, rhyme: "tea" },
  { tense: "present", word: "citește", syllables: 3 },
];

async function generate(rows: Record<string, string | number | undefined>[], type = "haiku", html = false) {
  configureRuntime({
    SUPABASE_URL: "https://example.invalid",
    SUPABASE_PUBLISHABLE_KEY: "offline",
  }, async (input, init) => {
    const url = new URL(String(input));
    const verbs = url.pathname === "/rest/v1/generation_verbs";
    const heads = url.pathname === "/rest/v1/generation_heads";
    if (!verbs && !heads && url.pathname !== "/rest/v1/generation_words") return new Response(null, { status: 403 });
    const pool = heads ? rows.filter(row => row.type === "N" && row.blocked !== 1) : rows;
    const matches = pool.filter(row => Boolean(row.tense) === verbs && Array.from(url.searchParams).every(([key, filter]) => {
      if (filter.startsWith("gte.")) return Number(row[key] ?? 2) >= Number(filter.slice(4));
      if (filter.startsWith("lte.")) return Number(row[key] ?? 2) <= Number(filter.slice(4));
      if (filter.startsWith("in.")) return filter.slice(4, -1).split(",").includes(String(row[key]));
      if (filter.startsWith("eq.")) return String(row[key]) === filter.slice(3);
      if (filter.startsWith("neq.")) return row[key] !== filter.slice(4);
      if (filter.startsWith("like.")) return String(row[key]).startsWith(filter.slice(5, -1));
      return true;
    }));
    if (init?.method === "HEAD") {
      return new Response(null, { headers: { "content-range": "*/" + matches.length } });
    }
    const offset = Number(url.searchParams.get("offset") ?? 0);
    const limit = Math.min(1000, Number(url.searchParams.get("limit") ?? 1000));
    return Response.json(matches.slice(offset, offset + limit));
  });
  const result = await handler({ method: "GET", headers: {}, query: { type } }, {
    setHeader() {},
    status(code) {
      expect(code).toBe(200);
      return { end() {}, json: body => body };
    },
  }) as Record<string, string>;
  return html ? result[type] : result[type].replace(/<\/?a\b[^>]*>/g, "");
}

it("uses the four-syllable masculine adjective for neuter singular in the LOC view", async () => {
  expect(await generate(neuter)).toBe("Calculatorul<br/>Miraculos citește<br/>Televizorul.");
});

const unsatisfied = "Nu există suficiente cuvinte pentru nivelul de raritate ales.";

it("never substitutes a short noun for either five-syllable line", async () => {
  const rows = neuter.map(row => row.word === "televizor"
    ? { ...row, word: "barem", articulated: "baremul", articulated_syllables: 3 }
    : row);
  expect(await generate(rows)).toBe(unsatisfied);
});

it("rejects a feminine line with a three-syllable adjective", async () => {
  const rows = [
    { type: "N", word: "locomotivă", gender: "F", articulated: "locomotiva", articulated_syllables: 5 },
    { type: "N", word: "motocicletă", gender: "F", articulated: "motocicleta", articulated_syllables: 5 },
    { type: "A", word: "albastru", feminine: "albastră", syllables: 3, feminine_syllables: 3 },
    { tense: "present", word: "citește", syllables: 3 },
  ];
  expect(await generate(rows)).toBe(unsatisfied);
});

it("finds a tautogram when the first matching verb is beyond the PostgREST page limit", async () => {
  const rows = [
    { type: "N", word: "masă", gender: "F", articulated: "masa" },
    { type: "N", word: "mare", gender: "F", articulated: "marea" },
    { type: "A", word: "mare", feminine: "mare" },
    { type: "N", word: "ban", gender: "M", articulated: "banul" },
    ...Array.from({ length: 1000 }, () => ({ tense: "present", word: "bate", prefix: "ba" })),
    { tense: "present", word: "marchează", prefix: "ma" },
  ];
  expect(await generate(rows, "tautogram")).toBe("Masa mare marchează marea.");
});

it("declines a tautogram if the displayed feminine form changes its prefix", async () => {
  const rows = [
    { type: "N", word: "oră", gender: "F", articulated: "ora" },
    { type: "N", word: "orchestră", gender: "F", articulated: "orchestra" },
    { type: "A", word: "orb", feminine: "oarbă" },
    { tense: "present", word: "ordonează", prefix: "or" },
  ];
  expect(await generate(rows, "tautogram")).toBe(unsatisfied);
});

it("keeps probing when two noun rows share one spelling", async () => {
  const rows = [
    { type: "N", word: "barem", gender: "N", articulated: "baremul" },
    { type: "N", word: "barem", gender: "N", articulated: "baremul" },
    { tense: "present", word: "bate", prefix: "ba" },
    ...Array.from({ length: 997 }, () => ({ type: "A", word: "banal", feminine: "banală" })),
    { type: "N", word: "masă", gender: "F", articulated: "masa" },
    { type: "N", word: "mare", gender: "F", articulated: "marea" },
    { type: "A", word: "mare", feminine: "mare" },
    { tense: "present", word: "marchează", prefix: "ma" },
  ];
  expect(await generate(rows, "tautogram")).toBe("Masa mare marchează marea.");
});

it("renders the same single-line comparison as Render", async () => {
  expect(await generate(neuter, "comparison")).toBe("Calculatorul e mai miraculos decât televizorul.");
});

it("uses care and the subject's gender in a definition", async () => {
  const rows = [...neuter, {type:"N", word:"zi", gender:"F", articulated:"ziua"}];
  expect(await generate(rows, "definition")).toBe("CALCULATOR: televizorul miraculos care citește ziua.");
});

it("keeps articulated nouns available when only one definition head is allowed", async () => {
  const rows = [...neuter.map(row => ({ ...row, blocked: 1 })), { type: "N", word: "zi", gender: "F", articulated: "ziua" }];
  expect(await generate(rows, "definition")).toBe("ZI: calculatorul miraculos care citește televizorul.");
  expect(await generate(rows.map(row => ({ ...row, blocked: 1 })), "definition")).toBe(unsatisfied);
});

const verseRows = [
  ...neuter,
  { type: "N", word: "zi", gender: "F", articulated: "ziua" },
  { type: "N", word: "fată", gender: "F", articulated: "fata" },
  { type: "A", word: "corect", feminine: "corectă" },
  { type: "A", word: "greu", feminine: "grea" },
  { type: "A", word: "vesel", feminine: "veselă" },
  { tense: "imperfect", word: "vedea", rhyme: "dea" },
  { tense: "imperfect", word: "cădea", rhyme: "dea" },
  { tense: "imperfect", word: "mergea", rhyme: "gea" },
  { tense: "imperfect", word: "fugea", rhyme: "gea" },
];

it("agrees both pairs on each line of a distih", async () => {
  expect(await generate(verseRows, "distih")).toBe(
    "Calculatorul miraculos citea televizorul corect.<br/>Ziua grea vedea fata veselă."
  );
});

it("returns the placeholder when all eligible Mirror keys end in ea", async () => {
  expect(await generate(verseRows, "mirror")).toBe(unsatisfied);
});

const mirrorRows = [
  ...verseRows,
  { tense: "imperfect", word: "cânta", rhyme: "nta" },
  { tense: "imperfect", word: "planta", rhyme: "nta" },
];

it("selects four distinct imperfect forms in ABBA order with contrasting endings", async () => {
  const text = await generate(mirrorRows, "mirror");
  const verbs = text.split("<br/>").map(line => line.split(" ").pop()!.slice(0, -1));
  expect([...verbs].sort()).toEqual(["cânta", "cădea", "planta", "vedea"]);
  const endings = verbs.map(word => word.slice(-3));
  expect(endings).toEqual([...endings].reverse());
});

it("uses the displayed prefix even when the infinitive starts differently", async () => {
  const rows = [
    { type: "N", word: "casă", gender: "F", articulated: "casa" },
    { type: "N", word: "cale", gender: "F", articulated: "calea" },
    { type: "A", word: "calm", feminine: "calmă" },
    { type: "V", word: "cădea" },
    { tense: "imperfect", word: "cădea", prefix: "că" },
    { tense: "present", word: "cade", prefix: "ca" },
  ];
  expect(await generate(rows, "tautogram")).toBe("Casa calmă cade calea.");
});

it("never substitutes a lemma or imperfect when present is outside the range", async () => {
  const rows = neuter.map(row => row.tense === "present" ? { ...row, rarity_level: 5 } : row);
  expect(await generate(rows)).toBe(unsatisfied);
});

it("skips a rhyme supplied by two IDs with the same displayed spelling", async () => {
  const duplicate = { tense: "imperfect", word: "lucra", rhyme: "cra" };
  const text = await generate([duplicate, duplicate, ...mirrorRows], "mirror");
  expect(text.split("<br/>")).toHaveLength(4);
  expect(text).not.toContain("lucra");
});

it("links the displayed present form and keeps the verse breaks", async () => {
  const html = await generate(neuter, "haiku", true);
  expect(html).toContain('href="https://dexonline.ro/definitie/cite%C8%99te"');
  expect(html).toContain(">citește</a><br/>");
});

it("honors the sampled present offset after filtering by tense", async () => {
  vi.mocked(Math.random).mockReturnValue(0.99);
  const rows = [...neuter, { tense: "present", word: "dansează", syllables: 3 }];
  expect(await generate(rows)).toBe("Televizorul<br/>Miraculos dansează<br/>Calculatorul.");
});

it("finds the second rhyme group beyond the first thousand imperfect forms", async () => {
  const duplicates = Array.from({ length: 1000 }, () => ({
    tense: "imperfect", word: "lucra", rhyme: "cra",
  }));
  expect((await generate([...duplicates, ...mirrorRows], "mirror")).split("<br/>")).toHaveLength(4);
});
