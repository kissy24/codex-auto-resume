# codex-auto-resume

Codex CLI が利用上限で止まったら、通常の利用枠が回復するまで待ち、元の作業ディレクトリから同じ会話に一度だけ続きを依頼します。上限に達する前でも、停止した後でも起動できます。

## 導入

macOS、PATH 上の `python3.14`、ChatGPT アカウントでログイン済みの `codex` を用意します。実行時に使う Python パッケージは標準ライブラリだけです。

旧版から更新する場合は、`~/Library/Application Support/codex-auto-resume/` 直下のディレクトリ名で各予約の UUID を確認できます。実行ファイルを上書きする前に、その UUID を `SESSION_ID` に指定して旧版の `codex-auto-resume cancel SESSION_ID` で予約を解除してください。`dispatching` の場合は、旧版の `codex-auto-resume status SESSION_ID` で送信終了を確認してから更新します。

初めて導入する場合は、リポジトリを取得してそのディレクトリに移動します。

```sh
git clone https://github.com/kissy24/codex-auto-resume.git
cd codex-auto-resume
```

すでに clone 済みの場合は、旧版の予約を解除した後、既存の clone 内で次を実行します。切り替えや更新が失敗した場合は、ローカルの変更を確認して更新を完了してからインストールしてください。

```sh
git switch main && git pull --ff-only origin main
```

どちらの場合も、更新したリポジトリのルートから実行ファイルを配置します。

```sh
mkdir -p "$HOME/.local/bin"
install -m 755 bin/codex-auto-resume "$HOME/.local/bin/codex-auto-resume"
export PATH="$HOME/.local/bin:$PATH"
codex-auto-resume --help
```

別の端末でも使うには、上の `export PATH="$HOME/.local/bin:$PATH"` をシェルの設定ファイル（zsh では `~/.zshrc`）にも追加してください。uv で Python を用意した場合は、`uv python dir --bin` が示すディレクトリも PATH に含めます。新しい端末で `command -v codex-auto-resume python3.14 codex` が3つのパスを表示することを確認してください。

## 使い方

対象の Codex で `/status` を開き、セッション ID（UUID）をコピーします。別の端末で `SESSION_ID` をその値に置き換えて実行してください。

```sh
codex-auto-resume SESSION_ID
```

元の作業ディレクトリが Git 管理外の場合は、対象のディレクトリを確認したうえで `codex-auto-resume SESSION_ID --skip-git-repo-check` と起動してください。この指定は再開時の Codex CLI に渡します。既定では CLI の Git チェックが適用されます。

監視はフォアグラウンドで動きます。送信前に止めるには **Ctrl+C** を押します。端末を閉じたい場合は、先に tmux セッションを開いてその中で実行し、デタッチしてください。

利用枠が一つなら自動選択します。複数あるときは候補の ID を表示して終了します。対象の ID を確認して指定してください。一度選んだ枠が照会結果から消えた場合も終了します。

```sh
codex-auto-resume SESSION_ID --bucket LIMIT_ID
```

## いつ再開するか

1. App Server にセッションの UUID と作業ディレクトリを照会し、起動直後から60秒間隔で最新ターンを読みます。`status=failed` かつ `error.codexErrorInfo=usageLimitExceeded` の場合だけ失敗ターンの ID を記憶します。通常の通信エラー、本文にある「上限」という文言、手動中断は対象外です。
2. 使用率が100%以上の時間枠（`primary`、`secondary`）に対して、判明している最も遅い `resetsAt` まで待機します。sleep を最大60秒に区切り、各回の終了時に現在時刻と期限を比較します。未回復で将来のリセット時刻が分からない場合は60秒後に再照会します。
3. 元のディレクトリで ChatGPT 認証と利用枠を照会し、通常利用が明示的に許可され、対象の時間枠がすべて回復し、支出・クレジット制限への到達が報告されていないことを確認します。最後に最新ターンを再読し、同じ上限停止が続いている場合だけ `codex exec resume SESSION_ID` に次のメッセージを渡します。

> 利用上限で中断した依頼について、現在の作業状況と実行済みの操作を確認し、元の依頼の範囲で未完了の作業を続けてください。

再開は新しいターンの送信です。処理結果は元の会話で確認できます。手動で会話が進んでいた場合は送信せず正常終了します。各 RPC のタイムアウトは30秒です。通信・認証・応答形式のエラーでは理由を表示して終了し、再開用 CLI の異常終了時も再送しません。

## 制約

- **一度だけの保証は監視プロセス単位です。** 同じ UUID で二重起動すると、両方が同じ失敗ターンを読み、それぞれが続きを送信できます。監視は一つだけ起動してください。プロセス終了や PC 再起動で待機状態は失われます。送信中に中断した場合は、会話履歴と実行中の Codex を確認してください。送信の成否が不明な間は再実行しないでください。
- **手動操作との競合が残ります。** 最新ターンを確認してから送信するまでの間に、別の端末から新しいターンが始まる可能性があります。監視開始時や照会の間に別のターンが最新になった場合、過去の停止は検知できません。
- **課金と権限は Codex 側の設定にも依存します。** OpenAI プロバイダーの ChatGPT セッションが対象です。`CODEX_API_KEY` が設定されている場合は終了します。購入・リセットクレジット消費の RPC や、権限・信頼を上書きするフラグは使いません。送信直前の枠の照会は残量を確保する操作ではなく、再開後の消費額は制御できません。
- **監視ツールが作成する状態ファイルやログはありません。** 最新ターンの照会では項目本文を要求せず、RPC の応答や再開用 CLI の出力も保存しません。Codex 自身による通常の会話履歴の保存はその設定に従います。

## 検証範囲

2026年12月5日、macOS 27.2.1、Python 3.14.9、Codex CLI 0.174.0 で確認しました。この版の CLI ヘルプと `codex app-server generate-json-schema` の出力で、使用する引数・RPC・エラー種別・利用枠のフィールドを照合しました。[CLI リリース](https://github.com/openai/codex/releases/tag/rust-v0.174.0) · [App Server 仕様](https://developers.openai.com/codex/app-server/) · [非対話実行と認証](https://developers.openai.com/codex/noninteractive/)

| 環境 | 確認した範囲 |
| --- | --- |
| 実アカウント | App Server の初期化、ChatGPT 認証、対象 UUID・作業ディレクトリ・最新ターンの取得、利用枠 ID と通常利用可否の照会 |
| 模擬 Codex | 上限到達前後の起動、複数時間枠、期限後も未回復の場合の待機、手動再開時の中止、元のディレクトリ・UUID での一回送信、異常応答・タイムアウト・Ctrl+C |
| 未検証 | 実アカウントで自然に起きた上限停止が履歴に残ること、その後の回復から実送信まで、再開後に承認が必要な操作、OS のスリープをまたぐ待機 |

リポジトリのルートで `uv run --locked python -I scripts/check.py` を実行すると、静的検査と模擬テストを再現できます。
