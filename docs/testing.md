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

## R8 と R9 の回帰試験

tests/test_context.py では登録訳・数式・参照を同時に含む英文をモデルが一度に受け取ることを確認する。番号の欠落・逆順・重複・追加、特殊文字の注入、日本語なしを Lean で拒否する。文の復元に失敗したときの節単位再試行と、句読点だけの片を翻訳対象から外す処理も検査する。

### 前版 abacfb4 の未置換 6 箇所

すべて model_architecture.tex にあった。同じ重みで候補を再生成し、Lean の採用結果と比較した。

| 原因 | 件数 | 対応 |
| --- | ---: | --- |
| 辞書語直前の The だけがモデルに渡り、星印のみの候補になった | 5 | Transformer・encoder・decoder に対応する記号と文の述部を同じ入力にする |
| layers, or heads. For each of these we use の直後で数式が分離し、候補に未知語トークンが出た | 1 | 文末で分け、後半は直後の数式を含めて推論する |

旧版の拒否条件を緩めず、原文の削除や個別文の置換規則を使わずに再翻訳した。CLI の unchanged は原文を残した編集対象片の件数。文脈単位で採用した場合、その入力中の編集対象片をまとめて処理済みと数える。モデルの訳抜けまでは検出できない。

## R10〜R12 のモデル比較

評価条件と24件の自作英日対を先にコミットした。test_quality.py は得点の集計、空集合と欠落の拒否、モデルへの指示と打ち切り、学術文向け補正、二段階の補完、連続する保護記号の復元を検査する。保存済みの両モデルの訳を CI で再採点するため、通常の CI では GPU や Ollama は不要。実際のモデルを比較する手順と結果は [評価レポート](../evaluation/README.md) を参照。

## R13〜R15 の外部評価

[公開論文の評価手順](../evaluation/public.md)を参照。test_public.py では小数点を含む文の抽出、文数不一致、PMID の欠落・順序違い・重複、空入力、非有限値、指標の方向、集計値の整合を検査する。Lean の aggregate_correct と paired_correct は整数化済みの対応スコアに対する差の合計、増減・同点件数、非空かつ同じ ID 列という条件を検証する。予定列の一意性は Python で検査する。文対応の意味、推論、浮動小数点からの変換、信頼区間や自然さの判断は Lean の検証範囲外。
