"""Shared engine behind the QwenTrans CLI and GUI.

One DashScope key, two routes:

- a word or short phrase goes to a general Qwen model that writes a
  dictionary entry (pronunciation, senses by part of speech, examples);
- anything longer goes to qwen-mt-plus, the dedicated translation model.

Both routes stream, so callers can render while the answer is still arriving.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Iterable, Iterator, Optional

from openai import OpenAI

BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"

# qwen3.8-flash writes clearly better entries than the older qwen-flash for
# about 0.4 s more time to first token; swap it here if speed matters more.
DICT_MODEL = "qwen3.8-flash"
MT_MODEL = "qwen-mt-plus"

CHINESE = "Chinese"
ENGLISH = "English"
AUTO = "auto"

DICT = "dict"
MT = "mt"

_client: Optional[OpenAI] = None


def client() -> OpenAI:
    global _client
    if _client is None:
        api_key = os.getenv("DASHSCOPE_API_KEY")
        if not api_key:
            raise RuntimeError("Set the DASHSCOPE_API_KEY environment variable to use QwenTrans.")
        _client = OpenAI(
            api_key=api_key,
            base_url=BASE_URL,
            timeout=30.0,
            max_retries=1,
        )
    return _client


# --- Routing -----------------------------------------------------------------

_HAN = re.compile(r"[一-鿿]")
_LATIN_WORD = r"[A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ'’-]*"
# One or two Latin words, or up to four Chinese characters. Neither pattern
# admits punctuation or line breaks, so sentences never match.
_LOOKUP = re.compile(rf"{_LATIN_WORD}(?: +{_LATIN_WORD})?|[一-鿿]{{1,4}}")

# Leading ":xx" tokens, translate-shell style.
_DIRECTIVE = re.compile(r"(:\w+)(?:\s+|$)")
_DIRECTIVES = {
    ":zh": ("target", CHINESE),
    ":en": ("target", ENGLISH),
    ":d": ("mode", DICT),
    ":t": ("mode", MT),
}


def detect_language(text: str) -> str:
    return CHINESE if _HAN.search(text) else ENGLISH


def opposite(language: str) -> str:
    return ENGLISH if language == CHINESE else CHINESE


def display_name(language: str) -> str:
    """A language's name as its own speakers write it."""
    return {CHINESE: "中文", ENGLISH: "English", AUTO: "Auto"}.get(language, language)


def describe_error(exc: Exception) -> str:
    """The short, human part of an API error."""
    body = getattr(exc, "body", None)
    if isinstance(body, dict) and body.get("message"):
        return str(body["message"])
    return str(exc) or type(exc).__name__


def is_lookup_query(text: str) -> bool:
    """True when the text reads as a dictionary headword, not a sentence."""
    return bool(_LOOKUP.fullmatch(text.strip()))


@dataclass(frozen=True)
class Plan:
    """A resolved request: what to send, where, and in which direction."""

    text: str
    mode: str  # DICT or MT
    source: str
    target: str


def make_plan(
    text: str, mode: str = AUTO, source: str = AUTO, target: str = AUTO
) -> Plan:
    """Resolve a request.

    Leading directives in the text win over the arguments: ``:en`` / ``:zh``
    set the target language, ``:d`` / ``:t`` force the dictionary or the
    translation route.
    """
    text = text.strip()
    while match := _DIRECTIVE.match(text):
        directive = _DIRECTIVES.get(match.group(1).lower())
        if directive is None:
            break
        if directive[0] == "target":
            target = directive[1]
        else:
            mode = directive[1]
        text = text[match.end() :]

    detected = detect_language(text)
    if target == AUTO:
        target = opposite(detected)
    if source == AUTO and target != detected:
        source = detected
    # Otherwise the source stays "auto": an explicit target that matches our
    # two-way guess means the text is probably in a third language, so the
    # model works it out.
    if mode == AUTO:
        mode = DICT if is_lookup_query(text) else MT
    return Plan(text=text, mode=mode, source=source, target=target)


# --- Dictionary route --------------------------------------------------------

PHONETIC = "phonetic"  # pronunciation of the headword
TRANSLATION = "translation"  # the single best translation
TRANSLATION_PHONETIC = "translation_phonetic"
POS = "pos"  # opens a part-of-speech group
SENSE = "sense"  # text = a translation, extra = synonyms in the source language
EXAMPLE = "example"  # text = source-language example, extra = its translation
TEXT = "text"  # a line that did not follow the format; shown as is


@dataclass(frozen=True)
class Item:
    """One line of a dictionary entry."""

    kind: str
    text: str
    extra: str = ""


_TAGS = {
    "P": PHONETIC,
    "T": TRANSLATION,
    "R": TRANSLATION_PHONETIC,
    "#": POS,
    "-": SENSE,
    "E": EXAMPLE,
}

_PRONUNCIATION = {
    CHINESE: "pinyin with tone marks",
    ENGLISH: "IPA between slashes",
}

_DICT_PROMPT = """\
You are a bilingual dictionary. The user gives a headword, a word or short \
phrase in {source}. Write its entry for a {target} reader in exactly the line \
format below. Plain text, one item per line, no Markdown, no blank lines, \
nothing outside the format.

P <pronunciation of the headword: {source_pron}>
T <the single best {target} translation of the headword>
R <pronunciation of that translation: {target_pron}>
# <part of speech in English, lowercase: noun, verb, adjective, adverb, idiom, ...>
- <a {target} translation> | <2 to 4 {source} words with this meaning, comma-separated; the headword may be one of them>
E <a short example or collocation in {source} that uses the headword> | <its {target} translation>

Rules:
- Write one "#" line per part of speech, each followed by its "-" lines, most \
common meaning first. Cover every core part of speech of the headword, with at \
most 5 "-" lines each.
- Left of "|" on a "-" line is always {target}; right of it is always {source}.
- Finish with 2 or 3 "E" lines.
- Leave out the P or R line when the pronunciation is unknown or the text is \
longer than three words.
- Begin every line with its tag. Do not repeat the headword on a line of its own.

Example entry for the headword "{example_headword}":
{example}"""

_EXAMPLE_FROM_CHINESE = (
    "投射",
    """\
P tóushè
T projection
R /prəˈdʒekʃn/
# noun
- projection | 投影, 投射
# verb
- project | 投射, 放映, 发射
- cast | 投, 抛, 撒
E 把影像投射到墙上 | project the image onto the wall
E 阳光投射在湖面上 | sunlight is cast on the lake""",
)

_EXAMPLE_TO_CHINESE = (
    "light",
    """\
P /laɪt/
T 光
R guāng
# noun
- 光 | light, ray, glow
- 灯 | lamp, light
# adjective
- 轻的 | light, lightweight
- 浅色的 | light, pale
# verb
- 点燃 | light, ignite, kindle
E turn on the light | 开灯
E as light as a feather | 轻如鸿毛""",
)


def _dict_prompt(plan: Plan) -> str:
    source = "its own language" if plan.source == AUTO else plan.source
    # Pick the example by target: it is what fixes the language of each column.
    headword, example = (
        _EXAMPLE_TO_CHINESE if plan.target == CHINESE else _EXAMPLE_FROM_CHINESE
    )
    return _DICT_PROMPT.format(
        source=source,
        target=plan.target,
        source_pron=_PRONUNCIATION.get(plan.source, "IPA or romanization"),
        target_pron=_PRONUNCIATION.get(plan.target, "IPA or romanization"),
        example_headword=headword,
        example=example,
    )


def parse_line(line: str) -> Optional[Item]:
    """Turn one line of model output into an Item; None for lines to skip."""
    line = line.strip()
    if not line or line.startswith("```"):
        return None
    tag, rest = line[0], line[1:]
    kind = _TAGS.get(tag)
    # Letter tags need a separator after them, or any word starting with
    # "P", "T", "R" or "E" would be mistaken for one.
    if kind is None or (tag.isalpha() and rest[:1] not in (" ", ":", "：")):
        return Item(TEXT, line)
    text, _, extra = rest.lstrip(":： ").replace("｜", "|").partition("|")
    text, extra = text.strip(), extra.strip()
    return Item(kind, text, extra) if text else None


def _lines(deltas: Iterable[str]) -> Iterator[str]:
    buffer = ""
    for delta in deltas:
        buffer += delta
        while "\n" in buffer:
            line, buffer = buffer.split("\n", 1)
            yield line
    if buffer:
        yield buffer


def _deltas(**request) -> Iterator[str]:
    with client().chat.completions.create(stream=True, **request) as stream:
        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content


def lookup(plan: Plan) -> Iterator[Item]:
    """Stream a dictionary entry for the plan's text, one Item per line."""
    deltas = _deltas(
        model=DICT_MODEL,
        temperature=0.1,
        # Thinking would add seconds before the first token of a lookup.
        extra_body={"enable_thinking": False},
        messages=[
            {"role": "system", "content": _dict_prompt(plan)},
            {"role": "user", "content": f"Headword: {plan.text}"},
        ],
    )
    for line in _lines(deltas):
        item = parse_line(line)
        if item is not None:
            yield item


# --- Translation route -------------------------------------------------------


def translate(plan: Plan) -> Iterator[str]:
    """Stream a translation. Every value is the whole translation so far."""
    so_far = ""
    for piece in _deltas(
        model=MT_MODEL,
        messages=[{"role": "user", "content": plan.text}],
        extra_body={
            "translation_options": {
                "source_lang": plan.source,
                "target_lang": plan.target,
            }
        },
    ):
        # qwen-mt-plus repeats everything translated so far in each chunk;
        # the fallback keeps this correct if it ever switches to deltas.
        so_far = piece if piece.startswith(so_far) else so_far + piece
        yield so_far
