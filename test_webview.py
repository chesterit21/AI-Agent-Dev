import os
os.environ["PYWEBVIEW_GUI"] = "qt"

import webview

webview.create_window("Test", "https://google.com")
webview.start()
