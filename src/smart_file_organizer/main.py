"""アプリケーションの起動口。CLI の起動をこの1か所にまとめる。"""

from smart_file_organizer.cli.commands import app


def main() -> None:
    """コマンドラインアプリを起動する。"""
    app()


if __name__ == "__main__":
    main()
