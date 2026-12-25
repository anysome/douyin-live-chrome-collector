# Darkit MachineID Skill Package

`darkit-machineid` 是面向 `github.com/darkit/machineid` 的可安装 skill 包，用于指导 Go 项目中的机器标识生成、容器绑定策略与 `cert` 授权体系落地。

## 核心职责

- 提供 `ID` / `ProtectedID` / `UniqueID` 的选型入口
- 梳理硬件指纹、MAC、custom provider、container-aware 绑定链
- 提供 `cert` 子包的签发、验证、吊销、监控、批处理工作流导航
- 帮助模型在必要时再回到 workspace 搜索真实实现

## 目录结构

```text
machineid/
├── SKILL.md
├── README.md
├── DESIGN.md
├── agents/
│   └── openai.yaml
├── assets/
│   └── examples/
│       ├── basic_protected_id.go.tmpl
│       ├── batch_issue.go.tmpl
│       ├── cert_authorizer_flow.go.tmpl
│       ├── container_unique_id.go.tmpl
│       ├── custom_binding_provider.go.tmpl
│       ├── revoke_and_validate.go.tmpl
│       └── watcher_monitoring.go.tmpl
└── references/
    ├── api-map.md
    ├── binding-and-container.md
    ├── cert-workflows.md
    ├── quickstart.md
    ├── repo-doc-map.md
    └── troubleshooting.md
```

## 使用方式

1. 打开 `SKILL.md`，先锁定任务类型。
2. 只读取对应 `references/` 文档，避免整库知识一次性灌入。
3. 若已有相近需求，优先从 `assets/examples/*.go.tmpl` 复制修改。
4. 若要确认真实接口、平台差异或测试行为，再按 `references/repo-doc-map.md` 回到源码。

## 示例模板

- `references/examples-index.md`：模板索引、场景映射与常见误区
- `assets/examples/basic_protected_id.go.tmpl`：最小业务接入模板
- `assets/examples/container_unique_id.go.tmpl`：容器唯一 / 宿主机优先策略模板
- `assets/examples/custom_binding_provider.go.tmpl`：自定义绑定来源模板
- `assets/examples/cert_authorizer_flow.go.tmpl`：授权签发与校验模板
- `assets/examples/watcher_monitoring.go.tmpl`：证书监控与 watcher 模板
- `assets/examples/revoke_and_validate.go.tmpl`：吊销列表与版本门禁模板
- `assets/examples/batch_issue.go.tmpl`：批量签发与批量验证模板

## 适用任务

- 机器码接入与对外暴露策略
- 容器环境唯一性与绑定模式设计
- 自定义绑定源扩展
- 证书签发与客户端授权验证
- 证书监控、吊销与批量操作
- 跨平台回归测试与排障

## 非目标

- 不替代完整 API 文档
- 不复制整个仓库实现
- 不假设宿主 workspace 一定包含 `machineid` 仓库
