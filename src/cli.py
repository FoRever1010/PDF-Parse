import argparse

# argparse：Python 内置标准库，专门用来解析终端命令行参数，实现命令、参数、选项、帮助文档；

from src.pipelines.native_text import parse_native_text

def main() -> None:
    """    
    
    python -m src.cli parse input.pdf --output outputs/example

    parse：子命令（代表执行解析操作）
    input.pdf：位置参数，PDF 文件路径
    --output outputs/example：必填选项，输出文件夹
    
    """
    
    # prog="pdf_parse"：程序名称，打印帮助文档时会显示程序名；
    # ArgumentParser：顶层命令解析器，用来承载所有子命令。
    parser = argparse.ArgumentParser(prog = "src")

    # add_subparsers()：开启子命令功能（类似 git commit /git push 这种多命令结构）；
    # dest="command"：解析完成后，输入的子命令名称会存到 args.command；
    # required=True：强制用户必须输入子命令，不写会直接报错。    
    subcommands = parser.add_subparsers(dest = "command", required = True)

    # add_parser("parse")：新增子命令 parse，对应 PDF 解析功能；
    # "pdf" 是位置参数：直接跟在命令后面，必须传，比如 input.pdf；
    # --output 是可选参数（命名参数），加了 required=True 变成必填；
    # help=：执行 --help 时展示提示文字。

    parse_command = subcommands.add_parser("parse")
    parse_command.add_argument("pdf", help="Input PDF path")
    parse_command.add_argument("--output", required=True, help="Output directory")

    # 读取终端输入，把所有参数打包成 args 对象，后续通过 args.xxx 获取值：
    # args.command → 子命令名 parse
    # args.pdf → 传入的 PDF 文件路径
    # args.output → 输出目录路径
    args = parser.parse_args()

    if args.command == "parse":
        parse_native_text(args.pdf, args.output)

    
if __name__ == "__main__":
    main()

