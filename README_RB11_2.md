# ChronoStorm RB11.2 — RA2 原版资源首次运行

基于 RB11.1 完整工程。修复 UI 动态脚本导入及 Rules.ini 每帧线性查询。新增两个回归测试，381/381 通过。测试采用 Pygame 2.6.1、Python 3.13.5、SDL dummy。

## 运行

将自己的 ra2.mix 解压到独立资源目录，安装 requirements.txt，然后在工程目录执行：

```
python main.py --assets "你的RA2资源目录" --edition ra2 --stock-skirmish --credits 10000
```

无地图时使用原版 TMP 素材组成的合成平坦测试场，不是真实原版地图。原版地图与 Cameo 需要补齐 multi.mix、language.mix 等实际资源。未进行完整实机视觉验收、原版地图回归及长时间对局。本版本不包含 MIX 或原版游戏可执行文件。保留 RB11.1 所有功能；直接修改 IniParser.sections 的同长度替换未专门验证。

复现实验（在工程根目录、依赖已安装时）：

```
python -m unittest discover -s tests -v
python QA_RB11_2/smoke.py "你的RA2资源目录" "QA输出目录"
python QA_RB11_2/ini_lookup_benchmark.py "你的RA2资源目录"
```

运行 smoke.py 时设置 SDL_VIDEODRIVER=dummy、SDL_AUDIODRIVER=dummy；必要时设 PYTHONPATH 为工程根目录。输出目录需预先创建。实际测试经过 1200 步、模拟 60 秒，未到胜负结算；玩家通过生产栏回调入队并放置 NAHAND。报告与原始日志在 QA_RB11_2。
