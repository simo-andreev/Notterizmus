"""Spell checking through Enchant (the engine GNOME apps use; Hunspell dictionaries).

Talks to libenchant-2 via ctypes so no extra Python packages are needed.
"Add to dictionary" writes to Enchant's personal word list, shared with other apps.
"""
from __future__ import annotations

import ctypes
import re
import weakref

WORD_RE = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")

LANG_NAMES = {
    "en_US": "English (US)", "en_GB": "English (UK)", "en_AU": "English (Australia)",
    "en_CA": "English (Canada)", "bg_BG": "Bulgarian", "bg": "Bulgarian", "de_DE": "German",
    "fr": "French", "fr_FR": "French (France)", "fr_BE": "French (Belgium)", "fr_CA": "French (Canada)",
    "fr_CH": "French (Switzerland)", "fr_LU": "French (Luxembourg)", "fr_MC": "French (Monaco)",
    "es_ES": "Spanish", "it_IT": "Italian", "ru_RU": "Russian", "pt_PT": "Portuguese",
    "pt_BR": "Portuguese (Brazil)", "nl_NL": "Dutch", "pl_PL": "Polish", "uk_UA": "Ukrainian",
}

_DESCRIBE = ctypes.CFUNCTYPE(None, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p,
                             ctypes.c_char_p, ctypes.c_void_p)


_CYRILLIC_LANGS = ("bg", "ru", "uk", "sr", "mk", "be")


def should_check(word):
    return len(word) > 1 and not word.isupper()


def script_of_word(word):
    return "cyrillic" if any("\u0400" <= c <= "\u04ff" for c in word) else "latin"


def script_of_lang(tag):
    return "cyrillic" if tag and tag.split("_")[0] in _CYRILLIC_LANGS else "latin"


def guess_language(text, languages):
    """Pick a dictionary for a text by which alphabet dominates."""
    cyr = sum(1 for c in text if "\u0400" <= c <= "\u04ff")
    lat = sum(1 for c in text if c.isascii() and c.isalpha())
    want = "cyrillic" if cyr > lat else "latin"
    prefs = ("bg_BG", "bg", "ru_RU", "uk_UA") if want == "cyrillic" else ("en_US", "en_GB", "en")
    for p in prefs:
        if p in languages:
            return p
    return next((t for t in languages if script_of_lang(t) == want), None)


def pick_language(wanted, text, languages, fallback=None):
    """The dictionary for a chapter: its own language (`wanted`, the chapter's `lang`) if
    installed, else by its text's alphabet, else `fallback` (the last one chosen), then
    English, then any. None without dictionaries."""
    if wanted in languages:
        return wanted
    if any(c.isalpha() for c in text):
        guess = guess_language(text, languages)
        if guess:
            return guess
    for cand in (fallback, "en_US", "en_GB", "en"):
        if cand in languages:
            return cand
    return languages[0] if languages else None


# Words added or ignored in any Speller, as (tag, bytes), in order: the notes and the Tests
# and Assessments window have one each, with an Enchant session of its own, so each takes
# in the others' words when it next checks (Speller._catch_up).
_shared = []
_watchers = []  # weakref.WeakMethods told when a word was added or ignored


def watch(method):
    """Call method() whenever a word is added or ignored, while its object lives: the
    underlines of every editor follow, whichever window it was done in."""
    _watchers.append(weakref.WeakMethod(method))


def _tell():
    _watchers[:] = [w for w in _watchers if w() is not None]
    for w in list(_watchers):
        method = w()
        if method is not None:
            method()


def forget_shared():
    """For the tests: later Spellers start without the words shared so far."""
    _shared.clear()


class Speller:
    def __init__(self):
        self.lib = None
        self.broker = None
        self.dict = None
        self.lang = None
        self._dicts = {}   # tag -> EnchantDict*
        self._alt = {}     # script -> tag used for words in the other alphabet
        self._open_ignores = frozenset()  # words passed while one chapter is open (ignore_while_open)
        self._cache = {}
        self._seen = 0     # how many of the _shared words its dictionaries have
        try:
            lib = ctypes.CDLL("libenchant-2.so.2")
        except OSError:
            return
        vp, cp, ss = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_ssize_t
        lib.enchant_broker_init.restype = vp
        lib.enchant_broker_request_dict.argtypes = [vp, cp]
        lib.enchant_broker_request_dict.restype = vp
        lib.enchant_broker_list_dicts.argtypes = [vp, _DESCRIBE, vp]
        lib.enchant_dict_check.argtypes = [vp, cp, ss]
        lib.enchant_dict_check.restype = ctypes.c_int
        lib.enchant_dict_suggest.argtypes = [vp, cp, ss, ctypes.POINTER(ctypes.c_size_t)]
        lib.enchant_dict_suggest.restype = ctypes.POINTER(cp)
        lib.enchant_dict_free_string_list.argtypes = [vp, ctypes.POINTER(cp)]
        lib.enchant_dict_add.argtypes = [vp, cp, ss]
        lib.enchant_dict_add_to_session.argtypes = [vp, cp, ss]
        self.lib = lib
        self.broker = lib.enchant_broker_init()

    @property
    def available(self):
        return bool(self.broker)

    def languages(self):
        if not self.broker:
            return []
        tags = []
        cb = _DESCRIBE(lambda tag, *_: tags.append(tag.decode()))
        self.lib.enchant_broker_list_dicts(self.broker, cb, None)
        # hide dictionary sub-variants such as en_US-variant_0 / en_GB-ize
        return sorted({t for t in tags if re.fullmatch(r"[a-z]{2,3}(_[A-Z]{2})?", t)})

    @staticmethod
    def language_name(tag):
        return LANG_NAMES.get(tag, tag)

    def _get(self, tag):
        if tag not in self._dicts:
            d = self._dicts[tag] = self.lib.enchant_broker_request_dict(self.broker, tag.encode()) or None
            if d:
                self._take_in(d, tag, _shared[:self._seen])
        return self._dicts[tag]

    def _take_in(self, d, tag, words):
        for t, b in words:
            if t == tag:
                self.lib.enchant_dict_add_to_session(d, b, len(b))

    def _catch_up(self):
        """Pass the words added or ignored in another Speller since the last check."""
        if self._seen == len(_shared):
            return
        for tag, d in self._dicts.items():
            if d:
                self._take_in(d, tag, _shared[self._seen:])
        self._seen = len(_shared)
        self._cache.clear()

    def set_language(self, tag):
        """Primary language. Words in the other alphabet (Latin/Cyrillic) are checked
        with a matching installed dictionary, so mixed notes are not all red."""
        if not self.broker:
            return False
        self._cache.clear()
        self.lang, self.dict = None, None
        if tag and self._get(tag):
            self.lang, self.dict = tag, self._get(tag)
        langs = self.languages()
        self._alt = {}
        for script in ("latin", "cyrillic"):
            if self.lang and script_of_lang(self.lang) == script:
                self._alt[script] = self.lang
            else:
                self._alt[script] = guess_language("а" if script == "cyrillic" else "a", langs)
        return self.dict is not None

    def tag_for(self, word):
        """Dictionary tag used for a word (by its alphabet), e.g. "en_US" or "bg_BG"."""
        return self._alt.get(script_of_word(word)) or self.lang

    def _dict_for(self, word):
        tag = self.tag_for(word)
        return self._get(tag) if tag else None

    @staticmethod
    def _b(word):
        return word.replace("’", "'").encode()

    def ignore_while_open(self, words):
        """Pass these words while the chapter now opening is open (Getting Started's own
        words: Ctrl, TopCoding, …). ignore() lasts for the whole run, which left them
        unflagged in every chapter opened after the guide (CR21 in CODE_REVIEW.md)."""
        self._open_ignores = frozenset(words)
        self._cache.clear()

    def check(self, word):
        if not self.dict or word in self._open_ignores:
            return True
        self._catch_up()
        hit = self._cache.get(word)
        if hit is None:
            d = self._dict_for(word)
            b = self._b(word)
            hit = self._cache[word] = (d is None) or self.lib.enchant_dict_check(d, b, len(b)) == 0
        return hit

    def suggest(self, word, limit=6):
        d = self._dict_for(word) if self.dict else None
        if not d:
            return []
        b = self._b(word)
        n = ctypes.c_size_t()
        arr = self.lib.enchant_dict_suggest(d, b, len(b), ctypes.byref(n))
        if not arr:
            return []
        out = [arr[i].decode() for i in range(min(n.value, limit))]
        self.lib.enchant_dict_free_string_list(d, arr)
        return out

    def add(self, word):
        """Add to Dictionary: to Enchant's personal word list, and every open Speller."""
        self._pass(word, "enchant_dict_add")

    def ignore(self, word):
        """Ignore, in every Speller, until the app closes."""
        self._pass(word, "enchant_dict_add_to_session")

    def _pass(self, word, how):
        d = self._dict_for(word) if self.dict else None
        if d:
            self._catch_up()
            b = self._b(word)
            getattr(self.lib, how)(d, b, len(b))
            _shared.append((self.tag_for(word), b))
            self._seen = len(_shared)  # (this one has it)
            self._cache[word] = True
            _tell()
