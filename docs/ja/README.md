# ableton-ear

[English](../../README.md) · 日本語

Ableton Live を操作するエージェントが、編集した結果を実際の音で確かめるためのツールです。Producer Pal で再生位置やソロを操作し、ableton-ear で録ったトラックやマスターの音をエージェントに渡します。エージェントはその音を聴いて、音色、リズムの噛み合い、ミックスのバランスを判断できます。[Producer Pal 公式サイト](https://producer-pal.org/) · [Producer Pal の GitHub](https://github.com/adamjmurray/producer-pal)

## エージェントの作業の流れ

1. Producer Pal で確認したいトラックと区間を選び、Live を再生します。
2. 変更前の音を WAV に録音し、試す設定の元の値を控えます。
3. Producer Pal で一つだけ変更を試し、同じ区間を録り直します。
4. 前後を聴き比べ、明確に改善した変更を残します。採用できない場合は、Producer Pal で元の値に戻します。試聴のために変更した設定も復元します。[エージェントの手順](skill.md)

録音には macOS の Core Audio Process Tap を使います。仮想オーディオドライバの導入や、録音のための Live プロジェクトの変更は不要です。[Apple の Core Audio Tap ドキュメント](https://developer.apple.com/documentation/CoreAudio/capturing-system-audio-with-core-audio-taps)

## Producer Pal 公式の音声スキルとの違い

Producer Pal には音声を扱う補助スキルが2つあります。`ableton-export-audio` は Live から音声を書き出し、`ableton-analyze-audio` は既存の音声ファイルを Gemini に送って評価を返します。[公式の書き出しスキル](https://github.com/adamjmurray/producer-pal/blob/main/examples/skills/ableton-export-audio/SKILL.md) · [公式の解析スキル](https://github.com/adamjmurray/producer-pal/blob/main/examples/skills/ableton-analyze-audio/SKILL.md)

| 観点 | `ableton-ear` | Producer Pal 公式の書き出し・解析スキル |
| --- | --- | --- |
| 音の取り出し方 | Core Audio Process Tap で Live のステレオ出力をリアルタイムに録音し、16-bit PCM WAV に保存します。 | AppleScript で Live 12 の「オーディオ／ビデオをエクスポート」ダイアログを操作し、MP3 に書き出します。 |
| 範囲と所要時間 | Live で再生している音を指定秒数分録ります。6 秒分なら約 6 秒の再生時間がかかります。 | 個別トラックや Session クリップでも、アレンジメント全体の長さで書き出すため、無音を含む場合があります。オフライン書き出しは再生より短時間で終わることがあります。 |
| 画面と権限 | macOS のシステムオーディオ録音権限を使います。録音はバックグラウンドで行い、Live の UI 言語やショートカットに依存しません。 | macOS のアクセシビリティ権限を使い、Live を最前面にして実行します。英語 UI と既定のショートカットが前提です。 |
| 試聴と計測 | ピーク、RMS、クレストファクター、6 帯域のエネルギーをローカルで計測します。Antigravity の `read_file` が WAV を音声入力として扱える場合は、Gemini API キーなしで試聴できます。`listen.py` で Gemini 経由の試聴もできます。 | 書き出し自体に API キーは不要です。解析スキルは Gemini API キーを使って音声を送り、音色やミックスの評価を返します。 |

- **制作中の音色やミックスの確認**には `ableton-ear` を使います。ソロにしたトラックやマスターを数秒ずつ録り、編集後に同じ箇所を聴き直せます。
- **アレンジメント全体を確認用の MP3 にする**場合は `ableton-export-audio` を使います。書き出した音を Gemini で評価するなら `ableton-analyze-audio` を組み合わせます。
- **小節範囲を指定した WAV や、24-bit などの納品用ファイル**には Live の手動エクスポートを使います。ダイアログで開始位置、長さ、PCM 形式を指定できます。所要時間はセットによって異なり、外部機器を経由する場合はリアルタイムで処理されることがあります。[Ableton Live の書き出しマニュアル](https://www.ableton.com/en/live-manual/12/managing-files-and-sets/#exporting-audio-and-video)

公式の音声スキルは `producer-pal-all-skills.zip` に含まれ、`ableton-ear` と併用できます。[補助スキルの導入手順とダウンロード](https://producer-pal.org/guide/skills#companion-skills)

## Antigravity に組み込む

録音には macOS 14.2 以降と Ableton Live、ビルドには Xcode Command Line Tools または Xcode（macOS 14.2 以降の SDK）が必要です。Python スクリプトを使う場合は Python 3.11 以降を用意します。

先に Producer Pal を Antigravity に接続します。Ableton Live 側の要件と接続手順は Producer Pal の公式ガイドにあります。[Producer Pal の Antigravity 導入ガイド](https://producer-pal.org/installation/antigravity)

リポジトリのフォルダで次を実行すると、Producer Pal と併用できるグローバルスキルとして配置されます。[Antigravity のスキル配置ガイド](https://antigravity.google/docs/skills)

```sh
skill_dir="$HOME/.gemini/config/skills/ableton-ear"
mkdir -p "$skill_dir/src" "$skill_dir/scripts"
cp SKILL.md build.sh requirements.txt LICENSE "$skill_dir/"
cp src/Info.plist src/main.swift "$skill_dir/src/"
cp scripts/analyze.py scripts/listen.py "$skill_dir/scripts/"
(cd "$skill_dir" && ./build.sh)
```

Antigravity で `/ableton-ear` を呼び出すか、Producer Pal を使った編集とあわせて実音の確認を頼みます。Antigravity で WAV を直接聴ける環境なら、スキルはその音声入力を使います。エージェントが実行する手順は、英語版の `SKILL.md` とその日本語訳で確認できます。[スキル原文](../../SKILL.md) · [日本語訳](skill.md)

## Gemini API を経由して試聴する

Gemini API を使う構成では、`scripts/listen.py` が WAV などを API に送り、評価を標準出力でエージェントに返します。エージェントの実行環境で Python の依存関係を入れ、API キーを環境変数に設定します。

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
export GEMINI_API_KEY="YOUR_API_KEY"
```

エージェントが Live を再生中なら、録音と試聴を一度に実行できます。

```sh
python3 ./scripts/listen.py --duration 6
```

既に録った WAV や MP3 を評価する場合は `--file` で渡します。この使い方では Swift のビルドは不要です。既定の評価は英語です。確認したい点や別の回答言語を指定するには `--prompt` で指示を渡します。

```sh
python3 ./scripts/listen.py --file ./capture.wav --prompt "ドラムとボーカルのタイミングや音量バランスを確認して"
```

既定のモデルは `gemini-4-hydrogen` で、`--model` で切り替えられます。録音と試聴を一度に行う場合は `--output` で WAV を保存できます。[Gemini API の音声入力ガイド](https://aistudio.google.com/docs/audio)

A/B 比較では、同じ区間の録音を 2 本と、音で確認したい狙いを渡します。比較結果は JSON です。エージェントは `keep` なら変更を残し、`revert`、`inconclusive`、または比較に失敗した場合は Producer Pal で元の値に戻します。

```sh
python3 ./scripts/listen.py --compare ./before.wav ./after.wav \
  --goal "Make the kick more defined without losing bass weight."
```

## 録音と解析の動作確認

エージェントへの組み込み前に、クローンしたフォルダで録音と解析を確認できます。開発ツールが未インストールの場合は `xcode-select --install` を実行してください。

```sh
./build.sh
./build/ableton-ear --list
# Live で再生しながら実行
./build/ableton-ear --duration 6 --output capture.wav
python3 ./scripts/analyze.py capture.wav
```

録音の保存先には新しいファイル名を指定します。初回に macOS がシステムオーディオの録音許可を求めたら、実行元のアプリに許可を与えてください。無音の場合は録音権限と Live の再生状態を確認します。録音中もスピーカーやヘッドホンから音が出ます。

`--process` でバンドル ID の一部を指定すると別のアプリを、`--all` を指定するとシステムオーディオ全体を録音できます。`analyze.py` は 16-bit PCM WAV のピーク、RMS、クレストファクター、6 帯域の周波数バランスを表示します。

## ディレクトリ構成

- `src/` に録音 CLI の Swift ソースと録音許可の設定があります。
- `scripts/` にローカル解析用の `analyze.py` と Gemini API 用の `listen.py` があります。
- `build/` はビルド時に作られ、macOS 用の実行ファイル `ableton-ear` が入ります。

## ライセンス

MIT ライセンスで提供します。[ライセンス本文](../../LICENSE)
