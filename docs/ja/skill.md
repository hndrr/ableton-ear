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

## 編集前後の A/B 比較を回す

音の改善や編集案の検証を依頼されたときに使います。編集を始める前に、このセッションで WAV 2 本を直接聴けるか、下記の Gemini 比較を実行できることを確認します。途中で終了する場合も、手順 5 で変更した設定を確認し、必要な復元を行います。

1. **狙いを決め、元の状態を控える。** 音で確かめたい狙いを一つ決め、元に戻せるミキサーやデバイスの設定を一つ選びます。`ppal-read-track` の `mixer`、または `ppal-read-device` の `params` と `param-values`（利用できる場合）で、対象の ID と元の値を控えます。アレンジメントオートメーションのない設定を選び、変更する再生設定とソロ設定も控えます。
2. **変更前の音を録る。** 対象が入る短いアレンジメントのループを再生します。すでに同じ範囲のループがあるならそれを使い、ループを変更するなら Producer Pal の Direct Live API などで元の範囲と有効状態を先に読みます。ループ先頭から再生し、録音開始が遅れても対象の音が入るよう、2 周分以上を収めます。元のループを読んだり再利用したりできない場合は、ループ設定を保ち、2 回とも対象の手前の同じ位置から再生します。特徴的な音を手がかりに、両方に対象のフレーズが入っていることを確認します。上の録音コマンドに決めた録音時間を渡し、新しい一時ディレクトリに `before.wav` として保存します。音が録れたことを確認してから再生を止めます。
3. **変更を一つ試す。** 控えた ID に対して `ppal-update-track` または `ppal-update-device` を実行し、実際に設定された値を読み返します。元の値のままなら、その試行を終了します。同じ箇所を同じ位置、ソロ設定、録音時間で再生して `after.wav` に録り、録音後に再生を止めます。
4. **前後の音を比較する。** 2 本の WAV を元の狙いに照らして聴き比べます。同じフレーズを比べ、音量差や意図しない悪化も確認します。必要なら下記の Gemini コマンドを使います。採用には、実際に聴いて改善が確認できることが必要です。
5. **採用するか元に戻す。** 採否を反映する前に、対象の現在値を再確認します。狙いに対して明確に改善し、問題のある副作用が聴こえなければ採用します。同等、悪化、判定不能、録音やツールの失敗の場合は、同じ Producer Pal の更新操作で元の値に戻し、読み直して確認します。すでに元の値ならそこで完了です。別の編集が重なっていた場合は、現在値を保持し、競合を報告します。書き込みの結果が不明なら、自分の変更が反映されたかを読んでから復元します。復元を確認できなかった場合は、その旨を報告します。試聴用の再生設定やソロは、失敗時も復元します。

次の変更を試す場合は、新しい変更前の音を録ります。狙いが達成されたか、次に試す根拠が得られなくなったら終了し、試した変更、聴こえた差、採用または復元の結果を報告します。

### Gemini で A/B 比較する

2 本の WAV を同時に送り、`verdict` と聴こえた根拠を示す `reason` を JSON で受け取ります。`keep` なら採用できます。`revert`、`inconclusive`、またはコマンドの失敗時は元の値に戻します。

```bash
python3 ./scripts/listen.py --compare /path/to/before.wav /path/to/after.wav \
  --goal "Give the kick more definition while preserving the bass weight."
```

## Gemini を経由して試聴する

Gemini API を使う設定が済んでいれば、録音した WAV のパスを渡します。スクリプトは音声を Gemini に送り、評価を標準出力に返します。`requirements.txt` の依存関係と Gemini API キーが必要です。

```sh
python3 ./scripts/listen.py --file /path/to/capture.wav
```
