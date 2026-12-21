# -*- coding: utf-8 -*-
"""运行本目录下的 unittest 测试文件，被测试的代码在 ../src。

用法（在仓库的根目录）：
    python tests/run_tests.py                 # 交互选择一个或多个测试文件
    python tests/run_tests.py --list          # 列出测试文件和测试数量
    python tests/run_tests.py --all -v        # 运行全部测试并显示详细名称
    python tests/run_tests.py test_merge_texts.py test_normalize_quotes.py

安装全部测试依赖后运行：
    uv run --no-project --with-requirements tests/requirements-test.txt python tests/run_tests.py --all

双击 run_tests.command（Mac）或 run_tests.cmd（Windows）即用 Python 3.13 运行全部测试。
"""
import argparse
import builtins
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / "src"
for directory in (ROOT, SOURCE):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

from util_common import list_candidate_files, pick_files


def discover_test_files(root=ROOT):
    """返回 root 目录下按文件名排序的直接测试文件。"""
    candidates = list_candidate_files(str(root), extensions=(".py",))
    return sorted(
        Path(path)
        for path in candidates
        if Path(path).is_file() and Path(path).name.startswith("test_")
    )


def _module_name(value):
    path = Path(value)
    return path.stem if path.suffix.lower() == ".py" else path.name


def resolve_test_modules(values, test_files):
    """把文件名或模块名解析为可运行的模块名。"""
    available = {path.stem: path for path in test_files}
    modules = []
    unknown = []
    for value in values:
        module = _module_name(value)
        if module not in available:
            unknown.append(value)
        elif module not in modules:
            modules.append(module)
    if unknown:
        raise ValueError(
            "找不到测试文件: " + ", ".join(str(value) for value in unknown)
        )
    return modules


def build_suite(modules):
    """加载指定测试模块并组装 unittest suite。"""
    loader = unittest.defaultTestLoader
    suite = unittest.TestSuite()
    for module in modules:
        suite.addTests(loader.loadTestsFromName(module))
    return suite


def _print_test_list(test_files):
    print(f"发现 {len(test_files)} 个单元测试文件：")
    for index, path in enumerate(test_files, 1):
        suite = build_suite([path.stem])
        print(f"  [{index}] {path.name} ({suite.countTestCases()} 项)")


def _interactive_modules(test_files):
    original_input = builtins.input
    first_input = True

    def input_with_default(message):
        nonlocal first_input
        value = original_input(message)
        if first_input:
            first_input = False
            if not value.strip():
                return "all"
        return value

    builtins.input = input_with_default
    try:
        selected = pick_files(
            [str(path) for path in test_files],
            "请选择要运行的单元测试（回车=all）",
        )
    finally:
        builtins.input = original_input
    return [Path(path).stem for path in selected]


def _short_failure_reason(details):
    """返回 unittest traceback 中最后一行有效的错误原因。"""
    lines = [line.strip() for line in str(details).splitlines() if line.strip()]
    if not lines:
        return "无详细原因"
    reason = lines[-1]
    return reason if len(reason) <= 200 else reason[:197] + "..."


def _test_identifier(test):
    identifier = getattr(test, "id", None)
    if callable(identifier):
        return identifier()
    return str(test)


def _print_run_summary(modules, result, stream=None):
    """打印本次运行的统计信息和失败用例。"""
    stream = sys.stdout if stream is None else stream
    failure_count = len(getattr(result, "failures", ()))
    error_count = len(getattr(result, "errors", ()))
    skipped_count = len(getattr(result, "skipped", ()))
    test_count = result.testsRun
    success_count = max(
        0,
        test_count - failure_count - error_count - skipped_count,
    )
    failed_count = failure_count + error_count

    print("\n测试运行统计：", file=stream)
    print(f"  测试文件: {len(modules)}", file=stream)
    print(f"  测试用例: {test_count}", file=stream)
    print(f"  成功: {success_count}", file=stream)
    print(f"  断言失败: {failure_count}", file=stream)
    print(f"  运行错误: {error_count}", file=stream)
    print(f"  失败总数: {failed_count}", file=stream)
    print(f"  跳过: {skipped_count}", file=stream)

    print("失败用例：", file=stream)
    failed_tests = [
        ("断言失败", test, details)
        for test, details in getattr(result, "failures", ())
    ]
    failed_tests.extend(
        ("运行错误", test, details)
        for test, details in getattr(result, "errors", ())
    )
    if not failed_tests:
        print("  无", file=stream)
        return

    for category, test, details in failed_tests:
        print(
            f"  [{category}] {_test_identifier(test)}: "
            f"{_short_failure_reason(details)}",
            file=stream,
        )


def run_modules(modules, verbose=False):
    """运行模块并返回 shell 退出码。"""
    runner = unittest.TextTestRunner(verbosity=2 if verbose else 1)
    result = runner.run(build_suite(modules))
    _print_run_summary(modules, result, stream=runner.stream)
    return 0 if result.wasSuccessful() else 1


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="列出并运行 tests 目录下的 unittest 测试文件。"
    )
    parser.add_argument(
        "tests",
        nargs="*",
        help="测试文件名或模块名；省略时进入交互选择",
    )
    parser.add_argument("--all", action="store_true", help="运行全部测试")
    parser.add_argument(
        "--list",
        action="store_true",
        help="只列出测试文件和测试数量",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="显示每个测试用例的详细名称",
    )
    args = parser.parse_args(argv)
    if args.all and args.tests:
        parser.error("--all 不能与位置测试文件参数同时使用")
    if args.list and (args.all or args.tests):
        parser.error("--list 不能与运行参数同时使用")
    return args


def main(argv=None):
    args = parse_args(argv)
    test_files = discover_test_files()
    if not test_files:
        print(f"没有找到 test_*.py: {ROOT}", file=sys.stderr)
        return 2

    if args.list:
        _print_test_list(test_files)
        return 0

    if args.all:
        modules = [path.stem for path in test_files]
    elif args.tests:
        try:
            modules = resolve_test_modules(args.tests, test_files)
        except ValueError as exc:
            print(f"参数错误: {exc}", file=sys.stderr)
            return 2
    else:
        modules = _interactive_modules(test_files)
        if not modules:
            print("已取消测试运行。")
            return 0

    return run_modules(modules, verbose=args.verbose)


if __name__ == "__main__":
    sys.exit(main())
