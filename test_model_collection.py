#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试模型收集功能
"""

import gemini
import json

def test_model_collection():
    """测试模型收集功能"""
    print("=== 测试模型收集功能 ===")
    
    # 获取API文档
    api_path = "/erp/b2c/trades/open"
    print(f"获取API文档: {api_path}")
    api_doc = gemini.get_api_doc(api_path)
    
    if not api_doc:
        print("❌ 获取API文档失败")
        return
    
    print("✅ API文档获取成功")
    
    # 收集相关模型
    print("\n收集相关模型...")
    related_models = gemini.collect_related_models(api_doc)
    
    print(f"\n收集到 {len(related_models)} 个模型:")
    for model_name, model_data in related_models.items():
        print(f"\n📋 模型: {model_name}")
        if isinstance(model_data, dict) and 'properties' in model_data:
            print(f"   字段数量: {len(model_data['properties'])}")
            print("   字段列表:")
            for prop in model_data['properties']:
                name = prop.get('name', 'unknown')
                title = prop.get('title', 'no title')
                required = prop.get('required', False)
                required_mark = " [必需]" if required else ""
                print(f"     - {name}: {title}{required_mark}")
        else:
            print(f"   数据: {str(model_data)[:200]}...")
    
    # 特别检查orders模型
    orders_models = [name for name in related_models.keys() if 'orders' in name.lower()]
    if orders_models:
        print(f"\n🔍 找到orders相关模型: {orders_models}")
        for model_name in orders_models:
            model_data = related_models[model_name]
            if isinstance(model_data, dict) and 'properties' in model_data:
                print(f"\n   {model_name} 的字段:")
                for prop in model_data['properties']:
                    name = prop.get('name', 'unknown')
                    if 'title' in name or 'item' in name:
                        print(f"     ⭐ {name}: {prop.get('title', 'no title')}")
    else:
        print("\n❌ 未找到orders相关模型")

if __name__ == "__main__":
    test_model_collection()

