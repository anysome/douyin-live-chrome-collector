// 发布包构建自测：node --test tests/test_release.mjs
// 覆盖精简产物（无源码/无依赖）与构建期内联 proto 的编解码能力。
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');

test('发布包构建产物是精简代码，且 protobuf 解码链路可用', async () => {
  execFileSync('sh', ['scripts/pack-release.sh'], { cwd: ROOT, stdio: 'pipe' });
  const tgz = join(ROOT, 'dist', 'douyin-live-chrome-collector.tar.gz');
  assert.ok(existsSync(tgz), '发布包存在');

  const out = mkdtempSync(join(tmpdir(), 'douyin-pkg-'));
  try {
    execFileSync('tar', ['-xzf', tgz, '-C', out]);
    const pkg = join(out, 'douyin-live-chrome-collector');
    for (const f of ['manifest.json', 'combine.mjs', 'collector.mjs', 'danmaku.mjs', 'README.md', 'docs/COLLECTOR-DOUYIN.md']) {
      assert.ok(existsSync(join(pkg, f)), `包内包含 ${f}`);
    }
    for (const f of ['events.mjs', 'poster.mjs', 'douyin.proto.json', 'node_modules']) {
      assert.ok(!existsSync(join(pkg, f)), `包内不应出现 ${f}`);
    }
    const manifest = JSON.parse(readFileSync(join(pkg, 'manifest.json'), 'utf8'));
    assert.equal(manifest.cmd[1], '{collector}/combine.mjs');

    // 从精简产物里抽出构建期内联的 proto JSON，验证 runtime 可直接 fromJSON/decode
    const collector = readFileSync(join(pkg, 'collector.mjs'), 'utf8');
    assert.ok(collector.length < 200_000, 'collector 产物已精简');
    const m = collector.match(/Root\.fromJSON\(JSON\.parse\('(\{"nested":.+?)'\)\)/);
    assert.ok(m, 'proto JSON 在构建期内联，运行时不读文件');
    const proto = JSON.parse(m[1]);
    const { createRequire } = await import('node:module');
    const req = createRequire(join(ROOT, 'package.json'));
    const pb = req('protobufjs');
    const root = pb.Root.fromJSON(proto);
    const PushFrame = root.lookupType('douyin.PushFrame');
    const Response = root.lookupType('douyin.Response');
    const payload = Response.encode({ messagesList: [{ method: 'WebcastChatMessage', payload: Buffer.from('hi') }] }).finish();
    const frame = PushFrame.encode({ payload }).finish();
    const decoded = Response.decode(PushFrame.decode(frame).payload);
    assert.equal(decoded.messagesList[0].method, 'WebcastChatMessage');
    assert.equal(decoded.messagesList[0].payload.toString(), 'hi');
  } finally {
    rmSync(out, { recursive: true, force: true });
  }
});
