from flask import Blueprint, jsonify

blueprint = Blueprint("legacy", __name__, url_prefix="/legacy")


@blueprint.route("/orders/<int:order_id>", methods=["GET", "POST"])
def show_order(order_id):
    return jsonify(build_order(order_id))


def build_order(order_id):
    return {"id": order_id}
