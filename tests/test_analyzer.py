"""採点エンジンのテスト（授業14「デバッグ手法とソフトウェアテスト」の実践）。"""

import pytest

from app.analyzer import (
    Commit,
    analyze,
    analyze_commit,
    display_width,
    grade_of,
    parse_commits,
)

# ------------------------------------------------------------------ パース


def test_parse_oneline():
    commits = parse_commits("3f2a91c 初回コミット\n8a7b6c5 READMEを追加")
    assert [c.sha for c in commits] == ["3f2a91c", "8a7b6c5"]
    assert commits[1].subject == "READMEを追加"


def test_parse_full_git_log():
    log = """commit 3f2a91c4b6d7e8f0a1b2c3d4e5f6a7b8c9d0e1f2
Author: Yuki <y@example.com>
Date:   Mon Jul 20 10:12:03 2026 +0900

    feat(api): 診断エンドポイントを追加

    なぜ: 画面から採点を呼び出す口が必要だったため。

commit 8a7b6c5d4e3f2a1b0c9d8e7f6a5b4c3d2e1f0a9b
Author: Yuki <y@example.com>
Date:   Sun Jul 19 22:40:11 2026 +0900

    いろいろ修正
"""
    commits = parse_commits(log)
    assert len(commits) == 2
    assert commits[0].subject == "feat(api): 診断エンドポイントを追加"
    assert "なぜ" in commits[0].body
    assert commits[0].author == "Yuki <y@example.com>"
    assert commits[1].subject == "いろいろ修正"
    assert commits[1].body == ""


def test_parse_plain_lines():
    commits = parse_commits("修正\nupdate\nwip")
    assert len(commits) == 3
    assert commits[0].subject == "修正"


def test_parse_empty_returns_empty_list():
    assert parse_commits("   \n\n ") == []


# ------------------------------------------------------------------ 表示幅


@pytest.mark.parametrize(
    "text,expected",
    [("abc", 3), ("あいう", 6), ("あa", 3), ("", 0)],
)
def test_display_width(text, expected):
    assert display_width(text) == expected


# ------------------------------------------------------------------ 個別ルール


def _rule(result, rule_id):
    return next(r for r in result.rules if r.rule_id == rule_id)


def test_conventional_commit_scores_full():
    r = analyze_commit(Commit(subject="fix(auth): セッション期限の判定を修正"))
    assert _rule(r, "conventional").score == 100


def test_unknown_type_is_partially_credited():
    r = analyze_commit(Commit(subject="wip(auth): 途中経過"))
    assert _rule(r, "conventional").score == 55


def test_vague_subject_scores_zero():
    r = analyze_commit(Commit(subject="修正"))
    assert _rule(r, "vague").score == 0
    assert r.grade == "D"


def test_long_subject_is_penalised():
    long_subject = "a" * 80
    assert _rule(analyze_commit(Commit(subject=long_subject)), "length").score == 25


def test_multi_topic_subject_is_penalised():
    r = analyze_commit(Commit(subject="ログイン修正、テスト追加、CI変更"))
    assert _rule(r, "atomic").score == 20


def test_multiple_actions_without_separator_is_penalised():
    """読点がなくても、動作を表す語が並べば分割候補として検出する。"""
    r = analyze_commit(Commit(subject="バグ修正とリファクタリングとREADMEの更新"))
    assert _rule(r, "atomic").score == 20


def test_single_action_subject_is_not_penalised():
    r = analyze_commit(Commit(subject="feat(auth): ログイン画面にパスワード再設定を追加"))
    assert _rule(r, "atomic").score == 100


def test_missing_blank_line_between_subject_and_body():
    log = """commit 3f2a91c4b6d7e8f0a1b2c3d4e5f6a7b8c9d0e1f2
Author: Yuki <y@example.com>
Date:   Mon Jul 20 10:12:03 2026 +0900

    feat(x): 何かを追加
    直後に本文が続いている
"""
    commits = parse_commits(log)
    assert len(commits) == 1
    assert commits[0].separated is False
    assert _rule(analyze_commit(commits[0]), "separator").score == 0


def test_plain_single_lines_are_one_commit_each():
    """空行のない素のテキストは 1 行 1 コミットとして扱う（仕様）。"""
    commits = parse_commits("feat(x): 何かを追加\nfix(y): 何かを直した")
    assert len(commits) == 2
    assert all(c.body == "" for c in commits)


def test_issue_reference_detected():
    r = analyze_commit(Commit(subject="fix(api): 404 を返すよう修正", body="Closes #123"))
    assert _rule(r, "issue").score == 100


# ------------------------------------------------------------------ 総合


def test_good_commit_gets_high_grade():
    c = Commit(
        subject="fix(auth): セッション有効期限の判定に UTC を使うよう修正",
        body="なぜ: JST で比較していたため深夜に強制ログアウトしていた。\nRefs #412",
    )
    result = analyze_commit(c)
    assert result.score >= 90
    assert result.grade == "S"


@pytest.mark.parametrize(
    "score,grade", [(100, "S"), (90, "S"), (85, "A"), (72, "B"), (61, "C"), (10, "D")]
)
def test_grade_boundaries(score, grade):
    assert grade_of(score) == grade


def test_analyze_returns_summary_and_prescription():
    data = analyze("修正\nupdate\nfeat(x): 診断機能を追加")
    assert data["ok"] is True
    assert data["summary"]["count"] == 3
    assert 0 <= data["summary"]["score"] <= 100
    assert data["prescription"]["worst_subject"] in ("修正", "update")
    assert "なぜ:" in data["prescription"]["rewrite"]
    # ルール別スコアは弱い順に並ぶ
    scores = [r["score"] for r in data["rule_scores"]]
    assert scores == sorted(scores)


def test_analyze_rejects_empty_input():
    data = analyze("")
    assert data["ok"] is False
    assert "error" in data
