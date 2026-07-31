"""コミットメッセージ健康診断の採点エンジン。

入力（git log のテキスト）を Commit のリストへパースし、7 つのルールで
1 コミットずつ採点したうえで、リポジトリ全体の診断結果を組み立てる。
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

# ---------------------------------------------------------------- 定数定義

#: Conventional Commits で標準的に使われる type
CONVENTIONAL_TYPES = {
    "feat", "fix", "docs", "style", "refactor",
    "perf", "test", "build", "ci", "chore", "revert",
}

#: `type(scope)!: description` の形
CONVENTIONAL_RE = re.compile(
    r"^(?P<type>[a-zA-Z]+)(?:\((?P<scope>[^)]+)\))?(?P<bang>!)?:\s*(?P<desc>.+)$"
)

#: 件名がこれ「だけ」だと何をしたのか分からない語
VAGUE_SUBJECTS = {
    "wip", "fix", "fixed", "fixes", "update", "updated", "updates",
    "change", "changed", "changes", "misc", "tmp", "temp", "test",
    "asdf", "hoge", "aaa", "commit", "save", "done", "ok", "minor",
    "修正", "更新", "変更", "対応", "追加", "削除", "調整", "反映",
    "いろいろ", "とりあえず", "こまごま", "微修正", "ミス修正",
    "バグ修正", "その他", "作業中", "途中", "仮", "とりあえずコミット",
}

#: 1 コミットに複数の話題を詰め込んだ疑いを示す接続表現
MULTI_TOPIC_MARKERS = ("、", "，", ",", " and ", "および", "及び", "＆", " & ", "＋", " + ")

#: 「〜を追加し、〜を修正」のように動作が複数並ぶことを検出するための語
ACTION_WORDS = (
    "追加", "修正", "削除", "変更", "更新", "対応", "実装", "リファクタリング",
    "改善", "整理", "移行", "置き換え",
)

#: Issue / チケット参照の表記
ISSUE_RE = re.compile(
    r"(#\d+|\b[A-Z][A-Z0-9]+-\d+\b|\b(?:refs?|closes?|fixes|resolves)\b\s*[:#])",
    re.IGNORECASE,
)

#: 件名から type を推定するためのキーワード
TYPE_HINTS: list[tuple[str, tuple[str, ...]]] = [
    ("docs", ("readme", "ドキュメント", "docs", "コメント", "説明")),
    ("test", ("test", "テスト", "spec")),
    ("fix", ("fix", "bug", "修正", "不具合", "バグ", "対処", "直")),
    ("refactor", ("refactor", "リファクタ", "整理", "共通化")),
    ("perf", ("perf", "高速化", "パフォーマンス", "最適化")),
    ("build", ("docker", "build", "ビルド", "依存", "package")),
    ("ci", ("ci", "workflow", "actions", "パイプライン")),
    ("feat", ("add", "追加", "新規", "実装", "作成", "対応")),
]

GRADE_TABLE = [(90, "S"), (80, "A"), (70, "B"), (60, "C"), (0, "D")]


def display_width(text: str) -> int:
    """全角を 2、半角を 1 として数えた表示幅を返す。"""
    return sum(2 if unicodedata.east_asian_width(ch) in "WFA" else 1 for ch in text)


# ---------------------------------------------------------------- データ構造


@dataclass
class Commit:
    """1 件のコミットメッセージ。"""

    subject: str
    body: str = ""
    sha: str = ""
    author: str = ""
    raw: str = ""
    #: 件名と本文の間に空行があったか
    separated: bool = True


@dataclass
class RuleResult:
    rule_id: str
    name: str
    weight: int
    score: int
    comment: str


@dataclass
class CommitResult:
    commit: Commit
    score: int
    grade: str
    rules: list[RuleResult] = field(default_factory=list)


# ---------------------------------------------------------------- パース


_GIT_LOG_HEADER = re.compile(r"^commit\s+([0-9a-f]{7,40})", re.MULTILINE)
_ONELINE = re.compile(r"^([0-9a-f]{7,40})\s+(.*)$")


def parse_commits(text: str) -> list[Commit]:
    """git log 形式・oneline 形式・素のメッセージ列を自動判別してパースする。"""
    text = text.replace("\r\n", "\n").strip()
    if not text:
        return []
    if _GIT_LOG_HEADER.search(text):
        return _parse_full_log(text)
    lines = [ln for ln in text.split("\n") if ln.strip()]
    if lines and all(_ONELINE.match(ln) for ln in lines):
        return _parse_oneline(lines)
    return _parse_plain(text)


def _parse_full_log(text: str) -> list[Commit]:
    """`git log` の既定フォーマットを解釈する。"""
    commits: list[Commit] = []
    chunks = re.split(r"^commit\s+", text, flags=re.MULTILINE)
    for chunk in chunks:
        if not chunk.strip():
            continue
        lines = chunk.split("\n")
        sha = lines[0].strip().split()[0] if lines[0].strip() else ""
        author = ""
        idx = 1
        while idx < len(lines) and lines[idx].strip():
            if lines[idx].startswith("Author:"):
                author = lines[idx].split(":", 1)[1].strip()
            idx += 1
        # ヘッダ後の空行を読み飛ばし、4 スペースのインデントを外す
        message_lines = [re.sub(r"^ {4}", "", ln) for ln in lines[idx:]]
        commits.append(_build_commit(message_lines, sha=sha, author=author))
    return [c for c in commits if c.subject]


def _parse_oneline(lines: list[str]) -> list[Commit]:
    commits = []
    for line in lines:
        m = _ONELINE.match(line)
        assert m is not None  # 呼び出し側で検証済み
        commits.append(Commit(subject=m.group(2).strip(), sha=m.group(1), raw=line))
    return commits


def _parse_plain(text: str) -> list[Commit]:
    """空行 2 つ以上、または 1 行 1 コミットとみなしてパースする。"""
    if "\n\n" in text:
        blocks = [b for b in re.split(r"\n{2,}", text) if b.strip()]
        # 空行区切りが「件名＋本文」なのか「コミットの区切り」なのか曖昧なため、
        # 先頭行を件名、残りを本文として扱う（1 ブロック＝1 コミット）
        return [_build_commit(b.split("\n")) for b in blocks]
    return [Commit(subject=ln.strip(), raw=ln) for ln in text.split("\n") if ln.strip()]


def _build_commit(lines: list[str], sha: str = "", author: str = "") -> Commit:
    while lines and not lines[0].strip():
        lines = lines[1:]
    while lines and not lines[-1].strip():
        lines = lines[:-1]
    if not lines:
        return Commit(subject="", sha=sha, author=author)
    subject = lines[0].strip()
    rest = lines[1:]
    separated = True
    if rest and rest[0].strip():
        separated = False  # 件名の直後に空行なしで本文が続いている
    body = "\n".join(rest).strip()
    return Commit(
        subject=subject,
        body=body,
        sha=sha,
        author=author,
        raw="\n".join(lines),
        separated=separated,
    )


# ---------------------------------------------------------------- 採点ルール


def _normalize(subject: str) -> str:
    s = subject.strip().lower()
    s = re.sub(r"^(?:[a-z]+(?:\([^)]*\))?!?:\s*)", "", s)  # type: を除去
    s = re.sub(r"[。．.!！\s　]+$", "", s)
    return s


def rule_conventional(c: Commit) -> RuleResult:
    m = CONVENTIONAL_RE.match(c.subject)
    if m and m.group("type").lower() in CONVENTIONAL_TYPES:
        return RuleResult("conventional", "Conventional Commits 準拠", 18, 100,
                          f"type「{m.group('type')}」で分類されている")
    if m:
        return RuleResult("conventional", "Conventional Commits 準拠", 18, 55,
                          f"「{m.group('type')}」は標準の type ではない")
    if ":" in c.subject:
        return RuleResult("conventional", "Conventional Commits 準拠", 18, 30,
                          "コロンはあるが type(scope): の形になっていない")
    return RuleResult("conventional", "Conventional Commits 準拠", 18, 0,
                      "変更の種類（feat/fix/docs...）が示されていない")


def rule_subject_length(c: Commit) -> RuleResult:
    w = display_width(c.subject)
    if w < 6:
        return RuleResult("length", "件名の長さ", 14, 20, f"短すぎる（{w}カラム）")
    if w <= 50:
        return RuleResult("length", "件名の長さ", 14, 100, f"適切（{w}カラム）")
    if w <= 72:
        return RuleResult("length", "件名の長さ", 14, 65, f"やや長い（{w}カラム、50以下が目安）")
    return RuleResult("length", "件名の長さ", 14, 25, f"長すぎる（{w}カラム、72が上限の目安）")


def rule_vagueness(c: Commit) -> RuleResult:
    s = _normalize(c.subject)
    if s in VAGUE_SUBJECTS:
        return RuleResult("vague", "件名の具体性", 20, 0, f"「{c.subject}」では何をしたか分からない")
    for word in VAGUE_SUBJECTS:
        if s and s.startswith(word) and display_width(s) <= display_width(word) + 6:
            return RuleResult("vague", "件名の具体性", 20, 45,
                              f"「{word}」に近く、対象が特定できない")
    return RuleResult("vague", "件名の具体性", 20, 100, "何を変えたかが読み取れる")


def rule_body(c: Commit) -> RuleResult:
    body = c.body.strip()
    if not body:
        return RuleResult("body", "本文（なぜ変えたか）", 16, 35, "本文がなく、変更理由が残っていない")
    if display_width(body) >= 40 or body.count("\n") >= 1:
        return RuleResult("body", "本文（なぜ変えたか）", 16, 100, "背景・理由が本文に書かれている")
    return RuleResult("body", "本文（なぜ変えたか）", 16, 65, "本文はあるが短く、理由の説明が薄い")


def rule_separator(c: Commit) -> RuleResult:
    if not c.body.strip():
        return RuleResult("separator", "件名と本文の分離", 8, 100, "本文がないため対象外")
    if c.separated:
        return RuleResult("separator", "件名と本文の分離", 8, 100, "件名の後に空行がある")
    return RuleResult("separator", "件名と本文の分離", 8, 0,
                      "件名の直後に本文が続き、git が件名を認識できない")


def rule_issue_ref(c: Commit) -> RuleResult:
    if ISSUE_RE.search(c.subject + "\n" + c.body):
        return RuleResult("issue", "課題・Issue への参照", 8, 100, "Issue 番号が参照されている")
    return RuleResult("issue", "課題・Issue への参照", 8, 40, "対応する Issue が参照されていない")


def rule_atomicity(c: Commit) -> RuleResult:
    subject = c.subject
    hits = sum(subject.count(mark) for mark in MULTI_TOPIC_MARKERS)
    # 「Aを修正しBを追加」のように動作を表す語が 2 つ以上並ぶ場合も分割候補とみなす
    actions = sum(subject.count(word) for word in ACTION_WORDS)
    hits += max(0, actions - 1)
    if hits == 0:
        return RuleResult("atomic", "変更の粒度", 16, 100, "1 コミット 1 目的になっている")
    if hits == 1:
        return RuleResult("atomic", "変更の粒度", 16, 55, "複数の変更が 1 コミットに含まれている疑い")
    return RuleResult("atomic", "変更の粒度", 16, 20,
                      f"件名に接続表現が {hits} 個あり、分割すべき可能性が高い")


RULES = (
    rule_conventional,
    rule_subject_length,
    rule_vagueness,
    rule_body,
    rule_separator,
    rule_issue_ref,
    rule_atomicity,
)


def grade_of(score: float) -> str:
    for threshold, grade in GRADE_TABLE:
        if score >= threshold:
            return grade
    return "D"


def analyze_commit(c: Commit) -> CommitResult:
    results = [rule(c) for rule in RULES]
    total_weight = sum(r.weight for r in results)
    score = round(sum(r.score * r.weight for r in results) / total_weight)
    return CommitResult(commit=c, score=score, grade=grade_of(score), rules=results)


# ---------------------------------------------------------------- 処方箋


def suggest_rewrite(c: Commit) -> str:
    """最も点の低いコミットに対する書き直し案を組み立てる。"""
    subject = c.subject.strip()
    lowered = subject.lower()
    guessed = "feat"
    for type_name, hints in TYPE_HINTS:
        if any(h in lowered for h in hints):
            guessed = type_name
            break
    core = _normalize(subject) or "変更内容"
    lines = [
        f"{guessed}(<対象モジュール>): {core}（何をどう変えたかを 50 カラム以内で）",
        "",
        "なぜ: <この変更が必要になった背景・直前の問題を書く>",
        "どう: <採用した方法と、採用しなかった案があればその理由>",
        "影響: <互換性・移行手順・関連する Issue 番号 (#123)>",
    ]
    return "\n".join(lines)


def analyze(text: str) -> dict:
    """入力テキストを診断し、画面表示用の辞書を返す。"""
    commits = parse_commits(text)
    if not commits:
        return {"ok": False, "error": "コミットメッセージを 1 件も読み取れませんでした。"}

    results = [analyze_commit(c) for c in commits]
    overall = round(sum(r.score for r in results) / len(results))

    # ルール別の平均点（弱点の特定に使う）
    rule_avg: dict[str, dict] = {}
    for r in results:
        for rule in r.rules:
            entry = rule_avg.setdefault(
                rule.rule_id,
                {"id": rule.rule_id, "name": rule.name, "weight": rule.weight, "total": 0},
            )
            entry["total"] += rule.score
    for entry in rule_avg.values():
        entry["score"] = round(entry["total"] / len(results))
        del entry["total"]
    rule_scores = sorted(rule_avg.values(), key=lambda e: e["score"])

    worst = min(results, key=lambda r: r.score)
    conventional_ok = sum(
        1 for r in results
        if next(x for x in r.rules if x.rule_id == "conventional").score == 100
    )
    with_body = sum(1 for r in results if r.commit.body.strip())

    return {
        "ok": True,
        "summary": {
            "count": len(results),
            "score": overall,
            "grade": grade_of(overall),
            "conventional_rate": round(conventional_ok / len(results) * 100),
            "body_rate": round(with_body / len(results) * 100),
        },
        "rule_scores": rule_scores,
        "weak_points": [e["name"] for e in rule_scores[:3] if e["score"] < 80],
        "commits": [
            {
                "sha": r.commit.sha[:7],
                "subject": r.commit.subject,
                "score": r.score,
                "grade": r.grade,
                "rules": [
                    {"id": x.rule_id, "name": x.name, "score": x.score, "comment": x.comment}
                    for x in r.rules
                ],
            }
            for r in results
        ],
        "prescription": {
            "worst_subject": worst.commit.subject,
            "worst_score": worst.score,
            "rewrite": suggest_rewrite(worst.commit),
        },
    }
