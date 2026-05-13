import tempfile
from paracache_server.core.errors import RuntimeError



class ServerSession:
    def __init__(self, uid: str, callback_url: str):
        """
        Server session class
        1. Initialize an instance of ServerSession class
        2. Assign passed uid and callback_url to instance attributes
        3. Try to create a temporary directory and assign it to instance's temp_dir attribute
        4. If exception occurs when creating temporary directory, throw RuntimeError with exception information
        """
        self.uid = uid
        self.callback_url = callback_url
        try:
            self.temp_dir = tempfile.TemporaryDirectory(prefix=f'paracache_temp_{uid}_',)
        except Exception as e:
            raise RuntimeError(f"Failed to create temp directories: {str(e)}")
