# 🩺 Commit Doctor — コミットメッセージ健康診断

`git log` を貼り付けるだけで、コミットメッセージの品質を **7 つの観点で採点**し、
弱点と**具体的な書き直し案（処方箋）**を返す Web アプリケーションです。
Docker コンテナ上で動作し、ホスト PC のブラウザからアクセスします。

> 名古屋工業大学「ソフトウェア工学」期末課題7（AI 駆動開発による Web アプリ作成）の成果物です。
> 実装はすべて生成 AI（Claude Code）に行わせています。

---

## 1. これは何をするアプリか

| 段階 | 内容 |
| --- | --- |
| **入力** | `git log` の出力テキスト（`git log --oneline` や 1 行 1 件のメッセージ列も自動判別） |
| **処理** | コミットを分解し、7 つのルールで重み付き採点 → 集計・弱点抽出・改善案生成 |
| **出力** | 総合グレード（S〜D）と点数、観点別スコア、コミット別の採点表、書き直し案、JSON API |

### なぜ作ったか

コミットメッセージは「後から読む人のためのドキュメント」ですが、
`修正` `update` `wip` のような件名は**何をしたのか分からず、障害時の切り分けを遅らせます**。
授業12・13（バージョン管理と GitHub）と授業15（コード品質管理）で扱った内容を、
**機械的に測れる形にした**のがこのアプリです。

---

## 2. 採点ルール（合計 100 点）

| 重み | 観点 | 見ているもの |
|-----:|------|--------------|
| 20 | **件名の具体性** | `修正` `update` `wip` `とりあえずコミット` など、何をしたか分からない件名でないか |
| 18 | **Conventional Commits 準拠** | `type(scope): description` の形か。type は `feat/fix/docs/style/refactor/perf/test/build/ci/chore/revert` |
| 16 | **本文（なぜ変えたか）** | 変更理由が本文に残っているか。What ではなく **Why** が書かれているか |
| 16 | **変更の粒度** | 件名に `、` `and` `および` などが並び、複数の話題が 1 コミットに混ざっていないか |
| 14 | **件名の長さ** | 表示幅 50 カラム以下が目安、72 超は減点（全角は 2 カラムで計算） |
| 8 | **件名と本文の分離** | 件名の直後に空行があるか（無いと git が件名を正しく認識できない） |
| 8 | **課題・Issue への参照** | `#123` `ABC-456` `Closes #789` などの参照があるか |

グレードは **S: 90 以上 / A: 80 以上 / B: 70 以上 / C: 60 以上 / D: 60 未満**。

---

## 3. 実行方法

### 3.1 Docker Compose で起動する（推奨）

```bash
git clone <このリポジトリのURL>
cd commit-doctor

docker compose up -d --build
```

起動したらブラウザで **<http://localhost:8080>** を開きます。

```bash
docker compose ps        # 稼働確認（healthy になれば成功）
docker compose logs -f   # ログを追う
docker compose down      # 停止・削除
```

### 3.2 docker run で起動する

```bash
docker build -t commit-doctor .
docker run -d --name commit-doctor -p 8080:8000 commit-doctor
```

`-p 8080:8000` は「ホストの 8080 番 → コンテナの 8000 番」というポート変換です。
`docker-compose.yml` の `ports: ["8080:8000"]` と同じ意味になります。

### 3.3 コンテナを使わずに動かす（開発時）

```bash
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000   # http://localhost:8000
pytest -q                                    # テスト実行（25 件）
```

---

## 4. 使い方

1. トップページ上部の **サンプルボタン**（「悪い例」「良い例」「実際の git log 形式」）を押すと、
   テキストエリアにサンプルが入ります。自分のリポジトリで試す場合は
   `git log -n 30` の出力をそのまま貼り付けてください。
2. **［診断する］** を押します。
3. 結果が表示されます。
   - **総合グレードと点数**：リポジトリ全体の平均
   - **観点別のスコア**：弱い観点から順に並ぶので、どこを直せばよいかがすぐ分かる
   - **コミット別の採点**：70 点未満のルールの指摘だけが「指摘」列に出る
   - **処方箋**：最も点の低いコミットに対する書き直しテンプレート

> デモやドキュメント用に、`http://localhost:8080/?sample=bad&auto=1` のように
> クエリパラメータを付けると、サンプルの読み込みと診断を自動実行できます
> （`sample` は `bad` / `good` / `mixed`）。

### 動作画面

![Commit Doctor の診断結果画面](docs/screenshot-result.png)

*「悪い例」サンプルを診断したところ。総合 D 評価となり、弱点として「件名の具体性」
「Conventional Commits 準拠」「本文（なぜ変えたか）」が挙がっている。*

![入力画面](docs/screenshot-input.png)

*入力画面。サンプルボタンから 3 種類のログを読み込める。*

---

## 5. API

| メソッド | パス | 説明 |
|---------|------|------|
| `POST` | `/api/analyze` | `{"log": "..."}` を送ると診断結果の JSON を返す |
| `GET` | `/api/samples` | サンプルログの一覧 |
| `GET` | `/api/health` | ヘルスチェック（Docker の HEALTHCHECK が使用） |
| `GET` | `/docs` | FastAPI が自動生成する Swagger UI |

```bash
curl -s http://localhost:8080/api/analyze \
  -H 'Content-Type: application/json' \
  -d '{"log":"修正\nupdate\nfeat(api): 診断エンドポイントを追加"}' | python -m json.tool
```

---

## 6. 構成

```text
commit-doctor/
├── app/
│   ├── main.py          # FastAPI のルーティング（入力と出力）
│   ├── analyzer.py      # 採点エンジン（処理の本体・7 ルール）
│   ├── samples.py       # デモ用サンプルログ
│   └── static/          # 画面（HTML / CSS / JS。外部 CDN 非依存）
├── tests/
│   └── test_analyzer.py # pytest による単体テスト 25 件
├── Dockerfile           # python:3.12-slim ベース。HEALTHCHECK つき
├── docker-compose.yml   # ポート変換 8080:8000
└── requirements.txt
```

- **フレームワーク**：FastAPI + Uvicorn（Python 3.12）
- **フロントエンド**：素の HTML / CSS / JavaScript。**外部 CDN に依存しない**ため、
  ネットワークのないコンテナ内でも画面が完全に動作します。
- **データベースなし**：状態を持たないため、コンテナを落としても壊れるものがありません。

---

## 7. テスト

```bash
pytest -q
```

パース（`git log` 形式 / oneline 形式 / 素のテキスト）、表示幅計算の境界値、
各ルールの単体、グレードの境界値、総合診断の出力構造を検証しています。

---

## 8. ライセンス

MIT License（[LICENSE](LICENSE)）
