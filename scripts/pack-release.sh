#!/bin/sh
# 产出精简发布包：只含构建后单文件产物 + manifest.json，零文档/测试/源码/依赖，解压即用。
set -e
cd "$(dirname "$0")/.."
rm -rf dist
npm ci
mkdir -p dist/douyin-live-chrome-collector
node scripts/build-release.mjs
rm -f dist/douyin-live-chrome-collector/.proto.generated.mjs
cp manifest.json dist/douyin-live-chrome-collector/
(cd dist && tar -czf douyin-live-chrome-collector.tar.gz douyin-live-chrome-collector)
echo "release package: dist/douyin-live-chrome-collector.tar.gz"
