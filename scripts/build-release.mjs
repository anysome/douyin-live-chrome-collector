// 发布包构建：esbuild 把 ESM 源码 + protobufjs + douyin.proto.json 编成单文件精简产物。
// 产物零 node_modules、零 .mjs 源码，解压即用，不执行 npm install。
import { build } from 'esbuild';
import { readFileSync, writeFileSync, rmSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const OUT_DIR = join(ROOT, 'dist', 'douyin-live-chrome-collector');
const PROTO = readFileSync(join(ROOT, 'douyin.proto.json'), 'utf8');

const common = {
  bundle: true,
  platform: 'node',
  format: 'esm',
  target: 'node20',
  minify: true,
  legalComments: 'none',
  logLevel: 'warning',
};

for (const name of ['combine', 'danmaku']) {
  await build({ ...common, entryPoints: [join(ROOT, `${name}.mjs`)], outfile: join(OUT_DIR, `${name}.mjs`) });
}

// ws 实现：构建期把 proto JSON 内联进 Root.fromJSON，运行时不再读 douyin.proto.json，
// 也不再通过 createRequire("protobufjs") 解析 node_modules。
const protoSnippet = `const protoRoot = protobuf.Root.fromJSON(JSON.parse(${JSON.stringify(PROTO)}));`;
const collector = readFileSync(join(ROOT, 'collector.mjs'), 'utf8')
  .replace("import { createRequire } from 'node:module';\n", '')
  .replace("const require = createRequire(import.meta.url);\nconst protobuf = require('protobufjs');\n", "import protobuf from 'protobufjs';\n")
  .replace("const protoRoot = protobuf.loadSync(join(HERE, 'douyin.proto.json'));", protoSnippet);

const tmp = join(ROOT, '.collector.release.mjs');
writeFileSync(tmp, collector);
try {
  await build({ ...common, entryPoints: [tmp], outfile: join(OUT_DIR, 'collector.mjs') });
} finally {
  rmSync(tmp, { force: true });
}
