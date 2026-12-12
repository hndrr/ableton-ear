# 付属ツールの使い方

[日本語 README](README.md) · [English](../cli.md)

## Gemini API を経由して試聴する

Python 3.11 以降を用意し、インストール先のフォルダで実行します。

- プロジェクト内なら `.agents/skills/ableton-ear/`
- グローバルなら `~/.agents/skills/ableton-ear/`
- リポジトリをクローンした場合は `skills/ableton-ear/`

```sh
python3 -m venv ~/.venvs/ableton-ear
source ~/.venvs/ableton-ear/bin/activate
python3 -m pip install -r scripts/requirements.txt
export GEMINI_API_KEY="YOUR_API_KEY"
```

エージェントから使う場合も、この Python 環境と API キーを利用できるようにします。

```sh
# 再生前に初回ビルドを済ませ、一覧に Live があることを確認
bash scripts/record.sh --list

# Live で再生を始めてから 6 秒録音して試聴
python3 scripts/listen.py --duration 6 --prompt "ベースでキックが埋もれていない？"

# 手元の WAV や MP3 を試聴
python3 scripts/listen.py --file /path/to/mix.wav --prompt "ドラムと歌の音量バランスを日本語で教えて"

# 同じ区間の WAV を編集前、編集後の順に比較
python3 scripts/listen.py --compare /path/to/before.wav /path/to/after.wav \
  --goal "低音の厚みを保ったままキックが際立ったか"
```

### オプションと比較結果

- `--model` でモデルを変更します。既定は `gemini-4-hydrogen` です。
- `--prompt` で質問や回答言語を指定します。既定の回答は英語です。
- `--output` で録音を WAV に保存します。録音用の `--duration`、`--output`、`--process`、`--all` は `--file`、`--compare` と併用できません。
- 単体試聴では、取得できた計測値を評価前に表示します。API 呼び出しに失敗しても確認できます。

比較には 16-bit または 24-bit の PCM WAV を 2 本使います。チャンネル数とサンプルレートをそろえ、長さの差は 0.25 秒以内にします。\
`--compare` は判定と理由を JSON で返します。エージェントは[編集手順](skill.md#編集前後を聴き比べるab-比較)に従い、`keep` なら採用、`revert`、`inconclusive`、比較失敗なら復元を試みます。

### 音声データの扱い

[Gemini API](https://aistudio.google.com/docs/audio) には履歴を保存しないよう [`store=False`](https://aistudio.google.com/docs/interactions-overview#data-storage-retention) を指定します。\
大きな録音は Files API にアップロードし、評価の成否にかかわらず削除をリクエストします。

### タイムアウトと削除失敗時の確認

評価は 180 秒、アップロードは 120 秒、削除は 15 秒でリクエストがタイムアウトします。\
削除に失敗したファイル名は標準エラー出力の警告で確認できます。

アップロード後はファイルごとに最大 60 秒、状態が `ACTIVE` になるのを待ちます。\
一時的な HTTP エラーは期限内に再試行し、期限内に開始した最後の問い合わせは期限後の応答も使います。\
処理に失敗した場合や時間切れの場合は、評価を依頼しません。

## 録音と解析の動作確認

[録音環境](README.md#live-の録音に必要なもの)を用意し、リポジトリのルートで実行します。\
開発ツールは `xcode-select --install` で導入できます。

初回のビルド先は `~/Library/Caches/ableton-ear/` です。`XDG_CACHE_HOME` を設定している場合は `$XDG_CACHE_HOME/ableton-ear/` を使います。\
ビルドが成功すると、同じ CPU 向けの古い実行ファイルと一時ファイルを整理します。

録音には新しいファイル名を指定してください。既存のファイルは上書きされます。

```sh
bash skills/ableton-ear/scripts/record.sh --list
# ビルドが終わったら Live で再生を開始
bash skills/ableton-ear/scripts/record.sh --duration 6 --output capture.wav
python3 skills/ableton-ear/scripts/analyze.py capture.wav
```

録音中もスピーカーやヘッドホンから音が出ます。無音の場合は録音権限と Live の再生状態を確認します。\
別のアプリを録るには `--process` にバンドル ID の一部を指定します。`--all` はシステム全体を録音します。

`analyze.py` は 16-bit と 24-bit の PCM WAV に対応し、ピーク、RMS、クレストファクター、6 帯域のエネルギーをローカルで計測します。

## 自動テスト

リポジトリのルートで実行します。Python 3.11 以降と Node.js 22 以降が必要です。Live や API キーは不要です。

```sh
python3 -m unittest
node --test
```
