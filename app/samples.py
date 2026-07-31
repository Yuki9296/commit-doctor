"""デモ用のサンプルログ。画面の「サンプルを読み込む」で使う。"""

BAD_LOG = """\
修正
とりあえずコミット
いろいろ直した
update
バグ修正とリファクタリングとREADMEの更新
fix
ログイン画面のバグを直して、ついでにテストも追加して、あとCIの設定も変えた
wip
"""

GOOD_LOG = """\
fix(auth): セッション有効期限の判定に UTC を使うよう修正

なぜ: JST のローカル時刻で比較していたため、日付をまたぐ 0:00〜9:00 に
ログイン済みユーザーが強制ログアウトされる不具合が発生していた。
どう: datetime.now() を datetime.now(timezone.utc) に置き換え、
保存側も UTC で統一した。
影響: 既存セッションは再ログインが必要。Refs #412

feat(report): 月次レポートに CSV エクスポートを追加

なぜ: 経理部門が集計のたびに画面をコピーしており、月 3 時間の手作業が
発生していた。
どう: 既存の集計クエリを再利用し、StreamingResponse で返す。
影響: 権限は既存の閲覧権限を流用する。Closes #388

docs(readme): Docker での起動手順を追記

なぜ: 新規参加者が環境構築で毎回つまずいていた。
どう: docker compose up の手順とポート番号を明記した。

test(analyzer): 件名の表示幅計算に全角文字のケースを追加

なぜ: 全角のみの件名で桁数が半分に数えられる不具合を見逃していた。
どう: 境界値（50 カラム前後）のテストを 4 件追加した。Refs #431
"""

REAL_WORLD_LOG = """\
commit 3f2a91c4b6d7e8f0a1b2c3d4e5f6a7b8c9d0e1f2
Author: Yuki Shimizu <example@example.com>
Date:   Mon Jul 20 10:12:03 2026 +0900

    feat(docker): マルチステージビルドで実行イメージを削減

    なぜ: 単一ステージのイメージが 1.2GB あり、CI の pull に 3 分かかっていた。
    どう: ビルド用と実行用のステージを分け、実行側は python:3.12-slim のみとした。
    影響: イメージサイズは 210MB になった。Refs #57

commit 8a7b6c5d4e3f2a1b0c9d8e7f6a5b4c3d2e1f0a9b
Author: Yuki Shimizu <example@example.com>
Date:   Sun Jul 19 22:40:11 2026 +0900

    いろいろ修正

commit 1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d
Author: Yuki Shimizu <example@example.com>
Date:   Sun Jul 19 18:05:47 2026 +0900

    テストを追加した、あとlintの警告も消した
"""

SAMPLES = {
    "bad": {
        "label": "悪い例（診断してみる用）",
        "description": "何をしたか分からない件名ばかりのログ",
        "log": BAD_LOG,
    },
    "good": {
        "label": "良い例",
        "description": "Conventional Commits に沿い、理由が本文に書かれたログ",
        "log": GOOD_LOG,
    },
    "mixed": {
        "label": "実際の git log 形式",
        "description": "`git log` をそのまま貼り付けた場合の例（良し悪し混在）",
        "log": REAL_WORLD_LOG,
    },
}
