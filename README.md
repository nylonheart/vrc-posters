# vrc-posters

VRChat ワールドのポスター画像。ワールド起動時に VRCImageDownloader で読み込まれる。

- ルート直下: BrassveilExpress（Poster_SheetA/B）
- utsuro-yokocho/: うつろ横丁（T_PosterSheetA/B は 2048、T_Poster1〜4 は 1024）

- 2048x2048 以下にする。比率が元の画像と違う場合は、引き伸ばさずに中央でクロップして表示される
- アトラス（SheetA/B）は各ポスターの位置を元と同じにする
- 同じファイル名で上書きして push すると、次のインスタンスから反映される

## 差し替えスクリプト（tools/）

```
python tools/swap_poster.py list                         # 登録済みの場所
python tools/swap_poster.py swap nfm <画像> --push       # 集会ポスターを両ワールドで差し替え
python tools/swap_poster.py locate <名前> <シート> <今のポスター画像> --world W --label L   # 新しい場所を登録
```

- 場所は tools/slots.json。枠の比率に合わせて中央でクロップして貼る（引き伸ばさない）
- プレビューは tools/_preview/ に出る（git 管理外）
- Windows では `PYTHONUTF8=1` を付けて実行する
