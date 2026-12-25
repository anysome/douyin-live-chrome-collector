#!/bin/sh
# 产出精简发布包：构建后单文件产物 + manifest/docs，零源码、零 node_modules，解压即用。
set -e
cd "$(dirname "$0")/.."
rm -rf dist
npm ci
mkdir -p dist/douyin-live-chrome-collector
node scripts/build-release.mjs
rm -f dist/douyin-live-chrome-collector/.proto.generated.mjs
cp manifest.json README.md dist/douyin-live-chrome-collector/
cp -R docs dist/douyin-live-chrome-collector/docs
(cd dist && tar -czf douyin-live-chrome-collector.tar.gz douyin-live-chrome-collector)
echo "release package: dist/douyin-live-chrome-collector.tar.gz"
