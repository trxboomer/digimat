import os


class script_exception(Exception):
    def __init__(self, log_path: str):
        self.log_path = f"{log_path}//log.txt"

    def check_exists(self):
        if os.path.isfile(self.log_path):
            return
        else:
            with open(self.log_path, "w") as file:
                pass

    def error(self, message: str):
        self.message = message

        super().__init__(self.message)
        with open(self.log_path, "w") as f:
            f.write(message)
