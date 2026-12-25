#!/usr/bin/env node
"use strict";

const { execFileSync } = require("child_process");
const path = require("path");
const fs = require("fs");
const { parseCliArgs, buildReport, hasFatal, DASH } = require(path.join(__dirname, '..', '..', '_lib', 'shared.js'));

const CODE_EXT = new Set([".py",".go",".rs",".ts",".js",".jsx",".tsx",".java",".c",".cpp",".h",".hpp"]);
const DOC_EXT = new Set([".md",".rst",".txt",".adoc"]);
const TEST_PATTERNS = ["test_","_test.",".test.","spec_","_spec.","/tests/","/test/","/__tests__/"];
const CONFIG_FILES = new Set(["package.json","pyproject.toml","go.mod","cargo.toml","pom.xml","makefile","dockerfile"]);
const CONFIG_EXT = new Set([".yaml",".yml",".json",".toml",".ini"]);
// Go 生态专用标识: go.mod / go.sum / go.work 必成对同步
const GO_CONFIG_FILES = new Set(["go.mod", "go.sum", "go.work"]);
const GO_BENCHMARK_PATTERN = "_bench_test.";
// testdata/ 目录在 Go 项目里是测试 fixture, 不计入业务代码
const GO_TESTDATA_PATTERN = "/testdata/";

function normalizePath(p) {
  let s = p.trim();
  if (s.startsWith('"') && s.endsWith('"') && s.length >= 2) {
    s = s.slice(1, -1).replace(/\\"/g, '"').replace(/\\\\/g, "\\");
  }
  if (s.startsWith("./")) s = s.slice(2);
  return s;
}

function classifyFile(filePath) {
  const ext = path.extname(filePath).toLowerCase();
  const name = path.basename(filePath).toLowerCase();
  const lower = filePath.toLowerCase();
  return {
    path: filePath, type: "modified", additions: 0, deletions: 0,
    is_code: CODE_EXT.has(ext), is_doc: DOC_EXT.has(ext),
    is_test: TEST_PATTERNS.some(p => lower.includes(p)),
    is_config: CONFIG_FILES.has(name) || CONFIG_EXT.has(ext),
    is_go_module: GO_CONFIG_FILES.has(name),
    is_go_bench: lower.includes(GO_BENCHMARK_PATTERN),
    is_testdata: lower.includes(GO_TESTDATA_PATTERN),
  };
}

function parseNameStatusLine(line) {
  const parts = line.split("\t");
  if (parts.length < 2) return null;
  const status = parts[0][0];
  const p = normalizePath(parts[parts.length - 1]);
  if (!p) return null;
  const c = classifyFile(p);
  const map = { A: "added", M: "modified", D: "deleted", R: "renamed" };
  if (map[status]) c.type = map[status];
  return c;
}

function parsePorcelainLine(line) {
  if (line.length < 3) return null;
  const status = line.slice(0, 2);
  let raw = line.slice(3);
  if (!raw) return null;
  if (raw.includes(" -> ")) raw = raw.split(" -> ")[1];
  const p = normalizePath(raw);
  if (!p) return null;
  const c = classifyFile(p);
  if (status.includes("?") || status.includes("A")) c.type = "added";
  else if (status.includes("R")) c.type = "renamed";
  else if (status.includes("M")) c.type = "modified";
  else if (status.includes("D")) c.type = "deleted";
  return c;
}

function git(...args) {
  try { return execFileSync('git', args, { encoding: "utf8", stdio: ["pipe","pipe","pipe"] }); }
  catch { return ""; }
}

function getGitChanges(base = "HEAD~1", target = "HEAD") {
  const changes = [];
  for (const line of git('diff', '--name-status', base, target).split("\n")) {
    if (!line) continue;
    const c = parseNameStatusLine(line);
    if (c) changes.push(c);
  }
  const statMap = {};
  for (const line of git('diff', '--numstat', base, target).split("\n")) {
    if (!line) continue;
    const parts = line.split("\t");
    if (parts.length >= 3) {
      statMap[normalizePath(parts[2])] = [
        parts[0] === "-" ? 0 : parseInt(parts[0], 10),
        parts[1] === "-" ? 0 : parseInt(parts[1], 10),
      ];
    }
  }
  for (const c of changes) {
    if (statMap[c.path]) { [c.additions, c.deletions] = statMap[c.path]; }
  }
  return changes;
}

function getStagedChanges() {
  const changes = [];
  for (const line of git('diff', '--cached', '--name-status').split("\n")) {
    if (!line) continue;
    const c = parseNameStatusLine(line);
    if (c) changes.push(c);
  }
  return changes;
}

function getWorkingChanges() {
  const changes = [];
  for (const line of git('status', '--porcelain').split("\n")) {
    if (!line) continue;
    const c = parsePorcelainLine(line);
    if (c) changes.push(c);
  }
  return changes;
}

function isPathInModule(filePath, mod) {
  const np = normalizePath(filePath);
  if (mod === ".") return !np.includes("/");
  return np === mod || np.startsWith(mod + "/");
}

function identifyModules(changes) {
  const modules = new Set();
  for (const c of changes) {
    const np = normalizePath(c.path);
    const parts = np.split("/").filter(Boolean);
    if (parts.length === 1) { modules.add("."); continue; }
    let found = false;
    for (let i = 0; i < parts.length; i++) {
      const mp = parts.slice(0, i + 1).join("/");
      if (fs.existsSync(path.join(mp, "README.md")) || fs.existsSync(path.join(mp, "DESIGN.md"))) {
        modules.add(mp); found = true; break;
      }
    }
    if (!found && parts.length > 1) modules.add(parts[0]);
  }
  return modules;
}

function checkDocSync(changes, modules) {
  const docStatus = {};
  const issues = [];
  const codeChanges = changes.filter(c => c.is_code && c.type !== "deleted");
  const docPaths = new Set(changes.filter(c => c.is_doc).map(c => normalizePath(c.path)));

  for (const mod of modules) {
    const readme = normalizePath(mod === "." ? "README.md" : `${mod}/README.md`);
    const design = normalizePath(mod === "." ? "DESIGN.md" : `${mod}/DESIGN.md`);
    const modCode = codeChanges.filter(c => isPathInModule(c.path, mod));
    if (!modCode.length) continue;
    const total = modCode.reduce((s, c) => s + c.additions + c.deletions, 0);
    if (total > 50 && !docPaths.has(design)) {
      issues.push({
        severity: "warning",
        message: `模块 ${mod} 有较大代码变更 (${total} 行)，但 DESIGN.md 未更新`,
        related_files: modCode.map(c => c.path)
      });
      docStatus[`${mod}/DESIGN.md`] = false;
    } else {
      docStatus[`${mod}/DESIGN.md`] = true;
    }
    const newFiles = modCode.filter(c => c.type === "added");
    if (newFiles.length && !docPaths.has(readme)) {
      issues.push({
        severity: "info",
        message: `模块 ${mod} 新增了文件，建议更新 README.md`,
        related_files: newFiles.map(c => c.path)
      });
    }
    // ── Go 友好提示：单文件 >300 行常意味着应拆分 ──
    const bigGoFiles = modCode.filter(c => c.path.endsWith(".go") && (c.additions + c.deletions) > 300);
    if (bigGoFiles.length) {
      issues.push({
        severity: "info",
        message: `Go 单文件改动 ${bigGoFiles.length} 个超过 300 行，建议评估是否按职责拆分 (Go 惯例: 1 文件 1 类型, 复杂逻辑下沉到 internal/)`,
        related_files: bigGoFiles.map(c => c.path)
      });
    }
  }
  return { docStatus, issues };
}

function analyzeImpact(changes) {
  const issues = [];
  // testdata/ 目录是测试 fixture, 不计入业务代码缺测警告
  const code = changes.filter(c => c.is_code && !c.is_test && !c.is_testdata);
  const tests = changes.filter(c => c.is_test);
  if (code.length && !tests.length) {
    const total = code.reduce((s, c) => s + c.additions + c.deletions, 0);
    if (total > 30) {
      issues.push({
        severity: "warning",
        message: `代码变更 ${total} 行，但没有对应的测试更新`,
        related_files: code.map(c => c.path)
      });
    }
  }
  const configs = changes.filter(c => c.is_config);
  if (configs.length) {
    issues.push({
      severity: "info",
      message: "配置文件有变更，请确认是否需要更新文档",
      related_files: configs.map(c => c.path)
    });
  }
  const deleted = changes.filter(c => c.type === "deleted");
  if (deleted.length) {
    issues.push({
      severity: "info",
      message: `删除了 ${deleted.length} 个文件，请确认相关引用已清理`,
      related_files: deleted.map(c => c.path)
    });
  }

  // ── Go 特定"变更指纹" ──
  // 1) go.mod 改 → go.sum 必同步 (go mod tidy / go mod download)
  const goModChanged = changes.some(c => c.path === "go.mod");
  const goSumChanged = changes.some(c => c.path === "go.sum");
  if (goModChanged && !goSumChanged) {
    issues.push({
      severity: "warning",
      message: "go.mod 变更但 go.sum 未同步，请运行 go mod tidy / go mod download",
      related_files: ["go.mod", "go.sum"]
    });
  }
  // 2) *.go 改 → 同包 _test.go 同步 (按所在目录判定涉及几个包)
  const goFiles = changes.filter(c => c.path.endsWith(".go") && !c.is_test);
  const goTestFiles = changes.filter(c => c.path.endsWith("_test.go"));
  if (goFiles.length && !goTestFiles.length) {
    const dirs = new Set(goFiles.map(c => path.dirname(c.path)));
    issues.push({
      severity: "info",
      message: `Go 代码变更但未发现同包 _test.go 同步更新（涉及 ${dirs.size} 个包）`,
      related_files: goFiles.map(c => c.path)
    });
  }
  return issues;
}

function analyzeChanges(mode = "working") {
  let changes;
  if (mode === "staged") changes = getStagedChanges();
  else if (mode === "committed") changes = getGitChanges();
  else changes = getWorkingChanges();

  const issues = [];
  let modules = new Set(), docStatus = {};
  if (changes.length) {
    modules = identifyModules(changes);
    const ds = checkDocSync(changes, modules);
    docStatus = ds.docStatus;
    issues.push(...ds.issues, ...analyzeImpact(changes));
  }
  const passed = !issues.some(i => i.severity === "error");
  const totalAdd = changes.reduce((s, c) => s + c.additions, 0);
  const totalDel = changes.reduce((s, c) => s + c.deletions, 0);
  return { changes, issues, modules, docStatus, passed, totalAdd, totalDel };
}

function formatReport(r, verbose) {
  const fields = {
    '变更文件': r.changes.length,
    '新增行数': `+${r.totalAdd}`,
    '删除行数': `-${r.totalDel}`,
    '受影响模块': [...r.modules].join(", ") || "无",
    '分析结果': r.passed ? "✓ 通过" : "✗ 需要关注",
  };
  let report = buildReport('变更分析报告', fields, r.issues, verbose);

  if (r.changes.length && verbose) {
    const lines = ["\n" + DASH, "变更文件列表:", DASH];
    const icons = { added: "➕", modified: "📝", deleted: "➖", renamed: "📋" };
    for (const c of r.changes) {
      const tags = [];
      if (c.is_code) tags.push("代码");
      if (c.is_doc) tags.push("文档");
      if (c.is_test) tags.push("测试");
      if (c.is_testdata) tags.push("测试数据");
      if (c.is_config) tags.push("配置");
      if (c.is_go_module) tags.push("Go 模块");
      if (c.is_go_bench) tags.push("Go 基准");
      const t = tags.length ? ` [${tags.join(", ")}]` : "";
      lines.push(`  ${icons[c.type] || "📝"} ${c.path}${t} (+${c.additions}/-${c.deletions})`);
    }
    report += '\n' + lines.join('\n');
  }

  if (Object.keys(r.docStatus).length) {
    const lines = ["\n" + DASH, "文档同步状态:", DASH];
    for (const [doc, synced] of Object.entries(r.docStatus)) {
      lines.push(`  ${synced ? "✓" : "✗"} ${doc}`);
    }
    report += '\n' + lines.join('\n');
  }

  return report;
}

// CLI
if (require.main === module) {
  const opts = parseCliArgs(process.argv);
  const result = analyzeChanges(opts.mode || "working");

  if (opts.json) {
    console.log(JSON.stringify({
      passed: result.passed,
      total_additions: result.totalAdd,
      total_deletions: result.totalDel,
      affected_modules: [...result.modules],
      changes: result.changes.map(c => ({
        path: c.path, type: c.type, additions: c.additions,
        deletions: c.deletions, is_code: c.is_code,
        is_doc: c.is_doc, is_test: c.is_test
      })),
      issues: result.issues.map(i => ({
        severity: i.severity, message: i.message,
        related_files: i.related_files,
      })),
      doc_sync_status: result.docStatus,
    }, null, 2));
  } else {
    console.log(formatReport(result, opts.verbose));
  }

  process.exit(result.passed ? 0 : 1);
}

module.exports = { normalizePath, classifyFile, parsePorcelainLine, parseNameStatusLine, identifyModules };
