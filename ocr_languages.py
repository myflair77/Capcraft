"""Language routing and offline labels. Lightweight 5-language Latin detector (zero 290MB lingua binary)."""
import re

LANGUAGES={'auto':'자동 판별 (10개 언어·한자)','ko':'한국어','hanja':'한자','en':'영어','es':'스페인어',
           'de':'독일어','fr':'프랑스어','it':'이탈리아어','ru':'러시아어','zh':'중국어','ja':'일본어','th':'태국어'}
GROUPS={'ko':'rec','hanja':'cjk','en':'latin','es':'latin','de':'latin','fr':'latin','it':'latin','ru':'ru','zh':'cjk','ja':'cjk','th':'th'}

_LATIN_STOPWORDS = {
    'en': {'the','and','for','that','with','this','from','have','are','not','you','your','will','can','was','were','but','all','about','more'},
    'es': {'que','los','las','una','por','con','para','como','pero','sus','del','más','este','esta','son','todo','también','sobre','entre','muy'},
    'de': {'der','die','das','und','ist','nicht','mit','ein','eine','für','auf','den','von','sie','ich','auch','sich','dem','des','wie'},
    'fr': {'les','des','une','est','pour','dans','que','qui','pas','sur','plus','avec','tout','nous','vous','sont','mais','comme','cette','aussi'},
    'it': {'che','non','per','una','con','sono','del','della','anche','come','più','questo','questa','tutto','degli','nel','nella','dalla','gli','dei'},
}
_LATIN_DIACRITICS = {
    'es': re.compile(r'[ñ¿¡áíóú]'),
    'de': re.compile(r'[äöüß]'),
    'fr': re.compile(r'[çœæêëîïûùàèé]'),
    'it': re.compile(r'[àèéìòù]'),
}


def recognition_groups(language):
    if language=='auto':return ['rec','latin','ru','cjk','th']
    if language=='ko':return ['rec','cjk']
    return [GROUPS[language]]


def detect_language(text):
    if re.search('[가-힣]',text):return 'ko'
    if re.search('[ぁ-ヿ]',text):return 'ja'
    if re.search('[\u0e00-\u0e7f]',text):return 'th'
    if re.search('[Ѐ-ӿ]',text):return 'ru'
    if re.search('[一-鿿]',text):return 'zh'
    if sum(c.isalpha() for c in text)<4:return 'unknown'
    lower = text.lower()
    words = re.findall(r"[a-zà-ÿœæß]+", lower)
    scores = {lang: 0.0 for lang in ('en', 'es', 'de', 'fr', 'it')}
    for w in words:
        for lang, sw in _LATIN_STOPWORDS.items():
            if w in sw:
                scores[lang] += 2.0
    for lang, pat in _LATIN_DIACRITICS.items():
        hits = len(pat.findall(lower))
        if hits:
            scores[lang] += hits * (2.5 if lang in ('de', 'es') else 1.2)
    best_lang, best_score = max(scores.items(), key=lambda item: item[1])
    return best_lang if best_score > 0 else 'en'


def choose_candidate(candidates):
    def rank(row):
        text,score,group=row
        native={'rec':'[가-힣]','cjk':'[一-鿿ぁ-ヿ]','ru':'[Ѐ-ӿ]','th':'[\u0e00-\u0e7f]','latin':'[A-Za-zÀ-ÿ]'}[group]
        compact=''.join(text.split())
        # A model confidently reading only "English" must not replace an
        # otherwise well-recognized Korean/English sentence containing it.
        partial=any(other_score>=.85 and compact and compact in ''.join(other.split())
                    and len(''.join(other.split()))>=len(compact)*1.5
                    for other,other_score,_ in candidates)
        return score + (0.015 if re.search(native,text) else 0) - (0.2 if not text.strip() else 0) - (.12 if partial else 0)
    return max(candidates,key=rank)
