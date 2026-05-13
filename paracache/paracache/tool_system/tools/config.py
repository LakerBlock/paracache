
from paracache.utils.network import get_user_tool_url
from paracache.core.config import get_config

USER_TOOL_URL  = get_user_tool_url()
FILE_KEY_NAME = get_config("backend.file_key_name","_file_param_names")