# Go Data Access Skill

## 模块名称与定位

`go-data-access` 是面向 Go 项目数据访问开发与排障的 skill，用于统一 repository、事务、连接池、SQL 组织、分页与 ORM 边界。

## 存在理由

Go 项目里的数据库问题往往不是“会不会查”，而是边界混乱、事务漂移、慢查询放大与连接池误调。此 skill 用一套固定骨架帮助 AI 稳定输出更可落地的数据访问方案。

## 核心职责

- 规划 repository / service / tx 的分层边界
- 设计幂等写入、分页、排序、错误处理与慢查询观察
- 约束 GORM 与原生 SQL 的使用边界
- 输出可直接用于代码实现与 review 的数据访问方案

## 非目标

- 不替代具体数据库驱动文档
- 不覆盖完整迁移工具链细节
- 不直接承担业务规则设计

## 依赖关系

- 核心入口：`SKILL.md`
- 样板参考：`references/examples.md`
- 常与 `database-change`、`performance-debug`、`backend-api` 协同使用

## 快速使用

1. 先读 `SKILL.md`，锁定数据访问目标与事务边界。
2. 再读 `references/examples.md`，套用 repository / tx / 分页方案骨架。
3. 最后结合具体 schema、SQL 与慢查询证据收口实现。
