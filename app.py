from miniproject.app_factory import create_app

app = create_app()

if __name__ == "__main__":
    try:
        app.run(host="0.0.0.0", port=5050)
    finally:
        app.extensions["camera_streams"].close()
