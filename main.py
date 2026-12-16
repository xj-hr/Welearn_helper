import welearn_time
import welearn_accuracy
from core.logging import setup_file_logging
from core.version import APP_VERSION

try:
    setup_file_logging()
except OSError:
    pass

print("**********  Created By Avenshy & SSmJaE  **********")
print("                 完成度/时长工具 Version:%s" % APP_VERSION)
print("         原项目作者github https://github.com/Avenshy")
print("         更新维护者github https://github.com/xj-hr/Welearn_helper/")
print("***************************************************\n")

if __name__ == '__main__':
    while True:
        selected = input("1.刷完成度正确度启动\n2.刷时长启动\n0.退出=>").strip()
        if selected == "1":
            welearn_accuracy.welearn_accuracy_run()
        elif selected == "2":
            welearn_time.welearn_time_run()
        elif selected in ("0", "q", "quit", "exit"):
            break
        else:
            print("无效选项，请输入 0、1 或 2")
