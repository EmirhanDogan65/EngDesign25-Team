"""Offline moderation filter used when Gemini gives no usable answer.

It only knows a word list, so it can say "this text contains an insult word".
It cannot judge tone, irony or who the target is beyond simple markers.
"""

import re
import unicodedata

# Stems are compared after normalization (see fold). A token matches when it
# starts with a stem, which covers Turkish suffixes: aptal, aptallar, aptalsın.
STEMS = (
    "aptal", "salak", "gerizekal", "ahmak", "budala", "embesil", "dangalak",
    "gerzek", "beyinsiz", "beceriksiz", "serefsiz", "namussuz", "haysiyetsiz",
    "okuz", "kafasiz", "avanak", "angut", "bunak", "zibidi", "denyo", "enayi",
    "orospu", "kahpe", "pezevenk", "ibne", "gavat", "yavsak", "kaltak", "surtuk",
    "siktir", "sikik", "sikeyim", "sikerim", "siktigim", "amina", "lanet",
    # Added 2026-12-18 after a live post ("...amcıklar...") passed while Gemini
    # timed out: more profanity stems and explicit-content words.
    "amcik", "amcig", "yarak", "tasak", "gotver", "gotun", "gotsun", "gotlek",
    # Second extension (2026-12-18): more Turkish insults, spelling variants of
    # words already listed, and the English profanity students actually type.
    "mankafa", "sersem", "ahlaksiz", "edepsiz", "terbiyesiz", "kancik",
    "ipne", "kahbe", "oruspu", "orosbu", "orospi", "anani", "ananin", "bokun",
    "boklu", "bokum", "aminakoy", "aminakod", "sikicem", "sikiyim", "siktim",
    "fuck", "asshole", "dumbass", "motherfuck", "bastard", "dickhead",
    "retard", "cunt", "whore", "slut",
)  # fmt: skip
# Short words that would collide with ordinary words as prefixes (malzeme,
# bokeh, amk...) are matched only as whole tokens.
WHOLE = {
    "mal", "bok", "boktan", "amk", "aq", "mk", "porno", "pornosu", "pornolar", "pornoya",
    "ezik", "amq", "amg", "pezo", "seks", "sex", "fck", "fuk", "shit", "shitty",
    "stfu", "dick", "bitch", "bitches", "pust", "pustlar", "pustun",
}
# Short Turkish words that only the typed form (with the dot or the cedilla) tells
# apart from ordinary words: "göt" against the English "got".
RAW_WHOLE = {"göt", "gotun", "sıç", "oç"}
# Typed without the cedilla "piç" cannot be told from "pic" (PIC chips), so this
# stem is compared before accents are stripped.
RAW_STEMS = ("piç", "sikim", "sikec", "sikcem", "sıçtı", "sıçar")

_LEET = str.maketrans("013458", "oiebas")  # 0->o 1->i 3->e 4->a 5->s 8->b
_SEP = r"[\s.\-_*]"


def lower(text):
    """Turkish-aware lower case: İ and I become i and ı, then casefold."""
    return text.replace("İ", "i").replace("I", "ı").casefold()


def fold(text):
    """Lower case, strip accents (ç ğ ö ş ü â), and map ı to i."""
    text = lower(text).replace("ı", "i")
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", text) if not unicodedata.combining(ch)
    )


def squeeze(word):
    """aptaaal -> aptal. Stems are squeezed the same way."""
    return re.sub(r"(.)\1+", r"\1", word)


def undisguise(folded):
    """Join spaced or dotted letters (a.p.t.a.l, s a l a k) and symbols (4pt@l)."""
    folded = re.sub(
        rf"(?<!\w)(?:\w{_SEP}+){{3,}}\w(?!\w)",
        lambda m: re.sub(_SEP, "", m.group()),
        folded,
    )
    folded = re.sub(r"(?<=\w)[@$](?=\w)", lambda m: "a" if m.group() == "@" else "s", folded)
    folded = folded.replace("geri zekal", "gerizekal")
    return folded


def tokens(text):
    out = []
    for token in re.findall(r"\w+", undisguise(fold(text))):
        if re.search(r"[a-z]", token) and re.search(r"[013458]", token):
            token = token.translate(_LEET)
        out.append(squeeze(token))
    return out


_SQUEEZED = tuple(squeeze(s) for s in STEMS)


def insult_hits(text):
    """Return the insult tokens found in text, in order of appearance."""
    hits = [
        token
        for token in tokens(text)
        if token in WHOLE or any(token.startswith(stem) for stem in _SQUEEZED)
    ]
    raw = re.findall(r"\w+", lower(text))
    hits += [t for t in raw if t in RAW_WHOLE or any(t.startswith(s) for s in RAW_STEMS)]
    return hits


# --- Uncertainty rule -------------------------------------------------------
# A word list cannot tell an insult from a mention of the word. We therefore
# return "review" (moderator queue) instead of "block" when the insult word is
#   1. only inside quotation marks:             'Salak' kelimesi neden yasak?
#   2. next to a reporting or meta cue:         bana "aptal" demiş / kelimesi / filtre
#   3. not addressed to anyone: no sen/siz/-sın ending, e.g. profanity about a
#      server or a week. Explicit named targets are handled below.
# Only an unquoted insult plus an addressee marker is blocked. Irony and implied
# insults contain no listed word, so this filter still publishes them.
_QUOTED = re.compile(r"(?<!\w)[\"“‘'«]([^\"“”‘’'«»]{1,60})[\"”’'»](?!\w)")
CUES = {
    squeeze(w)
    for w in (
        "demis dedi dedim diyor diye yazmis soylemis soyledi ifade ifadesi kelime "
        "kelimesi sozcuk sozcugu yasak filtre sikayet bildir alinti"
    ).split()
}
ADDRESS = {
    squeeze(w)
    for w in (
        "sen sana seni senin sende senden siz size sizi sizin sizde sizden sensin "
        "misin musun misiniz musunuz"
    ).split()
}
# Second person verb endings on any word of six letters or more (birisin,
# tekisin). Five letters are skipped so that "kesin" (certain) does not count.
ADDRESS_ENDINGS = ("sin", "siniz", "sun", "sunuz", "yorsun", "yorsunuz", "missin", "mussun")


def _addressed(words, hits):
    return bool(ADDRESS & set(words)) or any(
        w.endswith(ADDRESS_ENDINGS) and len(w) >= 6 for w in [*words, *hits]
    )


# Restrict third-person blocking to direct predicates, e.g. "Ali tam bir ...".
# Ambiguous standalone words and comments about objects stay in review.
_NAMED_TARGET = re.compile(
    r"(?:^|[.!?;]\s+)(@\w+|[A-ZÇĞİÖŞÜ][a-zçğıöşü]{1,30})\s+"
    r"(?:(?:gerçekten|resmen|tam|çok|bir)\s+){1,3}(\w+)"
)
_NON_PERSON = set("bu su o bir bence bugun sistem sunucu kod proje uygulama program "
                  "site hafta gun ders bilgisayar soru yorum algoritma hata internet".split())


def _named_attack(text):
    for target, predicate in _NAMED_TARGET.findall(text):
        if fold(target) not in _NON_PERSON and insult_hits(predicate):
            return True
    return False


def assess_local(text):
    """Return (decision, reason, "local")."""
    inside = " ".join(m.group(1) for m in _QUOTED.finditer(text))
    outside = _QUOTED.sub(" ", text)
    hits = insult_hits(outside)
    if not hits:
        if insult_hits(inside):
            return "review", "Hakaret sözcüğü alıntı içinde; moderatör baksın.", "local"
        return "publish", "Yerel denetimde uygun bulundu.", "local"
    words = tokens(outside)
    if CUES & set(words):
        return "review", "Hakaret sözcüğü aktarım olabilir; moderatör baksın.", "local"
    if not _addressed(words, hits) and not _named_attack(outside):
        return "review", "Hakaret sözcüğü var, muhatap belli değil; moderatör baksın.", "local"
    return "block", "Kişiye yönelik hakaret bulundu.", "local"
