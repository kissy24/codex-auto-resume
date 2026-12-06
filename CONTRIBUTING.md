# PR のレビューとマージ

変更は `main` 宛ての PR で提出します。CodeRabbit の自動レビューが始まらない場合は、PR に `@coderabbitai review` とコメントしてください。無料 OSS 枠では、スターが10未満の公開リポジトリで手動起動が必要です。[CodeRabbit のプランと制限](https://docs.coderabbit.ai/management/plans)

1. GitHub Actions の `test` と CodeRabbit のチェックが完了するまで待ちます。CodeRabbit のチェックはレビューの進捗を示し、スキップやレート制限でも成功する場合があります。
2. 指摘を確認し、必要な修正を push します。最新の差分のレビューとスレッドの解決を確認し、PR 右側の **Reviewers** で承認者と判定を確認します。作成者が自分の PR に承認を指示するコマンドは無効です。
   `main` へのマージには、GitHub が数える承認が1件必要です。CodeRabbit の承認もこの1件に数えられます。差分を変えるコミットを追加すると古い承認は失効します。
3. 書き込み権限を持つメンテナーは、自動マージしたい PR のマージ欄で **Squash and merge** を選び、**Enable auto-merge** で予約します。条件をすでに満たす PR は通常の Squash merge が可能です。書き込み権限がない場合は、メンテナーにマージを依頼してください。
