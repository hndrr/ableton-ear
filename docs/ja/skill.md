# ableton-ear スキル手順

日本語訳です。Antigravity にインストールするファイルはリポジトリ直下の `SKILL.md` です。[スキル原文](../../SKILL.md) · [日本語 README](README.md)

Producer Pal で Ableton Live を編集するときに使います。録音を聴いて変更点を決め、編集後に音色、リズム、アレンジ、ミックスが狙いどおりに変わったか確かめます。

## 前提条件

- macOS 14.2 以降と Ableton Live
- Ableton Live に接続済みの Producer Pal。[Producer Pal の導入ガイド](https://producer-pal.org/installation)
- 録音ツールをビルドするための Xcode Command Line Tools または Xcode
- 必要に応じて DSP 解析を実行するための Python 3
- 録音ツールを実行するアプリへの macOS のシステムオーディオ録音許可

`build/ableton-ear` が存在しない場合や別の CPU アーキテクチャ向けの場合は、スキルのフォルダで `./build.sh` を実行します。以降のコマンドも同じフォルダから実行します。

## 対象区間を試聴する

1. **試聴する内容を選ぶ。** Producer Pal でソロを変更する前に、その設定を記録します。
   - 個別トラックを確認する場合は `ppal-update-track(path="t0", solo=true)` を使います。2 トラックの組み合わせを確認するなら両方をソロにします。
   - ミックス全体を確認する場合は、すべてのトラックの `solo` が `false` か確認します。
2. **対象区間を再生する。** たとえば、`ppal-playback(action="play-arrangement", startTime="21|1", loop=true, loopStart="21|1", loopEnd="29|1")` でループ再生します。
3. **Ableton Live の再生音を 4〜8 秒録音する。**

   ```sh
   capture_dir="$(mktemp -d)"
   wav_path="$capture_dir/ableton_capture.wav"
   ./build/ableton-ear --duration 6 --output "$wav_path" && printf '%s\n' "$wav_path"
   ```

   標準出力のピークと RMS を見て、無音でないことを確認します。出力例は `peak=-2.1 dBFS, rms=-14.0 dBFS` です。
4. **再生を止めてソロを復元する。** `ppal-playback(action="stop")` で停止します。録音に失敗した場合も、変更したトラックのソロ設定を元に戻します。
5. **録音を聴いて、依頼された点を確認する。**
   - 出力された WAV のパスを音声入力に対応するツールに渡します。Antigravity の `read_file` が音声を扱える場合はそれを使います。Gemini を使う設定が済んでいる場合は、下記の手順で試聴できます。
   - 必要に応じて `python3 ./scripts/analyze.py <wav-path>` を実行し、ピーク、RMS、クレストファクター、6 帯域のエネルギーバランスを確認します。計測値だけで判断した場合は、結果とあわせて伝えます。
6. **編集結果を確かめる。** 変更を加えた後は同じ区間を録り直し、狙った変化を聴き取れたか報告します。

## Gemini を経由して試聴する

Gemini API を使う設定が済んでいれば、録音した WAV のパスを渡します。スクリプトは音声を Gemini に送り、評価を標準出力に返します。`requirements.txt` の依存関係と Gemini API キーが必要です。

```sh
python3 ./scripts/listen.py --file /path/to/capture.wav
```
