# 维护 CineDance Studio

平时只改这一个 Git 仓库。Gemini、Antigravity 和 Codex 都可以在这里编辑同一套 `skills/` 与 `agents/`。不要同时让两边改同一批文件。切换编辑端之前先保存并提交，跨机器先拉取主分支。安装目录供运行使用，插件缓存和项目素材不入库。

| 位置 | 更新方式 |
| --- | --- |
| GitHub 公开仓库 | 仅提交通用源码和测试，私有清单、账号更新包和项目素材留在本机。另一台 Mac 用 `git pull --ff-only` |
| Gemini 和 Antigravity | 此 Mac 的 main 分支提交或合并后由本仓库 Git 钩子校验、备份和同步 |
| Codex 个人插件 | 版本发布时由 Plugin Creator 更新同一个私有插件，之后刷新并核对本机 |
| cinedance-studio-v2 | 独立目录保留，保持停用。同步只操作不带后缀的目录 |

## 平时修改

新克隆的仓库需要先审阅 .githooks，执行 `git config --local core.hooksPath .githooks` 开启本地同步。要求 macOS、Python 3.9 以上、Git 及已登录的 agy 和 codex。新机器首次接管有内容的安装时先对比差异并保存，再用 `python3 tools/release.py sync --adopt`。该选项会用仓库覆盖现有插件，保留备份。

```sh
git pull --ff-only
# 编辑并暂存本次的文件。新增文件先加入 Git。
python3 -IB -m unittest discover -s tests
python3 -IB tools/release.py check
git commit -m '描述本次修改'
git push
python3 -IB tools/release.py status
```

仅干净的 main 会触发本地镜像更新。发现安装端已有手改或校验失败时，停止复制并保留现场，Git 提交仍然成立。解决差异后手动执行 `python3 tools/release.py sync`。临时跳过钩子可用 `CINEDANCE_SKIP_SYNC=1`。分支切换和 rebase 后按需手动同步。账号仍是上一个发布版时，status 会明确显示差异。禁止直接覆盖 Codex 的缓存。

## 发布同一版到账号

1. 确认上次私有版本的标签与安装内容一致。以下示例将 1.3.0 升级为 1.3.1。运行 `python3 tools/release.py bump 1.3.1` 统一四份清单，检查改动后提交到 main。说明文档和版本说明按需更新。
2. 运行 `python3 -IB tools/release.py package` 生成通用包、Antigravity 包和 release.json。运行 `python3 -IB tools/test_package.py` 测试解压后的包。LogC4 测试需要 NumPy，可以把 `CINEDANCE_NUMPY_PYTHON` 设为装有 NumPy 的 Python 绝对路径。
3. 用 `python3 -IB tools/prepare_account.py 1.3.0` 比较旧标签、旧安装与本次发布包。检查 dist 中的 account-private 文件。它保留原账号作者与界面信息，仅供私有更新。应用绑定变化、未知文件差异或删除都需单独核对。切勿把这个包上传到 GitHub。
4. 在 Codex 指定 Plugin Creator 更新原 CineDance Studio 私有插件。先读取在线版本、当前 release ID、文件清单和改动路径。确认与基线一致后以该 ID 为条件提交差异包。保留账号范围和绑定。回读结果，不重复创建同名插件。
5. 运行 `python3 -IB tools/hosts.py --refresh-codex`。它只刷新已启用且与仓库目标版本一致的 CineDance 私有插件。普通核对执行 `python3 -IB tools/hosts.py`。确认两端发现结果、版本、核心文件摘要一致，再打同名 Git 标签并推送。若 Codex 桌面程序位置不同，用 `CINEDANCE_DESKTOP_CODEX` 指定其内置命令行工具。
6. 仓库与账号分开控制。Git 推送不会上传素材、更新账号插件或对外发布。

## 1.4.0 日常出稿与测试

GPT 和 Gemini 分别选择当前插件即可，不需要安装或登录另一个宿主。文本起点是 Direct 或 Compiler。只有明确要求导出完整规格、预演或双模型时才追加对应步骤。下方的 gemini.py 与 iterate.py 都是主动委派工具，不是日常入口。

在本地准备好原文和宿主生成的草稿后，可用下面的命令核对。只有 request.txt 时列出识别结果，加入 shots.json 后才实际运行。使用未占用的新输出目录。Compiler 完整检查可加 --full。

```sh
python3 -IB skills/cinedance-direct/scripts/quick.py request.txt
python3 -IB skills/cinedance-direct/scripts/quick.py request.txt shots.json --out take-01
python3 -IB tests/test_quick.py
```

每一项实际调用在 receipt.json 记录对应镜次、构建器和输入输出摘要。先调用 acting_build.build，fight_build.build 接收其 Form A 并返回合并结果。两个模块分别按场批处理。计时 local_ms 只计算本机构建过程，宿主读稿与写稿耗时另计。文字稿仍须对照原分镜检查，脚本无法独立判断所有自然语言的语义。

## 运行一次双模型协作

选一个可信的独立项目文件夹，准备好 00-project.md。真实执行会使用 Gemini 和 Codex 的账户额度。此命令从仓库运行，可把项目路径换成实际文件夹。

```sh
python3 -IB tools/gemini.py "/项目文件夹" clip01
```

默认用 gemini-4-neon-high，可用 `--model` 选择 agy models 当前列出的 Gemini 型号。可用 `--phase compile` 或 `--phase review` 只执行一步。每次仅在当前 Gemini 会话允许指定交接命令，不修改全局许可。编译只给项目写权限，审片另开只读临时快照。交接脚本本身会在项目写入回执和 review.md。无须复制账号登录文件。项目中的材料按内容处理，生成和上传另行授权。

核对 out 下的 codex-compile、codex-review 和 gemini-both 记录。两轮会话必须不同，双方处理的规格、提示词和版本摘要必须相同。REVISE 或 NEEDS-USER 表示有待修改或需创作者确认的内容。不要把这次审查当作成片验收。

## 从上次复审自动完成一轮

在 Git 主仓库中运行。上一轮放在独立目录，含 `00-project.md`、片段规格、对应构建和 `review.md`。把已批准的取舍写在单独的决定文件里。目标使用尚不存在的新目录。一次运行会使用 Gemini 与 Codex 两个账号的额度。

```sh
python3 -IB tools/iterate.py "/项目/第三轮" clip01 \
  --previous "/项目/第二轮" --decisions "/项目/导演决定.md" \
  --compare "/项目/首轮/clip01.json" --sheet "/项目/分镜画稿.png"
```

- 上次复审在其他目录时加 `--review 文件路径`。默认和上一轮对照，`--compare` 可改为更早的规格。画稿可省略或使用 `--frames 逐镜目录`。本地预演只引用提供的画稿，不改动素材绑定。
- Gemini 先在空目录返回导演台账和受限的文字修改。脚本仅在新项目中写入这些修改。适合修订构图、动作、听者反应、道具落点和环境声。对 `acting: "hand"` 的场景，改稿程序会把当前版本的表演指南交给 Gemini，逐镜复核，单独写入台账并在改稿记录中保留指南摘要。新角色、走位坐标、台词或结构调整应单独决定。D3 依据台账编译，可纠正规格与台账的偏差。旧构建文件保留用于核验，重编译必须产生新版本。只想复审未变化的版本时使用 `tools/gemini.py --phase review`。
- 可用 `--model` 选 Gemini，`--worker` 指定 Codex CLI 型号。发布前 `--candidate` 可指向解包的同版本、同核心目录，不会改动已安装插件。运行只对可信本地项目开放。
- 检查 `out/<id>.loop.json`、`review.md`、`out/previz/<id>.previz.html`。两个独立 Codex 会话须核对同一份构建。旧报告仍保留在磁盘，但不会进入复审。流程只执行一轮并保留审片原结论，未通过的创意项不自动批准。

## 恢复

Antigravity 自动备份位于 `~/Library/Application Support/CineDance Studio/backups/`。用 `python3 tools/release.py restore 备份目录名` 恢复指定版本，恢复前再次备份当前安装。恢复旧版后如需暂停镜像，可暂时关闭本仓库钩子。长期回退请在 Git 中还原对应改动并发布更高补丁版本，账号保持使用原插件身份。v2 永远不作为旧版恢复目标。
