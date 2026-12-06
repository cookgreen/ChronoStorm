# ChronoStorm RB11.4

完整工程，基于 RB11.3。无需再应用 RB01–RB11.3 补丁。

## 运行
在项目目录运行 `python -m pip install -r requirements.txt`，将用户合法拥有的 RA2 MIX 资源放入指定目录。
```
python main.py --assets "你的RA2资源目录" --edition ra2 --stock-skirmish --map-menu
```
或者直接测试城市突击战：
```
python main.py --assets "你的RA2资源目录" --edition ra2 --stock-skirmish --map mix:multi.mix:97D325A0 --credits 10000
```
F3 切换调试 HUD 和调试单位标记。常规模式保留操作/任务消息，健康值满的建筑在鼠标不位于其地基上时不显示健康条。

## 改动
- `game/world/shroud.py`：仅对已绘制图层内缘进行软化，不采样隐藏地形，不改变 alpha 及逻辑可见性。当前是独立视觉近似，不是原版 shroud 素材算法。
- `game/world/map.py`：缓存键包含 soft_shroud。
- `game/world/terrain.py` / `engine/radar.py`：从真实 TMP 调色板取样颜色，按一致的像素边界绘制，隐藏格不取样。
- `game/world/world.py` / `engine/core.py`：地图视口独立绘制、F3 调试开关、玩家操作反馈。
- `tests/test_rb114_visual.py`：6 项专项测试。

## 实测
Python 3.13.5，Pygame 2.6.1，SDL dummy。完整测试 394/394，语法检查通过。
城市突击战（97D325A0），双方 StockAI，10000 初始资金，模拟 427.7 秒（4277 个 .1 秒更新步）后自然结算为苏军失败、盟军获胜。两次试验的采样模拟结果一致。最终版抽样绘制平均 44.37 ms（44 次，非实时 FPS）。
雪地和城市各运行 1200 个 .05 秒步，兵营生产、放置通过。
原始资料和截图另附 QA 包；没有将原版 MIX、地图文件或其他零售版素材打入源码包。

## 本地复测
```
python -m unittest discover -s tests -v
python tools/rb114_retail_match.py "你的RA2资源目录" "QA输出目录" mix:multi.mix:97D325A0 temperate 18000
```
先创建输出目录。第二条命令建议设置 SDL_VIDEODRIVER=dummy 和 SDL_AUDIODRIVER=dummy，并在项目根目录设置 PYTHONPATH=.（Windows 使用 set PYTHONPATH=.）。
`rb114_retail_match.py` 仅为双方 AI 自动化测试工具，不会修改用户存档或通过强行删除实体结束游戏。
尚未验证真实玩家完整对局、30 分钟连续运行、精确原版桥梁通行、地基/美术锚点及 VXL/HVA 对照、原版战役和 YR。此前 3 个地图条目的资源缺失问题仍未解决。本轮没有修改 GitHub 仓库。
