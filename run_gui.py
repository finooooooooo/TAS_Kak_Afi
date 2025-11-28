import webview
import threading
import sys
import os

# Ensure we are running inside the correct directory context if needed
# But typically standard invocation works.

# Import the Flask app
from app import app

def start_server():
    """
    Starts the Flask server.
    """
    app.run(port=5000, threaded=True)

def main():
    """
    Launches the Desktop Window.
    """
    # Start Flask in a separate thread
    t = threading.Thread(target=start_server)
    t.daemon = True
    t.start()

    # Create the window
    webview.create_window('Kasir POS Enterprise', 'http://127.0.0.1:5000')

    # Start the webview loop
    webview.start()

if __name__ == '__main__':
    main()
