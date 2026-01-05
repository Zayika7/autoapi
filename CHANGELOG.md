### 2025-09-02

- 新增：二次追问“选择必填参数”对话框
  - 树状展示请求参数，支持展开多层模型与数组 `[0]`
  - 默认勾选接口文档中 `required=true` 的字段
  - 支持勾选任意“参数路径”（如 `trades[0].orders[0].item_title`）作为强制必填
  - 所选项持久化保存至 `doubao_gui_config.json` 的 `extra_required_params`，下次打开自动勾选

- 新增：“二次生成”按钮
  - 将所选必填“参数路径”注入到提示词（第四部分），指导模型覆盖这些入参

- 新增：最多用例数配置
  - 在 GUI 配置行加入“最多用例”输入框，默认 6
  - 配置项 `max_cases` 持久化到 `doubao_gui_config.json`
  - 生成提示词中明确“最多输出 N 条”以减少超长回复

- 可靠性：降低截断/解析失败概率
  - 调用豆包 API 增加流式组装，自动在普通模式异常时切换到流式
  - 加强 JSON 数组提取：对缺失闭合时尝试修复与容错
  - `call_doubao_api_fallback` 保留作为 HTTP 兜底

- 解析能力增强（模型字段树）
  - 兼容多种模型文档结构：`fields`、`properties`（list/dict）、`children`/`items`、`fieldsList` 等
  - 兼容“方法文档”外层包裹模型；必要时回退到 `request.args`
  - 增加模型抓取调试日志（URL、状态码、JSON 预览）

- 生成脚本质量
  - 统一占位符：自动把 `${{var}}` 规范化为 `${var}`（递归处理）
  - 对复杂对象参数（含 `url` 的类型或数组元素）继续采用压缩+转义策略并参与签名

- 配置/文件
  - `doubao_gui_config.json` 新增：`extra_required_params`、`max_cases`

- 使用小贴士
  - 若模型回复仍偏长导致截断：适当降低“最多用例”，并保持简洁变量描述
  - 可在终端查看以 `[模型抓取]` 开头的调试输出定位模型字段结构


