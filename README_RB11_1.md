# ChronoStorm RB11.1 完整集成工程

基于用户上传 ChronoStorm-main.zip，使用 RB11 集成工具成功应用全部38个路径变换。
使用用户上传的 Linux wheels 离线安装 pygame 2.6.1 和 pycryptodome 3.23.0，Python 3.13.5、SDL dummy。

## 实际验证
- 首轮完整测试 375/377，通过后修复 Theater 优先级和更新 RB03 动画收尾回归断言。
- 修复基准测试工具的旧帧残影，加入测试。
- 最终完整测试 379/379，无跳过。compileall 通过。
- 实际无窗口演示遭遇战 58.45 模拟秒，胜利结算；非真实原版资源游戏。
- QA_RB11_1/report.json、日志、skirmish.png 保存实际验收证据。

## 启动（Windows 本地使用匹配系统的依赖）
```cmd
python -m pip install -r requirements.txt
python main.py --skirmish --extended
python -m unittest discover -s tests -v
```

原版资源模式仍需提供合法 RA2/YR MIX 及地图：
```cmd
python main.py --assets "D:\RA2" --edition ra2 --map "D:\RA2\test.mpr" --stock-skirmish
```

未进行真实 MIX、原版地图、实际窗口交互、长时间运行、原版模式存档及完整视觉验收。不得视为 RB12 发布通过。
不包含用户上传的 Linux 依赖 wheels 或原版游戏资源；无需再次应用 RB01–RB11。
RB11_BUILD.json 为原集成基线哈希；QA_RB11_1/report.json 为本轮新增修复哈希。
