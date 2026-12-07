# 八仙

八仙是装在主入口 Agent 上的调度 skill。它先问用哪种模式（不差钱 / 过日子 / 讨生活），再确认要交付什么，然后按本机的 Agent、模型和推理强度派活。能力靠多轮同题比较慢慢积累，一次胜负不定终身。

安装页在 `site/`。构建会把 `baxian/` 下的 skill 发布到 `site/dist/skill/`，并生成 `install.json` 与 `package-manifest.json`。维护 skill 时只改 `baxian/`，再重新构建。

仓库地址：[github.com/zhyongrui/ba-xian](https://github.com/zhyongrui/ba-xian)。

## 当前内容

- [八仙 skill](baxian/SKILL.md)：模式选择、需求确认、资源发现、同题竞争或直接路由、评估与学习。
- [设计文档](docs/baxian-design-v1.md)：V1.0 方案。
- `site/`：安装页、静态构建、下载计数和 nginx 示例。

## 构建安装页

需要 Node.js 18 或更新版本：

```sh
node site/build.mjs
```

部署域名写在 `site/config.json` 的 `origin`，当前为 `https://baxian.zhiwu.net.cn`。构建时会写进 `install.json`。页面上复制的提示词会按你正在打开的地址改写；正式上线前，让 `origin`、nginx 的 `server_name` 和真实域名一致，再重新构建。

将 `site/dist/` 放到静态网站服务器，并安装 `site/baxian-download-counter.service` 与 `site/download-counter.py`。有人用 GET 打开 `/skill/SKILL.md` 时记一次；重复获取会重复计数，不代表独立用户。计数服务不保存 IP，也不读取任务内容。页面从 `/api/download-count` 读取这个数字。

已安装的 skill 在每次开始调度前运行 `scripts/check_update.py`。距上次检查超过 8 小时，才向官网查询 `version.json`；发现新版本时按 `package-manifest.json` 覆盖 skill 文件，并保留 `.update-check.json`。这个过程不改 `~/.baxian/`。发布时要递增 `baxian/VERSION`，并在 `baxian/RELEASE_NOTES.md` 写上这一版的说明。

本机预览：

```sh
node site/build.mjs
python3 -m http.server 8765 --directory site/dist
```

## 使用 Skill

本机安装：

```sh
bash scripts/install-baxian-skill.sh
```

或把 `baxian/` 复制到支持 Agent Skills 的 `skills/baxian/` 目录。运行时数据写在 `~/.baxian/`，更新 skill 不会清掉历史。

## 许可

仓库当前没有附加开源许可证。GitHub 上的 public 可见性本身不会授予复制、修改或再发布的权限。

## 参与

提交代码前请阅读 [贡献指南](CONTRIBUTING.md)。
