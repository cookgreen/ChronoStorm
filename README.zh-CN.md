<div align="center">

# ChronoStorm · 超时空风暴

### 用 Python 重新构建红色警戒 2。

**独立开源 RTS 引擎 · 原版资源兼容 · 面向未来的 Mod 创作**

[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Alpha](https://img.shields.io/badge/development-RB13%20Alpha-BF573D)](README_RB13.md)
[![CI](https://github.com/cookgreen/ChronoStorm/actions/workflows/alpha-ci.yml/badge.svg?branch=main)](https://github.com/cookgreen/ChronoStorm/actions)

[获取源码](https://github.com/cookgreen/ChronoStorm/archive/refs/heads/main.zip) · [快速试玩](#快速试玩) · [开发视频](https://www.youtube.com/@ckgndodocat) · [反馈问题](https://github.com/cookgreen/ChronoStorm/issues/new) · [English](README.md)

</div>

![ChronoStorm 实际运行截图：原版地图、苏军基地、雷达及生产栏](https://media.moddb.com/images/members/4/3399/3398047/2026-11-30_19-30-05-10.png)

*2026 年 11 月 30 日 Windows 实际运行截图，来自较早版本，使用本地原版资源，不是概念图。*

## 这是什么项目？

ChronoStorm 使用 Python 和 Pygame 从零实现《命令与征服：红色警戒 2》的独立开源引擎，并以《尤里的复仇》兼容为后续目标。它不是原版 EXE 补丁，也不是原版游戏的再发行，而是一个可阅读、可扩展、面向 Mod 与原创 RTS 开发的引擎。

**现在已经可以加载原版 RA2 地图，建设基地、采矿、生产部队、与 AI 交战、保存与恢复游戏，并进入胜负结算。** 当前仍为源码 Alpha，欢迎试玩和反馈。

## RB13 实际成果

| 游戏体验 | 引擎能力 |
| --- | --- |
| 原版元素主菜单、战役浏览器、遭遇战大厅 | MIX、TMP、SHP、PAL、VXL/HVA、BAG/IDX、INI 读取 |
| 基地建设、电力、经济与生产 | 数据驱动的单位、建筑、武器 |
| 选兵、编组、摄像机、迷雾及雷达 | 区域寻路与 A* 回退 |
| 暂停、结算、重赛与原版地图存档 | 桥面/桥下独立占地与脚本桥梁状态 |
| 自定义战役任务 | 事件、动作、任务变量及状态恢复 |

- RB13 整合版 474 项自动化测试全部通过，[对应 GitHub CI 已通过](https://github.com/cookgreen/ChronoStorm/actions/runs/47625280402)。
- 原版资源验收发现 97 个多人地图目录条目（含模式变体），17 个原版 UI 元素成功加载。
- 原版地图 AI 对战在模拟 8 分 8 秒后自然结束，进入胜利结算。
- 真实对局存档可恢复生产、移动、采矿和交战状态。
- 固定负载性能分析中，耗时由 24.31 秒降低至 16.32 秒，测试终点像素一致；并非实机 FPS 测量。

[RB13 开发说明](README_RB13.md) · [性能与整合报告](docs/rb13-integration-performance.md) · [开发历史](docs/development-history.md)

## 快速试玩

> 当前暂无独立安装器及正式 GitHub Release。请获取源码，并使用自己合法持有的红警 2 游戏资源。

**第一步：获取源码、安装依赖。**

```bash
git clone https://github.com/cookgreen/ChronoStorm.git
cd ChronoStorm
python -m pip install -r requirements.txt
```

推荐 Python 3.11 / 3.12（CI 测试版本），Windows 也可运行 `setup_windows.cmd` 安装依赖。

**第二步：准备本地游戏资源。** 已验证的 RA2 配置使用 `ra2.mix`、`language.mix` 和 `multi.mix`。资源可留在原游戏目录，或自行放入 `assets/mix`。

**第三步：启动。**

Windows：

```cmd
run.bat --assets "D:\RA2" --edition ra2
```

Linux / 其他 Python 环境（在项目目录运行）：

```bash
python main.py --menu --assets "/path/to/RA2" --edition ra2
```

进入主菜单，选择 Skirmish，选择地图、阵营及 AI 难度。战役浏览器支持自定义 ChronoStorm 任务，原版数字任务脚本尚未完整兼容。

没有原版资源也可以试玩无素材原型：

```bash
python main.py --skirmish --extended
```

### 操作与诊断

| 操作 | 按键 |
| --- | --- |
| 选择单位 | 左键 / 框选 |
| 移动或攻击 | 右键 |
| 编组 | Ctrl + 数字 / 数字召回 |
| 摄像机 | 屏幕边缘、方向键、右键或中键拖动、Home 聚焦 |
| 暂停 | 遭遇战中 Esc / P |
| 保存 | F5；从主菜单 Load Game 恢复 |
| 调试信息 | F3 |

```bash
python -m tools.rb13_doctor --assets "/path/to/RA2" --edition ra2
```

## 当前限制

RB13 是持续开发阶段，不是原版完全兼容版本。97 个地图目录记录并不等于全部可玩，部分资源依赖仍有缺失。步兵子单元格、工程师交互、海空军、原版 AI 与战役操作码、精确 VXL/VPL 渲染、完整断桥修桥机制、YR 兼容性及 Mod 支持仍需完善。30 分钟真实时间压力测试和人工完整对局尚未完成验收。

## 参与开发

欢迎红警玩家、Mod 作者和开发者参与。当前最需要的是可复现的真实试玩反馈：地图名称、Python/Pygame 版本、复现步骤、实际效果与预期效果、截图或报错日志。性能问题可附 FPS / Update / Draw 数据。请勿上传原版 MIX 或提取的游戏美术及音频。

如果喜欢这个项目，欢迎 Star，让更多 RTS 玩家发现它。

[提交问题](https://github.com/cookgreen/ChronoStorm/issues/new) · [查看开发记录](https://github.com/cookgreen/ChronoStorm/commits/main/) · [开发视频](https://www.youtube.com/@ckgndodocat)

## 许可与版权

ChronoStorm 自有源码采用 [MIT 许可](LICENSE)，全部开发在 main 分支进行。本项目是独立的粉丝开源引擎，并非 Electronic Arts 官方产品或原版游戏发行包。原版美术、数据、音频及商标不属于本项目 MIT 许可范围，不随源码分发；截图仅用于展示本地原版资源下的引擎运行效果。

### 体素渲染器（RB14-V.42 正式启用）
默认使用 Ordered RLE 和原版观测阵营色阶，无需编辑 Rules.ini。旧 `ChronoStormVoxelRaster=splat` 自动迁移至 `ordered`，矩形 Splat 绘制已删除。Solid/Fixed 保留用于诊断；不支持的姿态回退至 Fixed 并记录原因。详见 [迁移说明](docs/RB14-ordered-default.md)。
