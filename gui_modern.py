import customtkinter as ctk
from tkinter import filedialog, messagebox
import threading
import traceback
import os
import json
import re
from pathlib import Path
import time

try:
    import gemini
    import conversation_prompt
    BACKEND_AVAILABLE = True
except Exception:
    BACKEND_AVAILABLE = False
    print("警告: 后端模块不可用，部分功能将被禁用。")

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

CONFIG_FILE = "gemini_gui_config.json"

def load_config():
    default = {
        "api_path": "/erp/opentrade/v2/list/trades",
        "model": "gemini-1.5-pro-latest",
        "api_key": "",
        "test_data_file": "MS_25_Environments_variables.json",
        "proxy_enabled": False,
        "proxy_url": "http://127.0.0.1:7890",
        "base_url": "",
        "extra_required_params": [],
        "max_cases": 6
    }
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                conf = json.load(f)
            for k, v in default.items():
                if k not in conf:
                    conf[k] = v
            return conf
    except Exception as e:
        print("读取配置失败:", e)
    return default

def save_config(conf):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(conf, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("保存配置失败:", e)

def parse_script_block(script_block: str) -> dict:
    result = {"case_name": "", "pre1": "", "pre2": "", "body": ""}
    m = re.search(r"--- 用例: (.*?) ---", script_block)
    if m:
        result["case_name"] = m.group(1).strip()
    pre1 = re.search(r"\(1\) 前置脚本.*?```beanshell\n(.*?)\n```", script_block, flags=re.DOTALL)
    pre2 = re.search(r"\(2\) 前置脚本.*?```beanshell\n(.*?)\n```", script_block, flags=re.DOTALL)
    body = re.search(r"\(3\) 请求体.*?```text\n(.*?)\n```", script_block, flags=re.DOTALL)
    if pre1:
        result["pre1"] = pre1.group(1).strip()
    if pre2:
        result["pre2"] = pre2.group(1).strip()
    if body:
        result["body"] = body.group(1).strip()
    return result

# 移除了旧的 pack-based ModernApp 类，避免重复的GUI实例。
# 下方的 grid-based App 类是主要的UI实现。

    def update_file_status(self):
        fp = self.test_data_file_var.get()
        if not fp:
            self.file_status_var.set("未选择文件")
            return
        if os.path.exists(fp):
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list) and data:
                    self.file_status_var.set(f"✅ 有效文件 ({len(data)} 条数据)")
                else:
                    self.file_status_var.set("⚠️ 文件格式异常或为空")
            except Exception as e:
                self.file_status_var.set(f"❌ 文件读取失败: {e}")
        else:
            self.file_status_var.set("❌ 文件不存在")

    def copy_text(self, widget):
        try:
            content = widget.get("1.0", "end-1c").strip()
            if content:
                self.clipboard_clear()
                self.clipboard_append(content)
                self.status_var.set("已复制到剪贴板")
            else:
                self.status_var.set("文本框为空")
        except Exception as e:
            self.status_var.set(f"复制失败: {e}")

    def on_generate(self):
        if not BACKEND_AVAILABLE:
            messagebox.showerror("错误","后端不可用")
            return
        base_url = self.base_url_var.get().strip()
        if not base_url:
            messagebox.showerror("错误","请填写反代URL（base_url）")
            return
        api_key = self.api_key_var.get().strip()
        if not api_key:
            messagebox.showerror("错误","请输入API Key")
            return
        fp = self.test_data_file_var.get()
        if not fp or not os.path.exists(fp):
            messagebox.showerror("错误","请选择有效的测试数据文件")
            return
        self.generate_btn.configure(state="disabled")
        self.status_var.set("正在生成测试用例...")
        threading.Thread(target=self._generate_thread, daemon=True).start()

    def _generate_thread(self):
        try:
            api_path = self.api_path_var.get().strip()
            model = self.model_var.get().strip()
            api_key = self.api_key_var.get().strip()
            base_url = self.base_url_var.get().strip()
            self.api_doc = gemini.get_api_doc(api_path)
            if not self.api_doc:
                self.after(0, lambda: self.status_var.set("获取API文档失败"))
                return
            test_data = gemini.load_test_data(self.test_data_file_var.get())
            if test_data == "[]":
                self.after(0, lambda: self.status_var.set("测试数据文件为空"))
                return
            self.test_cases = gemini.design_knowledge_driven_cases(self.api_doc, test_data, model, self.extra_required_params, int(self.max_cases_var.get()), api_key, base_url)
            if not self.test_cases:
                self.after(0, lambda: self.status_var.set("未能生成测试用例"))
                return
            self.script_blocks = []
            self.parsed_cases = []
            for case in self.test_cases:
                block = gemini.generate_scripts_for_case(self.api_doc, case)
                self.script_blocks.append(block)
                self.parsed_cases.append(parse_script_block(block))
            self.after(0, lambda: self.status_var.set(f"成功生成 {len(self.test_cases)} 个用例"))
        except Exception as e:
            self.after(0, lambda: self.status_var.set(f"生成失败: {e}"))
        finally:
            self.after(0, lambda: self.generate_btn.configure(state="normal"))

    def fetch_models(self):
        if not BACKEND_AVAILABLE:
            self.status_var.set("后端不可用")
            return
        base_url = self.base_url_var.get().strip()
        if not base_url:
            self.status_var.set("请先填写反代URL")
            return
        api_key = self.api_key_var.get().strip()
        self.get_models_btn.configure(state="disabled")
        self.status_var.set("正在获取模型列表...")
        def run():
            try:
                models = gemini.list_models(base_url=base_url, api_key=api_key)
                if not models:
                    self.after(0, lambda: self.status_var.set("未能获取模型列表"))
                    return
                self.after(0, lambda: self.model_option.configure(values=models))
                if self.model_var.get() not in models:
                    self.after(0, lambda: self.model_var.set(models[0]))
                self.after(0, lambda: self.status_var.set(f"已获取 {len(models)} 个模型"))
            except Exception as e:
                self.after(0, lambda: self.status_var.set(f"获取模型失败: {e}"))
            finally:
                self.after(0, lambda: self.get_models_btn.configure(state="normal"))
        threading.Thread(target=run, daemon=True).start()

    def open_conversation_window(self):
        if not BACKEND_AVAILABLE:
            messagebox.showerror("错误","后端不可用")
            return
        base_url = self.base_url_var.get().strip()
        if not base_url:
            messagebox.showerror("错误","请填写反代URL后再打开对话窗口")
            return
        conv = ctk.CTkToplevel(self)
        conv.title("对话窗口")
        conv.geometry("800x600")
        frame = ctk.CTkFrame(conv)
        frame.pack(fill="both", expand=True, padx=8, pady=8)
        display = ctk.CTkTextbox(frame, wrap="word")
        display.pack(fill="both", expand=True, pady=(0,8))
        entry_var = ctk.StringVar()
        entry = ctk.CTkEntry(frame, textvariable=entry_var)
        entry.pack(fill="x", side="left", expand=True, padx=(0,8))
        def send():
            text = entry_var.get().strip()
            if not text:
                return
            display.configure(state="normal")
            display.insert("end", "你: " + text + "\n\n")
            display.see("end")
            display.configure(state="disabled")
            entry_var.set("")
            threading.Thread(target=self._conv_request, args=(text, display), daemon=True).start()
        btn = ctk.CTkButton(frame, text="发送", command=send)
        btn.pack(side="right")

    def _conv_request(self, text, display_widget):
        try:
            prompt = conversation_prompt.get_conversation_prompt([], text) if BACKEND_AVAILABLE else text
            model = self.model_var.get().strip()
            api_key = self.api_key_var.get().strip()
            base_url = self.base_url_var.get().strip()
            resp = gemini.call_gemini_api(prompt, model, api_key, base_url)
            if not resp:
                resp = "[无响应]"
            def append():
                display_widget.configure(state="normal")
                display_widget.insert("end", "AI: " + resp + "\n\n")
                display_widget.see("end")
                display_widget.configure(state="disabled")
            self.after(0, append)
        except Exception as e:
            self.after(0, lambda: self.status_var.set(f"对话出错: {e}"))

# 注意：不要在此自动启动旧的 pack-based ModernApp。
# 主入口是文件末尾的 grid-based App 类。

import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog, messagebox
import re
import threading
import traceback
import os
import json
from pathlib import Path

# 导入 Gemini 后端模块
import gemini
import conversation_prompt

# 设置界面主题
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

CONFIG_FILE = "gemini_gui_config.json"

def load_config():
    """加载配置文件"""
    default_config = {
        "api_path": "/erp/opentrade/v2/list/trades",
        "model": "gemini-1.5-pro-latest",  # 默认使用Gemini模型
        "api_key": "",  # 用户必须自己配置API密钥
        "test_data_file": "MS_25_Environments_variables.json",
        "proxy_enabled": False,  # 是否启用代理
        "proxy_url": "http://127.0.0.1:7890",  # 代理地址
        "base_url": "",  # 反代URL（如果使用反代访问Gemini，留空则使用google-generativeai库直接调用）
        "extra_required_params": [],  # 二次选择的必填参数路径
        "max_cases": 6  # 最多生成的用例数量
    }

    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                config = json.load(f)
                # 合并默认配置和保存的配置
                for key, value in default_config.items():
                    if key not in config:
                        config[key] = value
                return config
        else:
            return default_config
    except Exception as e:
        print(f"加载配置文件失败: {e}")
        return default_config

def save_config(config):
    """保存配置文件"""
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"保存配置文件失败: {e}")


def parse_script_block(script_block: str) -> dict:
    """从 generate_scripts_for_case 的文本块中解析出 case_name、pre1、pre2、body。"""
    result = {"case_name": "", "pre1": "", "pre2": "", "body": ""}

    # 提取用例名
    m = re.search(r"--- 用例: (.*?) ---", script_block)
    if m:
        result["case_name"] = m.group(1).strip()

    # 提取代码块，顺序依次是：可选pre1、pre2、body
    # 更新正则表达式以匹配(1), (2), (3)的标题
    pre1_block = re.search(r"\(1\) 前置脚本.*?```beanshell\n(.*?)\n```", script_block, flags=re.DOTALL)
    pre2_block = re.search(r"\(2\) 前置脚本.*?```beanshell\n(.*?)\n```", script_block, flags=re.DOTALL)
    body_block = re.search(r"\(3\) 请求体.*?```text\n(.*?)\n```", script_block, flags=re.DOTALL)

    if pre1_block:
        result["pre1"] = pre1_block.group(1).strip()
    if pre2_block:
        result["pre2"] = pre2_block.group(1).strip()
    if body_block:
        result["body"] = body_block.group(1).strip()

    # 兼容没有 pre1 的情况
    if not pre1_block and pre2_block and body_block:
        # 如果 pre2 的内容看起来像签名脚本，而 pre1 是空的，这是预期的
        # 如果 pre2 的内容不是签名脚本，可能AI把定义脚本放在了pre2的位置
        pass # 逻辑上已经正确处理

    return result


class App(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        self.title("用例脚本生成器 (Gemini)")
        self.geometry("1400x800")

        self.config = load_config()

        self.api_title_var = tk.StringVar(value="接口名称")
        self.case_name_var = tk.StringVar(value="用例名称")
        self.case_count_var = tk.StringVar(value="生成的用例数量: 0")
        self.current_idx_var = tk.IntVar(value=0)

        self.api_path_var = tk.StringVar(value=self.config.get("api_path", "/erp/opentrade/v2/list/trades"))
        self.model_var = tk.StringVar(value=self.config.get("model", "gemini-1.5-pro-latest"))
        self.api_key_var = tk.StringVar(value=self.config.get("api_key", ""))

        self.test_data_file_var = tk.StringVar(value=self.config.get("test_data_file", "MS_25_Environments_variables.json"))
        self.proxy_enabled_var = tk.BooleanVar(value=self.config.get("proxy_enabled", False))
        self.proxy_url_var = tk.StringVar(value=self.config.get("proxy_url", "http://127.0.0.1:7890"))
        self.base_url_var = tk.StringVar(value=self.config.get("base_url", ""))
        self.max_cases_var = tk.IntVar(value=int(self.config.get("max_cases", 6)))

        self.test_cases = []
        self.script_blocks = []
        self.parsed_cases = []
        self.api_doc = None
        self.extra_required_params = self.config.get("extra_required_params", [])  # 参数路径列表

        # 撤回（undo）栈：用于支持 Ctrl+Z 多级撤回
        self._undo_stacks = {"pre1": [], "pre2": [], "body": []}
        self._max_undo_stack = 50

        self._bind_config_events()

        self._build_ui()

    def _safe_call(self, fn, *args, **kwargs):
        """安全执行回调，避免 widget 销毁错误"""
        try:
            if not getattr(self, "winfo_exists", lambda: True)():
                return
            fn(*args, **kwargs)
        except Exception as e:
            print(f"[safe_call] 回调失败: {e}")

    def _safe_after(self, ms, fn, *args, **kwargs):
        """安全延迟执行，避免异常"""
        try:
            self.after(ms, lambda: self._safe_call(fn, *args, **kwargs))
        except Exception:
            pass

    def _bind_config_events(self):
        """绑定配置变更事件"""
        self.api_path_var.trace_add("write", self._on_config_change)
        self.model_var.trace_add("write", self._on_config_change)
        self.api_key_var.trace_add("write", self._on_config_change)
        self.test_data_file_var.trace_add("write", self._on_config_change)
        self.proxy_enabled_var.trace_add("write", self._on_config_change)
        self.proxy_url_var.trace_add("write", self._on_config_change)
        self.base_url_var.trace_add("write", self._on_config_change)
        self.max_cases_var.trace_add("write", self._on_config_change)

    def _on_config_change(self, *args):
        """配置变更回调"""
        self._save_current_config()

    def _save_current_config(self):
        """保存当前配置"""
        current_config = {
            "api_path": self.api_path_var.get(),
            "model": self.model_var.get(),
            "api_key": self.api_key_var.get(),
            "test_data_file": self.test_data_file_var.get(),
            "proxy_enabled": self.proxy_enabled_var.get(),
            "proxy_url": self.proxy_url_var.get(),
            "base_url": self.base_url_var.get(),
            "extra_required_params": self.extra_required_params,
            "max_cases": int(self.max_cases_var.get())
        }
        save_config(current_config)

    def _reset_config(self):
        """重置配置到默认值"""
        if messagebox.askyesno("确认重置", "确定要重置所有配置到默认值吗？\n这将清除所有保存的设置。"):
            try:
                if os.path.exists(CONFIG_FILE):
                    os.remove(CONFIG_FILE)
                    messagebox.showinfo("重置成功", "配置已重置到默认值")
            except Exception as e:
                messagebox.showerror("重置失败", f"删除配置文件失败: {e}")
                return

            self.config = load_config()

            self.api_path_var.set(self.config["api_path"])
            self.model_var.set(self.config["model"])
            self.api_key_var.set(self.config["api_key"])
            self.test_data_file_var.set(self.config["test_data_file"])
            self.proxy_enabled_var.set(self.config["proxy_enabled"])
            self.proxy_url_var.set(self.config["proxy_url"])
            self.base_url_var.set(self.config.get("base_url", ""))
            self.max_cases_var.set(self.config["max_cases"])

            self.update_file_status()

    def _build_ui(self):
        """构建用户界面"""
        # 设置网格布局权重
        self.grid_rowconfigure(0, weight=0)  # 顶部区域
        self.grid_rowconfigure(1, weight=0)  # 配置区域
        self.grid_rowconfigure(2, weight=0)  # 文件区域
        self.grid_rowconfigure(3, weight=0)  # 代理区域
        self.grid_rowconfigure(4, weight=0)  # 反代区域
        self.grid_rowconfigure(5, weight=0)  # 状态区域
        self.grid_rowconfigure(6, weight=0)  # 导航区域
        self.grid_rowconfigure(7, weight=0)  # 用例标题区域
        self.grid_rowconfigure(8, weight=1)  # 主体区域
        self.grid_columnconfigure(0, weight=1)

        # 顶部区域：接口输入和按钮
        top_frame = ctk.CTkFrame(self)
        top_frame.grid(row=0, column=0, padx=12, pady=8, sticky="ew")
        top_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(top_frame, text="接口").grid(row=0, column=0, padx=(0, 8))
        self.api_path_entry = ctk.CTkEntry(top_frame, textvariable=self.api_path_var, width=400)
        self.api_path_entry.grid(row=0, column=1, padx=(0, 8))

        self.generate_btn = ctk.CTkButton(top_frame, text="生成", command=self.on_generate)
        self.generate_btn.grid(row=0, column=2, padx=(0, 8))

        self.select_required_btn = ctk.CTkButton(top_frame, text="选择必填参数", command=self.open_required_selector, state="disabled")
        self.select_required_btn.grid(row=0, column=3, padx=(0, 8))

        self.regen_btn = ctk.CTkButton(top_frame, text="二次生成", command=self.on_regenerate_with_selection, state="disabled")
        self.regen_btn.grid(row=0, column=4, padx=(0, 8))

        self.case_count_label = ctk.CTkLabel(top_frame, textvariable=self.case_count_var)
        self.case_count_label.grid(row=0, column=5, padx=(20, 0))

        # 配置区域：模型、API密钥、最多用例数
        config_frame = ctk.CTkFrame(self)
        config_frame.grid(row=1, column=0, padx=12, pady=4, sticky="ew")
        config_frame.grid_columnconfigure(1, weight=1)
        config_frame.grid_columnconfigure(3, weight=1)
        config_frame.grid_columnconfigure(5, weight=1)

        ctk.CTkLabel(config_frame, text="模型:").grid(row=0, column=0, padx=(0, 4))
        # 下拉显示模型并允许选择；旁边提供“获取模型”按钮
        self.model_option = ctk.CTkOptionMenu(config_frame, values=[self.model_var.get()], variable=self.model_var, width=220)
        self.model_option.grid(row=0, column=1, padx=(0, 8))
        self.get_models_btn = ctk.CTkButton(config_frame, text="获取模型", command=lambda: self.fetch_models(), width=90)
        self.get_models_btn.grid(row=0, column=2, padx=(0, 12))

        ctk.CTkLabel(config_frame, text="API密钥:").grid(row=0, column=3, padx=(0, 4))
        self.api_key_entry = ctk.CTkEntry(config_frame, textvariable=self.api_key_var, width=300, show="*")
        self.api_key_entry.grid(row=0, column=4, padx=(0, 20))

        ctk.CTkLabel(config_frame, text="最多用例:").grid(row=0, column=5, padx=(0, 4))
        self.max_cases_entry = ctk.CTkEntry(config_frame, textvariable=self.max_cases_var, width=60)
        self.max_cases_entry.grid(row=0, column=6, padx=(0, 20))

        self.reset_config_btn = ctk.CTkButton(config_frame, text="重置配置", command=self._reset_config, fg_color="transparent", border_width=2)
        self.reset_config_btn.grid(row=0, column=7)

        # 文件区域：测试数据文件选择
        file_frame = ctk.CTkFrame(self)
        file_frame.grid(row=2, column=0, padx=12, pady=4, sticky="ew")
        file_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(file_frame, text="测试数据:").grid(row=0, column=0, padx=(0, 4))
        self.test_data_entry = ctk.CTkEntry(file_frame, textvariable=self.test_data_file_var)
        self.test_data_entry.grid(row=0, column=1, padx=(0, 8), sticky="ew")

        self.select_file_btn = ctk.CTkButton(file_frame, text="选择文件", command=self.select_test_data_file, width=80)
        self.select_file_btn.grid(row=0, column=2, padx=(0, 8))

        self.file_status_label = ctk.CTkLabel(file_frame, text="", text_color="green")
        self.file_status_label.grid(row=0, column=3, padx=(8, 0))

        # 代理配置区域
        # 本地代理选项已移除，所有 API 调用通过反代进行

        # 反代URL配置区域
        proxy2_frame = ctk.CTkFrame(self)
        proxy2_frame.grid(row=4, column=0, padx=12, pady=4, sticky="ew")
        proxy2_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(proxy2_frame, text="反代URL:").grid(row=0, column=0, padx=(0, 4))
        self.base_url_entry = ctk.CTkEntry(proxy2_frame, textvariable=self.base_url_var)
        self.base_url_entry.grid(row=0, column=1, padx=(0, 8), sticky="ew")

        ctk.CTkLabel(proxy2_frame, text="(留空使用google-generativeai库，填写则使用openai库通过反代访问)", text_color="gray").grid(row=0, column=2, padx=(8, 0))

        # 状态区域：进度条和状态文本
        status_frame = ctk.CTkFrame(self)
        status_frame.grid(row=5, column=0, padx=12, pady=4, sticky="ew")
        status_frame.grid_columnconfigure(1, weight=1)

        self.progress_bar = ctk.CTkProgressBar(status_frame, mode="indeterminate", width=200)
        self.progress_bar.grid(row=0, column=0, padx=(0, 8))

        self.status_label = ctk.CTkLabel(status_frame, text="就绪", text_color="white")
        self.status_label.grid(row=0, column=1, padx=(8, 0), sticky="w")

        # 导航区域：上一条/下一条按钮和接口标题
        nav_frame = ctk.CTkFrame(self)
        nav_frame.grid(row=6, column=0, padx=12, pady=6, sticky="ew")
        nav_frame.grid_columnconfigure(1, weight=1)

        self.prev_btn = ctk.CTkButton(nav_frame, text="↑ 上一条", command=self.on_prev, width=80)
        self.prev_btn.grid(row=0, column=0, padx=(0, 12))

        self.api_title_label = ctk.CTkLabel(nav_frame, textvariable=self.api_title_var, font=ctk.CTkFont(size=14, weight="bold"))
        self.api_title_label.grid(row=0, column=1)

        self.next_btn = ctk.CTkButton(nav_frame, text="下一条 ↓", command=self.on_next, width=80)
        self.next_btn.grid(row=0, column=2, padx=(12, 0))

        # 用例标题区域
        case_frame = ctk.CTkFrame(self)
        case_frame.grid(row=7, column=0, padx=12, pady=4, sticky="ew")

        ctk.CTkLabel(case_frame, text="当前用例:").grid(row=0, column=0, padx=(0, 8))
        self.case_name_label = ctk.CTkLabel(case_frame, textvariable=self.case_name_var, font=ctk.CTkFont(size=12))
        self.case_name_label.grid(row=0, column=1, padx=(0, 8), sticky="w")
        # 复制用例名称按钮
        self.copy_case_name_btn = ctk.CTkButton(case_frame, text="复制名称", command=self.copy_case_name, width=80)
        self.copy_case_name_btn.grid(row=0, column=2, padx=(0, 8))

        # 主体区域：三个文本框
        body_frame = ctk.CTkFrame(self)
        body_frame.grid(row=8, column=0, padx=12, pady=8, sticky="nsew")
        body_frame.grid_rowconfigure(0, weight=1)
        # 左列更宽，右列用于上下分块显示
        body_frame.grid_columnconfigure(0, weight=2)
        body_frame.grid_columnconfigure(1, weight=1)

        # 左侧：前置脚本1和前置脚本2
        left_frame = ctk.CTkFrame(body_frame)
        left_frame.grid(row=0, column=0, padx=(0, 6), sticky="nsew")
        left_frame.grid_rowconfigure(1, weight=1)
        left_frame.grid_columnconfigure(0, weight=1)

        # 前置脚本1区域
        pre1_header = ctk.CTkFrame(left_frame, fg_color="transparent")
        pre1_header.grid(row=0, column=0, sticky="ew")
        pre1_header.grid_columnconfigure(0, weight=1)

        # 标题居中显示
        ctk.CTkLabel(pre1_header, text="前置脚本1 (定义数据)", anchor="center", font=ctk.CTkFont(size=12, weight="bold")).grid(row=0, column=0, sticky="ew")
        self.copy_pre1_btn = ctk.CTkButton(pre1_header, text="复制", command=lambda: self.copy_text(self.pre1_text), width=60)
        self.copy_pre1_btn.grid(row=0, column=1, padx=(8, 0))

        self.pre1_text = ctk.CTkTextbox(left_frame, wrap="none")
        self.pre1_text.grid(row=1, column=0, sticky="nsew")
        # 绑定撤回与变更记录
        self.pre1_text.bind("<KeyRelease>", lambda e: self._on_text_change("pre1", e))
        self.pre1_text.bind("<Control-z>", lambda e: self._undo_text("pre1", e))
        self.pre1_text.bind("<Control-Z>", lambda e: self._undo_text("pre1", e))

        # 右侧：前置脚本2和请求体
        right_frame = ctk.CTkFrame(body_frame)
        right_frame.grid(row=0, column=1, padx=(6, 0), sticky="nsew")
        right_frame.grid_rowconfigure(0, weight=1)
        right_frame.grid_rowconfigure(1, weight=1)
        right_frame.grid_columnconfigure(0, weight=1)

        # 前置脚本2区域
        pre2_frame = ctk.CTkFrame(right_frame, fg_color="transparent")
        pre2_frame.grid(row=0, column=0, sticky="nsew")
        pre2_frame.grid_rowconfigure(1, weight=1)
        pre2_frame.grid_columnconfigure(0, weight=1)

        pre2_header = ctk.CTkFrame(pre2_frame, fg_color="transparent")
        pre2_header.grid(row=0, column=0, sticky="ew")
        pre2_header.grid_columnconfigure(0, weight=1)

        # 标题居中显示
        ctk.CTkLabel(pre2_header, text="前置脚本2 (计算签名)", anchor="center", font=ctk.CTkFont(size=12, weight="bold")).grid(row=0, column=0, sticky="ew")
        self.copy_pre2_btn = ctk.CTkButton(pre2_header, text="复制", command=lambda: self.copy_text(self.pre2_text), width=60)
        self.copy_pre2_btn.grid(row=0, column=1, padx=(8, 0))

        self.pre2_text = ctk.CTkTextbox(pre2_frame, wrap="none")
        self.pre2_text.grid(row=1, column=0, sticky="nsew")
        # 绑定撤回与变更记录
        self.pre2_text.bind("<KeyRelease>", lambda e: self._on_text_change("pre2", e))
        self.pre2_text.bind("<Control-z>", lambda e: self._undo_text("pre2", e))
        self.pre2_text.bind("<Control-Z>", lambda e: self._undo_text("pre2", e))

        # 请求体区域
        body_sub_frame = ctk.CTkFrame(right_frame, fg_color="transparent")
        body_sub_frame.grid(row=1, column=0, sticky="nsew")
        body_sub_frame.grid_rowconfigure(1, weight=1)
        body_sub_frame.grid_columnconfigure(0, weight=1)

        body_header = ctk.CTkFrame(body_sub_frame, fg_color="transparent")
        body_header.grid(row=0, column=0, sticky="ew")
        body_header.grid_columnconfigure(0, weight=1)

        # 标题居中显示
        ctk.CTkLabel(body_header, text="请求体", anchor="center", font=ctk.CTkFont(size=12, weight="bold")).grid(row=0, column=0, sticky="ew")
        self.copy_body_btn = ctk.CTkButton(body_header, text="复制", command=lambda: self.copy_text(self.body_text), width=60)
        self.copy_body_btn.grid(row=0, column=1, padx=(8, 0))

        self.body_text = ctk.CTkTextbox(body_sub_frame, wrap="none")
        self.body_text.grid(row=1, column=0, sticky="nsew")
        # 绑定撤回与变更记录
        self.body_text.bind("<KeyRelease>", lambda e: self._on_text_change("body", e))
        self.body_text.bind("<Control-z>", lambda e: self._undo_text("body", e))
        self.body_text.bind("<Control-Z>", lambda e: self._undo_text("body", e))

            self.update_file_status()

    def select_test_data_file(self):
        """选择测试数据文件"""
        file_path = filedialog.askopenfilename(
            title="选择测试数据文件",
            filetypes=[("JSON文件", "*.json"), ("所有文件", "*.*")],
            initialfile=self.test_data_file_var.get()
        )
        if file_path:
            self.test_data_file_var.set(file_path)
            self.update_file_status()

    # 本地代理测试逻辑已移除；所有网络请求通过反代 base_url 完成

    def update_file_status(self):
        """更新文件状态显示"""
        file_path = self.test_data_file_var.get()
        if not file_path:
            self.file_status_label.configure(text="未选择文件")
            return
        if os.path.exists(file_path):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if isinstance(data, list) and len(data) > 0:
                        self.file_status_label.configure(text=f"✅ 有效文件 ({len(data)} 条数据)")
                    else:
                        self.file_status_label.configure(text="⚠️ 文件格式异常或为空")
            except Exception as e:
                self.file_status_label.configure(text=f"❌ 文件读取失败: {str(e)}")
        else:
            self.file_status_label.configure(text="❌ 文件不存在")

    def copy_text(self, text_widget):
        """复制文本框内容到剪贴板"""
        try:
            content = text_widget.get("1.0", tk.END).strip()
            if content:
                self.clipboard_clear()
                self.clipboard_append(content)
                self.status_label.configure(text="已复制到剪贴板")
            else:
                self.status_label.configure(text="文本框为空，无内容可复制")
        except Exception as e:
            self.status_label.configure(text=f"复制失败: {e}")

    def copy_case_name(self):
        """复制当前用例名称到剪贴板"""
        try:
            name = self.case_name_var.get().strip()
            if name:
                self.clipboard_clear()
                self.clipboard_append(name)
                self.status_label.configure(text="用例名称已复制")
            else:
                self.status_label.configure(text="用例名称为空")
        except Exception as e:
            self.status_label.configure(text=f"复制名称失败: {e}")

    # 撤回功能支持
    def _push_undo(self, key: str):
        """压入撤回栈，避免重复"""
        try:
            widget = getattr(self, f"{key}_text")
            content = widget.get("1.0", tk.END)
            stack = self._undo_stacks.setdefault(key, [])
            if not stack or stack[-1] != content:
                stack.append(content)
                if len(stack) > self._max_undo_stack:
                    stack.pop(0)
        except Exception:
            pass

    def _on_text_change(self, key: str, event=None):
        """记录文本变更用于撤回"""
        self._push_undo(key)

    def _undo_text(self, key: str, event=None):
        """执行撤回操作（Ctrl+Z）"""
        try:
            stack = self._undo_stacks.get(key, [])
            if len(stack) >= 2:
                # 弹出当前状态，恢复上一个状态
                stack.pop()
                prev = stack[-1]
                widget = getattr(self, f"{key}_text")
                widget.delete("1.0", tk.END)
                widget.insert("1.0", prev)
                self.status_label.configure(text="已撤回 (Ctrl+Z)")
            else:
                self.status_label.configure(text="无可撤回历史")
        except Exception:
            pass
        return "break"

    def on_generate(self):
        """生成测试用例"""
        api_key = self.api_key_var.get().strip()
        if not api_key:
            messagebox.showerror("错误", "请输入Gemini API密钥")
            return

        file_path = self.test_data_file_var.get()
        if not file_path or not os.path.exists(file_path):
            messagebox.showerror("错误", "请选择有效的测试数据文件")
            return

        self.generate_btn.configure(state="disabled")
        self.progress_bar.start()
        self.status_label.configure(text="正在生成测试用例...")

        thread = threading.Thread(target=self._generate_in_thread)
        thread.daemon = True
        thread.start()

    def _generate_in_thread(self):
        """在线程中执行生成逻辑"""
        try:
            # 强制使用反代 base_url；清除任何本地 HTTP_PROXY 环境以避免直连代理影响
                if 'HTTP_PROXY' in os.environ:
                    del os.environ['HTTP_PROXY']
                if 'HTTPS_PROXY' in os.environ:
                    del os.environ['HTTPS_PROXY']
                gemini.PROXY_CONFIG['http'] = None
                gemini.PROXY_CONFIG['https'] = None

            # 配置Gemini API密钥（仅在不使用反代时配置）
            api_key = self.api_key_var.get()
            base_url = self.base_url_var.get().strip() if self.base_url_var.get() else None
            if not base_url:
                # 不使用反代时，配置google-generativeai库
                gemini.genai.configure(api_key=api_key)

            model = self.model_var.get()
            api_path = self.api_path_var.get().strip()
            if not api_path:
                self.status_label.configure(text="请输入接口路径")
                return

            self.api_doc = gemini.get_api_doc(api_path)
            if not self.api_doc:
                self.status_label.configure(text="获取API文档失败")
                return

            self.api_title_var.set(api_path)

            env_file_path = self.test_data_file_var.get()
            test_data = gemini.load_test_data(env_file_path)
            if test_data == "[]":
                self.status_label.configure(text="测试数据文件为空")
                return

            # 使用修改后的函数，传入模型名称和额外参数
            base_url = self.base_url_var.get().strip() if self.base_url_var.get() else None
            self.test_cases = gemini.design_knowledge_driven_cases(
                self.api_doc, test_data, model, self.extra_required_params,
                int(self.max_cases_var.get()), api_key, base_url
            )

            if not self.test_cases:
                self.status_label.configure(text="未能生成测试用例")
                return

            self.script_blocks = []
            self.parsed_cases = []

            for case in self.test_cases:
                script_block = gemini.generate_scripts_for_case(self.api_doc, case)
                self.script_blocks.append(script_block)

                parsed = parse_script_block(script_block)
                self.parsed_cases.append(parsed)

            self._safe_after(0, self._update_ui_after_generate)

        except Exception as e:
            error_msg = f"生成失败: {str(e)}"
            print(f"错误详情: {traceback.format_exc()}")
            self.after(0, lambda: self.status_label.configure(text=error_msg))
        finally:
            self._safe_after(0, self._finish_generate)

    def _update_ui_after_generate(self):
        """生成完成后更新UI"""
        self.case_count_var.set(f"生成的用例数量: {len(self.test_cases)}")
        self.current_idx_var.set(0)
        self._display_current_case()
        self.status_label.configure(text=f"成功生成 {len(self.test_cases)} 个测试用例")
        # 允许进行二次选择与二次生成
        self.select_required_btn.configure(state="normal")
        self.regen_btn.configure(state="normal")

    def _finish_generate(self):
        """完成生成操作"""
        self.generate_btn.configure(state="normal")
        self.progress_bar.stop()

    def fetch_models(self):
        """通过反代列出可用模型并填充下拉菜单（后台线程）"""
        if not BACKEND_AVAILABLE:
            self.status_label.configure(text="后端不可用")
            return
        base_url = self.base_url_var.get().strip()
        if not base_url:
            self.status_label.configure(text="请先填写反代URL")
            return
        api_key = self.api_key_var.get().strip()

        try:
            self.get_models_btn.configure(state="disabled")
        except Exception:
            pass
        self.status_label.configure(text="正在获取模型列表...")

        def run():
            try:
                models = gemini.list_models(base_url=base_url, api_key=api_key)
                if not models:
                    self._safe_after(0, lambda: self.status_label.configure(text="未能获取模型列表"))
                    return

                def update_ui():
                    try:
                        self.model_option.configure(values=models)
                        if self.model_var.get() not in models:
                            self.model_var.set(models[0])
                        self.status_label.configure(text=f"已获取 {len(models)} 个模型")
                    except Exception as e:
                        self.status_label.configure(text=f"更新模型下拉失败: {e}")

                self._safe_after(0, update_ui)
            except Exception as e:
                self._safe_after(0, lambda: self.status_label.configure(text=f"获取模型失败: {e}"))
            finally:
                self._safe_after(0, lambda: self.get_models_btn.configure(state="normal"))

        threading.Thread(target=run, daemon=True).start()

    def _display_current_case(self):
        """显示当前用例"""
        if not self.parsed_cases:
            return

        idx = self.current_idx_var.get()
        if 0 <= idx < len(self.parsed_cases):
            case = self.parsed_cases[idx]

            self.case_name_var.set(case["case_name"])

            self.pre1_text.delete("1.0", tk.END)
            self.pre2_text.delete("1.0", tk.END)
            self.body_text.delete("1.0", tk.END)

            if case["pre1"]:
                self.pre1_text.insert("1.0", case["pre1"])
            if case["pre2"]:
                self.pre2_text.insert("1.0", case["pre2"])
            if case["body"]:
                self.body_text.insert("1.0", case["body"])
            # 初始化撤回栈，记录当前初始状态以便撤回
            try:
                self._undo_stacks["pre1"] = []
                self._undo_stacks["pre2"] = []
                self._undo_stacks["body"] = []
                self._push_undo("pre1")
                self._push_undo("pre2")
                self._push_undo("body")
            except Exception:
                pass

    def on_prev(self):
        """显示上一条用例"""
        if not self.parsed_cases:
            return

        current = self.current_idx_var.get()
        if current > 0:
            self.current_idx_var.set(current - 1)
            self._display_current_case()
            self.status_label.configure(text=f"显示第 {current} 条用例")
        else:
            self.status_label.configure(text="已经是第一条")

    def on_next(self):
        """显示下一条用例"""
        if not self.parsed_cases:
            return

        current = self.current_idx_var.get()
        if current < len(self.parsed_cases) - 1:
            self.current_idx_var.set(current + 1)
            self._display_current_case()
            self.status_label.configure(text=f"显示第 {current + 2} 条用例")
        else:
            self.status_label.configure(text="已经是最后一条")

    def open_required_selector(self):
        """打开必填参数选择对话框（树状结构，默认勾选文档中required=true的项）。"""
        if not self.api_doc:
            self.status_label.configure(text="请先生成一次用例以加载接口文档")
            return

        # 创建对话框
        dialog = ctk.CTkToplevel(self)
        dialog.title("选择必填参数（顶层与嵌套）")
        dialog.geometry("520x600")
        dialog.transient(self)
        dialog.grab_set()

        # 主框架
        main_frame = ctk.CTkFrame(dialog)
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        # 滚动框架用于显示参数树
        scrollable_frame = ctk.CTkScrollableFrame(main_frame, height=400)
        scrollable_frame.pack(fill="both", expand=True, padx=5, pady=5)

        # 保存每个节点的选择状态：name 为显示名，path 为参数路径
        selections = {}

        # 递归拉取模型并渲染字段
        def fetch_model(url: str):
            try:
                import requests
                print(f"[模型抓取] GET {url}")
                resp = requests.get(url, timeout=15, proxies=gemini.PROXY_CONFIG)
                print(f"[模型抓取] 状态码: {resp.status_code}, 长度: {len(resp.content)}")
                resp.raise_for_status()
                try:
                    data = resp.json()
                    preview = str(data)
                    print(f"[模型抓取] JSON预览: {preview[:1500]}")
                    return data
                except Exception as je:
                    text = resp.text
                    print(f"[模型抓取] 非JSON响应，文本预览: {text[:1500]}")
                    return None
            except Exception as e:
                print(f"[模型抓取] 失败: {e}")
                return None

        def iter_model_fields(model_obj):
            """Yield (field_name, field_info) from various model shapes.
            Supports: { 'fields': [...] } or list of fields or dict of field_name->info
            """
            if isinstance(model_obj, dict):
                # Newer schema: explicit fields list
                if isinstance(model_obj.get("fields"), list):
                    for f in model_obj.get("fields", []):
                        name = f.get("name") if isinstance(f, dict) else None
                        if name:
                            yield name, f
                    return
                # Search nested 'fields' anywhere (method-like doc wrapping the model)
                for k, v in model_obj.items():
                    if isinstance(v, dict) and isinstance(v.get("fields"), list):
                        for f in v.get("fields", []):
                            if isinstance(f, dict) and f.get("name"):
                                yield f.get("name"), f
                        return
                # Generic: properties map or list
                if isinstance(model_obj.get("properties"), dict):
                    for k, v in model_obj.get("properties").items():
                        if isinstance(v, dict):
                            fi = dict(v)
                        else:
                            fi = {"type": v}
                        fi.setdefault("name", k)
                        yield k, fi
                    return
                if isinstance(model_obj.get("properties"), list):
                    for f in model_obj.get("properties"):
                        if isinstance(f, dict) and f.get("name"):
                            yield f.get("name"), f
                    return
                # Alternate containers
                for key in ("children", "items", "fieldsList", "fieldList"):
                    if isinstance(model_obj.get(key), list):
                        for f in model_obj.get(key, []):
                            if isinstance(f, dict) and f.get("name"):
                                yield f.get("name"), f
                        return
                # Sometimes nested in data/result/model
                for key in ("data", "result", "model", "schema"):
                    if isinstance(model_obj.get(key), (dict, list)):
                        for item in iter_model_fields(model_obj.get(key)) or []:
                            yield item
                        return
                # Fallback: if looks like method doc, attempt request.args
                if isinstance(model_obj.get("request"), dict) and isinstance(model_obj["request"].get("args"), list):
                    for f in model_obj["request"]["args"]:
                        if isinstance(f, dict) and f.get("name"):
                            yield f.get("name"), f
                    return
                else:
                    # Sometimes model is a dict mapping field names to info
                    for k, v in model_obj.items():
                        if isinstance(v, dict):
                            yield k, v
            elif isinstance(model_obj, list):
                # Direct list of field descriptors
                for f in model_obj:
                    if isinstance(f, dict) and f.get("name"):
                        yield f.get("name"), f

        def get_type_dict(type_value):
            """Return dict type descriptor if applicable, else None."""
            if isinstance(type_value, dict):
                return type_value
            return None

        def add_object_fields(parent_frame, model_obj, base_path: str, indent_level: int = 0):
            """递归添加对象字段到滚动框架"""
            added = 0
            for field_name, field_info in iter_model_fields(model_obj) or []:
                node_path = f"{base_path}.{field_name}" if base_path else field_name

                # 创建字段行框架
                field_frame = ctk.CTkFrame(parent_frame, fg_color="transparent")
                field_frame.pack(fill="x", padx=indent_level*20, pady=1)

                # 复选框
                default_checked = bool(field_info.get("required")) if isinstance(field_info, dict) else False
                if node_path in self.extra_required_params:
                    default_checked = True

                checkbox = ctk.CTkCheckBox(field_frame, text=field_name, width=200)
                checkbox.pack(side="left", padx=(5, 5))
                checkbox.select() if default_checked else None

                selections[checkbox] = {"name": field_name, "path": node_path, "checked": default_checked, "is_top": indent_level == 0}

                added += 1
                ftype_raw = field_info.get("type") if isinstance(field_info, dict) else None
                ftype = get_type_dict(ftype_raw)
                if ftype:
                    if ftype.get("url"):
                        model = fetch_model(ftype.get("url"))
                        if model is not None:
                            add_object_fields(parent_frame, model, node_path, indent_level + 1)
                    elif ftype.get("kind") == "Array":
                        # 添加数组元素
                        array_frame = ctk.CTkFrame(parent_frame, fg_color="transparent")
                        array_frame.pack(fill="x", padx=(indent_level+1)*20, pady=1)

                        array_checkbox = ctk.CTkCheckBox(array_frame, text="[0]", width=200)
                        array_checkbox.pack(side="left", padx=(5, 5))

                        selections[array_checkbox] = {"name": "[0]", "path": f"{node_path}[0]", "checked": False, "is_top": False}

                        element = ftype.get("element")
                        if isinstance(element, dict):
                            if element.get("url"):
                                model = fetch_model(element.get("url"))
                                if model is not None:
                                    add_object_fields(parent_frame, model, f"{node_path}[0]", indent_level + 2)

            if added == 0 and indent_level > 0:
                # 如果没有可解析字段，添加提示
                empty_frame = ctk.CTkFrame(parent_frame, fg_color="transparent")
                empty_frame.pack(fill="x", padx=indent_level*20, pady=1)
                ctk.CTkLabel(empty_frame, text="（无可解析字段或模型为空）", text_color="gray").pack(side="left", padx=5)

        args = self.api_doc.get("request", {}).get("args", [])
        for arg in args:
            if not isinstance(arg, dict):
                continue
            name = arg.get("name")
            if not name:
                continue

            # 顶层参数
            top_frame = ctk.CTkFrame(scrollable_frame, fg_color="transparent")
            top_frame.pack(fill="x", pady=2)

            default_checked = bool(arg.get("required"))
            if name in self.extra_required_params:
                default_checked = True

            top_checkbox = ctk.CTkCheckBox(top_frame, text=name, width=200, font=ctk.CTkFont(weight="bold"))
            top_checkbox.pack(side="left", padx=5)
            if default_checked:
                top_checkbox.select()

            selections[top_checkbox] = {"name": name, "path": name, "checked": default_checked, "is_top": True}

            ptype = arg.get("type") if isinstance(arg.get("type"), dict) else None
            if isinstance(ptype, dict):
                if ptype.get("url"):
                    model = fetch_model(ptype.get("url"))
                    add_object_fields(scrollable_frame, model or {}, name, 1)
                elif ptype.get("kind") == "Array":
                    # 数组类型
                    array_frame = ctk.CTkFrame(scrollable_frame, fg_color="transparent")
                    array_frame.pack(fill="x", padx=20, pady=1)

                    array_checkbox = ctk.CTkCheckBox(array_frame, text="[0]", width=200)
                    array_checkbox.pack(side="left", padx=5)

                    selections[array_checkbox] = {"name": "[0]", "path": f"{name}[0]", "checked": False, "is_top": False}

                    element = ptype.get("element")
                    if isinstance(element, dict):
                        if element.get("url"):
                            model = fetch_model(element.get("url"))
                            add_object_fields(scrollable_frame, model or {}, f"{name}[0]", 2)

        # 按钮区域
        button_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        button_frame.pack(fill="x", padx=10, pady=10)

        def on_ok():
            chosen_paths = []
            for checkbox, meta in selections.items():
                if checkbox.get() == 1:  # CTkCheckBox 的选中状态
                    chosen_paths.append(meta.get("path") or meta["name"])
            # 去重并稳定排序
            chosen_paths = sorted(list(dict.fromkeys(chosen_paths)))
            # 更新到会话状态
            self.extra_required_params = chosen_paths
            self.status_label.configure(text=f"已选择必填参数: {', '.join(self.extra_required_params) if self.extra_required_params else '无'}")
            # 立即保存到配置文件
            self._save_current_config()
            dialog.destroy()

        def on_select_all():
            for checkbox in selections.keys():
                checkbox.select()

        def on_clear_all():
            for checkbox in selections.keys():
                checkbox.deselect()

        ctk.CTkButton(button_frame, text="全选", command=on_select_all, width=80).pack(side="left", padx=(0, 6))
        ctk.CTkButton(button_frame, text="全不选", command=on_clear_all, width=80).pack(side="left", padx=(0, 20))
        ctk.CTkButton(button_frame, text="确定", command=on_ok, width=80).pack(side="right")
        ctk.CTkButton(button_frame, text="取消", command=dialog.destroy, width=80).pack(side="right", padx=(0, 6))

    def on_regenerate_with_selection(self):
        """携带选择的必填参数，重新生成。"""
        if not self.api_doc:
            self.status_label.configure(text="请先生成一次用例")
            return
        self.generate_btn.configure(state="disabled")
        self.progress_bar.start()
        self.status_label.configure(text="正在二次生成...")

        def run():
            try:
                model = self.model_var.get()
                env_file_path = self.test_data_file_var.get()
                test_data = gemini.load_test_data(env_file_path)
                if test_data == "[]":
                    self.after(0, lambda: self.status_label.configure(text="测试数据文件为空"))
                    return
                # 使用已选择的 extra_required_params 重新生成
                base_url = self.base_url_var.get().strip() if self.base_url_var.get() else None
                api_key = self.api_key_var.get()
                self.test_cases = gemini.design_knowledge_driven_cases(
                    self.api_doc, test_data, model, self.extra_required_params,
                    int(self.max_cases_var.get()), api_key, base_url
                )
                if not self.test_cases:
                    self.after(0, lambda: self.status_label.configure(text="未能生成测试用例"))
                    return
                self.script_blocks = []
                self.parsed_cases = []
                for case in self.test_cases:
                    script_block = gemini.generate_scripts_for_case(self.api_doc, case)
                    self.script_blocks.append(script_block)
                    parsed = parse_script_block(script_block)
                    self.parsed_cases.append(parsed)
                self.after(0, self._update_ui_after_generate)
            except Exception as e:
                self.after(0, lambda: self.status_label.configure(text=f"二次生成失败: {e}"))
            finally:
                self.after(0, self._finish_generate)

        t = threading.Thread(target=run, daemon=True)
        t.start()


if __name__ == "__main__":
    app = App()
    app.mainloop()