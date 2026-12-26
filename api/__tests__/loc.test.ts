import { expect, it } from "vitest";
import handler, { configureRuntime } from "../../shared-api/src/domain.js";

// Same neuter haiku fixture as Render's V101. Keep PostgREST offline.
const neuter = [
  { type: "N", word: "calculator", gender: "N", articulated: "calculatorul", articulated_syllables: 5 },
  { type: "N", word: "televizor", gender: "N", articulated: "televizorul", articulated_syllables: 5 },
  { type: "A", word: "miraculos", feminine: "miraculoasă", syllables: 4, feminine_syllables: 5 },
  { type: "V", word: "respiră", syllables: 3 },
];

async function generate(rows: Record<string, string | number | undefined>[], type = "haiku") {
  configureRuntime({
    SUPABASE_URL: "https://example.invalid",
    SUPABASE_PUBLISHABLE_KEY: "offline",
  }, async (input, init) => {
    const url = new URL(String(input));
    if (url.pathname !== "/rest/v1/generation_words") return new Response(null, { status: 403 });
    const matches = rows.filter(row => Array.from(url.searchParams).every(([key, filter]) => {
      if (filter.startsWith("eq.")) return String(row[key]) === filter.slice(3);
      if (filter.startsWith("neq.")) return row[key] !== filter.slice(4);
      if (filter.startsWith("like.")) return String(row[key]).startsWith(filter.slice(5, -1));
      return true;
    }));
    if (url.searchParams.has("or")) {
      const offset = Number(url.searchParams.get("offset"));
      return Response.json(matches.slice(offset, offset + 1000));
    }
    return init?.method === "HEAD"
      ? new Response(null, { headers: { "content-range": "*/" + matches.length } })
      : Response.json(matches);
  });
  const result = await handler({ method: "GET", headers: {}, query: { type } }, {
    setHeader() {},
    status(code) {
      expect(code).toBe(200);
      return { end() {}, json: body => body };
    },
  }) as Record<string, string>;
  return result[type].replace(/<\/?a\b[^>]*>/g, "");
}

it("uses the four-syllable masculine adjective for neuter singular in the LOC view", async () => {
  expect(await generate(neuter)).toBe("Calculatorul<br/>Miraculos respiră<br/>Televizorul.");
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
    { type: "V", word: "respiră", syllables: 3 },
  ];
  expect(await generate(rows)).toBe(unsatisfied);
});

it("finds a tautogram when the first matching verb is beyond the PostgREST page limit", async () => {
  const rows = [
    { type: "N", word: "masă", gender: "F", articulated: "masa" },
    { type: "N", word: "mare", gender: "F", articulated: "marea" },
    ...Array.from({ length: 998 }, () => ({ type: "A", word: "mare", feminine: "mare" })),
    { type: "V", word: "marchează" },
  ];
  expect(await generate(rows, "tautogram")).toBe("Masa mare marchează marea.");
});

it("declines a tautogram if the displayed feminine form changes its prefix", async () => {
  const rows = [
    { type: "N", word: "oră", gender: "F", articulated: "ora" },
    { type: "N", word: "orchestră", gender: "F", articulated: "orchestra" },
    { type: "A", word: "orb", feminine: "oarbă" },
    { type: "V", word: "ordonează" },
  ];
  expect(await generate(rows, "tautogram")).toBe(unsatisfied);
});

it("keeps probing when two noun rows share one spelling", async () => {
  const rows = [
    { type: "N", word: "barem", gender: "N", articulated: "baremul" },
    { type: "N", word: "barem", gender: "N", articulated: "baremul" },
    { type: "V", word: "bate" },
    ...Array.from({ length: 997 }, () => ({ type: "A", word: "banal", feminine: "banală" })),
    { type: "N", word: "masă", gender: "F", articulated: "masa" },
    { type: "N", word: "mare", gender: "F", articulated: "marea" },
    { type: "A", word: "mare", feminine: "mare" },
    { type: "V", word: "marchează" },
  ];
  expect(await generate(rows, "tautogram")).toBe("Masa mare marchează marea.");
});

it("renders the same single-line comparison as Render", async () => {
  expect(await generate(neuter, "comparison")).toBe("Calculatorul e mai miraculos decât televizorul.");
});

it("uses care and the subject's gender in a definition", async () => {
  const rows = [...neuter, {type:"N", word:"zi", gender:"F", articulated:"ziua"}];
  expect(await generate(rows, "definition")).toBe("CALCULATOR: televizorul miraculos care respiră ziua.");
});

it("agrees both pairs on each line of a distih", async () => {
  const rows = [...neuter,
    { type: "N", word: "zi", gender: "F", articulated: "ziua" },
    { type: "N", word: "fată", gender: "F", articulated: "fata" },
    { type: "A", word: "corect", feminine: "corectă" },
    { type: "A", word: "greu", feminine: "grea" },
    { type: "A", word: "vesel", feminine: "veselă" },
    { type: "V", word: "vede" },
  ];
  expect(await generate(rows, "distih")).toBe(
    "Calculatorul miraculos respiră televizorul corect.<br/>Ziua grea vede fata veselă."
  );
});
