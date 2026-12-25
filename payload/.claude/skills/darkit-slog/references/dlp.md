# DLP 敏感信息脱敏

日志里常无意带出手机号/身份证/银行卡/密码/token。本库内置 DLP 子系统在写日志前对敏感数据打码。

## 开关

```go
slog.EnableDLPLogger()    // 全局开启脱敏
slog.DisableDLPLogger()   // 关闭
```

开启后：自由文本走内置正则规则自动检测；结构体字段按 `dlp` tag 脱敏。

## 结构体 tag 脱敏

```go
type User struct {
	Name        string `dlp:"chinese_name"`
	MobilePhone string `dlp:"mobile_phone"`   // 手机号
	IDCard      string `dlp:"id_card"`
	BankCard    string `dlp:"bank_card"`
	CreditCard  string `dlp:"credit_card"`
	Email       string `dlp:"email"`
	Password    string `dlp:"password"`
	Token       string `dlp:"access_token"`
}
```

常用策略名：`chinese_name / id_card / mobile_phone(别名 mobile) / landline / address / email /
password / bank_card / credit_card / ipv4 / ipv6 / url / plate / jwt / access_token /
refresh_token / private_key / mac / imei / first_mask / null / empty` 等（完整见 `dlp/sensitive.go` 的 getDesensitizeFunc）。

## dlp 子包直接用

```go
import "github.com/darkit/slog/dlp"

engine := dlp.NewDlpEngine()
masked := engine.DesensitizeText(rawText)       // 自动检测并脱敏自由文本
dlp.MaskString(s, keepStart, keepEnd, "*")      // 手动打码（越界参数会退化为整串打码，不 panic）
```

## ⚠️ 覆盖面与陷阱（务必看）

1. **主要覆盖顶层 string 字段**：`DesensitizeStruct`/`ProcessSensitiveData` 处理顶层 string；**嵌套 struct、`*string`、`[]string`、`uint`/数值字段可能不被脱敏**。敏感数据别用指针/数值承载，或用 `DesensitizeStructAdvanced`/自定义 strategy。

2. **tag 名必须匹配策略名**：写错 tag（如把 `mobile_phone` 写成不存在的名字）会静默不脱敏、明文入日志。用内置策略名，拿不准就查 `getDesensitizeFunc`。

3. **base64 不是脱敏**：base64 编码可逆，任何人可解码还原。需不可逆时用哈希类策略，别把 base64 当脱敏。

4. **性能**：超长文本会对多个匹配器逐个全扫；高吞吐 + 超大日志时注意 CPU 开销，必要时对超长字段先截断。

5. **脱敏 panic 隔离**：自定义脱敏器若 panic，不应回退到明文——用内置策略或确保自定义 strategy 稳健。
