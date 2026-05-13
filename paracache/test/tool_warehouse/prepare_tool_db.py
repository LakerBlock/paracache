from paracache.tool_system.tool_warehouse import scan_tools, enhance_tools_description, create_tool_embeddings
from paracache.core.logging import setup_logging


if __name__ == '__main__':
    setup_logging(log_level = 'debug')

    scan_tools()

    enhance_tools_description()

    create_tool_embeddings()
