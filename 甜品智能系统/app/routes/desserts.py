from decimal import Decimal, InvalidOperation

from flask import Blueprint, current_app, redirect, render_template, request, url_for
from sqlalchemy import func

from ..extensions import db
from ..models import Dessert, Order
from ..services.storage import remove_image, save_image


desserts_bp = Blueprint("desserts", __name__)
ALLOWED_CATEGORIES = ["蛋糕", "糕点"]


@desserts_bp.route("/")
def index():
    return render_template("index.html")


@desserts_bp.route("/assistant")
def assistant():
    return render_template("assistant/index.html")


@desserts_bp.route("/desserts")
def dessert_list():
    selected = request.args.get("category", "").strip()
    if selected and selected not in ALLOWED_CATEGORIES:
        selected = ""

    query = Dessert.query
    if selected:
        query = query.filter(Dessert.category == selected)

    desserts = query.order_by(Dessert.created_at.desc()).all()

    category_counts = dict(
        db.session.query(Dessert.category, func.count(Dessert.id))
        .group_by(Dessert.category)
        .all()
    )
    total_count = sum(category_counts.values())

    categories = [{"name": "全部", "value": "", "count": total_count}]
    for name in ALLOWED_CATEGORIES:
        categories.append(
            {"name": name, "value": name, "count": category_counts.get(name, 0)}
        )

    return render_template(
        "desserts/list.html",
        desserts=desserts,
        categories=categories,
        selected_category=selected,
    )


@desserts_bp.route("/desserts/new", methods=["GET", "POST"])
def dessert_create():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        price_raw = request.form.get("price", "").strip()
        category = request.form.get("category", "蛋糕").strip()
        image_file = request.files.get("image")

        if not name or not price_raw:
            return render_template(
                "desserts/create.html",
                error="名称和价格必填。",
                form=request.form,
                categories=ALLOWED_CATEGORIES,
            )

        if category not in ALLOWED_CATEGORIES:
            return render_template(
                "desserts/create.html",
                error="请选择正确的分类。",
                form=request.form,
                categories=ALLOWED_CATEGORIES,
            )

        try:
            price = Decimal(price_raw)
        except (InvalidOperation, ValueError):
            return render_template(
                "desserts/create.html",
                error="价格格式不正确。",
                form=request.form,
                categories=ALLOWED_CATEGORIES,
            )

        image_filename = save_image(image_file, current_app.config["UPLOAD_FOLDER"])

        dessert = Dessert(
            name=name,
            description=description,
            price=price,
            image_filename=image_filename,
            category=category,
        )
        db.session.add(dessert)
        db.session.commit()
        return redirect(url_for("desserts.dessert_list"))

    return render_template("desserts/create.html", categories=ALLOWED_CATEGORIES)


@desserts_bp.route("/desserts/<int:dessert_id>/edit", methods=["GET", "POST"])
def dessert_edit(dessert_id):
    dessert = Dessert.query.get_or_404(dessert_id)

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        price_raw = request.form.get("price", "").strip()
        category = request.form.get("category", "蛋糕").strip()
        image_file = request.files.get("image")

        if not name or not price_raw:
            return render_template(
                "desserts/edit.html",
                dessert=dessert,
                error="名称和价格必填。",
                form=request.form,
                categories=ALLOWED_CATEGORIES,
            )

        if category not in ALLOWED_CATEGORIES:
            return render_template(
                "desserts/edit.html",
                dessert=dessert,
                error="请选择正确的分类。",
                form=request.form,
                categories=ALLOWED_CATEGORIES,
            )

        try:
            price = Decimal(price_raw)
        except (InvalidOperation, ValueError):
            return render_template(
                "desserts/edit.html",
                dessert=dessert,
                error="价格格式不正确。",
                form=request.form,
                categories=ALLOWED_CATEGORIES,
            )

        if image_file and image_file.filename:
            new_filename = save_image(image_file, current_app.config["UPLOAD_FOLDER"])
            if new_filename:
                remove_image(dessert.image_filename, current_app.config["UPLOAD_FOLDER"])
                dessert.image_filename = new_filename

        dessert.name = name
        dessert.description = description
        dessert.price = price
        dessert.category = category

        db.session.commit()
        return redirect(url_for("desserts.dessert_list"))

    return render_template("desserts/edit.html", dessert=dessert, categories=ALLOWED_CATEGORIES)


@desserts_bp.route("/desserts/<int:dessert_id>/delete", methods=["POST"])
def dessert_delete(dessert_id):
    dessert = Dessert.query.get_or_404(dessert_id)
    remove_image(dessert.image_filename, current_app.config["UPLOAD_FOLDER"])
    db.session.delete(dessert)
    db.session.commit()
    return redirect(url_for("desserts.dessert_list"))


@desserts_bp.route("/desserts/<int:dessert_id>/order", methods=["GET", "POST"])
def dessert_order(dessert_id):
    dessert = Dessert.query.get_or_404(dessert_id)

    if request.method == "POST":
        customer_name = request.form.get("customer_name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        quantity_raw = request.form.get("quantity", "1").strip()

        if not customer_name or not phone or not address:
            return render_template(
                "desserts/order_form.html",
                dessert=dessert,
                error="请完整填写收货信息。",
                form=request.form,
            )

        try:
            quantity = int(quantity_raw)
            if quantity <= 0:
                raise ValueError
        except ValueError:
            return render_template(
                "desserts/order_form.html",
                dessert=dessert,
                error="购买数量必须为正整数。",
                form=request.form,
            )

        total_amount = (Decimal(dessert.price) * quantity).quantize(Decimal("0.01"))

        order = Order(
            dessert_id=dessert.id,
            dessert_name=dessert.name,
            unit_price=dessert.price,
            quantity=quantity,
            customer_name=customer_name,
            phone=phone,
            address=address,
            total_amount=total_amount,
        )
        db.session.add(order)
        db.session.commit()
        return redirect(url_for("desserts.order_list"))

    return render_template("desserts/order_form.html", dessert=dessert)


@desserts_bp.route("/orders")
def order_list():
    orders = Order.query.order_by(Order.created_at.desc()).all()
    return render_template("orders/list.html", orders=orders)
