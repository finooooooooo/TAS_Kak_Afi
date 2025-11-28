from flask import Flask, redirect, url_for
from blueprints.auth import auth_bp
from blueprints.admin import admin_bp
from blueprints.pos import pos_bp
import os

app = Flask(__name__)
app.secret_key = 'supersecretkey_dev_only' # In real prod, this should be env var
app.config['UPLOAD_FOLDER'] = os.path.join(app.static_folder, 'uploads')

# Register Blueprints
app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(pos_bp)

# Root Redirect (Anti-Bug: Root 404)
@app.route('/')
def index():
    return redirect(url_for('auth.login'))

if __name__ == '__main__':
    app.run(debug=True)
