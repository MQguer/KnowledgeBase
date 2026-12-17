"""Offline fielded lexical search. Indexes are disposable, never a second source of truth."""
from collections import Counter, defaultdict
from math import log1p
import re
import unicodedata

from . import loader

_CAMEL = re.compile(r'(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])')
_TOKENS = re.compile(r'[\u3400-\u9fff]+|[^\W_\u3400-\u9fff]+')
_NOISE = frozenset('the a an and or with how can for to do we in on of at is are be it does by what which when was that 相关 这个 怎么 如何 可以 哪些 是否 什么 需要'.split())


def tokens(text):
    """Keep token counts and order. Use overlapping bigrams without a word dictionary."""
    normalized = _CAMEL.sub(' ', unicodedata.normalize('NFKC', text or '')).casefold()
    for word in _TOKENS.findall(normalized):
        if len(word) > 1 and '\u3400' <= word[0] <= '\u9fff':
            for i in range(len(word) - 1):
                yield word[i:i+2]
        else:
            yield word


def keywords(text):
    terms = set(tokens(text))
    return terms - _NOISE or terms


def fields(card):
    fm = card.fm
    names = [card.id] + [s for key in ('aliases', 'terms', 'triggerKeywords', 'similarConcepts', 'tags')
                         for s in fm.get(key) or []]
    names.extend(ref.get('ref', '') for ref in card.code_refs)
    return (fm.get('title', ''), ' '.join(names), fm.get('summary', ''), card.body)


class SearchIndex:
    """BM25F-style length normalization and saturation, plus exact titles and symbols.

    Build once per visible collection. The same search powers CLI, case replay and MCP.
    """
    weights = (2.8, 2.1, 1.5, 1.0)
    normalization = (.35, .25, .45, .72)

    def __init__(self, cards):
        self.cards = {c.id: c for c in cards}
        self.by_term = defaultdict(list)
        self.lengths = {}
        self.text = {}
        totals = [0] * len(self.weights)
        for cid, card in self.cards.items():
            values = fields(card)
            self.text[cid] = tuple(s.casefold() for s in values)
            counts = [Counter(tokens(s)) for s in values]
            self.lengths[cid] = lengths = [sum(x.values()) for x in counts]
            totals = [a+b for a, b in zip(totals, lengths)]
            for term in set().union(*counts):
                self.by_term[term].append((cid, tuple(x[term] for x in counts)))
        n = len(self.cards)
        self.avg = [total / max(n, 1) or 1 for total in totals]
        self.idf = {t: log1p((n - len(rows) + .5) / (len(rows) + .5))
                    for t, rows in self.by_term.items()}

    def rank(self, query, allowed=None):
        phrase = query.strip().casefold()
        terms = keywords(query)
        exact_ref = bool(re.fullmatch(r'[\w.$:/#-]*[/#][\w.$:/#-]+', phrase, re.ASCII))
        scores, matched, prominent = defaultdict(float), defaultdict(list), set()
        for term in sorted(terms):
            for cid, counts in self.by_term.get(term, ()):
                if allowed is not None and cid not in allowed:
                    continue
                if exact_ref and not any(phrase in field for field in self.text[cid]):
                    continue
                tf = sum(w * f / (1 - b + b * length / avg)
                         for w, f, length, avg, b in zip(self.weights, counts, self.lengths[cid],
                                                         self.avg, self.normalization) if f)
                scores[cid] += self.idf[term] * 2.2 * tf / (1.2 + tf)
                matched[cid].append(term)
                if any(counts[:3]):
                    prominent.add(cid)
        results = []
        for cid, score in scores.items():
            hits = matched[cid]
            if len(terms) >= 5 and len(hits) == 1 and cid not in prominent:
                continue
            title, names, summary, body = self.text[cid]
            if phrase == title or phrase == cid or phrase in names.split():
                score *= 2.5
            elif phrase in title or phrase in names:
                score *= 1.55
            elif phrase in summary or phrase in body:
                score *= 1.15
            results.append((self.cards[cid], round(score, 6), hits))
        return sorted(results, key=lambda row: (-row[1], row[0].id))


def excerpt(body, terms, budget):
    """Use the densest matching lines, not just the start of a long card."""
    if len(body) <= budget:
        return body, 1
    if budget < 1:
        return '', None
    chunks = [(i, body[i:i+budget]) for i in range(0, len(body), max(1, budget//2))]
    start, piece = max(chunks, key=lambda pair: len(set(tokens(pair[1])) & terms))
    return piece, 1 + body.count('\n', 0, start)


def links(cards):
    """Only resolved, visible, explicitly declared edges. Keep inverse directions distinct."""
    lookup = loader.card_lookup(cards)
    result = defaultdict(list)
    for card in cards:
        for edge in loader.resolve_relations(card, lookup):
            other = lookup.get(edge.get('targetId'))
            if not other:
                continue
            for source, target, direction in ((card, other, 'out'), (other, card, 'in')):
                result[source.id].append({'id': target.id, 'title': target.fm.get('title'),
                    'type': target.type, 'status': target.status, 'direction': direction,
                    'relation': edge['type'], 'note': edge.get('note', '')})
    return result
