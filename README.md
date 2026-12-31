# 蝙蝠侠阿卡姆中文 Wiki _(arkham-chs)_

[![网站页面：阿卡姆之城](docs/site.jpg)](https://nexus469.github.io/arkham-chs/)

《蝙蝠侠：阿卡姆》系列七部作品的中英对照文本，以及简体中文补丁的构建代码。

网站地址：<https://nexus469.github.io/arkham-chs/>

## 目录

- [网站内容](#网站内容)
- [中文补丁](#中文补丁)
  - [环境要求](#环境要求)
  - [构建](#构建)
  - [安装与卸载](#安装与卸载)
  - [常见问题](#常见问题)
- [目录结构](#目录结构)
- [反馈](#反馈)
- [致谢](#致谢)
- [版权声明](#版权声明)
- [许可证](#许可证)

## 网站内容

收录七部作品的剧情对白、界面文字和游戏内资料，共 10 万余条，均为中英对照，支持中英文检索。内容涉及剧透。

### 作品

文本分为主线、支线、环境对话、战斗语音、玩法和界面等类别，主线按剧情顺序排列。部分作品不含其中某些类别。

| 作品 | 条数 | 专属内容 | 数据 |
|---|---|---|---|
| [阿卡姆疯人院](https://nexus469.github.io/arkham-chs/asylum/index.html)<br>Batman: Arkham Asylum，2009 | 6,777 | 病人访谈录音 35 盘、阿卡姆编年史 24 段、谜语 51 条 | [表格](games/asylum/README.md) |
| [阿卡姆之城](https://nexus469.github.io/arkham-chs/city/index.html)<br>Batman: Arkham City，2011 | 15,175 | 阿卡姆之城故事 62 篇、访谈录音和电话留言 42 段、谜语 71 条、2 个 DLC | [表格](games/city/README.md) |
| [阿卡姆骑士](https://nexus469.github.io/arkham-chs/knight/index.html)<br>Batman: Arkham Knight，2015 | 37,925 | 哥谭故事 40 篇、录音带 21 盘、AR 挑战 92 个、谜语 40 条、模型和概念图 219 个、9 个 DLC | [表格](games/knight/README.md) |
| [阿卡姆起源](https://nexus469.github.io/arkham-chs/origins/index.html)<br>Batman: Arkham Origins，2013 | 30,478 | 案件档案 9 起、录音 20 段、哥谭情报 32 篇、挑战 62 个、2 个 DLC 和联机版 | [表格](games/origins/README.md) |
| [阿卡姆起源 黑门监狱](https://nexus469.github.io/arkham-chs/blackgate/index.html)<br>Batman: Arkham Origins Blackgate，2013 | 1,778 | 侦探案件 14 件、猫女的台词与字条、概念图与过场画面 47 张 | [表格](games/blackgate/README.md) |
| [阿卡姆 VR](https://nexus469.github.io/arkham-chs/vr/index.html)<br>Batman: Arkham VR，2016 | 1,618 | 案件档案 3 份、谜语 9 条 | [表格](games/vr/README.md) |
| [阿卡姆之影](https://nexus469.github.io/arkham-chs/shadow/index.html)<br>Batman: Arkham Shadow，2024 | 13,183 | 现场调查 6 处、病人录音带 14 盘、回声 19 段、赛勒斯·平克尼的日志 | [表格](games/shadow/README.md) |

### 人物

收录 80 余名人物，每人一页，列出登场作品、游戏内档案和台词。同一人物的不同身份合并为一页，例如芭芭拉·戈登包括神谕和蝙蝠女。

### 资料

汇总七部作品中的同类内容。

| 栏目 | 内容 |
|---|---|
| 地点 | 岛屿、街区、建筑和房间，按层级排列 |
| 组织 | 警方、企业、媒体、帮派和秘密组织 |
| 武器装备 | 蝙蝠侠、其他角色及敌人的装备和载具 |
| 招式与升级 | 格斗、潜行、移动等招式及升级效果 |
| 战衣与皮肤 | 各角色战衣和蝙蝠车外观 |
| 谜语 | 谜语人的谜语及谜底 |
| 案件 | 犯罪现场的案情、证物和真相 |
| 挑战 | 格斗、潜行、竞速等挑战地图及目标 |
| 录音 | 访谈录音、录音带和电话留言 |
| 故事 | 可解锁的短篇、地点介绍、编年史和日志 |
| 失败画面台词 | 蝙蝠侠落败后反派和盟友的台词 |
| 译名表 | 全系列名词的中英对照及旧译名 |

## 中文补丁

补丁将游戏文字替换为简体中文，保留英文配音。效果如下。

<table><tr>
<td align="center" width="33%"><img src="site/images/shots/asylum-2.jpg" alt="阿卡姆疯人院"><br>阿卡姆疯人院</td>
<td align="center" width="33%"><img src="site/images/shots/city-4.jpg" alt="阿卡姆之城"><br>阿卡姆之城</td>
<td align="center" width="33%"><img src="site/images/shots/knight-6.jpg" alt="阿卡姆骑士"><br>阿卡姆骑士</td>
</tr></table>
<table><tr>
<td align="center" width="50%"><img src="site/images/shots/origins-2.jpg" alt="阿卡姆起源"><br>阿卡姆起源</td>
<td align="center" width="50%"><img src="site/images/shots/blackgate-1.jpg" alt="阿卡姆起源 黑门监狱"><br>阿卡姆起源 黑门监狱</td>
</tr></table>
<table><tr>
<td align="center" width="50%"><img src="site/images/shots/vr-4.jpg" alt="阿卡姆 VR"><br>阿卡姆 VR</td>
<td align="center" width="50%"><img src="site/images/shots/shadow-1.jpg" alt="阿卡姆之影"><br>阿卡姆之影</td>
</tr></table>

本仓库不提供编译好的补丁，需使用正版游戏自行构建。单部作品的构建时间为数秒至数分钟。

### 环境要求

- 英文原版正版游戏
- [Python](https://www.python.org/downloads/) 3.12 或更高版本

### 构建

下载或克隆本仓库，在 `patch` 目录下安装依赖并下载字体。此步骤只需执行一次，字体约 130 MB。

```
cd patch
pip install -r requirements.txt
python fonts/get.py
```

指定作品代号和游戏目录，开始构建。

```
python build.py city --game "D:\SteamLibrary\steamapps\common\Batman Arkham City GOTY"
```

| 作品 | 代号 |
|---|---|
| 阿卡姆疯人院 | `asylum` |
| 阿卡姆之城 | `city` |
| 阿卡姆骑士 | `knight` |
| 阿卡姆起源 | `origins` |
| 阿卡姆起源 黑门监狱 | `blackgate` |
| 阿卡姆 VR | `vr` |
| 阿卡姆之影 | `shadow` |

构建过程不会修改游戏目录。完成后输出如下信息，压缩包位于 `patch\_out\`。

```
  台词包 976 / 976
  台词 14820 处，按段存的文件 1002 个，29 MB
做好了：……\patch\_out\city-chs.zip，36 MB，110 秒
```

译文修改、字体更换和代码结构见 [patch/README.md](patch/README.md)。

### 安装与卸载

退出游戏，将压缩包解压至游戏目录，并将游戏语言设为英语（English）。

除《阿卡姆之影》外，补丁只新增文件，不改动原文件，删除新增文件即可卸载。《阿卡姆之影》需替换两个原文件，安装前请先备份，步骤见[作品说明](games/shadow/README.md#安装)。各作的具体文件见压缩包内的 `说明.txt`。

### 常见问题

| 现象 | 处理方法 |
|---|---|
| 提示缺字体文件 | 运行 `python fonts/get.py` |
| 提示目录不是游戏目录 | 在 Steam 库中右键游戏，选择“管理 → 浏览本地文件”，使用打开的目录 |
| 提示文件不是英文原版 | 游戏文件曾被其他汉化修改。在 Steam 中验证游戏文件完整性后重新构建 |
| 安装后仍显示英文 | 确认游戏语言为英语。阿卡姆疯人院、阿卡姆之城、阿卡姆骑士、阿卡姆起源可查看游戏目录下的 `CHS\log_*.txt`，其中记录了未生效的文件及原因 |
| 部分文字仍为英文 | 贴图中的文字和部分作品的制作人员名单未翻译 |

## 目录结构

```
arkham-chs
├─ games/     各作品的中英对照数据
├─ shared/    人物、译名、地点等共用数据
├─ site/      网站生成程序、样式和图片
├─ patch/     补丁构建代码和译文
└─ docs/      说明文档配图
```

运行 `python site/build.py` 可在本地生成网站，输出目录为 `site/out/`。

## 反馈

如发现错字、误译或说话人标注错误，请提交 [Issue](../../issues)，并注明作品和原句。

译文依据英文原文重新翻译，由 AI 翻译，人工确定译名并审校。译名以网站的[译名表](https://nexus469.github.io/arkham-chs/library/glossary.html)为准。

## 致谢

- 字体：[思源黑体、思源宋体](https://github.com/adobe-fonts)、[资源圆体](https://github.com/CyanoHao/Resource-Han-Rounded)、[马善政楷书](https://github.com/googlefonts/mashanzheng)，使用位置见[字体说明](patch/fonts/字体.md)
- 工具：[jieba](https://github.com/fxsjy/jieba)、[fontTools](https://github.com/fonttools/fonttools)、[UnityPy](https://github.com/K0lb3/UnityPy)、[Zig](https://ziglang.org)

## 版权声明

本项目由玩家制作，非官方、非营利，与华纳兄弟、DC、Rocksteady、Meta 等公司无关。仓库不含游戏本体，请支持正版。

游戏原文、图片、角色和商标的权利归原权利人所有，本项目仅为介绍和学习目的引用。权利人如有异议，请提交 [Issue](../../issues)，相关内容将尽快删除。

## 许可证

代码采用 [MIT 许可证](LICENSE)，不适用于游戏原文、图片和译文。
