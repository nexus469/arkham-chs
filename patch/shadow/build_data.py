"""《阿卡姆之影》：译文写进英文台词表，中文字体装进字体包 → pack/ 下两个同名文件，替换游戏里的。
游戏目录 = 放着 *.bundle 的那个文件夹，里面要是英文原版。要 UnityPy。"""
import json, sys
from pathlib import Path
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent / "common"))
import UnityPy
import linebreak as L
from env import GAME, WORK, rows
OUT = WORK / "pack"; EN = "localization-string-tables-english(unitedstates)(en-us)_assets_all.bundle"; FONT = "application_assets_all.bundle"
FONTS = {6527687598525308314: "MPLUS1-SemiBold SDF", -4367985554802277368: "NotoSansKR-Bold SDF"}; TABLE = 5541834754859351596   # 两款后备字体；“哪种语言用哪款后备字体”的表
ASC, DESC = 1.16, -0.288   # 上下留白，跟思源黑体原版一样，两行字才不会叠在一起
def save_tree(o, t):
    """save_typetree，补上 UnityPy 漏的一处：英文表的 references 里有空引用（rid -2，没有 data），读得出、写不回"""
    from UnityPy.helpers import TypeTreeHelper as T
    if not hasattr(T, "_wv"): T._wv = T.write_value; T.write_value = lambda v, n, w, c: None if n is None else T._wv(v, n, w, c)
    E = [x for x in (t.get("references") or {}).get("RefIds", []) if "data" not in x]
    for x in E: x["data"] = None
    o.save_typetree(t)
    for x in E: del x["data"]
def tables(env):
    """{表名: (对象, 内容)}"""
    r = {}
    for o in env.objects:
        if o.type.name == "MonoBehaviour" and "m_TableData" in (t := o.read_typetree()): r[t["m_Name"].removesuffix("_en-US")] = (o, t)
    return r
def text():
    R = list(rows(H / "text/lines.tsv")); ra = L.rights(); new = {}; bad = []; pages = 0
    for r in R:
        t, z = r["table"], r["zh"]; k = (t, int(r["id"])); new[k] = z if r["category"] == "-" else ra(t, r["key"], z) or L.export_en(t, r["category"], z)   # “-”：游戏里没用上的句子，原样写
        if r["category"] == "-" or L.route(t, r["category"], z) != "字幕" or "-->" in z or not any(map(L.han, z)): continue
        P = L.pages_en(new[k]); pages += len(P)   # 照游戏的算法翻页核对：每页最多两行、每行不超上限、一个字不少
        if L.bare("".join(P)) != L.bare(z) or any(p.count(L.EN_BR) > 1 or len(p) > L.EN_MAX or max(map(len, p.split(L.EN_BR))) > L.MAXC for p in P): bad.append((r["key"], z, P))
    ra.end(); assert not bad, ("字幕排不下", bad[:5]); env = UnityPy.load(str(GAME / EN)); hit = set(); want = {}
    for t, (o, d) in tables(env).items():
        for e in d["m_TableData"]:
            z = new.get((t, e["m_Id"]))
            if z is not None: hit.add((t, e["m_Id"])); e["m_Localized"] = z
        save_tree(o, d); want[t] = d["m_TableData"]
    assert hit == set(new), ("游戏里没有这些条目，版本不同？", len(set(new) - hit), list(set(new) - hit)[:5]); (OUT / EN).write_bytes(env.file.save(packer="lz4"))
    assert {t: d["m_TableData"] for t, (_, d) in tables(UnityPy.load(str(OUT / EN))).items()} == want, "回读不一致"; print("写入", len(hit), "条，字幕", pages, "页")
def font():
    from PIL import Image
    D = json.loads((H / "fonts/font.json").read_text("utf8")); G = []; C = []; img = Image.open(H / "fonts/atlas.png"); px = img.tobytes()
    for l in (H / "fonts/glyphs.tsv").read_text("utf8").splitlines()[1:]:
        i, *m = l.split("\t"); u = m.pop(); w, h, bx, by, ad, x, y, rw, rh, s = map(float, m)
        G.append({"m_Index": int(i), "m_Metrics": {"m_Width": w, "m_Height": h, "m_HorizontalBearingX": bx, "m_HorizontalBearingY": by, "m_HorizontalAdvance": ad}, "m_GlyphRect": {"m_X": int(x), "m_Y": int(y), "m_Width": int(rw), "m_Height": int(rh)}, "m_Scale": s, "m_AtlasIndex": 0, "m_ClassDefinitionType": 0}); C += [(int(c, 16), int(i)) for c in u.split()]
    C = [{"m_ElementType": 1, "m_Unicode": c, "m_GlyphIndex": i, "m_Scale": 1.0} for c, i in sorted(C)]; env = UnityPy.load(str(GAME / FONT)); by = {o.path_id: o for o in env.objects}
    for i, n in FONTS.items():
        o = by[i]; t = o.read_typetree(); assert t["m_Name"] == n; f = t["m_FaceInfo"]; f.update(D["face"][n]); f.update(m_AscentLine=ASC * f["m_PointSize"], m_DescentLine=DESC * f["m_PointSize"]); t.update(D["asset"], m_GlyphTable=G, m_CharacterTable=C); o.save_typetree(t)
        a = by[t["m_AtlasTextures"][0]["m_PathID"]]; x = a.read_typetree(); x.update(m_Width=img.width, m_Height=img.height, m_TextureFormat=1, m_CompleteImageSize=len(px), m_MipCount=1, m_StreamData={"offset": 0, "size": 0, "path": ""}); x["image data"] = px; a.save_typetree(x)
    o = by[TABLE]; t = o.read_typetree(); f = t["_fallbackFontTable"]; assert [x["m_Code"] for x in f["m_Keys"]] == ["ja-JP", "ko-KR"]; f["m_Keys"].append({"m_Code": "en-US"}); f["m_Values"].append(dict(f["m_Values"][0])); o.save_typetree(t)   # 英语也用中文后备字体
    (OUT / FONT).write_bytes(env.file.save(packer="original")); print("字体", len(G), "个字形，", len(C), "个字")
if __name__ == "__main__": OUT.mkdir(parents=True, exist_ok=True); text(); font()
