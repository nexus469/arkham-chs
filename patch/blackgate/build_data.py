"""《阿卡姆起源 黑门监狱》：text/lines.tsv + 游戏的 ozzyarchive.ara → pack/GameData/ozzypatcharchive.ara（原包不动，游戏先找补丁包）"""
import sys
from pathlib import Path
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent / "common"))
import font, linebreak, pack
from env import rows
if __name__ == "__main__": font.main(); pack.main([(int(r["table"]), r["key"], int(r["seg"]), linebreak.cook(r["zh"])) for r in rows(H / "text/lines.tsv")])
