"""
QuantClaw 管理端 - 一键启动脚本

使用方法:
    python main.py

启动后访问: http://127.0.0.1:8000/
"""

import os
import sys
import subprocess


def _auto_migrate(python_exe, manage_py, cwd, env):
    """自动检测并执行数据库迁移"""
    print("  检查数据库迁移状态...")

    # 检查是否有待迁移
    result = subprocess.run(
        [python_exe, manage_py, "showmigrations", "--plan"],
        cwd=cwd, env=env, capture_output=True, text=True
    )
    if result.returncode != 0:
        print("  [!] 无法检测迁移状态，尝试直接执行迁移...")
        subprocess.run([python_exe, manage_py, "migrate"], cwd=cwd, env=env)
        return

    # showmigrations --plan 输出中 [ ] 表示待迁移
    pending = [
        line for line in result.stdout.splitlines()
        if line.strip() and "[ ]" in line
    ]

    if not pending:
        print("  [OK] 数据库已是最新，无需迁移")
        return

    print(f"  [..] 发现 {len(pending)} 个待迁移项，自动执行迁移...")
    subprocess.run([python_exe, manage_py, "migrate"], cwd=cwd, env=env)


def _auto_init(python_exe, manage_py, cwd, env):
    """自动执行初始化：迁移等"""
    print()
    print("  +-------------------------------------------+")
    print("  | 自动初始化                                 |")
    print("  +-------------------------------------------+")

    _auto_migrate(python_exe, manage_py, cwd, env)

    print("  +-------------------------------------------+")
    print()


def main():
    project_root = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.join(project_root, "admin_backend")
    manage_py = os.path.join(backend_dir, "manage.py")

    if not os.path.exists(manage_py):
        print("错误: 未找到 manage.py，请检查项目结构")
        sys.exit(1)

    # 设置 Django 环境变量
    env = os.environ.copy()
    env["DJANGO_SETTINGS_MODULE"] = "admin_backend.settings"
    env["PYTHONPATH"] = (
        backend_dir + os.pathsep + project_root + os.pathsep + env.get("PYTHONPATH", "")
    )

    python_exe = sys.executable

    # 尝试检测虚拟环境
    if "VIRTUAL_ENV" not in env:
        for venv_name in [".venv", "venv", "env"]:
            venv_python = os.path.join(project_root, venv_name, "Scripts", "python.exe")
            if os.path.exists(venv_python):
                python_exe = venv_python
                break

    print("=" * 50)
    print("  QuantClaw 管理端启动中...")

    # 自动初始化（迁移等）
    _auto_init(python_exe, manage_py, backend_dir, env)

    print("  访问地址: http://127.0.0.1:8000/")
    print("  退出: Ctrl+C")
    print("=" * 50)

    # 启动 Django 开发服务器
    subprocess.run(
        [python_exe, manage_py, "runserver", "8000"],
        cwd=backend_dir,
        env=env
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("手动终止")
    except Exception as e:
        print(f"异常: {e}")
        sys.exit(1)
