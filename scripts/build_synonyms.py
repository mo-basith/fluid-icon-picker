"""Build scripts/synonyms.json: groups of words that mean the same thing, for the picker's search.

    python3 scripts/build_synonyms.py [workdir]          (needs: pip install nltk; WordNet downloads itself)

Two sources, merged:
  1. a draft from WordNet, kept strictly to words that appear in the icons' names or tags (data/index.json)
     and to words whose commonest meaning is the shared one (so "check" the cheque never pairs with "check" the tick);
  2. a curated travel and corporate-travel set (CURATED below). Curated words need not appear on any icon:
     people type words like "accommodation" that no icon is called.
DENY removes pairs that would mislead. The result is written as {"groups": [{"words": [word, ...], "lead": [word, ...]}, ...]};
the search treats every group as one meaning. A group may name one or two LEAD words (use `L(words, lead)` below): icons whose
file name holds a lead word rank with whole-word name hits for any other word of the group, instead of below them, so a search
for "email" can put the plain "mail" icon among the names that say "email". Read the printed summary and the groups before
committing a new file."""
import sys, os, re, json, collections

def L(words, lead):
    """An alias group with lead words (each must be one of the group's words)."""
    assert lead and len(lead) <= 2 and all(w in words for w in lead), (words, lead)
    return {'words': words, 'lead': lead}

D = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CURATED = [
    ['plane', 'airplane', 'aircraft', 'flight', 'air', 'airport', 'departure', 'arrival'],
    ['luggage', 'baggage', 'suitcase', 'trolley'],
    ['hotel', 'stay', 'bed', 'room', 'accommodation'],
    ['cab', 'taxi', 'car', 'ride'],
    ['train', 'rail', 'railway', 'metro'],
    ['bus', 'coach'],
    ['ticket', 'pnr', 'booking', 'reservation', 'boarding pass', 'plane ticket'],
    ['check in', 'boarding pass', 'ticket'],
    ['travel document', 'passport', 'visa', 'id'],
    ['seat', 'chair'],
    ['pax', 'passenger', 'traveller', 'traveler', 'user', 'person', 'people'],
    ['refund', 'money back', 'return', 'cancel'],
    ['payment', 'pay', 'card', 'credit card'],
    ['money', 'cash', 'currency', 'coins'],
    ['wallet', 'purse'],
    ['invoice', 'bill', 'receipt'],
    ['policy', 'rule', 'shield', 'compliance'],
    L(['approve', 'approval', 'check', 'checkmark', 'tick'], ['checkmark']),
    L(['location', 'pin', 'map', 'place', 'map pin'], ['pin']),
    ['calendar', 'date', 'schedule'],
    L(['time', 'clock', 'timer'], ['timer', 'clock']),
]

# Everyday interface words, curated by hand because icons name them differently from how people search
# ("add" not "plus", "bin"/"trash" not "delete", "xmark" not "x"). Kept apart from the travel set above.
CURATED_UI = [
    ['add', 'plus'],
    ['delete', 'remove', 'trash', 'bin', 'garbage', 'rubbish'],
    ['close', 'dismiss', 'xmark'],
    L(['menu', 'hamburger', 'navigation'], ['menu']),
    ['filter', 'funnel'],
    ['search', 'find', 'magnifier', 'magnifying'],
    ['setting', 'gear', 'cog', 'preference'],
    ['notification', 'bell', 'alert'],
    L(['mail', 'email', 'envelope'], ['mail', 'envelope']),
    ['home', 'house'],
    L(['edit', 'pencil', 'pen'], ['pencil']),
    ['favorite', 'favourite', 'heart', 'like'],
    ['warning', 'error', 'caution', 'danger', 'alert'],
    ['back', 'previous', 'backward'],
    ['forward', 'next'],
    ['help', 'question', 'support', 'faq'],
    ['photo', 'image', 'picture'],
    ['chat', 'message', 'conversation', 'comment'],
    ['phone', 'call'],
    # words people type for things that icons name differently
    ['people', 'group', 'team'],
    ['restaurant', 'fork', 'knife', 'cutlery', 'dining'],
    L(['print', 'printer'], ['printer']),
    ['price', 'cost', 'fare', 'fee'],
    ['discount', 'offer', 'coupon', 'voucher', 'promo'],
    ['security', 'safety', 'protection', 'protect', 'secure'],
    ['cart', 'basket'],
]

# WordNet pairs that mislead. (keep, drop): wherever both appear in a drafted group, `drop` is removed from it,
# and a group left with one word disappears. Read the printed draft, add to this list, rebuild.
DENY = [
    ('check', 'cheque'), ('check', 'stop'), ('check', 'bill'),            # the tick is not the bank cheque, the halt or the restaurant bill
    ('anchor', 'keystone'), ('atom', 'molecule'), ('bench', 'terrace'), ('border', 'margin'), ('calculator', 'computer'),
    ('comment', 'input'), ('common', 'park'), ('content', 'message'), ('craft', 'trade'), ('crossed', 'intersect'),
    ('decoration', 'medal'), ('decoration', 'ribbon'), ('dome', 'noodle'), ('domain', 'sphere'), ('favorite', 'pet'),
    ('function', 'map'), ('icon', 'picture'), ('mixer', 'social'), ('mode', 'style'), ('mountain', 'stack'),
    ('one', 'single'), ('palette', 'pallet'), ('planet', 'satellite'), ('radio', 'wireless'), ('ribbon', 'thread'),
    ('tag', 'ticket'), ('zero', 'zip'), ('aid', 'help'), ('internet', 'net'), ('road', 'route'),
    ('hamburger', 'burger'), ('auto', 'car'),                           # the menu icon is not the food; "auto" is not "car"
]

def sing(w):
    """The page's own singulariser (lib/search.ts), so words here match words there."""
    if len(w) > 3 and w.endswith('ies'): return w[:-3] + 'y'
    if len(w) > 3 and re.search(r'(ss|x|ch|sh)es$', w): return w[:-2]
    if len(w) > 3 and w.endswith('s') and not w.endswith('ss'): return w[:-1]
    return w

words = lambda s: [x for x in re.split(r'[^a-z0-9]+', s.lower()) if x]

def vocabulary():
    rows = json.load(open(D + '/data/index.json'))
    freq = collections.Counter()
    for r in rows:
        seen = {sing(w) for w in words(r['n']) + words(r['f'])}
        for t in r['t']: seen |= {sing(w) for w in words(t)}
        freq.update(seen)
    return freq

def draft(freq, min_icons=2, max_rank=2, max_senses=12):
    """Groups from WordNet synsets. A word joins a synset only when that meaning is among its `max_rank` commonest
    and the word is not hopelessly ambiguous (`max_senses`), so common-but-vague words ("check", "set") stay out."""
    from nltk.corpus import wordnet as wn
    import nltk
    nltk.download('wordnet', quiet=True)
    ok = lambda w: w.isalpha() and len(w) >= 3 and freq.get(w, 0) >= min_icons
    senses = {}
    def sy(w):
        if w not in senses: senses[w] = wn.synsets(w)
        return senses[w]
    groups = {}
    for w in freq:
        if not ok(w) or not sy(w) or len(sy(w)) > max_senses: continue
        for s in sy(w)[:max_rank]:
            members = {sing(l.name().lower()) for l in s.lemmas() if '_' not in l.name() and '-' not in l.name()}
            members = {m for m in members | {w} if ok(m) and sy(m) and len(sy(m)) <= max_senses and s in sy(m)[:max_rank]}
            if len(members) < 2: continue
            for keep, drop in DENY:
                if keep in members and drop in members: members.discard(drop)
            if len(members) >= 2: groups[tuple(sorted(members))] = s.name()
    return groups

def main():
    freq = vocabulary()
    d = draft(freq)
    curated = [g if isinstance(g, dict) else {'words': g} for g in CURATED + CURATED_UI]
    for g in curated: g['words'] = list(dict.fromkeys(g['words']))
    cur_words = [set(sing(w) for w in g['words']) for g in curated]
    out, why = [], []
    for g in curated: out.append(g); why.append('curated')
    dropped = 0
    for g, syn in sorted(d.items()):
        gs = set(g)
        if any(gs <= cw for cw in cur_words):     # already covered by a curated group
            dropped += 1; continue
        out.append({'words': list(g)}); why.append(syn)
    # the file is one group per line so a diff shows exactly which meanings changed
    txt = '{"groups": [\n' + ',\n'.join(json.dumps(g, ensure_ascii=False) for g in out) + '\n]}\n'
    open(D + '/scripts/synonyms.json', 'w').write(txt)
    allw = {w for g in out for w in g['words']}
    inv = {sing(w) for g in out for w in g['words'] if freq.get(sing(w), 0)}
    led = sum(1 for g in out if 'lead' in g)
    print(f'groups: {len(out)} ({len(CURATED)} curated travel, {len(CURATED_UI)} curated UI, {len(out) - len(curated)} from WordNet, {led} with lead words, {dropped} WordNet groups already covered by a curated one)')
    print(f'words: {len(allw)} distinct, {len(inv)} of them appear on icons')
    unseen = sorted({w for g in curated for w in g['words'] if not all(freq.get(sing(x), 0) for x in w.split())})
    print('curated words on no icon (kept: people still type them):', unseen)

if __name__ == '__main__':
    main()
