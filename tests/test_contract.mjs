// 清单与 --profile 路径契约自测：node --test tests/test_contract.mjs
// 不依赖 Chrome / 网络 / 家服务。
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { existsSync, readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const manifest = JSON.parse(readFileSync(join(ROOT, 'manifest.json'), 'utf8'));

test('manifest 身份与契约保持与 dsh-fun-live 一致', () => {
  assert.equal(manifest.id, 'douyin-live-chrome-collector');
  assert.equal(manifest.kind, 'collector');
  assert.ok(Array.isArray(manifest.cmd) && manifest.cmd.length >= 2);
  assert.equal(manifest.cmd[0], '{node}');
  assert.equal(manifest.cmd[1], '{collector}/combine.mjs');
  assert.ok(manifest.cmd.includes('--home={homeUrl}'), '唯一握手点 --home');
  assert.ok(manifest.cmd.includes('--session={session}'), '场次显式注入');
  assert.ok(manifest.cmd.includes('--profile={dataDir}/browser'), '登录态归组件私有目录');
  assert.ok(manifest.cmd.includes('--mode={config.mode}'));
  assert.ok(manifest.cmd.includes('--roomId={config.roomId}'));
  const mode = (manifest.config || []).find(f => f.key === 'mode');
  assert.equal(mode?.default, 'ws');
});

test('collector.mjs / danmaku.mjs 的 --profile 默认落组件包内，不出现 storages 或上跳路径', () => {
  for (const f of ['collector.mjs', 'danmaku.mjs']) {
    const src = readFileSync(join(ROOT, f), 'utf8');
    assert.match(src, /browserProfile:\s*resolve\(HERE,\s*'browser'\)/, f);
    assert.doesNotMatch(src, /resolve\(HERE,\s*'\.\.\//, f);
    assert.doesNotMatch(src, /storages\//, f);
    assert.doesNotMatch(src, /\.live-browser/, f);
    assert.doesNotMatch(src, /config\.json/, f);
  }
});

test('开发依赖含 esbuild，生产依赖不依赖家仓 backend/package.json', () => {
  const pkg = JSON.parse(readFileSync(join(ROOT, 'package.json'), 'utf8'));
  assert.equal(pkg.type, 'module');
  assert.equal(pkg.dependencies.protobufjs, '^8.8.1');
  assert.ok(pkg.devDependencies.esbuild, '构建期用 esbuild 产出精简包');
  assert.ok(readFileSync(join(ROOT, 'package-lock.json'), 'utf8').includes('"node_modules/protobufjs"'));
});

test('README 引用的文档留在仓内，不进发布包', () => {
  const readme = readFileSync(join(ROOT, 'README.md'), 'utf8');
  assert.ok(readme.includes('docs/COLLECTOR-DOUYIN.md'));
  assert.ok(existsSync(join(ROOT, 'docs/COLLECTOR-DOUYIN.md')));
  const files = JSON.parse(readFileSync(join(ROOT, 'package.json'), 'utf8')).files;
  assert.ok(!files.includes('docs/'), '文档不进发布包');
  assert.ok(!files.includes('README.md'), 'README 不进发布包');
  assert.ok(!files.includes('tests/'), '测试代码不进发布包');
  assert.ok(!files.includes('node_modules/'), '发布包不再随包分发 node_modules');
});

test('上报路径与家 0.3.0 契约一致：POST /funlive/home/events', () => {
  const poster = readFileSync(join(ROOT, 'poster.mjs'), 'utf8');
  const readme = readFileSync(join(ROOT, 'README.md'), 'utf8');
  const docs = readFileSync(join(ROOT, 'docs/COLLECTOR-DOUYIN.md'), 'utf8');

  assert.match(poster, /fetch\(`\$\{this\.base\}\/funlive\/home\/events`/, 'poster 写入口');
  assert.match(readme, /POST \/funlive\/home\/events/, 'README 写入口');
  assert.match(docs, /POST \/funlive\/home\/events/, '事件契约写入口');
  // 全仓生产代码不得残留裸 /home/、/api/、/thumb/ 旧主路径
  for (const f of ['collector.mjs', 'danmaku.mjs', 'events.mjs', 'poster.mjs', 'combine.mjs']) {
    const src = readFileSync(join(ROOT, f), 'utf8');
    assert.doesNotMatch(src, /(?<!funlive)\/(?:home|api|thumb)\//, `${f} 不得残留旧主路径`);
  }
});
