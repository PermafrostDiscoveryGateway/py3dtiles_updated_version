import argparse
import multiprocessing

from py3dtiles import convert


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Read/write 3dtiles files",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    convert._init_parser(parser)
    parser.add_argument("--verbose", "-v", action="count", default=0)

    args = parser.parse_args()

    convert._main(args)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
