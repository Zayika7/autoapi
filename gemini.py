# --- START OF CORRECTED FILE gemini.py ---

import requests
import json
import time
import os
import re
import google.generativeai as genai

try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    print("警告: 未安装openai库，反代功能将不可用。如需使用反代，请运行: pip install openai")

BASE_DOC_URL = "http://114.67.231.162/api/doc"

# 反代配置（如果使用反代服务访问Gemini）
GEMINI_BASE_URL = os.environ.get("GEMINI_BASE_URL", "")  # 如果设置，将使用openai库通过反代访问

# 代理配置
PROXY_CONFIG = {
    'http': None,
    'https': None
}

def setup_proxy():
    """设置代理配置"""
    global PROXY_CONFIG
    
    # 从环境变量获取代理设置
    http_proxy = os.environ.get('HTTP_PROXY') or os.environ.get('http_proxy')
    https_proxy = os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy')
    
    # 如果环境变量没有设置，尝试常见的代理端口
    if not http_proxy and not https_proxy:
        # Clash默认端口
        common_proxies = [
            'http://127.0.0.1:7890',  # Clash默认端口
            'http://127.0.0.1:1080',  # 常见代理端口
            'http://127.0.0.1:8080',  # 另一个常见端口
        ]
        
        for proxy_url in common_proxies:
            try:
                # 测试代理是否可用
                test_response = requests.get('http://httpbin.org/ip', 
                                           proxies={'http': proxy_url, 'https': proxy_url}, 
                                           timeout=3)
                if test_response.status_code == 200:
                    PROXY_CONFIG['http'] = proxy_url
                    PROXY_CONFIG['https'] = proxy_url
                    print(f"自动检测到可用代理: {proxy_url}")
                    break
            except:
                continue
    
    if http_proxy:
        PROXY_CONFIG['http'] = http_proxy
        PROXY_CONFIG['https'] = https_proxy or http_proxy
        print(f"使用环境变量代理: {http_proxy}")
    
    # 配置requests默认代理
    if PROXY_CONFIG['http']:
        requests.adapters.DEFAULT_RETRIES = 3
        session = requests.Session()
        session.proxies.update(PROXY_CONFIG)
        requests.sessions.Session = lambda: session

# 初始化代理设置
setup_proxy()

def _try_parse_json_array(text: str):
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, list) else None
    except Exception:
        return None

def _repair_json_array_text(text: str) -> str:
    # 轻量修复：
    fixed = text
    # 1) 中文逗号 -> 西文逗号
    fixed = fixed.replace('，', ',')
    # 2) 去除对象/数组末尾的尾随逗号
    fixed = re.sub(r',\s*([}\]])', r'\1', fixed)
    return fixed

def _extract_json_array_from_text(raw_text: str) -> str:
    # 优先提取 ```json 代码块
    code_blocks = re.findall(r"```(?:json)?\s*([\s\S]*?)```", raw_text)
    for block in code_blocks:
        candidate = block.strip()
        if candidate.startswith('['):
            if _try_parse_json_array(candidate) is not None:
                return candidate
            repaired = _repair_json_array_text(candidate)
            if _try_parse_json_array(repaired) is not None:
                return repaired

    # 回退：用括号配对提取第一个完整的数组
    start = raw_text.find('[')
    if start != -1:
        depth = 0
        in_string = False
        escape = False
        for i in range(start, len(raw_text)):
            ch = raw_text[i]
            if in_string:
                if escape:
                    escape = False
                elif ch == '\\':
                    escape = True
                elif ch == '"':
                    in_string = False
                continue
            else:
                if ch == '"':
                    in_string = True
                elif ch == '[':
                    depth += 1
                elif ch == ']':
                    depth -= 1
                    if depth == 0:
                        candidate = raw_text[start:i+1]
                        if _try_parse_json_array(candidate) is not None:
                            return candidate
                        repaired = _repair_json_array_text(candidate)
                        if _try_parse_json_array(repaired) is not None:
                            return repaired
                        # 返回候选，尽管可能不合法，供上层打印诊断
                        return candidate
    return ""

def configure_gemini_proxy():
    """为Google Generative AI配置代理"""
    if PROXY_CONFIG['http']:
        try:
            # 设置环境变量，让google-generativeai使用代理
            os.environ['HTTP_PROXY'] = PROXY_CONFIG['http']
            os.environ['HTTPS_PROXY'] = PROXY_CONFIG['https']
            print(f"已为Gemini配置代理: {PROXY_CONFIG['http']}")
        except Exception as e:
            print(f"配置Gemini代理失败: {e}")

# 配置API密钥，这主要用于独立运行此脚本时。
# GUI会通过 gemini.genai.configure() 再次设置，所以是安全的。
try:
    api_key = os.environ.get("GEMINI_API_KEY")
    if api_key:
        genai.configure(api_key=api_key)
    else:
        print("警告: 未找到环境变量 GEMINI_API_KEY。GUI运行时将使用界面上输入的密钥。")
except Exception as e:
    print(f"Gemini 初始化配置失败: {e}")

# 配置Gemini代理
configure_gemini_proxy()


def get_api_doc(api_path: str) -> dict:
    """获取API文档信息"""
    doc_url = f"{BASE_DOC_URL}{api_path}"
    try:
        response = requests.get(doc_url, timeout=30, proxies=PROXY_CONFIG)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"获取或解析API文档失败 {api_path}: {e}")
        return None

def load_test_data(file_path: str) -> str:
    """加载并简化测试数据"""
    try:
        # 处理相对路径和绝对路径
        if not os.path.isabs(file_path):
            # 如果是相对路径，尝试从当前工作目录查找
            current_dir = os.getcwd()
            full_path = os.path.join(current_dir, file_path)
        else:
            full_path = file_path
            
        # 检查文件是否存在
        if not os.path.exists(full_path):
            print(f"测试数据文件不存在: {full_path}")
            return "[]"
            
        with open(full_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            
        # 验证数据格式
        if not isinstance(data, list):
            print(f"测试数据文件格式错误，应为JSON数组: {file_path}")
            return "[]"
            
        simplified_data = [
            {"name": item.get("name"), "value": item.get("value"), "description": item.get("description", "")}
            for item in data
        ]
        
        print(f"成功加载测试数据文件: {full_path} ({len(simplified_data)} 条数据)")
        return json.dumps(simplified_data, ensure_ascii=False, indent=2)
        
    except json.JSONDecodeError as e:
        print(f"JSON格式错误 '{file_path}': {e}")
        return "[]"
    except Exception as e:
        print(f"读取或处理测试数据文件 '{file_path}' 失败: {e}")
        return "[]"

def collect_related_models(api_doc: dict) -> dict:
    """收集 args 中包含 type.url 的复杂对象模型，返回 {param_name: model_doc}。支持递归解析嵌套对象。"""
    models: dict = {}
    
    def _collect_from_type(param_type: dict, param_name: str = ""):
        """递归收集类型定义中的模型"""
        if not isinstance(param_type, dict):
            return
            
        # 直接URL类型
        if param_type.get('url'):
            try:
                resp = requests.get(param_type['url'], timeout=20, proxies=PROXY_CONFIG)
                resp.raise_for_status()
                model_data = resp.json()
                if param_name:
                    models[param_name] = model_data
                return model_data
            except Exception as fetch_err:
                error_data = {"_error": f"fetch_failed: {str(fetch_err)}", "url": param_type['url']}
                if param_name:
                    models[param_name] = error_data
                return error_data
        
        # 数组类型，递归处理元素
        if param_type.get('kind') == 'Array' and isinstance(param_type.get('element'), dict):
            element_data = _collect_from_type(param_type['element'], f"{param_name}_element" if param_name else "element")
            if element_data and not element_data.get('_error'):
                # 如果数组元素也是复杂对象，递归收集其内部字段
                _collect_nested_fields(element_data, f"{param_name}_nested" if param_name else "nested")
    
    def _collect_nested_fields(model_data: dict, prefix: str = ""):
        """收集嵌套模型中的字段定义"""
        if not isinstance(model_data, dict):
            return
            
        # 检查是否是properties结构（如DEhMMXB模型）
        if 'properties' in model_data:
            # 这是标准的模型结构，直接存储
            if prefix:
                models[prefix] = model_data
            return
            
        # 遍历模型的所有字段
        for field_name, field_info in model_data.items():
            if not isinstance(field_info, dict):
                continue
                
            field_type = field_info.get('type')
            if not isinstance(field_type, dict):
                continue
                
            # 如果字段类型有URL，递归收集
            if field_type.get('url'):
                nested_name = f"{prefix}_{field_name}" if prefix else field_name
                _collect_from_type(field_type, nested_name)
            # 如果字段类型是数组且元素有URL，递归收集
            elif field_type.get('kind') == 'Array' and isinstance(field_type.get('element'), dict):
                nested_name = f"{prefix}_{field_name}" if prefix else field_name
                _collect_from_type(field_type, nested_name)
    
    try:
        args = api_doc.get("request", {}).get("args", [])
        for arg in args:
            if not isinstance(arg, dict):
                continue
            name = arg.get("name")
            param_type = arg.get("type")
            if not name or not isinstance(param_type, dict):
                continue
                
            # 递归收集该参数类型的所有相关模型
            _collect_from_type(param_type, name)
            
    except Exception as e:
        print(f"收集相关模型时出错: {e}")
        
    return models

def call_gemini_api(prompt: str, model_name: str, api_key: str, base_url: str = None) -> str:
    """调用Gemini API生成内容，**仅支持通过反代（OpenAI-compatible）方式访问**。

    Args:
        prompt: 提示词
        model_name: 模型名称
        api_key: API密钥（可由反代在服务器端校验或由客户端提供）
        base_url: 反代URL（必须提供；仅支持通过反代访问）

    Returns:
        API返回的文本内容
    """
    # 强制使用反代：如果没有提供 base_url 则直接返回错误（不再使用 google-generativeai 直连）
    if not base_url:
        print("错误: 必须提供反代 URL（base_url），当前配置不允许直接使用 google-generativeai 直连。")
        return ""
    if not OPENAI_AVAILABLE:
        print("错误: openai 库不可用，无法通过反代访问。请安装 openai 库。")
        return ""

    # 使用openai库通过反代访问
    try:
        print(f">>> 正在通过反代请求Gemini API设计智能测试用例，请稍候...")
        print(f"反代URL: {base_url}")
        print(f"使用模型: {model_name}")
        
        client = OpenAI(
            base_url=base_url,
            api_key=api_key,
        )
        
        # 优先尝试非流式
        try:
            response = client.chat.completions.create(
                model=model_name,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.6,
                max_tokens=20000
            )
            if response.choices and len(response.choices) > 0:
                content = response.choices[0].message.content
                print(f"<<< 通过反代成功设计了测试用例！")
                return content
        except Exception as e_non_stream:
            print(f"普通模式可能被截断/失败，尝试流式模式: {e_non_stream}")
        
        # 流式：逐块拼接
        stream = client.chat.completions.create(
            model=model_name,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.6,
            max_tokens=20000,
            stream=True
        )
        chunks = []
        for event in stream:
            try:
                delta = getattr(event.choices[0].delta, "content", None)
                if delta:
                    chunks.append(delta)
            except Exception:
                continue
        content = "".join(chunks)
        if content:
            print(f"<<< 通过反代成功设计了测试用例！（流式）")
            return content
        print("反代API返回为空")
        return ""
            
    except Exception as e:
        print(f"通过反代调用Gemini API失败: {e}")
        return ""


def list_models(base_url: str = None, api_key: str = None) -> list:
    """通过反代（OpenAI-compatible）列出可用模型。返回模型 id 列表。"""
    if not base_url:
        base_url = os.environ.get("GEMINI_BASE_URL") or GEMINI_BASE_URL
    if not base_url:
        print("错误: list_models 需要提供反代 base_url 或设置环境变量 GEMINI_BASE_URL。")
        return []
    if not OPENAI_AVAILABLE:
        print("错误: openai 库不可用，无法通过反代列出模型。")
        return []
    try:
        client = OpenAI(base_url=base_url, api_key=api_key)
        resp = client.models.list()
        models = []

        # 尝试从 resp 中提取可迭代的 data 列表（支持多种返回类型）
        iterable = None
        if hasattr(resp, "data"):
            iterable = resp.data
        elif isinstance(resp, dict) and "data" in resp:
            iterable = resp.get("data")
        elif isinstance(resp, (list, tuple)):
            iterable = resp

        # 如果拿到可迭代对象，逐项提取 id/name
        if iterable is not None:
            try:
                for m in iterable:
                    if isinstance(m, dict):
                        name = m.get("id") or m.get("name")
                    else:
                        name = getattr(m, "id", None) or getattr(m, "name", None)
                    if name:
                        models.append(name)
            except Exception:
                # 如果 iterable 不是简单可迭代（例如 openai 的 paged 对象），尝试转换为 list 再处理
                try:
                    for m in list(iterable):
                        if isinstance(m, dict):
                            name = m.get("id") or m.get("name")
                        else:
                            name = getattr(m, "id", None) or getattr(m, "name", None)
                        if name:
                            models.append(name)
                except Exception:
                    iterable = None

        # 如果仍然没有解析到模型列表，退到解析字符串表示，尝试用正则提取 id 字段
        if not models:
            s = str(resp)
            # 匹配 id='gemini-2.5-pro' 或 id="..." 或 Model(id='...'
            found = re.findall(r"id=['\"]([^'\"]+)['\"]", s)
            if not found:
                found = re.findall(r"Model\(id=['\"]([^'\"]+)['\"]", s)
            for name in found:
                if name and name not in models:
                    models.append(name)

        # 最后兜底：如果仍为空，将整个响应字符串作为单一选项返回，便于诊断
        if not models:
            models.append(str(resp))
        return models
    except Exception as e:
        print(f"列出模型失败: {e}")
        return []


# --- MODIFICATION START ---
# 1. 修改函数签名，增加 extra_required_params 和 max_cases 参数
def design_knowledge_driven_cases(api_doc: dict, test_data_json: str, model_name: str, extra_required_params: list | None = None, max_cases: int = 6, api_key: str = None, base_url: str = None) -> list:
    """使用Gemini，结合API文档和预设业务数据，设计出引用环境变量的测试用例。
    
    extra_required_params: 由用户二次选择的、需要强制覆盖提供值的参数名列表（顶层参数名）。
    max_cases: 最多生成的测试用例数量。
    api_key: API密钥（如果通过反代访问，必须提供）
    base_url: 反代URL（如果提供，将使用openai库通过反代访问；否则使用google-generativeai库）
    """
    if not api_doc:
        print("错误：未提供API文档。")
        return []
    if not model_name:
        print("错误：未提供模型名称。")
        return []
    # 强制使用反代：优先使用传入的 base_url，其次使用环境变量或模块级常量
    if not base_url:
        base_url = os.environ.get("GEMINI_BASE_URL") or GEMINI_BASE_URL
    if not base_url:
        print("错误：当前配置只支持通过反代 URL 访问 Gemini，请在 GUI 中填写反代 URL（base_url）。")
        return []
    
    # 获取API密钥（仍然尝试从环境变量读取，如果未提供则警告）
    if not api_key:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            print("警告：未提供 API Key；如果反代需要认证，请在 GUI 中填写 API Key。")

    prompt_template = """
    你是一位顶尖的中文测试开发专家。你的任务是基于我提供的API文档和一套已有的测试环境变量，设计出高质量、有业务价值的测试用例。

    **第一部分：这是你要测试的API的文档。**
    ```json
    {api_doc_json}
    ```

    **第二部分：这是你可以使用的、包含真实业务含义的【测试环境变量库】。**
    ```json
    {test_data_json}
    ```

    **第三部分：这些是 `args` 中引用的复杂对象模型文档（当存在时）。**
    - 你需要基于这些模型的字段来构建对应参数（如 query_body、query_extend）的 JSON 结构。
    - 仅使用与业务有关的必需或常用字段，避免无意义的冗余字段。
    - **特别注意**：如果模型包含嵌套的复杂对象（如数组元素中的字段也是复杂对象），请递归构建完整的JSON结构。
    - **字段名要求**：必须严格按照模型文档中的字段名，不要使用别名或简化名称。例如，如果模型中是 `item_title`，就不要写成 `title`。
    - **重要提醒**：在构建嵌套JSON结构时，请仔细检查每个字段名是否与模型文档完全一致。常见的错误包括：
      * 将 `item_title` 写成 `title`
      * 将 `item_id` 写成 `id` 或 `goods_id`
      * 将 `size` 写成 `quantity` 或 `num`
      * 将 `order_id` 写成 `orderId` 或 `sub_order_id`
    ```json
    {related_models_json}
    ```

    **第四部分：这些"参数路径"在本轮必须被覆盖并提供有效值（除非文档声明为系统参数）**
    - 这些是由人工二次确认后追加的"必填/强制覆盖"参数，请在所有你产出的用例中优先考虑并确保提供值。
    - 如果它们的取值来源于环境变量库，请使用 `${{变量名}}` 的引用格式；如需字面量，应符合业务语义。
    - 支持顶层或嵌套路径，使用点号/下标表示，例如：`query_body.orders[0].item_title`。
    - 如果涉及复杂对象（如 `query_body`、`orders` 等），请确保结构完整且字段名严格匹配模型文档。
    ```json
    {extra_required_params_json}
    ```

    **你的核心工作方法和原则：**
    1.  **用例范围**：只设计 `args` 部分的业务参数。**完全不需要考虑 `_app`, `_t`, `_sign`, `_sign_kind` 等系统参数**，它们由框架自动处理。
    2.  **智能映射是关键！** 你需要深刻理解API参数的含义（参考其`description`），然后在【测试环境变量库】中找到`description`最匹配的变量。
        - **示例**：如果API参数`goods`的描述是"(系统)商品编码"，你应该在库中寻找，并发现变量`goodcode`的描述是"open测试普通商品编码"，因此你知道在测试普通商品场景时，应该使用`goodcode`。
    3.  **使用引用格式！** 当你决定使用一个环境变量时，在最终的`parameters`对象中，必须使用`${{变量名}}`的格式来引用它。
        - **示例**：为`goods`参数赋值时，应写为`"goods": "${{goodcode}}"`。
    4.  **设计业务场景！** 创造有意义的组合，而不是测试无用的技术细节。例如：
        - 设计一个"【专项】查询序列号商品"的用例，此时`goods`参数就应该引用`${{goodcode_sn}}`。
        - 设计一个"【组合】查询特定B2C店铺的组合商品"的用例，此时`shop_nick`应引用`${{b2c_shopNick}}`，`goods`应引用`${{coproduct}}`。
        - 对于包含嵌套数组的参数（如`orders`），请确保使用正确的字段名：`item_title`而不是`title`，`size`而不是`num`。
    5.  **特殊参数**：
        -   **`page`和`limit`**：完全不需要为它们设计边界值或异常用例。在所有用例中，如果需要，请默认使用 `page=1` 和 `limit=20` 的**字面量值**。
    6.  **负向用例同样重要**：
        -   业务规则违反（例如，"shop_name和shop_nick不能同时为空"的场景）。
        -   **创造性负向**：对于需要测试"不存在的"或"非法"场景的负向用例，你可以**合理地创造**符合数据类型和长度的**具体虚拟值**（例如`"shop_nick": "non_existent_shop_12345"`）。

    **最终输出格式（必须严格遵守）：**
    - 你的整个回答必须是一个**纯粹的、合法的JSON数组**。
    - `case_name`键的值**必须是中文**，简洁明了，能体现测试目的。
    - `parameters`键的值是一个对象，其键值对必须遵循上述的**引用格式**（`page`, `limit`, 和创造性负向用例的值除外）。
    - 请最多输出 {max_cases} 条用例，确保内容精炼、避免解释文字，仅输出数组本身。
    
    **JSON结构示例（正确格式）：**
    对于包含嵌套数组的参数，请使用如下格式：
    ```json
    {
      "case_name": "【正向】创建包含商品明细的B2C订单",
      "parameters": {
        "trades": "[{\"shop_nick\":\"${b2c_shopNick}\",\"trade_id\":\"AUTO_TRADE_${__time(yyyyMMddHHmmssSSS,)}_N001\",\"orders\":[{\"item_id\":\"${goodcode}\",\"item_title\":\"open测试普通商品\",\"size\":1,\"order_id\":\"SUB_${__time(yyyyMMddHHmmssSSS,)}_001\"}]}]"
      }
    }
    ```
    注意：`orders`数组中的字段名必须与模型文档完全一致：`item_title`、`item_id`、`size`、`order_id`等。
    """

    # 采集复杂对象模型文档，用于增强提示
    related_models = collect_related_models(api_doc)
    
    # 调试输出：显示收集到的模型信息
    print(f"\n=== 收集到的相关模型 ===")
    for collected_model_name, model_data in related_models.items():
        print(f"模型: {collected_model_name}")
        if isinstance(model_data, dict) and 'properties' in model_data:
            print(f"  字段数量: {len(model_data['properties'])}")
            for prop in model_data['properties'][:5]:  # 只显示前5个字段
                print(f"    - {prop.get('name', 'unknown')}: {prop.get('title', 'no title')}")
            if len(model_data['properties']) > 5:
                print(f"    ... 还有 {len(model_data['properties']) - 5} 个字段")
        else:
            print(f"  数据: {str(model_data)[:100]}...")
    print("=" * 30)

    # 使用字符串替换而不是format方法，避免花括号冲突
    prompt = prompt_template
    prompt = prompt.replace("{api_doc_json}", json.dumps(api_doc, ensure_ascii=False, indent=2))
    prompt = prompt.replace("{test_data_json}", test_data_json)
    prompt = prompt.replace("{related_models_json}", json.dumps(related_models, ensure_ascii=False, indent=2))
    prompt = prompt.replace("{extra_required_params_json}", json.dumps(extra_required_params or [], ensure_ascii=False, indent=2))
    prompt = prompt.replace("{max_cases}", str(max_cases))

    try:
        # 调用Gemini API（支持反代或直接调用）
        raw_text = call_gemini_api(prompt, model_name, api_key, base_url)
        
        if not raw_text:
            print("Gemini未返回有效内容")
            return []

        json_string = _extract_json_array_from_text(raw_text)

        if not json_string:
            print("【错误】在Gemini的响应中未能找到有效的JSON数组。")
            print("Gemini 原始响应:", raw_text[:1000])
            return []

        test_cases = json.loads(json_string)

        print(f"<<< Gemini 成功设计了 {len(test_cases)} 个智能测试用例！")
        return test_cases
    except Exception as e:
        print(f"\n调用或解析Gemini API时出错: {e}")
        if 'raw_text' in locals():
            print("Gemini 原始响应(部分):", raw_text[:500] if raw_text else "无响应")
        return []
# --- MODIFICATION END ---


def generate_scripts_for_case(api_doc: dict, test_case: dict) -> str:
    """为单个测试用例生成最终正确的BeanShell脚本和请求体"""
    case_name = test_case.get("case_name", "未命名用例")
    case_params = test_case.get("parameters", {})
    # 规范化占位符格式：将 ${{var}} 统一为 ${var}
    case_params = _normalize_placeholders_recursive(case_params)
    api_args = api_doc.get("request", {}).get("args", [])

    # 准备业务参数部分
    business_param_parts = []
    # 记录需要覆盖写入 BeanShell 变量定义的特殊字面量（如复杂对象参数）
    special_literal_overrides = {}
    # 记录需要将多变量合并到单一占位符（如 trade_ids）的映射
    combined_multi_var_map = {}
    for param_def in api_args:
        name = param_def['name']
        if name in case_params:
            value = case_params[name]

            # 若参数类型含有 URL（表示是一个模型/复杂对象），则按 JSON 对待并进行"压缩+转义"
            param_type = param_def.get('type') if isinstance(param_def.get('type'), dict) else None
            if isinstance(param_type, dict) and param_type.get('url'):
                # 对字面量值进行规范化，并存入 vars，再在签名/请求体使用 ${__urlencode(${var})}
                if not (isinstance(value, str) and value.startswith('${')):
                    normalized = _normalize_json_like_to_compact_text(value)
                    special_literal_overrides[name] = normalized
                business_param_parts.append(f"{name}=${{__urlencode(${{{name}}})}}")
                continue
            # 若参数类型是 Array 且包含复杂对象，也需要进行压缩转义
            elif isinstance(param_type, dict) and param_type.get('kind') == 'Array' and param_type.get('element', {}).get('url'):
                # 对字面量值进行规范化，并存入 vars，再在签名/请求体使用 ${__urlencode(${var})}
                if not (isinstance(value, str) and value.startswith('${')):
                    normalized = _normalize_json_like_to_compact_text(value)
                    special_literal_overrides[name] = normalized
                business_param_parts.append(f"{name}=${{__urlencode(${{{name}}})}}")
                continue

            # 简单类型为 String 的参数：字面量也需要进行 URL 编码，保证签名一致
            simple_type = param_def.get('type') if not isinstance(param_def.get('type'), dict) else None
            if isinstance(simple_type, str) and simple_type.lower() == 'string':
                if isinstance(value, str) and value.startswith('${'):
                    # 变量引用的字符串：已有逻辑会编码
                    var_names = re.findall(r'\$\{([a-zA-Z0-9_]+)\}', value)
                    is_multi_vars = len(var_names) >= 2
                    if name == 'page' or name == 'limit':
                        business_param_parts.append(f"{name}={value}")
                    elif is_multi_vars:
                        combined_multi_var_map[name] = var_names
                        business_param_parts.append(f"{name}=${{{name}}}")
                    elif len(var_names) == 1:
                        business_param_parts.append(f"{name}=${{__urlencode(${{{var_names[0]}}})}}")
                    else:
                        business_param_parts.append(f"{name}={value}")
                else:
                    # 字面量字符串：写入 vars 并在签名/请求体侧统一编码
                    special_literal_overrides[name] = str(value)
                    business_param_parts.append(f"{name}=${{__urlencode(${{{name}}})}}")
                continue

            # 根据值的类型决定格式
            if isinstance(value, str) and value.startswith('${'):
                # 对于变量引用（支持逗号分隔的多变量）
                var_names = re.findall(r'\$\{([a-zA-Z0-9_]+)\}', value)
                is_multi_vars = len(var_names) >= 2
                if name == 'page' or name == 'limit': # 理论上不会走到这里，但作为保险
                    business_param_parts.append(f"{name}={value}")
                elif is_multi_vars:
                    # 多变量：改为使用单一变量占位，值在前置脚本中拼接为逗号分隔；请求体不整体编码，避免逗号被编码
                    combined_multi_var_map[name] = var_names
                    business_param_parts.append(f"{name}=${{{name}}}")
                elif len(var_names) == 1:
                    business_param_parts.append(f"{name}=${{__urlencode(${{{var_names[0]}}})}}")
                else:
                    # 非常规格式，回退为原样
                    business_param_parts.append(f"{name}={value}")
            else:
                # 对于字面量值 (page, limit, 或AI创造的负向用例值)
                business_param_parts.append(f"{name}={value}")

    sorted_business_params = sorted(business_param_parts, key=lambda p: p.split('=')[0])
    sorted_business_params_str = '&'.join(sorted_business_params)

    # 1. 定义用例数据 (第一个前置脚本)
    # 只为AI创造的字面量值（非变量引用）定义vars.put
    beanshell_vars_def = []
    for name, value in sorted(case_params.items()):
        if not (isinstance(value, str) and value.startswith('${')):
            # 若存在特殊覆盖（例如已压缩/标准化的 query_body），优先使用覆盖值
            value_to_store = special_literal_overrides.get(name, value)
            escaped_value = str(value_to_store).replace('\\', '\\\\').replace('"', '\\"')
            beanshell_vars_def.append(f'vars.put("{name}", "{escaped_value}");')

    # 为需要合并的多变量生成赋值语句：将多个变量用逗号拼接后放入目标变量名
    for target_name, pieces in sorted(combined_multi_var_map.items()):
        conditions = ' && '.join([f'vars.get("{vn}") != null' for vn in pieces])
        beanshell_vars_def.append('java.util.ArrayList __parts = new java.util.ArrayList();')
        for vn in pieces:
            beanshell_vars_def.append(f'if (vars.get("{vn}") != null) {{ __parts.add(vars.get("{vn}")); }}')
        beanshell_vars_def.append('if (__parts.size() > 0) {')
        beanshell_vars_def.append('    StringBuffer __buf = new StringBuffer();')
        beanshell_vars_def.append('    for (int i = 0; i < __parts.size(); i++) {')
        beanshell_vars_def.append('        __buf.append(__parts.get(i));')
        beanshell_vars_def.append('        if (i < __parts.size() - 1) { __buf.append(","); }')
        beanshell_vars_def.append('    }')
        beanshell_vars_def.append(f'    vars.put("{target_name}", __buf.toString());')
        beanshell_vars_def.append('} else {')
        beanshell_vars_def.append(f'    vars.put("{target_name}", "");')
        beanshell_vars_def.append('}')

    # 2. 生成签名逻辑 (第二个前置脚本)
    beanshell_sign_builder_parts = []
    for part in sorted_business_params:
        param_name, value_str = (part.split('=', 1) + [''])[:2]

        # 提取其中的 JMeter 变量名，并忽略 __urlencode 包裹
        var_names = [vn for vn in re.findall(r'\$\{([a-zA-Z0-9_]+)\}', value_str) if vn != '__urlencode']
        if len(var_names) == 0:
            # 无变量引用，按字面量加入
            beanshell_sign_builder_parts.append(f'paramParts.add("{part}");')
            continue

        if param_name == 'page' or param_name == 'limit':
            env_var_name = var_names[0]
            beanshell_sign_builder_parts.append(f'if (vars.get("{env_var_name}") != null) {{ paramParts.add("{param_name}=" + vars.get("{env_var_name}")); }}')
        elif len(var_names) >= 2:
            # 多变量：签名侧使用原值（不对逗号编码），与请求体保持一致
            beanshell_sign_builder_parts.append(f'if (vars.get("{param_name}") != null) {{ paramParts.add("{param_name}=" + vars.get("{param_name}")); }}')
        else:
            env_var_name = var_names[0]
            beanshell_sign_builder_parts.append(f'if (vars.get("{env_var_name}") != null) {{ paramParts.add("{param_name}=" + URLEncoder.encode(vars.get("{env_var_name}"), "UTF-8")); }}')

    pre_script_template = f"""
import java.security.MessageDigest;
import java.net.URLEncoder;
import java.util.ArrayList;

ArrayList paramParts = new ArrayList();
{chr(10).join(beanshell_sign_builder_parts)}

StringBuffer argsBodyBuffer = new StringBuffer();
for (int i = 0; i < paramParts.size(); i++) {{
    argsBodyBuffer.append(paramParts.get(i));
    if (i < paramParts.size() - 1) {{
        argsBodyBuffer.append("&");
    }}
}}
String argsBody = argsBodyBuffer.toString();

String time = String.valueOf(System.currentTimeMillis() / 1000);
String stringToSign = vars.get("secret") + "_app=" + vars.get("appKey") + "&_t=" + time + "&" + argsBody + vars.get("secret");

log.info("String to sign: " + stringToSign);

MessageDigest md = MessageDigest.getInstance("MD5");
byte[] digest = md.digest(stringToSign.getBytes("UTF-8"));
StringBuffer sb = new StringBuffer();
for (int i = 0; i < digest.length; ++i) {{
    sb.append(Integer.toHexString((digest[i] & 0xFF) | 0x100).substring(1,3));
}}
String signature = sb.toString().toUpperCase();
vars.put("signature", signature);
vars.put("time", time);
"""

    # 3. 准备请求体（按官方文档顺序：_app, _t, 业务参数, _sign）
    request_body_text = f"_app=${{appKey}}&_t=${{time}}&{sorted_business_params_str}&_sign=${{signature}}"

    # 组合输出
    output_lines = []
    output_lines.append(f"\n--- 用例: {case_name} ---")
    # 只有在需要定义字面量变量时，才生成第一个前置脚本
    if beanshell_vars_def:
        output_lines.append("------------------------------------------------------------")
        output_lines.append("(1) 前置脚本 (JSR223PreProcessor - 定义数据)")
        output_lines.append("------------------------------------------------------------")
        output_lines.append("```beanshell")
        output_lines.append('\n'.join(beanshell_vars_def))
        output_lines.append("```\n")

    output_lines.append("------------------------------------------------------------")
    output_lines.append("(2) 前置脚本 (JSR223PreProcessor - 计算签名)")
    output_lines.append("------------------------------------------------------------")
    output_lines.append("```beanshell")
    output_lines.append(pre_script_template.strip())
    output_lines.append("```\n")
    output_lines.append("------------------------------------------------------------")
    output_lines.append("(3) 请求体 (Raw)")
    output_lines.append("------------------------------------------------------------")
    output_lines.append("```text")
    output_lines.append(request_body_text)
    output_lines.append("```")

    return "\n".join(output_lines)

def _normalize_json_like_to_compact_text(value) -> str:
    """将 dict/list 或 JSON/类JSON 字符串统一为双引号的紧凑 JSON 文本。"""
    try:
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False, separators=(',', ':'))
        if isinstance(value, str):
            # 先尝试当作合法 JSON
            try:
                parsed = json.loads(value)
                return json.dumps(parsed, ensure_ascii=False, separators=(',', ':'))
            except Exception:
                # 简单容错：单引号替换为双引号，并去除多余空白
                tmp = value.replace("'", '"')
                tmp = re.sub(r"\s+", "", tmp)
                return tmp
        # 其他类型，按 JSON 序列化
        return json.dumps(value, ensure_ascii=False, separators=(',', ':'))
    except Exception:
        # 兜底：转字符串
        return str(value)

def _normalize_var_placeholders_in_text(text: str) -> str:
    """将 ${{var}} 形式规范化为 ${var}。对非字符串输入原样返回。"""
    try:
        if not isinstance(text, str):
            return text
        return re.sub(r"\$\{\{([a-zA-Z0-9_]+)\}\}", r"${\1}", text)
    except Exception:
        return text

def _normalize_placeholders_recursive(value):
    """递归规范化任意结构中的占位符文本。"""
    try:
        if isinstance(value, dict):
            return {k: _normalize_placeholders_recursive(v) for k, v in value.items()}
        if isinstance(value, list):
            return [_normalize_placeholders_recursive(v) for v in value]
        if isinstance(value, str):
            return _normalize_var_placeholders_in_text(value)
        return value
    except Exception:
        return value

if __name__ == "__main__":
    env_file_path = "MS_25_Environments_variables.json"
    test_data = load_test_data(env_file_path)

    if test_data != "[]":
        target_api_path = "/erp/b2c/trades/open"
        api_doc = get_api_doc(target_api_path)

        if api_doc:
            # --- MODIFICATION START ---
            # 4. 在测试运行中，传递默认参数
            default_model = "gemini-2.5-flash"
            test_cases = design_knowledge_driven_cases(api_doc, test_data, default_model, None, 6)
            # --- MODIFICATION END ---

            if not test_cases:
                print("\n未能从Gemini获取测试用例。")
            else:
                print("\n============================================================")
                print(f"==  开始为接口 {target_api_path} 生成业务用例脚本...")
                print("============================================================")
                for case in test_cases:
                    script_block = generate_scripts_for_case(api_doc, case)
                    print(script_block)
# --- END OF CORRECTED FILE gemini.py ---