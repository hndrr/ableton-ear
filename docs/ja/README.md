# ableton-ear

[English](../../README.md) · 日本語

ableton-ear は、AI エージェントが Ableton Live の再生音や手元の WAV を聴くためのスキルです。\
ミックスや音色、グルーヴ、アレンジについて相談できます。

[Producer Pal](https://producer-pal.org/)（[GitHub](https://github.com/adamjmurray/producer-pal)）と連携すると、Live での編集も依頼できます。\
エージェントが同じフレーズを編集前後で聴き比べ、効果を確かめます。

## インストール

Node.js 22.20 以降を用意し、使いたいプロジェクトで [Skills CLI](https://github.com/vercel-labs/skills) を実行します。

```sh
npx skills add hndrr/ableton-ear
```

全プロジェクトで使うには `-g` を付けます。導入先は `-a codex` や `-a antigravity` で指定できます。

旧版を手動で登録した場合は、インストール前に既存のリンクやフォルダを退避してください。

## 使い方

**手元の WAV** はファイルのパスを伝えるだけです。Live や Producer Pal、録音ツールのビルドは不要です。

- 「`mix.wav` を聴いて。キックがベースに埋もれてない？」
- 「`before.wav` と `after.wav`、歌詞が聴き取りやすいのはどっち？」

**Live の再生音**を聴かせるには、確認したい箇所を再生します。\
再生位置の指定やソロ、ミックスの調整も任せる場合は、Producer Pal を接続します（[Codex](https://producer-pal.org/installation/chatgpt-app) · [Antigravity](https://producer-pal.org/installation/antigravity)）。

- 「今流してる曲、シンセが入るとグルーヴはどう変わる？」
- 「ベースを少し下げてみて。低音の厚みを保ったままキックが際立つなら、そのままにして」

### 試聴できる環境

| 環境 | 音声の扱い |
| --- | --- |
| [Codex](https://developers.openai.com/codex/skills) | `node_repl` の音声入力が使えるセッションで GPT-6.3 Astra を選びます。追加の API キーは不要です。 |
| [Antigravity](https://antigravity.google/docs/skills) | `read_file` が WAV を音声として扱える環境で `/ableton-ear` を呼び出します。 |
| [Gemini API](cli.md#gemini-api-を経由して試聴する) | 付属の Python スクリプトが音声を Gemini に送ります。API キーが必要です。 |

音声を直接扱えない場合、エージェントはその旨を伝えます。自動で Gemini に送信することはありません。

<details>
<summary>Codex で長い WAV を聴く場合</summary>

[Codex 用スクリプト](../../skills/ableton-ear/scripts/codex.mjs)は、`nodeRepl.emitAudio` で WAV を渡す前に [Astra の上限](https://developers.openai.com/api/docs/guides/audio-understanding)を確認します。

- PCM 音声は 1 本 20 分
- エンコード後の音声 URL は 1 本 50 MiB
- WAV の合計は 1 回 64 MiB

同じセッションで音声を扱った後は、上限内でも送れない場合があります。聴きたい区間だけ切り出してください。

</details>

### Live の録音に必要なもの

- macOS 14.2 以降と Ableton Live
- Xcode Command Line Tools または Xcode（macOS 14.2 以降の SDK）
- 実行元アプリへのシステムオーディオ録音許可

録音ツールは初回に自動でビルドされます。\
macOS の [Core Audio Process Tap](https://developer.apple.com/documentation/CoreAudio/capturing-system-audio-with-core-audio-taps) を使うため、仮想オーディオドライバや録音用のトラックは不要です。

### 編集を頼んだときの流れ

エージェントがミックスを変更するのは、編集を依頼したときだけです。

1. 対象の設定値を控え、変更前の音を録ります。
2. 値が変わっていないことを確認し、Producer Pal で設定を一つだけ変更します。
3. 変更が反映されたら同じ区間を録り、前後の音を聴き比べます。
4. 明確に改善した場合だけ変更を残し、それ以外は自分の変更が残っていることを確認して元に戻します。

競合があれば、現在の値を保って報告します。\
試聴用に変えた再生、ループ、ソロの設定は毎回戻します。

[エージェントの編集手順](skill.md#編集前後を聴き比べるab-比較)

## Producer Pal 公式の音声スキルとの違い

| 目的 | 使う機能 |
| --- | --- |
| 制作中の音を数秒ずつ聴き比べる | `ableton-ear` で Live のステレオ出力をリアルタイム録音（16-bit PCM WAV） |
| アレンジメント全体を MP3 に書き出す | [`ableton-export-audio`](https://github.com/adamjmurray/producer-pal/blob/main/examples/skills/ableton-export-audio/SKILL.md) |
| 既存の音声を Gemini に送って評価する | [`ableton-analyze-audio`](https://github.com/adamjmurray/producer-pal/blob/main/examples/skills/ableton-analyze-audio/SKILL.md)（API キーが必要） |
| 小節範囲や 24-bit などの形式を指定して納品する | [Live の書き出し機能](https://www.ableton.com/en/live-manual/12/managing-files-and-sets/#exporting-audio-and-video) |

[Producer Pal 公式の補助スキル](https://producer-pal.org/guide/skills#companion-skills)は `ableton-ear` と併用できます。

<details>
<summary>録音と書き出しの違い</summary>

`ableton-ear` は再生中の音を指定秒数だけバックグラウンドで録ります。Live の表示言語やショートカットには依存しません。

`ableton-export-audio` は AppleScript で Live 12 の書き出し画面を操作します。\
macOS のアクセシビリティ権限、英語表示、標準ショートカットが必要で、Live が最前面に移ります。

単独のトラックや Session クリップでもアレンジメント全体の長さで書き出すため、無音を含む場合があります。\
オフラインなら再生時間より短く済むこともありますが、外部機器を通す場合は実時間がかかることがあります。

</details>

## ディレクトリ構成

[スキル本体](../../skills/ableton-ear)には、次のファイルが含まれます。

| パス | 役割 |
| --- | --- |
| [`SKILL.md`](../../skills/ableton-ear/SKILL.md) | エージェントが最初に読む手順（[日本語訳](skill.md)） |
| [`references/`](../../skills/ableton-ear/references) | 環境別の試聴方法と編集手順 |
| [`scripts/`](../../skills/ableton-ear/scripts) | スキルが使う録音・試聴・解析ツール |

[録音と解析の動作確認](cli.md#録音と解析の動作確認) · [Gemini API の設定](cli.md#gemini-api-を経由して試聴する) · [自動テスト](cli.md#自動テスト)

## ライセンス

[MIT](../../LICENSE)
