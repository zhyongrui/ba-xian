import { cp, mkdir, readFile, readdir, rm, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "..");
const dist = path.join(here, "dist");
const config = JSON.parse(await readFile(path.join(here, "config.json"), "utf8"));
const origin = (process.env.SITE_ORIGIN || config.origin).replace(/\/$/, "");
const github = config.github;

await rm(dist, { recursive: true, force: true });
await mkdir(path.join(dist, "assets"), { recursive: true });
await mkdir(path.join(dist, "skill"), { recursive: true });

const index = (await readFile(path.join(here, "index.html"), "utf8"))
  .replaceAll("__SITE_ORIGIN__", origin)
  .replaceAll("__GITHUB__", github);
await writeFile(path.join(dist, "index.html"), index);
await cp(path.join(here, "styles.css"), path.join(dist, "styles.css"));
await cp(path.join(here, "assets", "developer-wechat.png"), path.join(dist, "assets", "developer-wechat.png"));
await cp(path.join(here, "assets", "favicon.svg"), path.join(dist, "assets", "favicon.svg"));

const skillSource = path.join(root, "baxian");
const skillTarget = path.join(dist, "skill");

async function copySkillFiles(source, target, prefix = "") {
  await mkdir(target, { recursive: true });
  const entries = await readdir(source, { withFileTypes: true });
  const files = [];
  for (const entry of entries.sort((a, b) => a.name.localeCompare(b.name))) {
    if (entry.name.startsWith(".")) continue;
    if (entry.name === "__pycache__" || entry.name.endsWith(".pyc")) continue;
    const from = path.join(source, entry.name);
    const relative = path.posix.join(prefix, entry.name);
    const to = path.join(target, entry.name);
    if (entry.isDirectory()) files.push(...await copySkillFiles(from, to, relative));
    else if (entry.isFile()) {
      await cp(from, to);
      files.push(relative);
    }
  }
  return files;
}

const files = await copySkillFiles(skillSource, skillTarget);
const version = (await readFile(path.join(skillSource, "VERSION"), "utf8")).trim();
await writeFile(
  path.join(skillTarget, "version.json"),
  JSON.stringify({ name: config.skillId, version }) + "\n",
);
await writeFile(
  path.join(skillTarget, "package-manifest.json"),
  JSON.stringify({ name: config.skillId, version, files }, null, 2) + "\n",
);

const prompt = `请为当前 Agent 安装八仙：读取 ${origin}/skill/package-manifest.json 中的 files 清单，逐项下载 ${origin}/skill/<相对路径> 并保留子目录，安装到个人 skills/baxian/。不要访问 GitHub。完成后告诉我如何调用。`;
const manifest = {
  name: config.skillName,
  description: "八仙多 Agent 调度 skill。先问模式（不差钱/过日子/讨生活），再确认交付；按 Combo 路由，并可用本机 Cast 跨 CLI 协作与隔离探索。",
  prompt,
  skill: `${origin}/skill/SKILL.md`,
};
await writeFile(path.join(dist, "install.json"), JSON.stringify(manifest, null, 2) + "\n");
console.log(`Built static site at ${dist} (${origin})`);
