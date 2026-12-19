# 再現手順

```bash
uv sync --locked
lean -DwarningAsError=true src/translate/Contract.lean
uv run ruff check src tests scripts
uv run ruff format --check src tests scripts
uv run python -m unittest discover -s tests -v
```

モデル重みは不要。CI もこの検査を実行する。仕様を先に定め、未実装の検証器で失敗する契約テストから開発した。保存後の再分割では日本語と空白の境界が失われる失敗を再現し、言語に依存しない空白の分離に修正した。

| 要件 | 試験 | 判定 |
| --- | --- | --- |
| R1, R2 | test_roundtrip | 2 ファイル、原本、改行、画像を照合し、保存後の片を Lean で再検査 |
| R2, R4 | test_structure | 数式・図・引用を含む結果を受理し、削除・追加・逆順・改変を拒否 |
| R3 | test_injection | 改行、制御命令、空文字などを原文に戻す |
| R5 | test_unclosed, test_archive, test_no_partial_output | 破損した数式、危険なパス、全候補不採用を拒否 |

## 実論文の回帰確認

同一バージョンの展開済みソースを paper に置く。重み取得後に実行する。

```bash
uv run latextranslate --source paper --output paper-ja
uv run python scripts/audit.py paper paper-ja
```

照合はファイル一覧・非 TeX のバイト列・各パターンの出現順を比較する。コメント内も数える可能性があり、独自マクロの見落としもある。意味の評価には原文と訳文の対読が必要。README の計測に使った arXiv ソースの SHA-256 は 2e7a7d9ee2520d22eb23dae0cb148e167be02a30d6cb3f11b1c67723194339c6。

## R6 と R7 の回帰試験

test_features.py は大小文字、最長一致、部分一致の除外、固定片保持、登録訳の改変拒否、辞書のみで完結する入力、公開条件の単独失敗を検査する。PDF の統合試験は組版環境のある Linux で次のように有効化する。

```bash
TEST_PDF=1 uv run --locked python -m unittest discover -s tests -v
```

実際に自作サンプルを組版し、さらに存在しないラベルを参照する TeX を与えて公開されないことを確認する。通常の CI は外部組版を省略し、Lean の判定関数と辞書のテストを実行する。PDF 付きの実論文を照合する場合は上記の翻訳コマンドに --pdf --glossary examples/terms.tsv を加える。audit.py は新規に生成した translated.pdf だけを原本との比較から除く。
