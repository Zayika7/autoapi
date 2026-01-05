import os
import sys
import time
import threading

# 确保能导入 kim 下的 gui_modern
proj_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "c:\\Users\\warmaofficial\\.cursor\\worktrees\\autoapi\\kim"))
if proj_dir not in sys.path:
    sys.path.insert(0, proj_dir)

os.environ["GUI_PROFILE"] = "1"

try:
    import gui_modern as gm
except Exception as e:
    print("导入 gui_modern 失败:", e)
    raise

def run_probe():
    print("创建 ModernApp 实例（不调用 mainloop）")
    # 为避免在无界面/自动化环境创建大量 UI 控件导致问题，
    # 先临时禁用 _build_ui，再实例化，然后提供最小的替代控件。
    orig_build_ui = gm.ModernApp._build_ui
    gm.ModernApp._build_ui = lambda self: None
    try:
        app = gm.ModernApp()
    finally:
        # 恢复原始方法以免影响后续运行
        gm.ModernApp._build_ui = orig_build_ui

    # 提供最小的占位控件，供 fetch_models 等方法调用
    class _Dummy:
        def configure(self, *args, **kwargs):
            return
        def set(self, v):
            try:
                self._v = v
            except Exception:
                pass

    app.get_models_btn = _Dummy()
    app.model_option = _Dummy()
    # 填充必要配置（尽量避免需要网络认证失败）
    app.base_url_var.set(os.environ.get("GEMINI_BASE_URL", ""))  # 若环境中设置了反代则使用
    app.api_key_var.set(os.environ.get("GEMINI_API_KEY", ""))   # 同上
    # 触发获取模型（会在后台线程中调用）
    try:
        print("触发 fetch_models()")
        app.fetch_models()
    except Exception as e:
        print("fetch_models 出错:", e)

    # 小等待后触发生成（如果配置齐全）
    def gen_after_delay():
        time.sleep(2)
        try:
            print("触发 _generate_thread()（直接调用，模拟生成流程）")
            t = threading.Thread(target=app._generate_thread, daemon=True)
            t.start()
            t.join(timeout=30)
            print("生成线程已返回或超时")
        except Exception as e:
            print("生成触发出错:", e)

    threading.Thread(target=gen_after_delay, daemon=True).start()

if __name__ == "__main__":
    run_probe()
    # 等待一段时间以收集 profile 输出
    time.sleep(10)
    print("探测结束")

