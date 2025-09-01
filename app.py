import os
from flask import Flask, render_template, request, redirect, url_for, send_from_directory, flash, session, abort, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from config import Config
from models import db, AdminUser, Customer, Document, Step, DEFAULT_STEPS
from utils import normalize_phone, gen_tracking_id, allowed_file, ensure_dir
from pabbly import send_whatsapp_template

def create_app():
    app = Flask(__name__, instance_relative_config=True, static_folder='static')
    app.config.from_object(Config)

    os.makedirs(app.instance_path, exist_ok=True)
    ensure_dir(app.config["UPLOAD_FOLDER"])

    db.init_app(app)

    login_manager = LoginManager(app)
    login_manager.login_view = "admin_login"

    @login_manager.user_loader
    def load_user(user_id):
        return AdminUser.query.get(int(user_id))

    with app.app_context():
        db.create_all()
        if AdminUser.query.count() == 0:
            admin = AdminUser(username="admin", password_hash=generate_password_hash("admin123"))
            db.session.add(admin)
            db.session.commit()
            print("Created default admin: username=admin, password=admin123 (CHANGE IT!)")

    @app.route("/healthz")
    def healthz():
        return jsonify({"status":"ok"})

    @app.route("/where")
    def where():
        return jsonify({
            "cwd": os.getcwd(),
            "instance_path": app.instance_path,
            "db_uri": app.config.get("SQLALCHEMY_DATABASE_URI"),
            "upload_folder": app.config.get("UPLOAD_FOLDER"),
        })

    @app.before_request
    def clear_admin_if_customer_paths():
        if request.path == "/" or request.path.startswith("/track") or request.path.startswith("/download"):
            if current_user.is_authenticated:
                logout_user()

    @app.route("/", methods=["GET", "POST"])
    def customer_home():
        if request.method == "POST":
            tracking_id = (request.form.get("tracking_id") or "").strip()
            return redirect(url_for("customer_status", tracking_id=tracking_id))
        return render_template("customer_home.html")

    def _compute_step_states(steps):
        completed_orders = [s.order for s in steps if s.is_done]
        next_order = (max(completed_orders) + 1) if completed_orders else 1
        states = []
        for s in steps:
            if s.is_done:
                states.append({"name": s.name, "status": "Completed", "time": s.updated_at})
            elif s.order == next_order:
                states.append({"name": s.name, "status": "In Process", "time": None})
            else:
                states.append({"name": s.name, "status": "Pending", "time": None})
        return states

    @app.route("/track/<tracking_id>")
    def customer_status(tracking_id):
        tracking_id = (tracking_id or "").strip()
        if not tracking_id:
            flash("Please enter a valid Tracking ID.", "warning")
            return redirect(url_for("customer_home"))
        c = Customer.query.filter_by(tracking_id=tracking_id).first()
        if not c:
            flash("Tracking ID not found.", "danger")
            return redirect(url_for("customer_home"))
        session["customer_tracking_id"] = tracking_id
        states = _compute_step_states(c.steps)
        any_completed = any(s.is_done for s in c.steps)
        return render_template("customer_status.html", customer=c, states=states, any_completed=any_completed)

    @app.route("/download/<kind>/<tracking_id>")
    def download_file(kind, tracking_id):
        c = Customer.query.filter_by(tracking_id=tracking_id).first_or_404()
        if kind == "invoice" and c.invoice_path:
            directory, filename = os.path.split(c.invoice_path)
            return send_from_directory(directory, filename, as_attachment=True)
        if kind == "courier" and c.courier_receipt_path:
            directory, filename = os.path.split(c.courier_receipt_path)
            return send_from_directory(directory, filename, as_attachment=True)
        abort(404)

    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        session.pop("customer_tracking_id", None)
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            user = AdminUser.query.filter_by(username=username).first()
            if user and check_password_hash(user.password_hash, password):
                login_user(user)
                return redirect(url_for("admin_dashboard"))
            flash("Invalid credentials.", "danger")
        return render_template("admin_login.html")

    @app.route("/admin/logout")
    @login_required
    def admin_logout():
        logout_user()
        return redirect(url_for("admin_login"))

    @app.route("/admin")
    @login_required
    def admin_dashboard():
        customers = Customer.query.order_by(Customer.created_at.desc()).all()
        return render_template("admin_dashboard.html", customers=customers)

    @app.route("/admin/add", methods=["GET", "POST"])
    @login_required
    def admin_add_customer():
        if request.method == "POST":
            name = (request.form.get("name") or "").strip()
            email = (request.form.get("email") or "").strip()
            phone = (request.form.get("phone") or "").strip()

            if not name or not phone:
                flash("Name and Phone are required.", "warning")
                return redirect(url_for("admin_add_customer"))

            existing = Customer.query.filter_by(phone=phone).first()
            if existing:
                flash("Customer exists with this phone number.", "danger")
                return redirect(url_for("admin_add_customer"))

            tracking_id = gen_tracking_id()
            c = Customer(name=name, email=email, phone=phone, tracking_id=tracking_id)
            db.session.add(c)
            db.session.flush()

            for idx, step_name in enumerate(DEFAULT_STEPS, start=1):
                db.session.add(Step(customer_id=c.id, name=step_name, order=idx))

            files = request.files.getlist("documents")
            for f in files:
                if not f or f.filename == "":
                    continue
                if allowed_file(f.filename, app.config["ALLOWED_EXTENSIONS"]):
                    fname = secure_filename(f.filename)
                    cust_dir = os.path.join(app.config["UPLOAD_FOLDER"], c.tracking_id)
                    ensure_dir(cust_dir)
                    save_path = os.path.join(cust_dir, fname)
                    f.save(save_path)
                    db.session.add(Document(customer_id=c.id, filename=fname, path=save_path))

            db.session.commit()

            ok, msg = send_whatsapp_template(
                name=c.name,
                phone=normalize_phone(c.phone, for_chatflow=True),
                tracking_id=c.tracking_id,
                workflow_url=app.config["PABBLY_WORKFLOW_URL"],
                api_token=app.config["PABBLY_API_TOKEN"]
            )
            flash(f"Customer created. Tracking ID: {c.tracking_id}. WhatsApp: {msg}", "success" if ok else "warning")
            return redirect(url_for("admin_dashboard"))
        return render_template("admin_add_customer.html")

    
# --- PATCH: safer admin_edit_customer with error handling ---
    @app.route("/admin/edit/<int:customer_id>", methods=["GET", "POST"])
    @login_required
    def admin_edit_customer(customer_id):
        c = Customer.query.get_or_404(customer_id)
        if request.method == "POST":
            try:
                c.name = (request.form.get("name") or "").strip() or c.name
                c.email = (request.form.get("email") or "").strip()

                files = request.files.getlist("documents")
                for f in files:
                    if not f or f.filename == "":
                        continue
                    if allowed_file(f.filename, app.config["ALLOWED_EXTENSIONS"]):
                        fname = secure_filename(f.filename)
                        cust_dir = os.path.join(app.config["UPLOAD_FOLDER"], c.tracking_id)
                        ensure_dir(cust_dir)
                        save_path = os.path.join(cust_dir, fname)
                        f.save(save_path)
                        db.session.add(Document(customer_id=c.id, filename=fname, path=save_path))

                invoice = request.files.get("invoice")
                if invoice and invoice.filename and allowed_file(invoice.filename, app.config["ALLOWED_EXTENSIONS"]):
                    fname = secure_filename(f"invoice_{invoice.filename}")
                    cust_dir = os.path.join(app.config["UPLOAD_FOLDER"], c.tracking_id)
                    ensure_dir(cust_dir)
                    save_path = os.path.join(cust_dir, fname)
                    invoice.save(save_path)
                    c.invoice_path = save_path

                courier = request.files.get("courier_receipt")
                if courier and courier.filename and allowed_file(courier.filename, app.config["ALLOWED_EXTENSIONS"]):
                    fname = secure_filename(f"courier_{courier.filename}")
                    cust_dir = os.path.join(app.config["UPLOAD_FOLDER"], c.tracking_id)
                    ensure_dir(cust_dir)
                    save_path = os.path.join(cust_dir, fname)
                    courier.save(save_path)
                    c.courier_receipt_path = save_path

                for s in c.steps:
                    done = request.form.get(f"step_{s.id}") == "on"
                    s.mark(done)

                db.session.commit()
                flash("Customer updated.", "success")
                return redirect(url_for("admin_dashboard"))
            except Exception as e:
                db.session.rollback()
                flash(f"Save failed: {e}", "danger")
                return redirect(url_for("admin_edit_customer", customer_id=customer_id))
        return render_template("admin_edit_customer.html", customer=c)
    @app.route("/admin/delete_doc/<int:doc_id>", methods=["POST"])
    @login_required
    def admin_delete_doc(doc_id):
        d = Document.query.get_or_404(doc_id)
        customer_id = d.customer_id
        try:
            if os.path.exists(d.path):
                os.remove(d.path)
        except Exception:
            pass
        db.session.delete(d)
        db.session.commit()
        flash("Document deleted.", "success")
        return redirect(url_for("admin_edit_customer", customer_id=customer_id))

    return app

if __name__ == "__main__":
    app = create_app()
    print("DB URI:", app.config["SQLALCHEMY_DATABASE_URI"])
    print("Instance:", app.instance_path)
    app.run(debug=True)