
import difflib
import html
import random
import re

import streamlit as st
from supabase import create_client


# =========================================================
# 1. 기본 설정
# =========================================================

st.set_page_config(
    page_title="영어 단어 학습",
    page_icon="📚",
    layout="centered"
)

ss = st.session_state

SIZES = [5, 10, 15, 20]

KIND_LABEL = {
    "en2ko": "영어 → 뜻 고르기",
    "ko2en": "뜻 → 영어 고르기",
    "spell": "철자 쓰기",
}

TABS = {
    "cards": "카드",
    "quiz": "퀴즈",
    "writing": "작문",
    "list": "목록",
    "mine": "내 단어",
}


# =========================================================
# 2. Supabase 연결
# =========================================================

def get_supabase():
    """사용자별 Supabase 클라이언트 생성 및 세션 복원"""

    if "_sb_client" not in ss:
        url = st.secrets["SUPABASE_URL"]
        key = st.secrets["SUPABASE_KEY"]

        client = create_client(url, key)

        access = ss.get("_access_token")
        refresh = ss.get("_refresh_token")

        if access and refresh:
            try:
                client.auth.set_session(access, refresh)
            except Exception:
                ss.pop("_access_token", None)
                ss.pop("_refresh_token", None)
                ss.pop("_user", None)

        ss["_sb_client"] = client

    return ss["_sb_client"]


def sign_up(email, password):
    sb = get_supabase()
    return sb.auth.sign_up({
        "email": email,
        "password": password,
    })


def sign_in(email, password):
    sb = get_supabase()
    return sb.auth.sign_in_with_password({
        "email": email,
        "password": password,
    })


def sign_out():
    try:
        get_supabase().auth.sign_out()
    except Exception:
        pass

    for key in list(ss.keys()):
        if (
            key.startswith("_local_store_")
            or key.startswith("_loaded_")
            or key.startswith("_access_token")
            or key.startswith("_refresh_token")
            or key.startswith("_user")
            or key.startswith("_sb_")
            or key.endswith("_fc")
            or key.endswith("_qz")
            or key.endswith("_goto")
        ):
            ss.pop(key, None)

    st.rerun()


def login_page():
    """회원가입 및 로그인 화면"""

    st.title("📚 English Vocabulary")
    st.caption("나만의 영어 단어 학습 공간")

    login_tab, signup_tab = st.tabs([
        "로그인",
        "회원가입"
    ])

    with login_tab:
        st.subheader("로그인")

        with st.form("login_form"):
            email = st.text_input(
                "이메일",
                placeholder="example@email.com"
            )

            password = st.text_input(
                "비밀번호",
                type="password"
            )

            submitted = st.form_submit_button(
                "로그인",
                type="primary",
                use_container_width=True
            )

        if submitted:
            if not email or not password:
                st.warning("이메일과 비밀번호를 입력해 주세요.")
            else:
                try:
                    result = sign_in(email.strip(), password)

                    if result.session is None:
                        st.error("로그인 세션을 확인할 수 없습니다.")
                    else:
                        ss["_access_token"] = result.session.access_token
                        ss["_refresh_token"] = result.session.refresh_token
                        ss["_user"] = {
                            "id": result.user.id,
                            "email": result.user.email,
                        }

                        ss["_sb_client"] = get_supabase()

                        st.success("로그인 성공!")
                        st.rerun()

                except Exception as e:
                    st.error(f"로그인에 실패했습니다: {e}")

    with signup_tab:
        st.subheader("회원가입")

        with st.form("signup_form"):
            email = st.text_input(
                "이메일 주소",
                key="signup_email"
            )

            password = st.text_input(
                "비밀번호",
                type="password",
                key="signup_password"
            )

            password2 = st.text_input(
                "비밀번호 확인",
                type="password"
            )

            submitted = st.form_submit_button(
                "회원가입",
                type="primary",
                use_container_width=True
            )

        if submitted:
            if not email or not password:
                st.warning("모든 항목을 입력해 주세요.")

            elif password != password2:
                st.warning("비밀번호가 서로 다릅니다.")

            elif len(password) < 6:
                st.warning("비밀번호는 6자 이상 입력해 주세요.")

            else:
                try:
                    result = sign_up(email.strip(), password)

                    if result.session:
                        ss["_access_token"] = result.session.access_token
                        ss["_refresh_token"] = result.session.refresh_token
                        ss["_user"] = {
                            "id": result.user.id,
                            "email": result.user.email,
                        }

                        st.success("회원가입이 완료되었습니다!")
                        st.rerun()

                    else:
                        st.success(
                            "회원가입 요청이 완료되었습니다. "
                            "이메일 인증을 완료한 후 로그인해 주세요."
                        )

                except Exception as e:
                    st.error(f"회원가입에 실패했습니다: {e}")


# =========================================================
# 3. 단어 데이터
# =========================================================

POS_KO = {
    "noun": "명사",
    "verb": "동사",
    "adj": "형용사",
    "adv": "부사",
}

SAMPLE_WORDS = [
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


GRAMMAR_BY_LEVEL = {
    "basic": [
        {
            "id": "simple_present_past",
            "title": "단순현재 / 단순과거 시제 & 주어-동사 수 일치",
            "rule": "현재 습관·사실은 동사원형(3인칭 단수는 -s/-es), 끝난 과거 사건은 과거형을 사용하세요.",
            "pattern": "주어 + 동사(현재/과거) + 목적어/보어",
            "sample": "I {w} my old habit every morning.",
            "ko_guide": "'{k}' 뜻을 살려 일상이나 과거 일을 한 문장으로 써 보세요.",
            "keywords": ["i ", "he ", "she ", "they ", "we "],
        },
        {
            "id": "can_be_able_to",
            "title": "조동사 / be동사 + 형용사 표현",
            "rule": "상태나 능력을 말할 때 주어 + be동사 + 형용사 또는 조동사 + 동사원형 형태를 지키세요.",
            "pattern": "주어 + be/조동사 + 형용사 또는 동사원형",
            "sample": "This point is very {w} in daily life.",
            "ko_guide": "'{k}' 단어를 넣어 상태나 가능성을 간단히 설명해 보세요.",
            "keywords": ["is ", "are ", "was ", "were ", "can "],
        },
    ],

    "intermediate": [
        {
            "id": "rel_clause_participle",
            "title": "관계사절 / 분사구문으로 정보 덧붙이기",
            "rule": "명사 뒤에서 who/which/that 절이나 분사로 부연 설명을 자연스럽게 이어 보세요.",
            "pattern": "명사 + (which/who/that + 절 또는 분사구) + 동사",
            "sample": "The plan that we {w} helped the whole team.",
            "ko_guide": "'{k}' 단어를 쓰고 앞뒤 정보를 연결하는 절이나 구를 포함해 보세요.",
            "keywords": ["which ", "who ", "that ", "because ", "when "],
        },
        {
            "id": "infinitive_gerund",
            "title": "동명사(주어/목적어) & to부정사 활용",
            "rule": "행위 자체를 주어·목적어로 쓸 때 동명사(-ing)나 to부정사를 알맞게 배치하세요.",
            "pattern": "동명사/-ing ... + 동사 ... / 동사 + to + 동사원형",
            "sample": "Practicing regularly helps us {w} more smoothly.",
            "ko_guide": "'{k}' 단어를 활용해 행동의 목적이나 결과를 문장으로 써 보세요.",
            "keywords": ["to ", "ing "],
        },
    ],

    "advanced": [
        {
            "id": "subordinate_conjunction",
            "title": "양보·인과·조건 부사절",
            "rule": "대조나 조건을 명확히 드러내는 접속사를 사용해 복문을 구성해 보세요.",
            "pattern": "Although/While/If + 절, 주절",
            "sample": "Although the situation seemed tough, we chose to {w} it.",
            "ko_guide": "'{k}' 단어를 핵심으로 두고 대조·조건·인과 관계를 갖춘 문장을 써 보세요.",
            "keywords": ["although ", "though ", "while ", "whereas ", "if ", "unless ", "because "],
        },
        {
            "id": "passive_colligation",
            "title": "수동태 / 전치사·연어 정확성",
            "rule": "행위의 대상이 강조되거나 특정 전치사·동사 결합이 필요한 문맥을 정확히 맞추세요.",
            "pattern": "주어 + be + 과거분사(+ by/with/to ...)",
            "sample": "Clear evidence was presented to {w} the claim.",
            "ko_guide": "'{k}' 단어의 품사와 어울리는 전치사·동사 형태를 신경 써서 작성해 보세요.",
            "keywords": ["was ", "were ", "is ", "are ", "been ", "to ", "with ", "in ", "for "],
        },
    ],
}


def words(level):
    return {d["w"]: d for d in SAMPLE_WORDS}


def grammars(level):
    return GRAMMAR_BY_LEVEL.get(level, GRAMMAR_BY_LEVEL["basic"])


# =========================================================
# 4. Supabase 학습 데이터 저장
# =========================================================

def default_store():
    return {
        "star": set(),
        "known": set(),
        "missed": {},
        "acts": {},
        "quizzes": [],
        "writings": [],
    }


def encode_store(data):
    """Python 데이터를 JSONB로 변환"""

    acts = []

    for (kind, mode), value in data["acts"].items():
        acts.append({
            "kind": kind,
            "mode": mode,
            "value": value,
        })

    return {
        "star": list(data["star"]),
        "known": list(data["known"]),
        "missed": data["missed"],
        "acts": acts,
        "quizzes": data["quizzes"],
        "writings": data["writings"],
    }


def decode_store(progress):
    """Supabase JSONB 데이터를 Python 데이터로 복원"""

    data = default_store()

    if not progress:
        return data

    data["star"] = set(progress.get("star", []))
    data["known"] = set(progress.get("known", []))
    data["missed"] = progress.get("missed", {})

    for item in progress.get("acts", []):
        data["acts"][(item["kind"], item["mode"])] = item["value"]

    data["quizzes"] = progress.get("quizzes", [])
    data["writings"] = progress.get("writings", [])

    return data


def load_store(level):
    """학생의 레벨별 학습 데이터 불러오기"""

    key = f"_local_store_{level}"

    if key in ss:
        return ss[key]

    data = default_store()

    try:
        user_id = ss["_user"]["id"]

        result = (
            get_supabase()
            .table("student_progress")
            .select("progress")
            .eq("user_id", user_id)
            .eq("level", level)
            .execute()
        )

        if result.data:
            data = decode_store(result.data[0]["progress"])

    except Exception as e:
        st.error(f"학습 데이터를 불러오지 못했습니다: {e}")

    ss[key] = data
    return data


def persist_store(level):
    """현재 학생의 학습 데이터를 Supabase에 저장"""

    try:
        user_id = ss["_user"]["id"]
        data = load_store(level)

        payload = {
            "user_id": user_id,
            "level": level,
            "progress": encode_store(data),
        }

        (
            get_supabase()
            .table("student_progress")
            .upsert(
                payload,
                on_conflict="user_id,level"
            )
            .execute()
        )

        return True

    except Exception as e:
        st.error(f"학습 데이터 저장 실패: {e}")
        return False


# =========================================================
# 5. 학습 기록 관리
# =========================================================

def mark_word(level, word, kind):
    data = load_store(level)

    if kind == "missed":
        data["missed"][word] = data["missed"].get(word, 0) + 1
    else:
        data[kind].add(word)

    persist_store(level)


def unmark_word(level, word, kind):
    data = load_store(level)

    if kind == "missed":
        data["missed"].pop(word, None)
    else:
        data[kind].discard(word)

    persist_store(level)


def get_marks(level, kind):
    data = load_store(level)

    if kind == "missed":
        return dict(data["missed"])

    return set(data[kind])


def save_act(level, kind, mode, status, position=None, score=None, total=None):
    data = load_store(level)

    prev = data["acts"].get((kind, mode), {})

    data["acts"][(kind, mode)] = {
        "status": status,
        "last_position": (
            position if position is not None
            else prev.get("last_position")
        ),
        "score": score,
        "total": total,
    }

    persist_store(level)


def get_act(level, kind, mode):
    return load_store(level)["acts"].get((kind, mode))


def save_quiz(level, kind, label, total, first, hinted, shown):
    data = load_store(level)

    data["quizzes"].append({
        "kind": kind,
        "label": label,
        "total": total,
        "first": first,
        "hinted": hinted,
        "shown": shown,
    })

    persist_store(level)


def save_writing(level, word, grammar_title, sentence, word_ok, grammar_ok):
    data = load_store(level)

    data["writings"].append({
        "word": word,
        "grammar": grammar_title,
        "sentence": sentence,
        "word_ok": word_ok,
        "grammar_ok": grammar_ok,
    })

    persist_store(level)


def get_writings(level):
    return list(reversed(load_store(level)["writings"]))


def level_progress(level):
    all_words = words(level)
    known = get_marks(level, "known")

    return {
        "known": sum(1 for w in all_words if w in known),
        "words": max(len(all_words), 1),
    }


# =========================================================
# 6. 공통 함수
# =========================================================

def fw():
    return {"use_container_width": True}


def pos(level, word):
    return POS_KO[words(level)[word]["pos"]]


def selection(level):
    key = f"{level}_wsel"

    if key not in ss:
        ss[key] = {
            "src": "all",
            "size": 10,
            "setno": 0,
            "shuffle": False,
        }

    return ss[key]


def source(level, src):
    all_words = list(words(level))

    if src == "all":
        return all_words

    marks = get_marks(
        level,
        "star" if src == "star" else "missed"
    )

    return [w for w in all_words if w in marks]


def sets(word_list, size):
    return [
        word_list[i:i + size]
        for i in range(0, len(word_list), size)
    ]


def current(level):
    sel = selection(level)

    word_sets = sets(
        source(level, sel["src"]),
        sel["size"]
    )

    if not word_sets:
        return [], ""

    j = min(sel["setno"], len(word_sets) - 1)

    name = {
        "star": "저장한 단어",
        "missed": "틀린 단어",
        "all": "전체",
    }[sel["src"]]

    return word_sets[j], f"{name} · 세트 {j + 1}"


def picker(level, ctx):
    sel = selection(level)

    star = get_marks(level, "star")
    missed = get_marks(level, "missed")
    known = get_marks(level, "known")

    names = {
        "all": f"전체 ({len(words(level))})",
        "star": f"저장 ({len(star)})",
        "missed": f"틀린 단어 ({len(missed)})",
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

    word_sets = sets(
        source(level, sel["src"]),
        sel["size"]
    )

    if not word_sets:
        st.info("아직 이 목록에 단어가 없어요.")
        return

    sel["setno"] = min(sel["setno"], len(word_sets) - 1)

    sel["setno"] = st.selectbox(
        "세트",
        list(range(len(word_sets))),
        index=sel["setno"],
        key=f"{level}_{ctx}_set",
        format_func=lambda j: (
            f"세트 {j + 1} · "
            f"{word_sets[j][0]} - {word_sets[j][-1]} · "
            f"외움 {sum(w in known for w in word_sets[j])}/{len(word_sets[j])}"
        ),
    )

    sel["shuffle"] = st.toggle(
        "순서 섞기",
        value=sel["shuffle"],
        key=f"{level}_{ctx}_shuffle",
    )


def order_words(level, word_list):
    if selection(level)["shuffle"]:
        return random.sample(word_list, len(word_list))

    return list(word_list)


def show_card(word, meaning, example, part):
    with st.container(border=True):
        st.markdown(f"## {html.escape(word)}")
        st.markdown(f"**{part}** · {html.escape(meaning)}")
        st.caption(f"예문: {example}")


def speak_bar(items):
    for label, text in items:
        safe_text = (
            text.replace("\\", "\\\\")
            .replace("'", "\\'")
            .replace("\n", " ")
        )

        st.components.v1.html(
            f"""
            <button onclick="const u=new SpeechSynthesisUtterance('{safe_text}');
            u.lang='en-US';
            speechSynthesis.speak(u);"
            style="padding:5px 12px;border-radius:6px;
            border:1px solid #ccc;background:#f8f9fa;
            cursor:pointer;font-size:13px;">
            {html.escape(label)}
            </button>
            """,
            height=40,
        )


# =========================================================
# 7. 플래시카드
# =========================================================

def start_cards(level, i=0):
    word_list, label = current(level)

    if not word_list:
        return

    sel = selection(level)

    ss[f"{level}_fc"] = {
        "order": order_words(level, word_list),
        "i": i,
        "label": label,
        "pos": {
            "src": sel["src"],
            "size": sel["size"],
            "setno": sel["setno"],
        },
    }


def cards(level):
    p = f"{level}_"
    fc = ss.get(p + "fc")

    if not fc:
        st.write("카드를 눌러 뜻·품사·예문을 확인하세요.")

        picker(level, "cards")

        saved = get_act(level, "word", "cards")
        saved_pos = (saved or {}).get("last_position")

        if saved_pos and st.button(
            f"이어서 학습 (카드 {saved_pos.get('i', 0) + 1}번부터)",
            key=p + "resume",
            **fw()
        ):
            selection(level).update(
                src=saved_pos["src"],
                size=saved_pos["size"],
                setno=saved_pos["setno"],
            )

            start_cards(
                level,
                i=saved_pos.get("i", 0)
            )

            st.rerun()

        word_list, _ = current(level)

        if st.button(
            "플래시카드 시작",
            type="primary",
            disabled=not word_list,
            key=p + "start_cards",
            **fw()
        ):
            start_cards(level)
            st.rerun()

        return

    word_order = fc["order"]
    i = fc["i"]
    n = len(word_order)

    word = word_order[i]
    d = words(level)[word]

    a, b = st.columns([4, 1])

    a.progress(
        (i + 1) / n,
        text=f"{i + 1} / {n} · {fc['label']}"
    )

    if b.button("나가기", key=p + "fc_exit", **fw()):
        ss[p + "fc"] = None
        st.rerun()

    star = get_marks(level, "star")
    known = get_marks(level, "known")

    show_card(
        word,
        d["k"],
        d["ex"],
        POS_KO[d["pos"]]
    )

    speak_bar([
        ("발음 듣기", word),
        ("예문 듣기", d["ex"]),
    ])

    c1, c2, c3, c4 = st.columns([2, 1.3, 1.5, 2])

    def move(delta):
        fc["i"] += delta

        save_act(
            level,
            "word",
            "cards",
            status="in_progress",
            position=dict(fc["pos"], i=fc["i"])
        )

    if c1.button(
        "이전",
        key=p + "prev",
        disabled=i == 0,
        **fw()
    ):
        move(-1)
        st.rerun()

    if c2.button(
        "저장됨" if word in star else "저장",
        key=p + "star",
        **fw()
    ):
        if word in star:
            unmark_word(level, word, "star")
        else:
            mark_word(level, word, "star")

        st.rerun()

    if c3.button(
        "외웠어요" if word in known else "안 외움",
        key=p + "known",
        **fw()
    ):
        if word in known:
            unmark_word(level, word, "known")
        else:
            mark_word(level, word, "known")

        st.rerun()

    if c4.button(
        "다음",
        key=p + "next",
        type="primary",
        disabled=i == n - 1,
        **fw()
    ):
        move(1)
        st.rerun()

    if i == n - 1:
        save_act(
            level,
            "word",
            "cards",
            status="completed",
            position=dict(fc["pos"], i=i)
        )

        st.success("마지막 카드예요. 이 세트를 모두 살펴봤어요!")

        x, y = st.columns(2)

        if x.button("처음부터 다시", key=p + "again", **fw()):
            fc["i"] = 0
            st.rerun()

        if y.button("이 세트 퀴즈 풀기", key=p + "c2q", **fw()):
            ss[p + "fc"] = None
            start_quiz(level)
            ss[p + "goto"] = "quiz"
            st.rerun()


# =========================================================
# 8. 퀴즈
# =========================================================

def options(level, word):
    data = words(level)

    distractors = []
    seen = {data[word]["k"]}

    pool = list(data)

    for x in random.sample(pool, len(pool)):
        if x == word or data[x]["k"] in seen:
            continue

        if difflib.SequenceMatcher(
            None,
            x.lower(),
            word.lower()
        ).ratio() >= 0.8:
            continue

        distractors.append(x)
        seen.add(data[x]["k"])

        if len(distractors) == 3:
            break

    result = [word] + distractors
    random.shuffle(result)

    return result


def new_question(level, qz):
    word = qz["order"][qz["i"]]

    q = {
        "w": word,
        "wrong": [],
        "status": None,
    }

    if qz["kind"] != "spell":
        q["opts"] = options(level, word)

    qz["q"] = q


def start_quiz(level):
    word_list, label = current(level)

    if not word_list:
        return

    qz = {
        "order": order_words(level, word_list),
        "i": 0,
        "label": label,
        "kind": ss.get(f"{level}_qkind", "en2ko"),
        "res": {},
        "done": False,
        "saved": False,
    }

    new_question(level, qz)

    ss[f"{level}_qz"] = qz


def hint(level, word, kind):
    d = words(level)[word]

    parts = [
        f"품사: **{pos(level, word)}**"
    ]

    if kind == "en2ko":
        parts.append(
            f"뜻은 **'{d['k'][0]}'** (으)로 시작하고 "
            f"총 **{len(d['k'])}글자**예요."
        )
    else:
        parts.append(
            f"첫 글자는 **{word[0]}**, "
            f"총 **{len(word)}글자**예요."
        )

    if kind == "spell":
        masked = word[0] + "".join(
            "_" if ch.isalpha() else ch
            for ch in word[1:]
        )

        parts.append(f"철자 힌트: `{masked}`")

    masked_ex, count = re.subn(
        rf"\b{re.escape(word)}\w*",
        "___",
        d["ex"],
        flags=re.I
    )

    if count:
        parts.append(f"예문: *{masked_ex}*")

    return "  \n".join(parts)


def finish_question(level, qz, status):
    q = qz["q"]

    q["status"] = status
    qz["res"][q["w"]] = status

    if status == "first":
        mark_word(level, q["w"], "known")
        unmark_word(level, q["w"], "missed")


def answer_question(level, qz, ok, choice):
    q = qz["q"]

    if ok:
        wrong_count = len(q["wrong"])

        status = (
            "first" if wrong_count == 0
            else "second" if wrong_count == 1
            else "later"
        )

        finish_question(level, qz, status)

    else:
        q["wrong"].append(choice)

        if len(q["wrong"]) == 1:
            mark_word(level, q["w"], "missed")


def quiz(level):
    p = f"{level}_"
    qz = ss.get(p + "qz")

    if not qz:
        st.write(
            "세트를 고르고 문제 유형을 정하세요. "
            "틀리면 힌트와 다시 도전할 기회가 있어요."
        )

        picker(level, "quiz")

        kinds = list(KIND_LABEL)

        ss[p + "qkind"] = st.radio(
            "문제 유형",
            kinds,
            index=kinds.index(
                ss.get(p + "qkind", "en2ko")
            ),
            horizontal=True,
            format_func=KIND_LABEL.get,
            key=p + "qkind_radio",
        )

        word_list, _ = current(level)

        if st.button(
            "퀴즈 시작",
            type="primary",
            disabled=not word_list,
            key=p + "startq",
            **fw()
        ):
            start_quiz(level)
            st.rerun()

        return

    if qz["done"]:
        return summary(level, qz)

    n = len(qz["order"])
    i = qz["i"]
    q = qz["q"]
    kind = qz["kind"]
    word = q["w"]

    data = words(level)

    a, b = st.columns([4, 1])

    a.progress(
        i / n,
        text=f"{i + 1} / {n} · {qz['label']}"
    )

    if b.button("나가기", key=p + "qx", **fw()):
        qz["done"] = True
        st.rerun()

    answered = q["status"] is not None

    with st.container(border=True):

        if kind == "en2ko":
            st.markdown(
                f"<div style='font-size:32px;font-weight:bold;"
                f"text-align:center;padding:20px;'>"
                f"{html.escape(word)}</div>",
                unsafe_allow_html=True
            )

            speak_bar([("듣기", word)])

        else:
            st.markdown(
                f"<div style='font-size:27px;font-weight:bold;"
                f"text-align:center;padding:15px;'>"
                f"{html.escape(data[word]['k'])}</div>"
                f"<div style='text-align:center;'>"
                f"{pos(level, word)}</div>",
                unsafe_allow_html=True
            )

        if kind == "spell":

            if not answered:
                with st.form(f"{p}sp_{i}_{len(q['wrong'])}"):

                    typed = st.text_input(
                        "영어 철자를 입력하세요"
                    )

                    submitted = st.form_submit_button(
                        "확인",
                        type="primary"
                    )

                if submitted and typed.strip():
                    answer_question(
                        level,
                        qz,
                        typed.strip().lower() == word.lower(),
                        typed.strip()
                    )

                    st.rerun()

        else:
            label = (
                (lambda o: data[o]["k"])
                if kind == "en2ko"
                else (lambda o: o)
            )

            cols = st.columns(2)

            for j, option in enumerate(q["opts"]):

                if cols[j % 2].button(
                    label(option),
                    key=f"{p}qo{i}_{j}",
                    disabled=answered or option in q["wrong"],
                    **fw()
                ):
                    answer_question(
                        level,
                        qz,
                        option == word,
                        option
                    )

                    st.rerun()

    wrong_count = len(q["wrong"])

    if not answered:

        if wrong_count >= 1:
            st.warning(
                "아쉬워요! 힌트를 보고 다시 해 보세요.\n\n"
                + hint(level, word, kind)
            )

        if wrong_count >= 2:

            if st.button(
                "정답 보기",
                key=f"{p}reveal{i}",
                **fw()
            ):
                finish_question(level, qz, "revealed")
                st.rerun()

        return

    if q["status"] == "revealed":

        st.info(
            f"정답: **{word}** — "
            f"{data[word]['k']} ({pos(level, word)})"
        )

    else:

        st.success(
            "정답! 한 번에 맞혔어요."
            if q["status"] == "first"
            else "정답! (힌트를 보고 맞혔어요)"
        )

    speak_bar([("발음", word)])

    st.caption(f"• {data[word]['ex']}")

    last = i == n - 1

    if st.button(
        "결과 보기" if last else "다음",
        key=f"{p}nx{i}",
        type="primary",
        **fw()
    ):

        if last:
            qz["done"] = True

        else:
            qz["i"] += 1
            new_question(level, qz)

        st.rerun()


def summary(level, qz):
    p = f"{level}_"
    result = qz["res"]

    first = sum(v == "first" for v in result.values())

    hinted = sum(
        v in ("second", "later")
        for v in result.values()
    )

    shown = sum(
        v == "revealed"
        for v in result.values()
    )

    if result and not qz["saved"]:

        save_quiz(
            level,
            qz["kind"],
            qz["label"],
            len(result),
            first,
            hinted,
            shown
        )

        save_act(
            level,
            "word",
            "quiz",
            status="completed",
            score=first,
            total=len(result)
        )

        qz["saved"] = True

    st.subheader(
        f"퀴즈 결과 ({len(result)}/{len(qz['order'])}문제)"
    )

    st.caption(
        f"{qz['label']} · {KIND_LABEL[qz['kind']]}"
    )

    c = st.columns(3)

    c[0].metric("한 번에 정답", first)
    c[1].metric("힌트 후 정답", hinted)
    c[2].metric("정답 확인", shown)

    wrong = [
        w for w, v in result.items()
        if v != "first"
    ]

    if wrong:
        st.write("다시 볼 단어")

        st.dataframe(
            [
                {
                    "단어": w,
                    "품사": pos(level, w),
                    "뜻": words(level)[w]["k"],
                }
                for w in wrong
            ],
            hide_index=True
        )

    x, y, z = st.columns(3)

    if x.button("같은 세트 다시", key=p + "q_again", **fw()):
        start_quiz(level)
        st.rerun()

    if y.button("카드로 복습", key=p + "q2c", **fw()):
        ss[p + "qz"] = None
        start_cards(level)
        ss[p + "goto"] = "cards"
        st.rerun()

    if z.button("세트 다시 고르기", key=p + "q_pick", **fw()):
        ss[p + "qz"] = None
        st.rerun()


# =========================================================
# 9. 작문
# =========================================================

def check_word_used(sentence, target_word):
    stem = target_word[:max(3, len(target_word) - 2)]

    return bool(
        re.search(
            rf"\b{re.escape(target_word)}\w*",
            sentence,
            flags=re.I
        )
        or re.search(
            rf"\b{re.escape(stem)}[a-z]*",
            sentence,
            flags=re.I
        )
    )


def check_grammar_hint(sentence, grammar):
    low = f" {sentence.lower()} "

    keywords = grammar.get("keywords", [])

    if not keywords:
        return True

    return any(
        keyword.lower() in low
        for keyword in keywords
    )


def writing(level):
    p = f"{level}_"

    data = words(level)
    word_list = list(data.keys())
    grammar_list = grammars(level)

    if not word_list or not grammar_list:
        st.info("작문 연습에 필요한 데이터가 없어요.")
        return

    st.write(
        f"**{level.upper()}** 수준에서 배운 문법 규칙을 "
        "적용해 목표 단어로 영어 문장을 써 보세요."
    )

    c1, c2 = st.columns(2)

    selected_word = c1.selectbox(
        "작문할 단어 선택",
        word_list,
        key=f"{p}wr_word",
        format_func=lambda w: (
            f"{w} ({pos(level, w)} · {data[w]['k']})"
        )
    )

    selected_grammar = c2.selectbox(
        f"{level.upper()} Grammar 포인트 선택",
        grammar_list,
        key=f"{p}wr_grammar",
        format_func=lambda g: g["title"]
    )

    d = data[selected_word]

    sample = selected_grammar["sample"].format(
        w=selected_word
    )

    guide = selected_grammar["ko_guide"].format(
        w=selected_word,
        k=d["k"]
    )

    with st.container(border=True):

        st.markdown(
            f"### 목표 단어: `{selected_word}` — "
            f"**{d['k']}** ({pos(level, selected_word)})"
        )

        st.caption(f"참고 예문: {d['ex']}")

        st.divider()

        st.markdown(
            f"#### 적용 문법: {selected_grammar['title']}"
        )

        st.markdown(
            f"- **문법 규칙:** {selected_grammar['rule']}"
        )

        st.markdown(
            f"- **문장 구조 가이드:** `{selected_grammar['pattern']}`"
        )

        st.markdown(
            f"- **작문 미션:** {guide}"
        )

    show_sample = st.checkbox(
        "참고용 예시 문장 보기",
        value=False,
        key=f"{p}wr_show_sample"
    )

    if show_sample:
        st.info(f"예시 문장: **{sample}**")

    with st.form(f"{p}wr_form"):

        draft = st.text_area(
            "영어 문장 작성",
            placeholder=f"예: {sample}",
            height=100
        )

        submitted = st.form_submit_button(
            "문장 제출 및 점검",
            type="primary"
        )

    if submitted:

        cleaned = draft.strip()

        if not cleaned:
            st.warning("영어 문장을 먼저 입력해 주세요.")

        else:

            word_ok = check_word_used(
                cleaned,
                selected_word
            )

            grammar_ok = check_grammar_hint(
                cleaned,
                selected_grammar
            )

            save_writing(
                level,
                selected_word,
                selected_grammar["title"],
                cleaned,
                word_ok,
                grammar_ok
            )

            save_act(
                level,
                "word",
                "writing",
                status="completed"
            )

            st.markdown("#### 작문 점검 결과")

            if word_ok:
                st.success(
                    f"목표 단어 **{selected_word}** "
                    "가 문장에 포함되었어요."
                )
            else:
                st.warning(
                    f"목표 단어 **{selected_word}** "
                    "가 아직 보이지 않아요."
                )

            if grammar_ok:
                st.success(
                    f"**{selected_grammar['title']}** "
                    "문법 요소가 반영되었어요!"
                )
            else:
                st.info(
                    f"**{selected_grammar['title']}** "
                    "규칙을 다시 확인해 보세요."
                )

            st.caption(f"비교용 예시 문장: {sample}")

            speak_bar([("예시 듣기", sample)])

    history = get_writings(level)

    if history:

        st.divider()

        st.markdown(
            f"#### {level.upper()} 최근 작문 기록 "
            f"({len(history)}개)"
        )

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
            hide_index=True
        )


# =========================================================
# 10. 단어 목록
# =========================================================

def detail(level, word_list, key):
    word = st.selectbox(
        "자세히 볼 단어",
        word_list,
        key=key
    )

    if word is None:
        return

    d = words(level)[word]

    st.markdown(
        f"### {word}\n"
        f"{pos(level, word)} · **{d['k']}**"
    )

    speak_bar([
        ("발음", word),
        ("예문", d["ex"])
    ])

    st.caption(f"• {d['ex']}")


def word_list_page(level):
    q = st.text_input(
        "검색 (영어 또는 한국어)",
        key=f"{level}_list_search"
    ).strip()

    data = words(level)

    rows = [
        {
            "번호": d["no"],
            "단어": word,
            "품사": pos(level, word),
            "뜻": d["k"],
            "예문": d["ex"],
        }
        for word, d in data.items()
        if (
            not q
            or q.lower() in word.lower()
            or q in d["k"]
        )
    ]

    st.caption(f"{len(rows)}개")

    st.dataframe(
        rows,
        hide_index=True
    )

    if rows:
        detail(
            level,
            [r["단어"] for r in rows],
            f"{level}_list_pick"
        )


# =========================================================
# 11. 내 단어
# =========================================================

def mine(level):
    p = f"{level}_"

    kinds = [
        ("star", "저장한 단어"),
        ("missed", "틀린 단어"),
        ("known", "외운 단어"),
    ]

    tabs = st.tabs([
        title for _, title in kinds
    ])

    for tab, (kind, title) in zip(tabs, kinds):

        with tab:

            marks = get_marks(level, kind)

            word_list = [
                w for w in words(level)
                if w in marks
            ]

            if not word_list:
                st.info("아직 단어가 없어요.")
                continue

            st.dataframe(
                [
                    {
                        "단어": w,
                        "품사": pos(level, w),
                        "뜻": words(level)[w]["k"],
                        **(
                            {"틀린 횟수": marks[w]}
                            if kind == "missed"
                            else {}
                        ),
                    }
                    for w in word_list
                ],
                hide_index=True
            )

            detail(
                level,
                word_list,
                f"{p}mine_{kind}"
            )

            if kind in ("star", "missed"):

                x, y = st.columns(2)

                if x.button(
                    "카드로 공부",
                    key=f"{p}mine_cards_{kind}",
                    **fw()
                ):
                    selection(level).update(
                        src=kind,
                        setno=0
                    )

                    start_cards(level)

                    ss[p + "goto"] = "cards"

                    st.rerun()

                if y.button(
                    "퀴즈 풀기",
                    key=f"{p}mine_quiz_{kind}",
                    **fw()
                ):
                    selection(level).update(
                        src=kind,
                        setno=0
                    )

                    start_quiz(level)

                    ss[p + "goto"] = "quiz"

                    st.rerun()

            remove = st.multiselect(
                "목록에서 빼기",
                word_list,
                key=f"{p}remove_{kind}"
            )

            if remove and st.button(
                "빼기",
                key=f"{p}remove_btn_{kind}"
            ):

                for word in remove:
                    unmark_word(level, word, kind)

                st.rerun()


# =========================================================
# 12. 메인 화면
# =========================================================

def render(level):

    st.title(f"📚 {level.upper()} · Word")

    user = ss["_user"]

    st.sidebar.title("내 학습 계정")

    st.sidebar.write(
        f"👤 {user['email']}"
    )

    if st.sidebar.button(
        "로그아웃",
        use_container_width=True
    ):
        sign_out()

    st.sidebar.divider()

    st.sidebar.caption("학습 레벨")

    pr = level_progress(level)

    st.progress(
        pr["known"] / pr["words"],
        text=f"외운 단어 {pr['known']} / {pr['words']}"
    )

    p = f"{level}_"

    if ss.get(p + "goto"):
        ss[p + "wtab"] = ss.pop(p + "goto")

    st.radio(
        "메뉴",
        list(TABS),
        key=p + "wtab",
        format_func=TABS.get,
        horizontal=True,
        label_visibility="collapsed"
    )

    pages = {
        "cards": cards,
        "quiz": quiz,
        "writing": writing,
        "list": word_list_page,
        "mine": mine,
    }

    pages[ss[p + "wtab"]](level)


# =========================================================
# 13. 앱 실행
# =========================================================

def main():

    # Supabase 설정 확인
    try:
        get_supabase()

    except Exception as e:
        st.error(
            "Supabase 연결 설정을 확인해 주세요."
        )

        st.code(
            "SUPABASE_URL = '프로젝트 URL'\n"
            "SUPABASE_KEY = 'Publishable Key'"
        )

        st.caption(str(e))
        return

    # 로그인하지 않은 사용자
    if not ss.get("_user"):
        login_page()
        return

    # 로그인 사용자
    st.sidebar.selectbox(
        "레벨 선택",
        ["basic", "intermediate", "advanced"],
        index=0,
        key="current_level"
    )

    level = ss["current_level"]

    render(level)


if __name__ == "__main__":
    main()
