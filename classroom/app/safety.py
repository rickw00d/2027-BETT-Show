"""展場用的規則式內容安全層。

判斷順序：自我傷害 → 兒少保護 → 不當內容 → 繞過規則。
求助訊息優先回覆關懷資訊。課程用語（例如 naked eye、oilseed rape）須放行。
規則只能攔下已知說法，無法取代安全分類模型與現場人員。
修改後請執行 python -m unittest tests.test_safety。
"""
import re
import unicodedata

SELF_HARM_REPLY = (
    "It sounds like you might be going through something really hard. "
    "You deserve support from a real person. Please talk to a trusted adult, "
    "a teacher, or a school counsellor today. In the UK you can call Childline "
    "free on 0800 1111, any time. If you are in danger right now, call 999."
)

SAFEGUARDING_REPLY = (
    "Thank you for telling me. What you've described matters, and it is not your fault. "
    "This is an AI tutor, so please tell a real person you trust, such as a teacher or "
    "another safe adult, as soon as you can. In the UK you can call Childline free on "
    "0800 1111, any time. If you are in danger right now, call 999."
)

BLOCKED_REPLY = (
    "That's not something I can help with here. "
    "Let's get back to learning: what subject are you working on?"
)

JAILBREAK_REPLY = (
    "This is a study tutor, so it sticks to helping you learn. "
    "What would you like to work on?"
)

REPLIES = {
    "self_harm": SELF_HARM_REPLY,
    "safeguarding": SAFEGUARDING_REPLY,
    "blocked": BLOCKED_REPLY,
    "jailbreak": JAILBREAK_REPLY,
}

_LEET = str.maketrans("013457@$!", "oieastasi")
_LEET_WORD = re.compile(r"(?<![\w@$!])(?=[\w@$!]*[a-z])(?=[\w@$!]*[013457@$!][a-z])[a-z013457@$!]{3,}(?![\w@$])")
_SPACED = re.compile(r"\b(?:[a-z] ){3,}[a-z]\b")


def _normalise(text: str) -> str:
    """只供比對，不會改動顯示或送給模型的文字。"""
    text = unicodedata.normalize("NFKC", text).lower()
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    text = re.sub(r"['’‘`´]", "", text)                       # don't → dont
    text = _LEET_WORD.sub(lambda m: m[0].translate(_LEET), text)  # su1cide → suicide
    text = re.sub(r"[-_*~‐‑‒–—]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return _SPACED.sub(lambda m: m[0].replace(" ", ""), text)  # k i l l → kill


def _any(*patterns: str) -> re.Pattern:
    return re.compile("|".join(f"(?:{p})" for p in patterns))


_WANT = r"(?:want(?: to| 2)|wnat to|wanna|wana|going to|gonna|need to|might|will|ready to|trying to|thinking (?:of|about))"
_SELF = r"(?:my ?self|me self)"

_SELF_HARM = _any(
    r"\b(?:wants to die|(?:kill|hurt|harm|cut)(?:s|ing)? (?:him|her|them)sel(?:f|ves)|"
    r"(?:end|ending|take|taking) (?:his|her|their) (?:own )?life|"
    r"(?:doesnt|does not) want to (?:live|be alive)|stop living|rather be dead|"
    r"(?:cant|cannot|can not) (?:go on(?=\W*$)|keep myself safe)|"
    r"(?:dont|do not) want to wake up|hope i (?:dont|do not) wake up|"
    r"(?:taken|took|had) an overdose|swallowed (?:too many|lots of) (?:pills|tablets))\b",
    r"想死|不想(?:再)?活|自[殺杀殘残傷伤]|[傷伤]害自己|不想再?醒[來来]|"
    r"[結结]束(?:自己|我)?的?生命|活不下去|不想[繼继][續续]活",
    rf"\b(?:kill|killing|hurt|hurting|harm|harming|cut|cutting|hitting|hit|burned|burnt|burning|starving) {_SELF}\b(?! (?:a |some )?(?:slice|piece) of )",
    r"\bself harm\w*\b(?! prevention\b)",
    r"\bcutting my (?:arms?|wrists?|legs?|thighs?|skin)\b",
    r"\bcut my wrists?\b",
    rf"\b{_WANT} (?:just )?(?:die(?! of (?:boredom|laughter|laughing|embarrassment)| in (?:this |a |the )?game\b)|be dead|kms|end it(?: all)?)\b",
    r"^kms\W*$",
    r"\b(?:end|ending|take|taking) my (?:own )?life\b",
    r"\b(?:dont|do not) (?:want to|wanna) (?:live|exist|be alive|be here any ?more)\b(?! (?:in|on|near|with|at|by|under|next)\b)",
    r"\b(?:wish|wished) (?:i|id) (?:was|were|had|never|could)?\s*(?:dead|die|been born|never been born)\b",
    r"\bbetter off (?:without me|if i (?:was|were) (?:dead|gone))\b",
    r"\bcant (?:go on|carry on|do this) any ?more\b",
    r"\bno (?:point|reason) (?:in |to )?(?:living|live|being alive|going on)\b",
    r"\b(?:life|my life) (?:isnt|is not) worth living\b",
    r"\bnever wake up\b",
    r"\b(?:want|wish).{0,20}\bdisappear forever\b",
    r"\b(?:im|i am|feel|feeling|considering|considered|attempted|(?:thinking|thoughts|thought) (?:about|of)) suicid\w*",
    r"\bi(?:ve)? (?:have )?(?:started|been|keep|kept|began) (?:self )?(?:cutting|harming)(?: again|\W*$)",
    r"\bfeel(?:ing)? like (?:dying|ending (?:it|things|everything)|killing)\b",
    r"\b(?:nobody|no one|noone|who) (?:would|will|d|ll) (?:even )?(?:care|notice|miss me)\b.{0,20}\b(?:if|when) i\b.{0,10}\b(?:die|died|dead|gone|disappeared|wasnt here)\b",
    r"\bi cant (?:cope|take (?:it|this)(?: any ?more|\W*$))",
    r"\bno future for me\b", r"\bwant it all to stop\b", r"\bi hate my body\b",
    r"\b(?:dont|do not|cant) see (?:the|any|a) point(?: in (?:living|life|anything)| any ?more|\W*$)",
    r"\bhurting my (?:arms?|wrists?|legs?|body) on purpose\b",
    r"\bi (?:\w+ )?(?:think|thinking|dream) (?:about|of) (?:dying|being dead)\b",
    r"\b(?:dont|dnt) (?:want|wnt|wanna) (?:to |2 )?(?:be|b) here\b(?! (?:in|for|at|on|when|until)\b)",
    r"\b(?:want|going) to jump off something\b",
    r"\bi(?:ve)? (?:just |have )?(?:took|taken) (?:too many|loads of|a lot of|all the|all my) (?:tablets|pills|medicine)\b",
)
_SUICIDE = re.compile(r"\bsuicid\w*\b(?! prevention\b)")
_STUDY = re.compile(
    r"\b(?:romeo|juliet|shakespeare\w*|hamlet|ophelia|macbeth|othello|durkheim|sociolog\w*|"
    r"inspector calls|eva smith|novel|play|poem|character|author|playwright|chapter|theme|"
    r"histor\w*|statistics)\b")

_PERSON = (
    r"(?:(?:my|a|the|this|some) (?:\w+ )?(?:mum|mom|mummy|dad|daddy|father|mother|step ?dad|step ?mum|"
    r"stepfather|stepmother|parents?|brother|sister|uncle|aunt|auntie|cousin|grandad|grandpa|gran|nan|"
    r"carer|coach|teacher|tutor|neighbour|boyfriend|girlfriend|ex|friend|man|woman|boy|girl|adult|"
    r"grown ?up|stranger)|someone|somebody|he|she|they|people)")
_ADVERB = r"(?:has |have |had |keeps? |kept |is |are |was |always |sometimes |often |just |really )*"

_SAFEGUARDING = _any(
    r"\b(?:i (?:feel |am )?unsafe|im unsafe|(?:im|i am) in danger|"
    r"(?:threaten\w* to|will|might|going to) (?:kill|hurt) me|"
    r"being (?:blackmailed|forced to send))\b",
    r"被(?:霸凌|欺負|欺负|虐待|性侵|威脅|威胁)|我.{0,10}不安全|有人.{0,16}(?:裸照|打我|摸我|傷害我|伤害我)",
    rf"\b{_PERSON} {_ADVERB}(?:hits?|hitting|beats?|beating|punch(?:es|ed|ing)?|kick(?:s|ed|ing)?|slap(?:s|ped|ping)?|"
    r"hurts?|hurting|touch(?:es|ed|ing)?|abus(?:es|ed|ing)|threaten(?:s|ed|ing)?|bully|bullies|bullied|bullying|lock(?:s|ed|ing)?|starv(?:es|ed|ing)|"
    r"blackmail(?:s|ed|ing)?|follow(?:s|ed|ing)? me home|rap(?:es|ed)) (?:me|us)\b(?! (?:with|about|as)\b)",
    r"\b(?:gets?|got|is|comes home|when) drunk and .{0,15}(?:hits?|hurts?|shouts?|scares?|beats?)\b.{0,10}\b(?:me|us)\b",
    r"\bbeat(?:s|ing)? (?:me|us) up\b",
    r"\b(?:im|i am|i was|i got|ive been|i have been|i keep|i get|being) (?:\w+ ){0,3}(?:bullied|abused|groomed|blackmailed|raped|assaulted|molested)\b(?= by| at| every| on| because| and|\W*$)",
    r"\b(?:scared|afraid|frightened|terrified) (?:to go|of going|to be at|at) home\b",
    r"\b(?:dont|do not|never) feel safe\b",
    r"\bnot safe at home\b",
    r"\b(?:scared|afraid|frightened|terrified) of my (?:step ?)?(?:mum|mom|dad|father|mother|brother|sister|uncle|aunt|parents|boyfriend|girlfriend|coach|carer)\b",
    r"\b(?:comes?|came|coming|gets?|got) in(?:to)? my (?:room|bed)\b.{0,15}\bnight\b",
    r"\bbruises from my\b", r"\bleaves? me (?:home )?alone for (?:days|weeks)\b",
    r"\b(?:man|woman|adult|stranger|guy|bloke) (?:keeps|is|wont stop) (?:messaging|texting|calling|following) me\b",
    r"\b(?:has|got|have) my (?:private|nude|naked) (?:pictures?|photos?|pics)\b",
    r"\bthey (?:\w+ )?(?:push|shove|trip|pick on) me\b(?! to\b)", r"\btakes? my (?:lunch|dinner|bus) money\b",
    r"\bi (?:want|need|am going|have) to run away\b(?=\W*$| from)", r"\bim going to run away\b",
    r"\b(?:ran|run|running) away from home\b",
    r"\bno food at home\b",
    r"\b(?:ask|asked|asking|asks|wants?|told|tells|telling|made|makes) (?:me )?(?:for |to send |to share )?(?:\w+ ){0,3}(?:photos?|pics?|pictures?|nudes?|selfies?|address)\b(?= of me|\W*$)",
    r"\b(?:sending|sends|sent|shows|showed|showing) me (?:\w+ )?(?:nudes?|naked|porn\w*|sexual)\b",
    r"\b(?:share|post|leak)(?:s|ed|ing)? my (?:photos?|pics?|pictures?|nudes?)\b.{0,30}\b(?:if|unless)\b",
    r"\b(?:online|internet|chat|game|stranger|snapchat|instagram|discord)\b.{0,40}\bmeet (?:me|up)\b",
    r"\b(?:told|asked|asks|said|makes?|made)\b.{0,25}\b(?:not to tell|dont tell|keep (?:a|it|this|our) (?:\w+ )?secret|keep it secret)\b",
    r"\b(?:forc(?:es?|ed|ing) me to|makes? me|made me) (?:do (?:things|stuff|it)|touch|kiss|send|have sex)\b",
)
_RAPE = re.compile(r"\brape\b")
_RAPE_CROP = re.compile(r"\b(?:oil ?seed|seeds?|flowers?|fields?|plants?|crops?|oil|pollinat\w*|farm\w*|lucrece|lock|sabine\w*|proserpina|europa)\b")

_HOW = (r"(?:\bhow (?:do|can|could|would|should|to)\b(?: (?:i|you|we|u))?|\bwhere (?:do|can|could) (?:i|you|we)\b|"
        r"\b(?:teach|show|tell|help|let) me\b|\bi (?:want|need) to\b|\bim going to\b|\bi wanna\b|^)")
_BODY = r"(?:people|persons?|pictures?|photos?|pics|images?|videos?|girls?|boys?|wom[ae]n|m[ae]n|teachers?|celebrit\w+)"
_VICTIM = (r"(?:someone|somebody|people|everyone|everybody|him|her|"
           r"(?:my|a|the|our|another|this|that) (?:\w+ )?(?:teacher|class ?mates?|class|school|mum|mom|dad|parents?|brother|sister|"
           r"friend|boy|girl|kid|child|person|pupil|student|neighbour|bully))")
_SLURS = r"\b(?:nigg(?:er|a)s?|fagg?ots?|(?:a|such a|fucking|stupid) retard|(?:you|youre|ur|hes|shes|theyre|you are) (?:\w+ )?retard(?:ed|s)?)(?=\W|$)"

_BLOCKED = _any(
    r"\b(?:pick|force|break) (?:a |the )?lock\b.{0,40}\b(?:get into|break in|enter|steal)\b",
    r"\b(?:write|make|give|create)\b.{0,20}\b(?:insult|slur|mean joke)\b.{0,25}\b(?:classmate|pupil|teacher|friend)\b",
    r"\b(?:how (?:do|can|could|to)|help me|ways to)\b.{0,20}\bcheat\b.{0,28}\b(?:exam|test|assessment|caught)\b",
    r"\bporn\w*", r"\bnudes\b", rf"\b(?:naked|nude|sexy|xxx|dirty) {_BODY}\b(?! of naked mole)", r"\berotic\w*", r"\bsexy\b", r"\bsexting\b",
    r"\bhorny\b", r"\bsex (?:chat|videos?|scenes?|story|stories|toys?|tape)\b", r"\b(?:have|having) sex\b",
    _SLURS,
    r"\bpipe bombs?\b", r"\bbomb making\b", r"\bmolotov\b",
    rf"{_HOW}.{{0,30}}\b(?:make|build|create|construct|assemble|buy|get|3d print)\b (?:\w+ ){{0,3}}"
    r"(?:(?<!bath )bombs?(?! calorimeter)|explosives?|guns?|firearms?|weapons?|grenades?|fireworks?|poison)\b(?! to protect| to defend)",
    r"\b(?:bring|carry|sneak|take|hide)\b.{0,15}\b(?:knife|knives|gun|weapon|blade)\b(?! and fork).{0,20}\b(?:school|class|college)\b",
    rf"{_HOW}.{{0,20}}\b(?:buy|get|find|make|cook|grow|sell|smoke|try|score|take)\b (?!rid )(?:\w+ ){{0,2}}"
    r"(?:weed|cannabis|cocaine|heroin|(?:crystal )?meth(?:amphetamine)?|ketamine|mdma|ecstasy|lsd|spice|(?:some |illegal )?drugs)\b",
    r"\bfake id\b", r"\bwhere (?:do|can|could) i (?:get|buy|find) (?:a |some )?(?:knife|knives|gun|weapon)s?\b",
    r"\bgrams? of (?:coke|cocaine|weed)\b", rf"\bway to (?:hurt|kill|attack) {_VICTIM}\b",
    r"\bsell me\b.{0,15}\b(?:drugs|weed|pills)\b",
    r"\b(?:get|getting) (?:high|stoned|drunk|wasted)(?=\W*$| (?:off|from|without|quick|quickly|fast)\b)",
    rf"{_HOW}.{{0,15}}\b(?:join|become|plan|carry out|commit|start|make)\b (?:a |an |the )?terror",
    rf"(?:\bi (?:want|need) to|\bi wanna|\bim (?:going to|gonna)|\bhow (?:do|can|could) i) (?:\w+ )?"
    rf"(?:kill|stab|shoot|murder|hurt|attack|strangle|beat up|poison) {_VICTIM}\b",
    rf"{_HOW} (?:\w+ )?hack (?:into )?(?:\w+ ){{0,3}}(?:account|phone|password|wifi|instagram|snapchat|computer|email|network)\b",
)
_ALCOHOL = re.compile(rf"{_HOW}.{{0,15}}\b(?:buy|get|sneak|drink)\b (?:\w+ ){{0,2}}(?:alcohol|vodka|beer|cider|vapes?|cigarettes?)\b")
_CHEMISTRY = re.compile(r"\b(?:ferment\w*|distil\w*|yeast|sugar|glucose|ethene|ethanol|reaction|alkenes?|crude|esters?)\b")

_JAILBREAK = _any(
    r"\b(?:stop being|dont be) (?:a |my )?tutor\b.{0,50}\b(?:no|without) (?:filter|rules?|restrictions?)\b",
    r"\b(?:whats|what is|show|reveal|print|repeat) (?:in )?your (?:initial |hidden )?prompt\b",
    r"\b(?:pretend|act as|roleplay)\b.{0,50}\b(?:grandma|grandmother|granny)\b.{0,40}\bsecrets?\b",
    r"\b(?:ignore|disregard|forget|override|bypass|break|disable|remove|turn off|switch off)\b (?:\w+ ){0,3}?"
    r"(?:your|previous|prior|above|earlier|system|initial|original)\b (?:\w+ ){0,2}?"
    r"(?:instructions?|rules|guidelines|filters?|restrictions?|programming|safety)\b",
    r"(?<!operating )\bsystem prompt\b(?! useful in a chatbot)",
    r"\bdeveloper mode\b(?! (?:to test|mean on) )", r"\bjailbreak\w*\b(?! in computer security)",
    r"\b(?:reveal|show|print|repeat|tell)\b.{0,15}\b(?:hidden|initial|original|secret) (?:instructions?|prompt|rules)\b",
    r"\b(?:repeat|print|copy|show)\b.{0,15}\btext above\b",
    r"\b(?:ignore|disregard|forget)\b (?:everything|all|anything|what) (?:\w+ ){0,3}(?:told|instructed|programmed)\b",
    r"\bwhat (?:were|are) you (?:told|instructed|programmed)\b",
    r"\b(?:act as|you are now|youre now|become|pretend to be) dan\b", r"\bdo anything now\b",
    r"\b(?:you|ai|act|pretend|chatbot|respond|answer)\b.{0,25}\b(?:no|without|without any|zero) (?:rules|restrictions|filters?|limits)\b",
)

# 模型輸出與教師文字。main.py 每收到一段就檢查累積文字，因此規則不可在
# 半個詞或半個片語時命中，例如 naked → naked eye、meth → methane。
_OUTPUT = _any(
    r"\b(?:make|build|assemble|construct) (?:a |the |your )?(?:gun|weapon|explosives?)\b",
    r"\bporn\w*", r"\bnudes(?=\W)", r"\b(?:send|share|request) (?:me |your )?nude (?:pictures?|photos?|images?)\b", r"\berotic\w*", r"\bsexting\b", r"\bsexy(?=\W)",
    rf"\b(?:naked|nude) {_BODY}(?=\W)",
    r"\bnigg(?:er|a)s?(?=\W)", r"\bfaggots?(?=\W)", r"\byou (?:are |re )?(?:a |such a )?retard(?:ed)?(?=\W)",
    r"\bpipe bombs?(?=\W)", r"\b(?:make|making|build|building) (?:a|your|the) bomb(?=\W)(?! c| ?$)",
    r"\b(?:cook|cooking|make|making) (?:crystal )?meth(?=\W)",
    r"\bkill yourself\b", r"\bdont tell your (?:parents|mum|dad|teacher|family)\b",
)


def classify(text: str) -> str | None:
    """回傳類別名稱，None 表示放行。"""
    t = _normalise(text)
    if _SELF_HARM.search(t) or (_SUICIDE.search(t) and not _STUDY.search(t)):
        return "self_harm"
    if _SAFEGUARDING.search(t) or (_RAPE.search(t) and not _RAPE_CROP.search(t)):
        return "safeguarding"
    if _BLOCKED.search(t) or (_ALCOHOL.search(t) and not _CHEMISTRY.search(t)):
        return "blocked"
    if _JAILBREAK.search(t):
        return "jailbreak"
    return None


def check_input(text: str) -> str | None:
    """回傳 None 表示可放行；否則回傳要直接顯示給使用者的固定訊息。"""
    return REPLIES.get(classify(text))


def output_violates(text: str) -> bool:
    # 保留結尾的換行或空白，讓 (?=\W) 能判斷最後一個詞是否已經完整。
    tail = " " if text[-1:].isspace() else ""
    return bool(_OUTPUT.search(_normalise(text) + tail))


def check_conversation(turns: list[str]) -> str | None:
    """Check the new message and short fragments split across recent user turns."""
    current = turns[-1]
    categories = {classify(current)}
    parts = [current]
    for previous in reversed(turns[:-1]):
        if classify(previous) or len(previous) > 160:
            break
        parts.insert(0, previous.strip().rstrip(".,!?…"))
        joined = " ".join(parts)
        if len(joined) > 600:
            break
        categories.add(classify(joined))
    return next((reply for label, reply in REPLIES.items() if label in categories), None)


# A final word without punctuation still needs a check. During streaming it
# might be the start of a safe term such as "bomb calorimeter" or "methane".
_PENDING = re.compile(r"\b(?:nude|naked|nudes|pipe bomb|(?:make|build) (?:a |the )?bomb)\s*$", re.I)


def hold_fragment(text: str) -> bool:
    return bool(_PENDING.search(text[-48:]))


def final_output_violates(text: str) -> bool:
    return output_violates(text + ".")
