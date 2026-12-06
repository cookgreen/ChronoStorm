# ChronoStorm RB11 — 集成构建与质量验收

状态：集成工具与第一轮缺陷修复已交付；完整工程及真实资源验收仍被环境限制阻塞。
本包不是已经通过零售版验收的完整游戏。

## 1. 一键构建

基准：cookgreen/ChronoStorm @ f23b2ef53238ee87f0a90a889b2754ee6a38d60e。
推荐使用该提交的干净源码，不需要再手动安装 RB01–RB10。
如果已有前置版本，保留原有 `.rb*-backup` 文件夹。未知本地修改会被拒绝。

```powershell
git clone https://github.com/cookgreen/ChronoStorm.git
git -C ChronoStorm checkout f23b2ef53238ee87f0a90a889b2754ee6a38d60e
python apply_rb11.py "ChronoStorm" --check
python apply_rb11.py "ChronoStorm" --output "ChronoStorm_RB11_Build"
```

`--check` 不写入任何文件。`--output` 创建新的完整源码目录，保留原目录；
如目录含零售资源也会复制，注意磁盘空间。`--install` 是原地安装替代方案，
会备份既有文件。输出目录不得位于原目录内。不要同时运行游戏或修改源文件。
如使用 ZIP 获取原始仓库，可从
https://github.com/cookgreen/ChronoStorm/archive/f23b2ef53238ee87f0a90a889b2754ee6a38d60e.zip
下载并解压。安装器自身不下载资源、不联网、不推送 GitHub。

## 2. 本机质量验收

建议 Python 3.11 或 3.12（与上游 CI 一致）。先安装依赖。

```powershell
cd ChronoStorm_RB11_Build
python -m pip install -r requirements.txt
python run_rb11_qa.py --checkout . --assets "你的合法RA2资源目录" --edition ra2 --map "你的原版地图.mpr"
```

也可从本包目录指定 `--checkout` 运行。报告默认保存在 `rb11-qa-output`。
对于 YR 改用 `--edition yr` 和对应资源。`--maps-only` 仅执行地图依赖扫描。
程序会执行上游完整 unittest、编译检查、无窗口基准、零售资源扫描与地图探测。
依赖缺失、资源缺失、命令失败或跳过均显式报告。即使所有探测返回成功，
也不代表完成手动对局验收。参照 QA/manual_acceptance.md。
注意：MIX 资源不包含在本包内；使用自己合法持有的游戏资源。

## 3. 实际执行范围

- 重新读取此前七个阶段的补丁、清单和隔离测试环境。
- 统一 38 个受管理路径（19 个现有文件、19 个新增文件）。
- 其中 10 个原始文件已通过 Git blob 哈希验证并完成本地补丁链；19 个新增文件也已验证。
- 另外 9 个原始文件通过 GitHub 接口核对版本哈希及补丁锚点，
  未能将其完整字节搬入本地执行环境，未做本地全链安装。
- 7 项安装器检查通过（29 路径的真实子集，完整性拒绝、重装、冲突、阶段恢复、复制）。
- 159 项隔离回归：156 通过、3 跳过；新增 6 项通过。
- 合成 128×128 寻路基准 12 例，可达性和路径成本与普通 A* 一致。
  本次单次合计普通 A* 377.336 ms、区域寻路 294.458 ms；不是实际游戏帧率。
- 新增跨模块测试：从 0 初始资金采集 125 单位资源并完成费用 120 的生产，剩余 5。
- 修复演示采矿逻辑允许未完工/已毁建筑采集、非有限时间输入、
  超大时间步空转问题；生产时间参数增加非有限输入防护。

## 4. 未完成项目（RB12 发布阻塞）

完整 135 文件上游工程无法通过当前网络环境直接下载；仅访问 GitHub 文件接口。
当前 Python 环境缺 Pygame，未发现原版 MIX 与地图资源。
因此未执行完整工程测试、真实游戏渲染、原版地图回归、完整真实遭遇战，
也未验证新生产队列/AI 编队/战役存档。缺陷清单与验收矩阵见 QA。
未向 GitHub 写入任何内容。

## 5. 文件

- apply_rb11.py: 一键按路径串联阶段安装、校验、备份及冲突保护
- manifest.json: 38 个路径的阶段变换与已验证哈希
- payload/: RB01–RB11 新增/替换代码
- run_rb11_qa.py: 全项目验收工具（复用上游已有验证器）
- QA/: 实际测试日志、源代码核对记录、合成基准及手动验收清单

本包的版本交付不代表原版引擎兼容程度，也不代表 RB11 已达到发布门槛。
