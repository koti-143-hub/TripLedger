"""Flask application entry point for BudgetTrip."""

import hmac
import os
import secrets
from flask import Flask, abort, jsonify, render_template, request, session
from mysql.connector import Error as MySQLError

from config import Config, _as_bool
from db import check_db_health, init_pool, release_request_connection
from routes.main import main_bp
from routes.auth import auth_bp
from routes.admin import admin_bp


BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(
        __name__,
        static_folder=os.path.join(BASE_DIR, "static"),
        template_folder=os.path.join(BASE_DIR, "templates"),
    )
    app.config.from_object(Config)
    app.config["DEBUG"] = _as_bool(os.environ.get("FLASK_DEBUG"), default=False)
    if test_config:
        app.config.update(test_config)

    # Initialize MySQL connection settings unless skipped in isolated unit tests
    if not app.config.get("SKIP_DB_POOL_INIT"):
        try:
            init_pool(app)
        except Exception:
            pass

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.teardown_appcontext(release_request_connection)

    def get_csrf_token() -> str:
        token = session.get("_csrf_token")
        if not token:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return token

    @app.before_request
    def protect_against_csrf():
        if not app.config.get("CSRF_ENABLED", True) or app.config.get("TESTING"):
            return None
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            expected = session.get("_csrf_token", "")
            provided = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
            if not expected or not provided or not hmac.compare_digest(expected, provided):
                abort(403)
        return None

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), camera=(), microphone=()")
        if app.config.get("SESSION_COOKIE_SECURE"):
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    @app.context_processor
    def inject_globals():
        return {
            "csrf_token": get_csrf_token,
            "current_user": {
                "user_id": session.get("user_id"),
                "name": session.get("user_name"),
                "email": session.get("user_email"),
                "role": session.get("user_role"),
            }
            if session.get("user_id")
            else None,
            "has_active_plan": bool(session.get("active_plan")),
        }

    @app.template_filter("inr")
    def format_inr(value) -> str:
        try:
            num = float(value)
        except (TypeError, ValueError):
            return "₹0"
        return f"₹{num:,.0f}" if num.is_integer() else f"₹{num:,.2f}"

    @app.route("/health")
    def health():
        ok, _ = check_db_health()
        status_code = 200 if ok else 503
        return jsonify({"status": "ok" if ok else "degraded", "database": "connected" if ok else "unavailable"}), status_code

    @app.errorhandler(404)
    def handle_404(error):
        return render_template("error.html", code=404, title="Page Not Found", message="The requested travel page or record could not be found."), 404

    @app.errorhandler(403)
    def handle_403(error):
        return render_template("error.html", code=403, title="Access Restricted", message="You do not have permission or a valid session token to perform this action."), 403

    @app.errorhandler(500)
    def handle_500(error):
        return render_template("error.html", code=500, title="Unexpected Server Error", message="An unexpected error occurred while processing your request. Please try again."), 500

    @app.errorhandler(MySQLError)
    def handle_mysql_error(error):
        return (
            render_template(
                "error.html",
                code=503,
                title="Database Connection Unavailable",
                message="BudgetTrip could not reach the MySQL database. Verify MySQL is running, budgettrip.sql is imported, and environment configuration is valid.",
            ),
            503,
        )

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    host = os.environ.get("HOST", "127.0.0.1")
    app.run(host=host, port=port, debug=bool(app.config.get("DEBUG", False)))
