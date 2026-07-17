from app import create_app

app = create_app()

if __name__ == '__main__':
    # On Windows, the reloader can sometimes cause [WinError 10038]
    # Using '127.0.0.1' is more stable than '0.0.0.0' for local development.
    # We also explicitly enable threading which is the default but helps stability.
    app.run(host='127.0.0.1', port=5000, debug=True, threaded=True)
