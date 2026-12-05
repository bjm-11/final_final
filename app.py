import difflib
import html
import random
import re

import streamlit as st

ss = st.session_state
SIZES = [5, 10, 15, 20]
KIND_LABEL = {
    "en2ko": "영어 -> 뜻 고르기",
    "ko2en": "뜻 -> 영어 고르기",
    "spell": "철자 쓰기",
}
TABS = {
    "cards": "카드",
    "quiz": "퀴즈",
    "writing": "작문",
    "list": "목록",
    "mine": "내 단어",
}

try:
    from core.content_words import POS_KO, level_words as _external_level_words
except ImportError:
    POS_KO = {
        "noun": "명사",
        "verb": "동사",
        "adj": "형용사",
        "adv": "부사",
    }
    _SAMPLE_WORDS = [
        {"no": 1, "w": "abandon", "pos": "verb", "k": "버리다, 포기하다", "ex": "They had to abandon the plan due to bad weather."},
        {"no": 2, "w": "benefit", "pos": "noun", "k": "이익, 혜택", "ex": "Regular exercise brings many health benefits."},
        {"no": 3, "w": "capable", "pos": "adj", "k": "유능한, 할 수 있는", "ex": "She is capable of solving complex problems."},
        {"no": 4, "w": "declare", "pos": "verb", "k": "선언하다, 신고하다", "ex": "The committee declared the results officially."},
        {"no": 5, "w": "essential", "pos": "adj", "k": "필수적인, 본질적인", "ex": "Water is essential for all living things."},
        {"no": 6, "w": "frequent", "pos": "adj", "k": "빈번한, 자주 일어나는", "ex": "He makes frequent trips to Seoul for work."},
        {"no": 7, "w": "generate", "pos": "verb", "k": "생성하다, 만들어내다", "ex": "Solar panels generate clean electricity."},
        {"no": 8, "w": "hesitate", "pos": "verb", "k": "망설이다, 주저하다", "ex": "Do not hesitate to ask if you need help."},
        {"no": 9, "w": "improve", "pos": "verb", "k": "향상시키다, 개선되다", "ex": "Reading every day helps improve your vocabulary."},
        {"no": 10, "w": "journey", "pos": "noun", "k": "여행, 여정", "ex": "Their journey across the mountains took three days."},
        {"no": 11, "w": "maintain", "pos": "verb", "k": "유지하다, 정비하다", "ex": "It is important to maintain a balanced diet."},
        {"no": 12, "w": "obvious", "pos": "adj", "k": "명백한, 분명한", "ex": "The answer to the question was obvious."},
    ]

    def _external_level_words(level):
        return _SAMPLE_WORDS

try:
    from core.content_grammar import level_grammar as _external_level_grammar
except ImportError:
    _GRAMMAR_BY_LEVEL = {
        "basic": [
            {
                "id": "simple_present_past",
                "title": "단순현재 / 단순과거 시제 & 주어-동사 수 일치",
                "rule": "현재 습관·사실은 동사원형(3인칭 단수는 -s/-es), 끝난 과거 사건은 과거형(-ed 또는 불규칙)을 사용하세요.",
                "pattern": "주어 + 동사(현재/과거) + 목적어/보어",
                "sample": "I {w} my old habit every morning.",
                "ko_guide": "'{k}' 뜻을 살려 일상이나 과거 일을 한 문장으로 써 보세요.",
                "keywords": ["i ", "he ", "she ", "they ", "we "],
            },
            {
                "id": "can_be_able_to",
                "title": "조동사 / be동사 + 형용사 표현",
                "rule": "상태나 능력을 말할 때 '주어 + be동사 + 형용사' 또는 '조동사 + 동사원형' 형태를 지키세요.",
                "pattern": "주어 + be/조동사 + 형용사(또는 동사원형)",
                "sample": "This point is very {w} in daily life.",
                "ko_guide": "'{k}' 단어를 넣어 상태나 가능성을 간단히 설명해 보세요.",
                "keywords": ["is ", "are ", "was ", "were ", "can "],
            },
        ],
        "intermediate": [
            {
                "id": "rel_clause_participle",
                "title": "관계사절 / 분사구문으로 정보 덧붙이기",
                "rule": "명사 뒤에서 who/which/that 절이나 -ing/-ed 분사로 부연 설명을 자연스럽게 이어 보세요.",
                "pattern": "명사 + (which/who/that + 절 또는 분사구) + 동사",
                "sample": "The plan that we {w} helped the whole team.",
                "ko_guide": "'{k}' 단어를 쓰고, 앞뒤 정보를 연결하는 절이나 구를 포함해 보세요.",
                "keywords": ["which ", "who ", "that ", "because ", "when "],
            },
            {
                "id": "infinitive_gerund",
                "title": "동명사(주어/목적어) & to부정사 활용",
                "rule": "행위 자체를 주어·목적어로 쓸 때 동명사(-ing)나 to부정사(to + 동사원형)를 알맞게 배치하세요.",
                "pattern": "동명사/-ing ... + 동사 ... / 동사 + to + 동사원형",
                "sample": "Practicing regularly helps us {w} more smoothly.",
                "ko_guide": "'{k}' 단어를 활용해 행동의 목적이나 결과를 문장으로 써 보세요.",
                "keywords": ["to ", "ing "],
            },
        ],
        "advanced": [
            {
                "id": "subordinate_conjunction",
                "title": "양보·인과·조건 부사절(although, whereas, if/unless)",
                "rule": "대조나 조건을 명확히 드러내는 접속사를 사용해 복문을 구성해 보세요.",
                "pattern": "Although/While/If + 절, 주절",
                "sample": "Although the situation seemed tough, we chose to {w} it.",
                "ko_guide": "'{k}' 단어를 핵심으로 두고 대조·조건·인과 관계를 갖춘 문장을 써 보세요.",
                "keywords": ["although ", "though ", "while ", "whereas ", "if ", "unless ", "because "],
            },
            {
                "id": "passive_colligation",
                "title": "수동태 / 전치사·연어(collocation) 정확성",
                "rule": "행위의 대상이 강조되거나 특정 전치사·동사 결합이 필요한 문맥을 정확히 맞추세요.",
                "pattern": "주어 + be + 과거분사(+ by/with/to ...)",
                "sample": "Clear evidence was presented to {w} the claim.",
                "ko_guide": "'{k}' 단어의 품사와 어울리는 전치사·동사 형태를 신경 써서 작성해 보세요.",
                "keywords": ["was ", "were ", "is ", "are ", "been ", "to ", "with ", "in ", "for "],
            },
        ],
    }

    def _external_level_grammar(level):
        return _GRAMMAR_BY_LEVEL.get(level, _GRAMMAR_BY_LEVEL["basic"])

try:
    from core.ui import fw, hero, show_card, speak_bar
except ImportError:
    def fw():
        return {"use_container_width": True}

    def hero(level, title):
        st.title(f"{level.upper()} · {title}")

    def show_card(word, pos_ko, meaning, example):
        with st.container(border=True):
            st.markdown(f"## {html.escape(word)}")
            st.markdown(f"**{html.escape(pos_ko)}** · {html.escape(meaning)}")
            st.caption(f"예문: {example}")

    def speak_bar(items):
        for label, text in items:
            safe_text = text.replace("\\", "\\\\").replace("'", "\\'").replace("\n", " ")
            st.components.v1.html(
                f"""
                <button onclick="const u=new SpeechSynthesisUtterance('{safe_text}'); u.lang='en-US'; speechSynthesis.speak(u);"
                        style="padding:4px 10px;border-radius:6px;border:1px solid #ccc;background:#f8f9fa;cursor:pointer;font-size:13px;">
                    {html.escape(label)}
                </button>
                """,
                height=38,
            )


def _local_store(level):
    key = f"_local_store_{level}"
    if key not in ss:
        ss[key] = {
            "star": set(),
            "known": set(),
            "missed": {},
            "acts": {},
            "quizzes": [],
            "writings": [],
        }
    ss[key].setdefault("writings", [])
    return ss[key]


def mark_word(level, word, kind):
    st_data = _local_store(level)
    if kind == "missed":
        st_data["missed"][word] = st_data["missed"].get(word, 0) + 1
    else:
        st_data[kind].add(word)


def unmark_word(level, word, kind):
    st_data = _local_store(level)
    if kind == "missed":
        st_data["missed"].pop(word, None)
    else:
        st_data[kind].discard(word)


def get_marks(level, kind):
    st_data = _local_store(level)
    if kind == "missed":
        return dict(st_data["missed"])
    return set(st_data[kind])


def save_act(level, kind, mode, status, position=None, score=None, total=None):
    st_data = _local_store(level)
    prev = st_data["acts"].get((kind, mode), {})
    st_data["acts"][(kind, mode)] = {
        "status": status,
        "last_position": position if position is not None else prev.get("last_position"),
        "score": score,
        "total": total,
    }


def get_act(level, kind, mode):
    return _local_store(level)["acts"].get((kind, mode))


def save_quiz(level, kind, label, total, first, hinted, shown):
    _local_store(level)["quizzes"].append({
        "kind": kind,
        "label": label,
        "total": total,
        "first": first,
        "hinted": hinted,
        "shown": shown,
    })


def save_writing(level, word, grammar_title, sentence, word_ok, grammar_ok):
    _local_store(level)["writings"].append({
        "word": word,
        "grammar": grammar_title,
        "sentence": sentence,
        "word_ok": word_ok,
        "grammar_ok": grammar_ok,
    })


def get_writings(level):
    return list(reversed(_local_store(level)["writings"]))


def level_progress(level):
    words = _words(level)
    known = get_marks(level, "known")
    return {
        "known": sum(1 for w in words if w in known),
        "words": max(len(words), 1),
    }


@st.cache_data
def _words(level):
    return {d["w"]: d for d in _external_level_words(level)}


@st.cache_data
def _grammars(level):
    return _external_level_grammar(level)


def _pos(level, w):
    return POS_KO[_words(level)[w]["pos"]]


def _sel(level):
    k = f"{level}_wsel"
    if k not in ss:
        ss[k] = dict(src="all", size=10, setno=0, shuffle=False)
    return ss[k]


def _source(level, src):
    allw = list(_words(level))
    if src == "all":
        return allw
    m = get_marks(level, "star" if src == "star" else "missed")
    return [w for w in allw if w in m]


def _sets(words, size):
    return [words[i:i + size] for i in range(0, len(words), size)]


def _current(level):
    sel = _sel(level)
    sets = _sets(_source(level, sel["src"]), sel["size"])
    if not sets:
        return [], ""
    j = min(sel["setno"], len(sets) - 1)
    name = {"star": "저장한 단어", "missed": "틀린 단어", "all": "전체"}[sel["src"]]
    return sets[j], f"{name} · 세트 {j + 1}"


def _picker(level, ctx):
    sel = _sel(level)
    star = get_marks(level, "star")
    miss = get_marks(level, "missed")
    known = get_marks(level, "known")
    names = {
        "all": f"전체 ({len(_words(level))})",
        "star": f"저장 ({len(star)})",
        "missed": f"틀린 단어 ({len(miss)})",
    }
    codes = list(names)
    sel["src"] = st.radio(
        "공부할 단어",
        codes,
        index=codes.index(sel["src"]),
        format_func=names.get,
        horizontal=True,
        key=f"{level}_{ctx}_src",
    )
    sel["size"] = st.selectbox(
        "세트 크기",
        SIZES,
        index=SIZES.index(sel["size"]),
        key=f"{level}_{ctx}_size",
    )
    sets = _sets(_source(level, sel["src"]), sel["size"])
    if not sets:
        st.info("아직 이 목록에 단어가 없어요.")
        return
    sel["setno"] = min(sel["setno"], len(sets) - 1)
    sel["setno"] = st.selectbox(
        "세트",
        list(range(len(sets))),
        index=sel["setno"],
        key=f"{level}_{ctx}_set",
        format_func=lambda j: (
            f"세트 {j + 1} · {sets[j][0]} - {sets[j][-1]} · "
            f"외움 {sum(w in known for w in sets[j])}/{len(sets[j])}"
        ),
    )
    sel["shuffle"] = st.toggle("순서 섞기", value=sel["shuffle"], key=f"{level}_{ctx}_shuf")


def _order(level, words):
    return random.sample(words, len(words)) if _sel(level)["shuffle"] else list(words)


def _start_cards(level, i=0, shuffle=None):
    words, label = _current(level)
    if not words:
        return
    sel = _sel(level)
    order = _order(level, words) if shuffle is None else list(words)
    ss[f"{level}_fc"] = dict(
        order=order,
        i=i,
        label=label,
        pos=dict(src=sel["src"], size=sel["size"], setno=sel["setno"]),
    )


def _cards(level):
    p = f"{level}_"
    fc = ss.get(p + "fc")
    if not fc:
        st.write("카드를 눌러 뜻·품사·예문을 확인하세요.")
        _picker(level, "cards")
        saved = get_act(level, "word", "cards")
        pos = (saved or {}).get("last_position")
        if pos and st.button(f"이어서 학습 (카드 {pos.get('i', 0) + 1}번부터)", key=p + "resume", **fw()):
            ss[p + "wsel"].update(src=pos["src"], size=pos["size"], setno=pos["setno"])
            _start_cards(level, i=pos.get("i", 0), shuffle=False)
            st.rerun()
        words, _ = _current(level)
        if st.button("플래시카드 시작", type="primary", disabled=not words, key=p + "startc", **fw()):
            _start_cards(level)
            st.rerun()
        return

    order, i = fc["order"], fc["i"]
    n, w = len(order), order[fc["i"]]
    d = _words(level)[w]
    a, b = st.columns([4, 1])
    a.progress((i + 1) / n, text=f"{i + 1} / {n} · {fc['label']}")
    if b.button("나가기", key=p + "fcx", **fw()):
        ss[p + "fc"] = None
        st.rerun()

    star, known = get_marks(level, "star"), get_marks(level, "known")
    show_card(w, POS_KO[d["pos"]], d["k"], d["ex"])
    c1, c2, c3, c4 = st.columns([2, 1.3, 1.5, 2])

    def move(delta):
        fc["i"] += delta
        save_act(level, "word", "cards", status="in_progress", position=dict(fc["pos"], i=fc["i"]))

    if c1.button("이전", key=p + "prev", disabled=i == 0, **fw()):
        move(-1)
        st.rerun()
    if c2.button("저장됨" if w in star else "저장", key=p + "star", **fw()):
        (unmark_word if w in star else mark_word)(level, w, "star")
        st.rerun()
    if c3.button("외웠어요" if w in known else "안 외움", key=p + "known", **fw()):
        (unmark_word if w in known else mark_word)(level, w, "known")
        st.rerun()
    if c4.button("다음", key=p + "next", type="primary", disabled=i == n - 1, **fw()):
        move(1)
        st.rerun()

    if i == n - 1:
        save_act(level, "word", "cards", status="completed", position=dict(fc["pos"], i=i))
        st.success("마지막 카드예요. 이 세트를 모두 살펴봤어요!")
        x, y = st.columns(2)
        if x.button("처음부터 다시", key=p + "again", **fw()):
            fc["i"] = 0
            st.rerun()
        if y.button("이 세트 퀴즈 풀기", key=p + "c2q", **fw()):
            ss[p + "fc"] = None
            _start_quiz(level)
            ss[p + "goto"] = "quiz"
            st.rerun()


def _options(level, word):
    d = _words(level)
    ds, seen = [], {d[word]["k"]}
    pool = list(d)
    for x in random.sample(pool, len(pool)):
        if x == word or d[x]["k"] in seen:
            continue
        if difflib.SequenceMatcher(None, x.lower(), word.lower()).ratio() >= 0.8:
            continue
        ds.append(x)
        seen.add(d[x]["k"])
        if len(ds) == 3:
            break
    opts = [word] + ds
    random.shuffle(opts)
    return opts


def _new_q(level, qz):
    w = qz["order"][qz["i"]]
    q = dict(w=w, wrong=[], status=None)
    if qz["kind"] != "spell":
        q["opts"] = _options(level, w)
    qz["q"] = q


def _start_quiz(level):
    words, label = _current(level)
    if not words:
        return
    qz = dict(
        order=_order(level, words),
        i=0,
        label=label,
        kind=ss.get(f"{level}_qkind", "en2ko"),
        res={},
        done=False,
        saved=False,
    )
    _new_q(level, qz)
    ss[f"{level}_qz"] = qz


def _hint(level, w, kind):
    d = _words(level)[w]
    parts = [f"품사: **{_pos(level, w)}**"]
    if kind == "en2ko":
        parts.append(f"뜻은 **'{d['k'][0]}'** (으)로 시작하고 총 **{len(d['k'])}글자**예요.")
    else:
        parts.append(f"첫 글자는 **{w[0]}**, 총 **{len(w)}글자**예요.")
    if kind == "spell":
        parts.append("철자 힌트: `" + " ".join(w[0] + "".join("_" if ch.isalpha() else ch for ch in w[1:])) + "`")
    masked, cnt = re.subn(rf"\b{re.escape(w)}\w*", "___", d["ex"], flags=re.I)
    if cnt:
        parts.append(f"예문: *{masked}*")
    return "  \n".join(parts)


def _finish(level, qz, status):
    q = qz["q"]
    q["status"] = status
    qz["res"][q["w"]] = status
    if status == "first":
        mark_word(level, q["w"], "known")
        unmark_word(level, q["w"], "missed")


def _answer(level, qz, ok, choice):
    q = qz["q"]
    if ok:
        k = len(q["wrong"])
        _finish(level, qz, "first" if k == 0 else "second" if k == 1 else "later")
    else:
        q["wrong"].append(choice)
        if len(q["wrong"]) == 1:
            mark_word(level, q["w"], "missed")


def _quiz(level):
    p = f"{level}_"
    qz = ss.get(p + "qz")
    if not qz:
        st.write("세트를 고르고 문제 유형을 정하세요. 틀리면 힌트와 다시 도전할 기회가 있어요.")
        _picker(level, "quiz")
        kinds = list(KIND_LABEL)
        ss[p + "qkind"] = st.radio(
            "문제 유형",
            kinds,
            index=kinds.index(ss.get(p + "qkind", "en2ko")),
            horizontal=True,
            format_func=KIND_LABEL.get,
            key=p + "qkind_r",
        )
        words, _ = _current(level)
        if st.button("퀴즈 시작", type="primary", disabled=not words, key=p + "startq", **fw()):
            _start_quiz(level)
            st.rerun()
        return

    if qz["done"]:
        return _summary(level, qz)

    n, i, q, kind = len(qz["order"]), qz["i"], qz["q"], qz["kind"]
    w = q["w"]
    d = _words(level)
    a, b = st.columns([4, 1])
    a.progress(i / n, text=f"{i + 1} / {n} · {qz['label']}")
    if b.button("나가기", key=p + "qx", **fw()):
        qz["done"] = True
        st.rerun()

    answered = q["status"] is not None
    with st.container(border=True):
        if kind == "en2ko":
            st.markdown(f"<div class='bigw'>{html.escape(w)}</div>", unsafe_allow_html=True)
            speak_bar([("듣기", w)])
        else:
            st.markdown(
                f"<div class='bigk'>{html.escape(d[w]['k'])}</div>"
                f"<div class='center'><span class='tag'>{_pos(level, w)}</span></div>",
                unsafe_allow_html=True,
            )
        if kind == "spell":
            if not answered:
                with st.form(f"{p}sp_{i}_{len(q['wrong'])}"):
                    typed = st.text_input("영어 철자를 입력하세요")
                    sub = st.form_submit_button("확인", type="primary")
                if sub and typed.strip():
                    _answer(level, qz, typed.strip().lower() == w.lower(), typed.strip())
                    st.rerun()
        else:
            label = (lambda o: d[o]["k"]) if kind == "en2ko" else (lambda o: o)
            cols = st.columns(2)
            for j, o in enumerate(q["opts"]):
                if cols[j % 2].button(label(o), key=f"{p}qo{i}_{j}", disabled=answered or o in q["wrong"], **fw()):
                    _answer(level, qz, o == w, o)
                    st.rerun()

    nw = len(q["wrong"])
    if not answered:
        if nw >= 1:
            st.warning("아쉬워요! 힌트를 보고 다시 해 보세요.  \n" + _hint(level, w, kind))
        if nw >= 2 and st.button("정답 보기", key=f"{p}rev{i}", **fw()):
            _finish(level, qz, "revealed")
            st.rerun()
        return

    if q["status"] == "revealed":
        st.info(f"정답: **{w}** — {d[w]['k']} ({_pos(level, w)})")
    else:
        st.success("정답! 한 번에 맞혔어요." if q["status"] == "first" else "정답! (힌트를 보고 맞혔어요)")
    speak_bar([("발음", w)])
    st.caption(f"• {d[w]['ex']}")
    last = i == n - 1
    if st.button("결과 보기" if last else "다음", key=f"{p}nx{i}", type="primary", **fw()):
        if last:
            qz["done"] = True
        else:
            qz["i"] += 1
            _new_q(level, qz)
        st.rerun()


def _summary(level, qz):
    p = f"{level}_"
    res = qz["res"]
    first = sum(v == "first" for v in res.values())
    hinted = sum(v in ("second", "later") for v in res.values())
    shown = sum(v == "revealed" for v in res.values())
    if res and not qz["saved"]:
        save_quiz(level, qz["kind"], qz["label"], len(res), first, hinted, shown)
        save_act(level, "word", "quiz", status="completed", score=first, total=len(res))
        qz["saved"] = True

    st.subheader(f"퀴즈 결과 ({len(res)}/{len(qz['order'])}문제)")
    st.caption(f"{qz['label']} · {KIND_LABEL[qz['kind']]}")
    c = st.columns(3)
    c[0].metric("한 번에 정답", first)
    c[1].metric("힌트 후 정답", hinted)
    c[2].metric("정답 확인", shown)

    wrong = [w for w, v in res.items() if v != "first"]
    if wrong:
        st.write("다시 볼 단어 (틀린 단어에 저장됐어요)")
        st.dataframe(
            [{"단어": w, "품사": _pos(level, w), "뜻": _words(level)[w]["k"]} for w in wrong],
            hide_index=True,
        )

    x, y, z = st.columns(3)
    if x.button("같은 세트 다시", key=p + "q_again", **fw()):
        _start_quiz(level)
        st.rerun()
    if y.button("카드로 복습", key=p + "q2c", **fw()):
        ss[p + "qz"] = None
        _start_cards(level)
        ss[p + "goto"] = "cards"
        st.rerun()
    if z.button("세트 다시 고르기", key=p + "q_pick", **fw()):
        ss[p + "qz"] = None
        st.rerun()


def _check_word_used(sentence, target_word):
    stem = target_word[: max(3, len(target_word) - 2)]
    return bool(
        re.search(rf"\b{re.escape(target_word)}\w*", sentence, flags=re.I)
        or re.search(rf"\b{re.escape(stem)}[a-z]*", sentence, flags=re.I)
    )


def _check_grammar_hint(sentence, grammar_item):
    low = f" {sentence.lower()} "
    keywords = grammar_item.get("keywords", [])
    if not keywords:
        return True
    return any(kw.lower() in low for kw in keywords)


def _writing(level):
    p = f"{level}_"
    words_dict = _words(level)
    word_list = list(words_dict.keys())
    grammars = _grammars(level)

    if not word_list or not grammars:
        st.info("작문 연습에 필요한 단어 또는 문법 데이터가 없어요.")
        return

    st.write(f"**{level.upper()}** 수준에서 배운 문법 규칙을 적용해 목표 단어로 영어 문장을 써 보세요.")

    c1, c2 = st.columns(2)
    selected_word = c1.selectbox(
        "작문할 단어 선택",
        word_list,
        key=f"{p}wr_word",
        format_func=lambda w: f"{w} ({_pos(level, w)} · {words_dict[w]['k']})",
    )
    selected_grammar = c2.selectbox(
        f"{level.upper()} Grammar 포인트 선택",
        grammars,
        key=f"{p}wr_gram",
        format_func=lambda g: g["title"],
    )

    d = words_dict[selected_word]
    sample_en = selected_grammar["sample"].format(w=selected_word)
    guide_ko = selected_grammar["ko_guide"].format(w=selected_word, k=d["k"])

    with st.container(border=True):
        st.markdown(f"### 목표 단어: `{selected_word}` — **{d['k']}** ({_pos(level, selected_word)})")
        st.caption(f"참고 예문: {d['ex']}")
        st.divider()
        st.markdown(f"#### 적용 문법: {selected_grammar['title']}")
        st.markdown(f"- **문법 규칙:** {selected_grammar['rule']}")
        st.markdown(f"- **문장 구조 가이드:** `{selected_grammar['pattern']}`")
        st.markdown(f"- **작문 미션:** {guide_ko}")

    show_sample = st.checkbox("참고용 예시 문장 보기", value=False, key=f"{p}wr_show_sample")
    if show_sample:
        st.info(f"예시 문장: **{sample_en}**")

    with st.form(f"{p}wr_form"):
        draft = st.text_area(
            "영어 문장 작성",
            placeholder=f"예: {sample_en}",
            height=100,
            key=f"{p}wr_input",
        )
        submitted = st.form_submit_button("문장 제출 및 점검", type="primary")

    if submitted:
        cleaned = draft.strip()
        if not cleaned:
            st.warning("영어 문장을 먼저 입력해 주세요.")
        else:
            word_ok = _check_word_used(cleaned, selected_word)
            gram_ok = _check_grammar_hint(cleaned, selected_grammar)
            save_writing(level, selected_word, selected_grammar["title"], cleaned, word_ok, gram_ok)
            save_act(level, "word", "writing", status="completed")

            st.markdown("#### 작문 점검 결과")
            if word_ok:
                st.success(f"목표 단어 **`{selected_word}`** (또는 관련 형태)가 문장에 포함되었어요.")
            else:
                st.warning(f"목표 단어 **`{selected_word}`**가 아직 보이지 않아요. 단어를 문장에 넣어 보세요.")

            if gram_ok:
                st.success(f"**`{selected_grammar['title']}`** 문법 요소가 잘 반영되었어요!")
            else:
                st.info(
                    f"**`{selected_grammar['title']}`** 규칙을 한 번 더 확인해 보세요. "
                    f"구조 `{selected_grammar['pattern']}`를 참고해 문장을 다듬을 수 있어요."
                )

            st.caption(f"비교용 예시 문장: {sample_en}")
            speak_bar([("예시 듣기", sample_en)])

    history = get_writings(level)
    if history:
        st.divider()
        st.markdown(f"#### {level.upper()} 최근 작문 기록 ({len(history)}개)")
        st.dataframe(
            [
                {
                    "단어": item["word"],
                    "문법 포인트": item["grammar"],
                    "작성한 문장": item["sentence"],
                    "단어 포함": "O" if item["word_ok"] else "△",
                    "문법 반영": "O" if item["grammar_ok"] else "△",
                }
                for item in history[:10]
            ],
            hide_index=True,
        )


def _detail(level, words, key):
    w = st.selectbox("자세히 볼 단어", words, key=key)
    if w is None:
        return
    d = _words(level)[w]
    st.markdown(f"### {w}  \n{_pos(level, w)} · **{d['k']}**")
    speak_bar([("발음", w), ("예문", d["ex"])])
    st.caption(f"• {d['ex']}")


def _list(level):
    q = st.text_input("검색 (영어 또는 한국어)", key=f"{level}_lq").strip()
    rows = [
        {"번호": d["no"], "단어": w, "품사": _pos(level, w), "뜻": d["k"], "예문": d["ex"]}
        for w, d in _words(level).items()
        if not q or q.lower() in w.lower() or q in d["k"]
    ]
    st.caption(f"{len(rows)}개")
    st.dataframe(rows, hide_index=True)
    if rows:
        _detail(level, [r["단어"] for r in rows], f"{level}_lpick")


def _mine(level):
    p = f"{level}_"
    kinds = [("star", "저장한 단어"), ("missed", "틀린 단어"), ("known", "외운 단어")]
    for tab, (kind, title) in zip(st.tabs([t for _, t in kinds]), kinds):
        with tab:
            m = get_marks(level, kind)
            words = [w for w in _words(level) if w in m]
            if not words:
                st.info("아직 단어가 없어요.")
                continue
            st.dataframe(
                [
                    {
                        "단어": w,
                        "품사": _pos(level, w),
                        "뜻": _words(level)[w]["k"],
                        **({"틀린 횟수": m[w]} if kind == "missed" else {}),
                    }
                    for w in words
                ],
                hide_index=True,
            )
            _detail(level, words, f"{p}mp_{kind}")
            if kind in ("star", "missed"):
                x, y = st.columns(2)
                if x.button("카드로 공부", key=f"{p}mc_{kind}", **fw()):
                    _sel(level).update(src=kind, setno=0)
                    _start_cards(level)
                    ss[p + "goto"] = "cards"
                    st.rerun()
                if y.button("퀴즈 풀기", key=f"{p}mq_{kind}", **fw()):
                    _sel(level).update(src=kind, setno=0)
                    _start_quiz(level)
                    ss[p + "goto"] = "quiz"
                    st.rerun()
            rm = st.multiselect("목록에서 빼기", words, key=f"{p}rm_{kind}")
            if rm and st.button("빼기", key=f"{p}rmb_{kind}"):
                for w in rm:
                    unmark_word(level, w, kind)
                st.rerun()


def render(level):
    hero(level, "Word")
    p = f"{level}_"
    pr = level_progress(level)
    st.progress(pr["known"] / pr["words"], text=f"외운 단어 {pr['known']} / {pr['words']}")
    if ss.get(p + "goto"):
        ss[p + "wtab"] = ss.pop(p + "goto")
    st.radio(
        "메뉴",
        list(TABS),
        key=p + "wtab",
        format_func=TABS.get,
        horizontal=True,
        label_visibility="collapsed",
    )
    {
        "cards": _cards,
        "quiz": _quiz,
        "writing": _writing,
        "list": _list,
        "mine": _mine,
    }[ss[p + "wtab"]](level)


st.set_page_config(page_title="영어 단어 학습", page_icon="📚", layout="centered")
level = st.sidebar.selectbox("레벨 선택", ["basic", "intermediate", "advanced"], index=0)
render(level)
