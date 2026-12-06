# ChronoStorm RB11.5

基于 RB11.4 完整源码；不需要再安装历史补丁。原版资源由用户自行提供，源码包不含 MIX 或原版地图。

## 本轮修复
- `game/entities/sprite_geometry.py`：共享像素拾取，排除透明填充、色键和低 alpha 阴影。建筑地基仍可点击。
- `game/entities/unit.py`：载具显示朝向跟随移动控制器，最后一段路径结束也同步；不再重复插值造成拖尾。保留当前八方向 SHP 约定。
- `game/world/world.py`：地面 Bib 先绘制，再绘制主体、动画和单位；玩家移动路线使用动态占地，目标预约包含多格单位完整 footprint。
- `engine/core.py`、`game/ui/ui_manager.py`：窗口失焦与暂停时清空 UI 按压和拖拽状态。
- `tests/test_rb115_interaction.py`：新增九项回归测试。旧拾取测试的全透明正样本调整为有实体像素的测试素材。

## 实测
完整工程 403/403 通过，0 跳过、0 失败；137 个 Python 文件语法检查通过。
原版城市突击战，注入实际 Pygame 鼠标/键盘事件，11 项选中、移动、停止、编组、暂停、恢复、焦点保护检查全部通过。
另以真实鼠标事件下达生产、放置苏军兵营和生产动员兵，650 个 .05 秒更新步，资金 10000 -> 9400，动员兵 2 -> 3。
双方 AI 对局在 427.7 模拟秒自然结束（苏军失败）；与 RB11.4 对局采样完全一致。
原版方向图包含 E1、E2、HTNK 共 24 个姿态；桥梁诊断识别 BRIDGE1/2 各 12 格，当前地形过滤 20 格可通行、4 格阻塞，并不证明桥梁通行正确。

## 运行
```
python -m pip install -r requirements.txt
python main.py --assets "你的RA2资源目录" --edition ra2 --stock-skirmish --map-menu
```
本机复测（在工程根目录）：
```
python -m unittest discover -s tests -v
python -m tools.rb115_retail_interaction --assets "你的RA2资源目录" --output QA
```
QA 输出目录需存在或可创建。生产测试：`python -m tools.rb115_retail_production "你的RA2资源目录" QA`，先建立 QA 目录。
无窗口测试时设置 SDL_VIDEODRIVER=dummy、SDL_AUDIODRIVER=dummy；实际玩家游玩不要设置这两个变量。

## 未完成
本轮不是人工完整对局，没有完成 30 分钟真实时间压力测试。桥梁分层、原版精确建筑锚点和 VXL/HVA 投影、地图初始方向精确映射、步兵子单元格共用、YR、原版任务和存档仍需后续验证。此前三个地图条目的缺失素材问题未重扫。选择和移动语音未成功解析为 WAV/OGG。未修改 GitHub。
