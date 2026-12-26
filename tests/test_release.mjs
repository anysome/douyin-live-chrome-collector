// 发布包构建自测：node --test tests/test_release.mjs
// 覆盖精简产物（无源码/无依赖）、构建锚点防静默降级与内联 proto 的编解码能力。
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const ANCHOR = "const protoRoot = protobuf.loadSync(join(HERE, 'douyin.proto.json'));";

test('构建锚点失配时直接失败，不静默降级', () => {
  const tmp = mkdtempSync(join(tmpdir(), 'douyin-build-'));
  try {
    for (const f of ['package.json', 'package-lock.json', 'douyin.proto.json', 'collector.mjs', 'combine.mjs', 'danmaku.mjs', 'events.mjs', 'poster.mjs']) {
      const src = join(ROOT, f);
      const dst = join(tmp, f);
      rmSync(dst, { force: true });
      if (f === 'collector.mjs') {
        const code = readFileSync(src, 'utf8');
        assert.ok(code.includes(ANCHOR), '开发源码的 proto 加载锚点存在');
        writeFileSync(dst, code.replace(ANCHOR, '// anchor drifted'));
      } else {
        execFileSync('cp', [src, dst]);
      }
    }
    execFileSync('cp', ['-R', join(ROOT, 'node_modules'), join(tmp, 'node_modules')]);
    execFileSync('cp', ['-R', join(ROOT, 'scripts'), join(tmp, 'scripts')]);
    assert.throws(
      () => execFileSync(process.execPath, ['scripts/build-release.mjs'], { cwd: tmp, stdio: 'pipe' }),
      /构建锚点失配/,
    );
  } finally {
    rmSync(tmp, { recursive: true, force: true });
  }
});

test('发布包构建产物是精简代码，且 protobuf 解码链路可用', async () => {
  execFileSync('sh', ['scripts/pack-release.sh'], { cwd: ROOT, stdio: 'pipe' });
  const tgz = join(ROOT, 'dist', 'douyin-live-chrome-collector.tar.gz');
  assert.ok(existsSync(tgz), '发布包存在');

  const out = mkdtempSync(join(tmpdir(), 'douyin-pkg-'));
  try {
    execFileSync('tar', ['-xzf', tgz, '-C', out]);
    const pkg = join(out, 'douyin-live-chrome-collector');
    for (const f of ['manifest.json', 'combine.mjs', 'collector.mjs', 'danmaku.mjs']) {
      assert.ok(existsSync(join(pkg, f)), `包内包含 ${f}`);
    }
    for (const f of ['events.mjs', 'poster.mjs', 'douyin.proto.json', 'node_modules', 'README.md', 'docs', 'tests', 'scripts', 'package.json', '.cnb.yml']) {
      assert.ok(!existsSync(join(pkg, f)), `包内不应出现 ${f}`);
    }
    assert.deepEqual(readdirSync(pkg).sort(), ['collector.mjs', 'combine.mjs', 'danmaku.mjs', 'manifest.json'], '包内只含运行必需文件');
    const manifest = JSON.parse(readFileSync(join(pkg, 'manifest.json'), 'utf8'));
    assert.equal(manifest.cmd[1], '{collector}/combine.mjs');

    // 产物静态断言：零 createRequire、零运行时读 proto 文件、proto 已内联
    const collector = readFileSync(join(pkg, 'collector.mjs'), 'utf8');
    assert.ok(collector.length < 200_000, 'collector 产物已精简');
    assert.doesNotMatch(collector, /createRequire/, '产物不通过 createRequire 解析依赖');
    assert.doesNotMatch(collector, /douyin\.proto\.json/, '产物不在运行时读 proto 文件');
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

test('发布包在零 node_modules 环境启动 combine.mjs 不报 protobufjs 缺失', () => {
  // 复现家侧启动链路：包落在 collectors/ 下，父级 backend/package.json 不含 protobufjs，
  // 且包内没有 node_modules。源码版会在此处 ERR_MODULE_NOT_FOUND，构建产物必须过关。
  const fixture = mkdtempSync(join(tmpdir(), 'douyin-host-'));
  try {
    execFileSync('sh', ['scripts/pack-release.sh'], { cwd: ROOT, stdio: 'pipe' });
    const pkg = join(fixture, 'backend', 'collectors', 'douyin-live-chrome-collector');
    execFileSync('mkdir', ['-p', join(fixture, 'backend', 'collectors')]);
    execFileSync('cp', ['-R', join(ROOT, 'dist', 'douyin-live-chrome-collector'), pkg]);
    writeFileSync(join(fixture, 'backend', 'package.json'), '{"name":"host-backend","private":true}\n');

    const r = spawnSync(process.execPath, [join(pkg, 'combine.mjs'), '--mode=ws'], {
      cwd: fixture,
      encoding: 'utf8',
      timeout: 15_000,
    });
    assert.doesNotMatch(r.stderr, /ERR_MODULE_NOT_FOUND|Cannot find package 'protobufjs'/);
    assert.match(r.stderr, /\[combine\] mode=ws/);
    assert.match(r.stderr, /缺少直播间号/);
    assert.equal(r.status, 1, '缺少直播间号时退出');
  } finally {
    rmSync(fixture, { recursive: true, force: true });
  }
});
