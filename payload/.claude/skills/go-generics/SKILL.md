---
name: go-generics
description: Go 泛型设计模板。覆盖 type param、constraints、泛型容器/算法、slices/maps 标准包、何时用/不用泛型。当用户提到 Go 泛型、generics、type parameter、constraints、comparable、泛型容器、slices/maps 包、泛型算法时路由到此。
license: MIT
user-invocable: false
disable-model-invocation: false
---

# 符箓模板 · Go Generics

## 适用场景

| 场景 | 触发词 | 目标 |
|------|--------|------|
| 类型安全容器 | Set、Stack、泛型 map | 消除 `interface{}` 断言，编译期锁类型 |
| 消除重复代码 | 多类型重复实现、copy-paste | 一份泛型实现覆盖多具体类型 |
| 通用算法 | Map/Filter/Reduce、排序、查找 | 对元素类型无关的算法只写一次 |

## 核心原则

```yaml
取舍:
  - 泛型减重复，但不是银弹：接口够用就别上泛型
  - 约束要最小：只约束算法真正依赖的能力（comparable / 有序 / 特定方法）
  - 类型信息优先：约束用 any 等于放弃类型收益，退化成 interface{}
可读性:
  - 泛型让签名变复杂，收益覆盖不了复杂度就别用
  - 只有一个具体类型时不要泛型，YAGNI
  - 运行时多态（不同实现）用接口，编译期同构（同逻辑异类型）用泛型
标准优先:
  - 1.21+ 标准 slices / maps / cmp 覆盖的场景，直接复用不重造
```

## Go 版本注意

- `1.18+`：泛型落地（type param、constraints、`comparable`、`~` 底层类型、`constraints` 实验包）
- `1.21+`：`slices` / `maps` / `cmp` 进标准库；`min` / `max` / `clear` 成内置函数
- `golang.org/x/exp/constraints` 里的 `Ordered` 已被内置 `cmp.Ordered`（1.21+）取代，新代码优先用标准库

## 协同技能

- `go-data-access`：泛型 Repository、typed DAO 与数据层结合
- `go-development`：Go 通用工程规范、命名与项目结构

## 标准 workflow

```text
1. 先判断是否真需要泛型：只有一个类型 / 接口够用 → 不用
2. 定 type param 与 constraint：从算法依赖倒推最小约束
3. 实现泛型容器或算法，签名越简单越好
4. 能用标准 slices / maps / cmp 就优先复用，别自己造轮子
5. 验证：多具体类型实例化 + 约束边界 + 可读性回看
```

## 示例与参考

典型触发语句、推荐输入、输出骨架与常见误区见 [references/examples.md](references/examples.md)。type param 语法、各类 constraint、Set/Stack 容器、Map/Filter/Reduce 算法、slices/maps/cmp 用法、接口 vs 泛型对比的完整代码见 [references/patterns.md](references/patterns.md)。

## 设计拆分

以下为设计决策清单，具体代码下沉 patterns.md。

1. **type param 语法与 constraints**：`[T any]` / `[T comparable]` 语法、约束接口、`~int` 底层类型近似、约束联合（`~int | ~string`）、`any` 与 `comparable` 的区别
2. **泛型容器**：`Set[T comparable]`、`Stack[T any]`、有序 map 封装；容器要暴露最小方法集，约束跟着操作走
3. **泛型算法**：`Map[T, U]`、`Filter[T]`、`Reduce[T, U]`；元素类型参数与结果类型参数分离
4. **标准库 slices/maps/cmp（优先复用）**：`slices.Sort/SortFunc/Contains/Index/Max`、`maps.Keys/Values/Clone`、`cmp.Compare/Ordered`——覆盖到的场景不自造
5. **constraints 包**：`cmp.Ordered`（标准，1.21+）优先于 `x/exp/constraints.Ordered`；自定义约束接口收敛在一处
6. **何时不用**：运行时多态用接口；单一类型不泛型；约束退化成 any 时回退接口；签名复杂度压过收益时放弃

## 检查清单

- [ ] 确认真需要泛型（≥2 个具体类型且逻辑同构）
- [ ] 约束取最小：只约束算法依赖的能力
- [ ] 约束没有退化成 `any`（否则用 interface{} 更直白）
- [ ] 标准 slices / maps / cmp 能覆盖的没有重造
- [ ] `comparable` 用在需要 `==` / map key 的地方，不滥用
- [ ] 泛型签名可读，收益覆盖复杂度
- [ ] 多具体类型实例化验证通过

## 常见病灶

| 病灶 | 风险 | 修正方式 |
|------|------|----------|
| 为泛型而泛型 | 单一类型强上泛型，签名变重收益为零 | 回退具体类型或接口 |
| 约束过宽（滥用 any） | 拿不到类型信息，退化成 interface{} | 收紧到 comparable / Ordered / 方法约束 |
| 该用接口却用泛型 | 运行时不同实现被硬塞进一个类型参数 | 运行时多态改用接口 |
| 重造标准库 | 自己写 Sort/Contains/Keys | 直接用 slices / maps / cmp |
| `comparable` 与有序混淆 | 用 comparable 却做大小比较 | 大小比较用 `cmp.Ordered` |

## 输出模板

```text
【判断】是否真需要泛型（类型数量 / 接口是否够用）
【约束】type param + 最小 constraint（any / comparable / Ordered / 方法约束）
【实现】容器或算法签名 + 关键方法
【标准库】可复用的 slices / maps / cmp
【验证】多类型实例化 + 约束边界 + 可读性回看
```
