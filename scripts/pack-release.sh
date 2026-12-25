#!/bin/sh
# 产出可运行包：生产依赖随包分发，用户解压即用，不执行 npm install。
set -e
cd "$(dirname "$0")/.."
rm -rf dist node_modules
npm ci --omit=dev
mkdir -p dist/douyin-collector
cp manifest.json combine.mjs collector.mjs danmaku.mjs events.mjs poster.mjs douyin.proto.json README.md dist/douyin-collector/
cp -R docs dist/douyin-collector/docs
cp -R node_modules dist/douyin-collector/node_modules
find dist/douyin-collector/node_modules -type d -name test -prune -exec rm -rf {} + 2>/dev/null || true
(cd dist && tar -czf douyin-collector.tar.gz douyin-collector)
echo "release package: dist/douyin-collector.tar.gz"
