// Port of translator_core.py for the browser: routing, prompts and the two
// streaming DashScope calls. Keep the prompts in step with the Python file.

export const BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1";
export const DICT_MODEL = "qwen3.8-flash";
export const MT_MODEL = "qwen-mt-plus";

export const CHINESE = "Chinese";
export const ENGLISH = "English";
export const AUTO = "auto";

export const DICT = "dict";
export const MT = "mt";

// --- Routing -----------------------------------------------------------------

const HAN = /[一-鿿]/;
const LATIN_WORD = "[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'’-]*";
// One or two Latin words, or up to four Chinese characters. Neither pattern
// admits punctuation or line breaks, so sentences never match.
const LOOKUP = new RegExp(
  `^(?:${LATIN_WORD}(?: +${LATIN_WORD})?|[\\u4e00-\\u9fff]{1,4})$`,
);

// Leading ":xx" tokens, translate-shell style.
const DIRECTIVE = /^(:\w+)(?:\s+|$)/;
const DIRECTIVES = {
  ":zh": ["target", CHINESE],
  ":en": ["target", ENGLISH],
  ":d": ["mode", DICT],
  ":t": ["mode", MT],
};

export function detectLanguage(text) {
  return HAN.test(text) ? CHINESE : ENGLISH;
}

export function opposite(language) {
  return language === CHINESE ? ENGLISH : CHINESE;
}

/** A language's name as its own speakers write it. */
export function displayName(language) {
  return { [CHINESE]: "中文", [ENGLISH]: "English", [AUTO]: "Auto" }[language] ?? language;
}

/** True when the text reads as a dictionary headword, not a sentence. */
export function isLookupQuery(text) {
  return LOOKUP.test(text.trim());
}

/**
 * Resolve a request into {text, mode, source, target}.
 *
 * Leading directives in the text win over the arguments: ":en" / ":zh" set
 * the target language, ":d" / ":t" force the dictionary or translation route.
 */
export function makePlan(text, mode = AUTO, source = AUTO, target = AUTO) {
  text = text.trim();
  let match;
  while ((match = DIRECTIVE.exec(text))) {
    const directive = DIRECTIVES[match[1].toLowerCase()];
    if (!directive) break;
    if (directive[0] === "target") target = directive[1];
    else mode = directive[1];
    text = text.slice(match[0].length);
  }

  const detected = detectLanguage(text);
  if (target === AUTO) target = opposite(detected);
  if (source === AUTO && target !== detected) source = detected;
  // Otherwise the source stays "auto": an explicit target that matches our
  // two-way guess means the text is probably in a third language, so the
  // model works it out.
  if (mode === AUTO) mode = isLookupQuery(text) ? DICT : MT;
  return { text, mode, source, target };
}

// --- Dictionary route --------------------------------------------------------

export const PHONETIC = "phonetic"; // pronunciation of the headword
export const TRANSLATION = "translation"; // the single best translation
export const TRANSLATION_PHONETIC = "translation_phonetic";
export const POS = "pos"; // opens a part-of-speech group
export const SENSE = "sense"; // text = a translation, extra = synonyms in the source language
export const EXAMPLE = "example"; // text = source-language example, extra = its translation
export const TEXT = "text"; // a line that did not follow the format; shown as is

const TAGS = {
  P: PHONETIC,
  T: TRANSLATION,
  R: TRANSLATION_PHONETIC,
  "#": POS,
  "-": SENSE,
  E: EXAMPLE,
};

const PRONUNCIATION = {
  [CHINESE]: "pinyin with tone marks",
  [ENGLISH]: "IPA between slashes",
};

const DICT_PROMPT =
  "You are a bilingual dictionary. The user gives a headword, a word or short " +
  "phrase in {source}. Write its entry for a {target} reader in exactly the line " +
  "format below. Plain text, one item per line, no Markdown, no blank lines, " +
  "nothing outside the format.\n" +
  "\n" +
  "P <pronunciation of the headword: {source_pron}>\n" +
  "T <the single best {target} translation of the headword>\n" +
  "R <pronunciation of that translation: {target_pron}>\n" +
  "# <part of speech in English, lowercase: noun, verb, adjective, adverb, idiom, ...>\n" +
  "- <a {target} translation> | <2 to 4 {source} words with this meaning, comma-separated; the headword may be one of them>\n" +
  "E <a short example or collocation in {source} that uses the headword> | <its {target} translation>\n" +
  "\n" +
  "Rules:\n" +
  '- Write one "#" line per part of speech, each followed by its "-" lines, most ' +
  "common meaning first. Cover every core part of speech of the headword, with at " +
  'most 5 "-" lines each.\n' +
  '- Left of "|" on a "-" line is always {target}; right of it is always {source}.\n' +
  '- Finish with 2 or 3 "E" lines.\n' +
  "- Leave out the P or R line when the pronunciation is unknown or the text is " +
  "longer than three words.\n" +
  "- Begin every line with its tag. Do not repeat the headword on a line of its own.\n" +
  "\n" +
  'Example entry for the headword "{example_headword}":\n' +
  "{example}";

const EXAMPLE_FROM_CHINESE = [
  "投射",
  [
    "P tóushè",
    "T projection",
    "R /prəˈdʒekʃn/",
    "# noun",
    "- projection | 投影, 投射",
    "# verb",
    "- project | 投射, 放映, 发射",
    "- cast | 投, 抛, 撒",
    "E 把影像投射到墙上 | project the image onto the wall",
    "E 阳光投射在湖面上 | sunlight is cast on the lake",
  ].join("\n"),
];

const EXAMPLE_TO_CHINESE = [
  "light",
  [
    "P /laɪt/",
    "T 光",
    "R guāng",
    "# noun",
    "- 光 | light, ray, glow",
    "- 灯 | lamp, light",
    "# adjective",
    "- 轻的 | light, lightweight",
    "- 浅色的 | light, pale",
    "# verb",
    "- 点燃 | light, ignite, kindle",
    "E turn on the light | 开灯",
    "E as light as a feather | 轻如鸿毛",
  ].join("\n"),
];

export function dictPrompt(plan) {
  const source = plan.source === AUTO ? "its own language" : plan.source;
  // Pick the example by target: it is what fixes the language of each column.
  const [headword, example] =
    plan.target === CHINESE ? EXAMPLE_TO_CHINESE : EXAMPLE_FROM_CHINESE;
  const values = {
    source,
    target: plan.target,
    source_pron: PRONUNCIATION[plan.source] ?? "IPA or romanization",
    target_pron: PRONUNCIATION[plan.target] ?? "IPA or romanization",
    example_headword: headword,
    example,
  };
  // A single pass, like str.format, so substituted text is never re-scanned.
  return DICT_PROMPT.replace(/\{(\w+)\}/g, (_, key) => values[key]);
}

/** Turn one line of model output into {kind, text, extra}; null to skip it. */
export function parseLine(line) {
  line = line.trim();
  if (!line || line.startsWith("```")) return null;
  const tag = line[0];
  const rest = line.slice(1);
  const kind = TAGS[tag];
  // Letter tags need a separator after them, or any word starting with
  // "P", "T", "R" or "E" would be mistaken for one.
  if (kind === undefined || (/[A-Za-z]/.test(tag) && ![" ", ":", "："].includes(rest.slice(0, 1)))) {
    return { kind: TEXT, text: line, extra: "" };
  }
  const body = rest.replace(/^[:： ]+/, "").replaceAll("｜", "|");
  const bar = body.indexOf("|");
  const text = (bar < 0 ? body : body.slice(0, bar)).trim();
  const extra = bar < 0 ? "" : body.slice(bar + 1).trim();
  return text ? { kind, text, extra } : null;
}

// --- Streaming ---------------------------------------------------------------

export class ApiError extends Error {}

async function errorMessage(response) {
  try {
    const body = await response.json();
    const message = body?.error?.message ?? body?.message;
    if (message) return String(message);
  } catch {
    // Not JSON; fall through to the status line.
  }
  return `HTTP ${response.status}${response.statusText ? " " + response.statusText : ""}`;
}

/** Yield the content deltas of a streaming chat completion. */
async function* deltas(apiKey, request, signal) {
  const response = await fetch(`${BASE_URL}/chat/completions`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ ...request, stream: true }),
    signal,
  });
  if (!response.ok) throw new ApiError(await errorMessage(response));

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    let newline;
    while ((newline = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, newline).trim();
      buffer = buffer.slice(newline + 1);
      if (!line.startsWith("data:")) continue;
      const data = line.slice(5).trim();
      if (data === "[DONE]") return;
      const chunk = JSON.parse(data);
      if (chunk.error) throw new ApiError(chunk.error.message ?? "The stream reported an error.");
      const content = chunk.choices?.[0]?.delta?.content;
      if (content) yield content;
    }
  }
}

async function* lines(pieces) {
  let buffer = "";
  for await (const piece of pieces) {
    buffer += piece;
    let newline;
    while ((newline = buffer.indexOf("\n")) >= 0) {
      yield buffer.slice(0, newline);
      buffer = buffer.slice(newline + 1);
    }
  }
  if (buffer) yield buffer;
}

/** Stream a dictionary entry for the plan's text, one item per line. */
export async function* lookup(plan, apiKey, signal) {
  const pieces = deltas(
    apiKey,
    {
      model: DICT_MODEL,
      temperature: 0.1,
      // Thinking would add seconds before the first token of a lookup.
      enable_thinking: false,
      messages: [
        { role: "system", content: dictPrompt(plan) },
        { role: "user", content: `Headword: ${plan.text}` },
      ],
    },
    signal,
  );
  for await (const line of lines(pieces)) {
    const item = parseLine(line);
    if (item) yield item;
  }
}

/** Stream a translation. Every value is the whole translation so far. */
export async function* translate(plan, apiKey, signal) {
  let soFar = "";
  const pieces = deltas(
    apiKey,
    {
      model: MT_MODEL,
      messages: [{ role: "user", content: plan.text }],
      translation_options: { source_lang: plan.source, target_lang: plan.target },
    },
    signal,
  );
  for await (const piece of pieces) {
    // qwen-mt-plus repeats everything translated so far in each chunk; the
    // fallback keeps this correct if it ever switches to deltas.
    soFar = piece.startsWith(soFar) ? piece : soFar + piece;
    yield soFar;
  }
}
