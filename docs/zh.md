# 发布前检查不同平台的 Python 包

[30 天试用与维护计划](maintenance-plan.md) · [维护记录](../MAINTENANCE.md)

同一版本的 Windows 和 Linux 安装包都可能单独装得好好的，但项目生成一份跨平台通用的依赖锁文件时，uv 可能只读取其中一个包的依赖说明。假如 Windows 包省略了 Linux 需要的运行库，最后在 Linux 上就可能漏装。

用 `uvx` 可以[一条命令检查 ecCodes 2.50.1](../study/eccodes/preflight.md)，预期退出码为 1。指南还演示了[在首次上传前对比本地构建](../study/eccodes/preflight.md#check-your-own-build)，以及如何用 Wetterdienst 和 atlite 的实际读数验证缺失依赖的影响。两项实验均由我们运行。

**同一个 Python 版本，为什么有人能用、有人报错？** 在 [atlite 的案例](https://github.com/PyPSA/atlite/issues/506#issuecomment-7708046095)里，固定 Python 3.14.4，只改项目声明的 Python 支持范围，uv 读取的包就变了。排查时也要对齐软件包的来源。用 [8 组离线对照](../study/README.md#why-two-maintainers-can-get-different-results)可以复查包索引和本地平铺目录的差异。缩小项目的支持范围可能掩盖问题。

[下载发布版](https://github.com/ingijy/wheel-deps-diff/releases/tag/v0.1.0)后，可以直接用 `python -m pip install` 安装下载的 wheel。也可以在代码仓库根目录，用 Python 3.10 及以上的虚拟环境分别运行以下命令。

```sh
python -m pip install .
wheel-deps-diff examples/before
wheel-deps-diff examples/after
```

第一条检查预期返回 1。报告里 G1 代表 Windows 包，G2 代表 Linux 包。同样假设在 Linux 上使用时，G2 比 G1 多出一个依赖。第二条检查返回 0。修复方法是在两个包中都写入 `runtime-demo==1.0; sys_platform == "linux"`。条件仍然保证只有 Linux 使用这个依赖。

**为什么三个环境都显示没有差异，退出码却是 1？** 运行 `wheel-deps-diff examples/marker-order` 可以看到，两个包只是调换了两个条件的顺序。声明写法不同，实际生效的依赖却一样。遇到别的包时也可能是默认环境没有覆盖关键情况。比如某个依赖只在 Python 3.14 上生效，默认的 3.12 就看不出来。用 `--target linux-x64@3.14.1` 或实际使用的 `--extra` 复查。开发版已增加这条提示，v0.1.0 的退出码与开发版相同。

**先看包支持的 Python 版本。** 假设所有包都要求 Python 3.13 及以上，只有一个包声明了从 3.13 起需要的运行库。v0.1.0 的三个默认环境都用 3.12，都会显示没有差异。运行 `wheel-deps-diff dist/ --target linux-x64@3.13.0` 就能看到差异。开发版会标出所有包都不支持的目标版本，即使声明一致也会提示。

实际发布时，将同一版本的各平台 wheel 文件放入同一层目录，再执行 `wheel-deps-diff dist/`。加上 `--json` 可以获得全部文件名和每份依赖元数据的 SHA-256。返回 2 表示输入不足或无法可靠比较，不能当成验证通过。

在 GitHub Actions 里首次试用时，可以用[这两步](maintenance-plan.md#自愿接入的试点片段)把结果写入运行摘要，让发布流程继续。看到 `different` 时查看差异。若显示 `error` 或缺少状态，说明检查没有完成。

如果试过自己维护的项目，欢迎[反馈试用结果](https://github.com/ingijy/wheel-deps-diff/issues/new?template=trial.yml)。哪一行改变了你的发布决定？哪一行误导了你？如果不打算接入，也欢迎说说原因。反馈公开可见，请勿上传私有包名、日志或文件。

要核对已经公开发布的包，可以运行 `wheel-deps-diff --pypi eccodes==2.50.1`。这个选项会把项目名发给 PyPI，按索引公布的 SHA-256 核对每种不同的元数据。摘要相同的文件共用一份已核对的数据。私有项目请只用本地文件。

程序默认离线，仅比较直接依赖、Python 版本范围、声明的可选功能。它还会用若干固定环境演示差异何时生效。分组不代表谁正确，也不预测安装器一定选中哪个包。没有差异时仍需检查实际安装和运行情况。

我们对三个指定版本的 145 个 wheel 索引条目按摘要核对，实际获取了 21 份不同的元数据，并下载 6 个完整包做对照。ecCodes 2.50.1 和 sherpa-onnx 1.13.8 都有两套依赖声明，uv 新生成的锁文件中分别缺少对应运行库的直接依赖。sherpa-onnx 2.0.4 的 73 个包声明一致，锁文件里也有该依赖。这是特意选取的历史案例，无法推断整个 Python 生态的发生率。

在 [ecCodes 原生构建实验](../study/eccodes/README.md)中，Linux 安装命令执行成功，导入时却找不到运行库。给 Windows 包补上现有的非 Windows 依赖条件后，同一份锁文件能让 Linux 装好运行库，Windows 继续使用自带的 DLL。实验还遇到另一种失败。依赖声明已经一致，但选中的运行库版本缺少 Linux 安装包。发布前仍需在目标平台实际安装并测试。

[重现实验](../study/README.md) · [选项和边界](../README.md) · [报告问题](https://github.com/ingijy/wheel-deps-diff/issues)
