"""Build-time check of the text chain of the phoonnx images: number words and phonemes.

The check needs no voice model. A voice reads its text in two steps, and both run here on
made-up sentences:

1. ``text2spoken.normalize`` (text2spoken with ovos-number-parser and numtag) turns figures
   into words. A number from 0 to 100 in a French sentence must give its French (France)
   number word, and a few numbers of English, German and Spanish must give theirs.
2. eSpeak NG turns the words into phonemes (``phoonnx.voice.voice_frontend``). A French
   number whose word ends in a spoken ``t`` (trente, quarante, cinquante, soixante,
   sept, huit) must keep that ``t`` as the last phoneme before the full stop.

A text or phoneme chain that drops the end of "quarante" fails the build. A voice model that
clips the sound does not: that needs the model and a recogniser.

Usage: ``python selftest_text.py`` (exit status 0 when every check passes).
"""
import sys
from typing import Dict, List, Tuple

import text2spoken
from phoonnx.voice import voice_frontend
from scriptconv.frontend import Stages
from scriptconv_copyleft.phonemizers.mul import EspeakPhonemizer

FR_UNITS: List[str] = [
    "zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix",
    "onze", "douze", "treize", "quatorze", "quinze", "seize",
]
FR_TENS: Dict[int, str] = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante"}


def french_words(number: int) -> str:
    """Return the French (France) words of a whole number from 0 to 100.

    Args:
        number: The number, 0 to 100.

    Returns:
        The words, hyphenated as the reform of 1990 allows and the readers write them:
        ``quarante et un``, ``quarante-deux``, ``quatre-vingts``, ``quatre-vingt-un``.
    """
    if number <= 16:
        return FR_UNITS[number]
    if number < 20:
        return "dix-" + FR_UNITS[number - 10]
    if number == 100:
        return "cent"
    tens, unit = divmod(number, 10)
    if tens in FR_TENS:
        if unit == 0:
            return FR_TENS[tens]
        return FR_TENS[tens] + (" et un" if unit == 1 else "-" + FR_UNITS[unit])
    if tens == 7:
        rest = number - 60
        return "soixante et onze" if rest == 11 else "soixante-" + french_words(rest)
    if number == 80:
        return "quatre-vingts"
    return "quatre-vingt-" + french_words(number - 80)


# Numbers whose French words end in a pronounced t before a pause, and the last phonemes that say it
# (eSpeak NG writes the nasal vowel of trente, quarante, cinquante and soixante as ɑ̃, and the glide of huit as y).
FINAL_T: Dict[int, str] = {30: "ɑ̃t", 40: "ɑ̃t", 50: "ɑ̃t", 60: "ɑ̃t", 7: "ɛt", 8: "it"}

OTHER: List[Tuple[str, str, str]] = [
    ("en-US", "There are 14 cats and 40 birds.", "There are fourteen cats and forty birds."),
    ("en-US", "The total is 44.", "The total is forty-four."),
    ("de-DE", "Es gibt 14 Katzen und 40 Vögel.", "Es gibt vierzehn Katzen und vierzig Vögel."),
    ("de-DE", "Die Summe ist 44.", "Die Summe ist vierundvierzig."),
    ("es-ES", "Hay 14 gatos y 40 pájaros.", "Hay catorce gatos y cuarenta pájaros."),
    ("es-ES", "El total es 44.", "El total es cuarenta y cuatro."),
]


_FRONTENDS: Dict[str, object] = {}


def phonemes(lang: str, text: str) -> str:
    """Return the phonemes of a sentence, the sentences joined with a bar.

    Args:
        lang: The language tag of the voice.
        text: The sentence to read.

    Returns:
        The phonemes of every sentence of ``text``, as one string.
    """
    if lang not in _FRONTENDS:
        _FRONTENDS[lang] = voice_frontend(EspeakPhonemizer(), lang, Stages(casing=None))
    chunks = _FRONTENDS[lang].phonemize(text, Stages(diacritize=False))
    return "|".join("".join(chunk) for chunk in chunks)


def main() -> int:
    """Run the checks.

    Returns:
        0 when every check passes, 1 otherwise (each failure is printed).
    """
    failures: List[str] = []
    for number in range(0, 101):
        for template in ("Il y a {n} chats dans la cour.", "Le total est de {n}."):
            sentence = template.format(n=number)
            expected = template.format(n=french_words(number))
            spoken = text2spoken.normalize(sentence, "fr-FR")
            if spoken != expected:
                failures.append(f"fr {sentence!r}: spoken {spoken!r}, expected {expected!r}")
            if template.startswith("Le total") and number in FINAL_T:
                ending = phonemes("fr-FR", spoken).rstrip(" .!?,")
                if not ending.endswith(FINAL_T[number]):
                    failures.append(f"fr {sentence!r}: phonemes {ending!r} do not end in {FINAL_T[number]!r}")
    for lang, sentence, expected in OTHER:
        spoken = text2spoken.normalize(sentence, lang)
        if spoken != expected:
            failures.append(f"{lang} {sentence!r}: spoken {spoken!r}, expected {expected!r}")
    for failure in failures:
        print("FAIL", failure)
    print(f"text chain self-test: {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
