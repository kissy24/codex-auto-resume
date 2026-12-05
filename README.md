# codex-auto-resume

macOS の Codex CLI で利用上限に達した会話に、枠の回復後、一度だけ続きを依頼するツールです。登録用のターミナルを閉じても監視は続きます。

**検証状況**　実アカウントで確認できたのは会話と利用枠の照会までです。登録から回復後の送信までは、実際の macOS と模擬 Codex で確認しました。実アカウントで自然に上限に達してから再開するまでの動作は未確認です。[検証記録](docs/design.md#検証記録)

## クイックスタート

### 1. インストールする

Mac にログインし、Git、Python 3.14 系（`python3.14`）、ChatGPT アカウントでログイン済みの `codex` を用意します。以下は zsh・bash 用です。

<details>
<summary>Python 3.14 を uv で用意する場合</summary>

```sh
uv python install 3.14
export PATH="$(uv python dir --bin):$PATH"
```

</details>

```sh
git clone https://github.com/kissy24/codex-auto-resume.git
cd codex-auto-resume
mkdir -p "$HOME/.local/bin"
install -m 755 bin/codex-auto-resume "$HOME/.local/bin/codex-auto-resume"
export PATH="$HOME/.local/bin:$PATH"
codex-auto-resume --help
```

すでに clone 済みなら、そのディレクトリで `mkdir` の行から実行します。別の端末でも使うには、使用した `export PATH=…` の行をシェルの設定に追加してください。

### 2. 会話を登録する

対象の Codex で `/status` を開き、セッション ID（UUID）をコピーします。ツールは元の作業ディレクトリで、同じ会話に次のメッセージを送ります。途中だったシェルコマンドの実行状態は復元できません。

> 利用上限で中断した依頼について、現在の作業状況と実行済みの操作を確認し、元の依頼の範囲で未完了の作業を続けてください。

インストールに使ったシェルで、`SESSION_ID` をコピーした ID に置き換えて実行します。上限に達する前でも登録できます。

```sh
codex-auto-resume watch SESSION_ID
```

初回は `watching 次の上限停止を監視しています` と表示されます。これで登録は完了です。

## 登録後の操作

| したいこと | コマンド |
| --- | --- |
| 現在の状態や次回確認時刻を見る | `codex-auto-resume status SESSION_ID` |
| 送信前の予約を取り消す | `codex-auto-resume cancel SESSION_ID` |
| 予約終了後、次の停止に備えて再登録する | `codex-auto-resume watch SESSION_ID --new` |

`watching` は監視中、`waiting` は利用枠の回復待ちです。`dispatching` は送信処理中なので終了を待ちます。`done` は再開用 CLI の正常終了を示します。作業の進捗と承認の要否は元の会話で確認してください。

## 再開しないとき

### 上限に達したのに `watching` のまま

次のメッセージを送る前に `codex-auto-resume probe SESSION_ID` で最新ターンを確認します（読み取り専用）。停止前の「検知なし」は正常です。停止直後も「検知なし」なら、現在の会話履歴からその停止は検知できません。

### 利用枠が複数ある

`codex-auto-resume probe SESSION_ID` で候補を表示し、`LIMIT_ID` を対象の枠の ID に置き換えます。

```sh
codex-auto-resume watch SESSION_ID --bucket LIMIT_ID
```

枠の特定に失敗して `needs_attention` になった予約には `--new` を追加します。監視中の予約で枠を変更するには、先に `cancel` で解除してから `--new` で登録し直します。

### 監視が終了した

`cancelled` は手動解除、または回復待ちに会話が進んだ場合です。`needs_attention` は `status` に理由が出ます。登録失敗なら `watch` で再試行し、送信結果が不明なら元の会話を確認します。同じ停止への送信は再試行しません。

## アンインストール

`~/Library/Application Support/codex-auto-resume/` にある各セッション ID の予約を `cancel` で解除し、`dispatching` の処理があれば終了を待ちます。その後、`~/.local/bin/codex-auto-resume` を削除します。履歴も不要なら上記の履歴ディレクトリを削除できます。

## 開発

リポジトリのルートで `uv run --locked python -I scripts/check.py` を実行すると、静的検査とテストが走ります。ログイン中の Mac では `uv run --locked python -I scripts/smoke-launchd.py` で LaunchAgent と模擬 Codex による送信を検証できます。[設計と運用](docs/design.md)
