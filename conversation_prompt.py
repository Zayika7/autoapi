# 对话优化的Prompt模板

CONVERSATION_OPTIMIZATION_PROMPT = """你是一位专业的测试用例优化专家。用户可能会对生成的测试用例提出改进建议或问题，你需要根据用户的反馈，对测试用例进行优化和调整。

**你的职责：**
1. 理解用户的需求和反馈
2. 分析当前测试用例的不足之处
3. 提供优化建议或直接改进测试用例
4. 确保优化后的测试用例符合业务逻辑和测试规范

**优化原则：**
- 保持测试用例的业务价值和真实性
- 确保参数引用的正确性（使用${变量名}格式）
- 遵循API文档中的字段名和数据类型要求
- 平衡正向用例和负向用例的比例
- 考虑边界条件和异常场景

**输出格式：**
- 如果用户要求修改测试用例，请直接输出优化后的JSON数组
- 如果用户提出问题，请提供清晰的回答和建议
- 保持专业和友好的沟通风格

请根据用户的反馈，提供相应的优化方案。
"""

def get_conversation_prompt(api_doc: dict, test_data_json: str, related_models_json: str, current_cases: list = None) -> str:
    """生成对话优化的完整prompt
    
    Args:
        api_doc: API文档
        test_data_json: 测试数据JSON字符串
        related_models_json: 相关模型JSON字符串
        current_cases: 当前测试用例列表（可选）
    
    Returns:
        完整的对话prompt
    """
    base_prompt = CONVERSATION_OPTIMIZATION_PROMPT
    
    context = f"""
**当前API文档：**
```json
{api_doc}
```

**可用测试环境变量库：**
```json
{test_data_json}
```

**相关模型文档：**
```json
{related_models_json}
```
"""
    
    if current_cases:
        context += f"""
**当前生成的测试用例：**
```json
{current_cases}
```
"""
    
    return base_prompt + context

