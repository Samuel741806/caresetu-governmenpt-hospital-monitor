"""Run the CareSetu development server."""
import os

from caregov import create_app

app = create_app()

if __name__ == "__main__":
    app.run(
        host=os.environ.get("CARESETU_HOST", "127.0.0.1"),
        port=int(os.environ.get("CARESETU_PORT", "5000")),
        debug=os.environ.get("CARESETU_DEBUG") == "1",
    )
