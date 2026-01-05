import time
import traceback
from gui_modern import App

def dump_layout(app: App):
    try:
        print("主窗口大小:", app.winfo_width(), app.winfo_height())
        def recurse(widget, indent=0):
            try:
                info = f"{'  '*indent}{widget.__class__.__name__}: id={str(widget)[:40]}"
                try:
                    geom = (widget.winfo_x(), widget.winfo_y(), widget.winfo_width(), widget.winfo_height())
                    info += f", geom={geom}"
                except Exception:
                    pass
                print(info)
                for child in widget.winfo_children():
                    recurse(child, indent+1)
            except Exception:
                pass
        recurse(app)
    except Exception:
        print("dump_layout 出错:", traceback.format_exc())
    finally:
        # 关窗退出
        try:
            app.destroy()
        except Exception:
            pass

if __name__ == "__main__":
    app = App()
    # 等待一会儿让窗口 Initialize/布局完成
    app.after(1200, lambda: dump_layout(app))
    app.mainloop()

